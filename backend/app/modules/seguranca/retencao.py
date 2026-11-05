"""Retenção da auditoria (claude-1 — produção): arquiva em arquivo comprimido e com hash as linhas antigas de
`auditoria` (requisições) e `auditoria_alteracoes` (alterações campo a campo) e as exclui em lotes.

Regras:
- prazos em meses por tabela (`AUDITORIA_RETENCAO_MESES` e `AUDITORIA_ALTERACOES_RETENCAO_MESES`);
- de `auditoria_alteracoes` só sai o que já foi selado no log imutável (`id <= max(seg_log_imutavel.origem_ate)`),
  para a cadeia continuar verificável: `governanca.verificar_cadeia` confere a origem arquivada pelo hash do
  arquivo e das linhas, e a marca como "arquivada" em vez de "excluída";
- cada arquivo (JSON Lines + gzip) tem o SHA-256 registrado em `seg_auditoria_arquivos`, com a faixa de ids.

Serviço: dá flush e nunca commit (a rotina do agendador confirma).
"""
import gzip
import hashlib
import json
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.config import settings
from app.modules.seguranca.identidades_models import ArquivoAuditoria, LogImutavel
from app.modules.seguranca.models import Auditoria, AuditoriaAlteracao

LOTE_EXCLUSAO = 1000
TABELAS = {"auditoria": Auditoria, "auditoria_alteracoes": AuditoriaAlteracao}


def politica() -> dict:
    return {"auditoria": settings.auditoria_retencao_meses,
            "auditoria_alteracoes": settings.auditoria_alteracoes_retencao_meses,
            "pasta": settings.auditoria_arquivo_dir, "limite_por_execucao": settings.auditoria_arquivo_limite}


def _menos_meses(momento: datetime, meses: int) -> datetime:
    ano, mes = divmod(momento.year * 12 + (momento.month - 1) - meses, 12)
    return momento.replace(year=ano, month=mes + 1, day=1, hour=0, minute=0, second=0, microsecond=0)


def corte(tabela: str, agora: datetime | None = None) -> datetime:
    """Linhas com data_hora anterior ao corte podem sair (início do mês, contado em meses inteiros)."""
    return _menos_meses(agora or datetime.now(), politica()[tabela])


def _pasta() -> Path:
    p = Path(settings.auditoria_arquivo_dir)
    if not p.is_absolute():
        raise RegraNegocio("AUDITORIA_ARQUIVO_DIR precisa ser um caminho absoluto")
    p.mkdir(parents=True, exist_ok=True)
    return p


def _linha(obj) -> dict:
    d = {}
    for c in obj.__table__.columns:
        v = getattr(obj, c.key)
        d[c.key] = v.isoformat() if isinstance(v, datetime) else v
    return d


def _sha256(caminho: Path) -> str:
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1024 * 1024), b""):
            h.update(bloco)
    return h.hexdigest()


def elegiveis(db: Session, tabela: str, agora: datetime | None = None):
    modelo = TABELAS[tabela]
    stmt = select(modelo).where(modelo.data_hora < corte(tabela, agora))
    if tabela == "auditoria_alteracoes":
        selado_ate = db.scalar(select(func.max(LogImutavel.origem_ate))) or 0
        stmt = stmt.where(modelo.id <= selado_ate)  # só o que já está no livro encadeado
    return stmt.order_by(modelo.id)


def arquivar_tabela(db: Session, tabela: str, agora: datetime | None = None, limite: int | None = None) -> dict:
    modelo = TABELAS[tabela]
    limite = limite or settings.auditoria_arquivo_limite
    linhas = list(db.scalars(elegiveis(db, tabela, agora).limit(limite)))
    if not linhas:
        return {"tabela": tabela, "arquivadas": 0, "arquivo": None}
    momento = datetime.now()
    nome = f"{tabela}_{linhas[0].id}-{linhas[-1].id}_{momento:%Y%m%d_%H%M%S}.jsonl.gz"
    caminho = _pasta() / nome
    with gzip.open(caminho, "wt", encoding="utf-8") as f:
        for a in linhas:
            f.write(json.dumps(_linha(a), ensure_ascii=False, sort_keys=True) + "\n")
    registro = ArquivoAuditoria(
        tabela=tabela, arquivo=str(caminho), sha256=_sha256(caminho), tamanho=caminho.stat().st_size,
        linhas=len(linhas), id_inicial=linhas[0].id, id_final=linhas[-1].id,
        data_inicial=min(a.data_hora for a in linhas), data_final=max(a.data_hora for a in linhas),
        corte=corte(tabela, agora), gerado_em=momento)
    db.add(registro)
    db.flush()
    ids = [a.id for a in linhas]
    for i in range(0, len(ids), LOTE_EXCLUSAO):  # exclui em lotes, depois de o arquivo estar gravado
        db.execute(delete(modelo).where(modelo.id.in_(ids[i:i + LOTE_EXCLUSAO])).execution_options(
            synchronize_session=False))
        db.flush()
    return {"tabela": tabela, "arquivadas": len(linhas), "arquivo": str(caminho), "sha256": registro.sha256}


def arquivar(db: Session, agora: datetime | None = None) -> dict:
    r = {t: arquivar_tabela(db, t, agora) for t in TABELAS}
    return {"auditoria": r["auditoria"]["arquivadas"], "auditoria_alteracoes": r["auditoria_alteracoes"]["arquivadas"],
            "arquivos": [x["arquivo"] for x in r.values() if x["arquivo"]]}


def pendentes(db: Session, agora: datetime | None = None) -> dict:
    return {t: db.scalar(select(func.count()).select_from(elegiveis(db, t, agora).subquery())) or 0 for t in TABELAS}


# ---- leitura do arquivo (verificação da cadeia) ---------------------------------------------------------------

class LeitorArquivos:
    """Carrega, sob demanda e uma vez por verificação, as linhas arquivadas de `auditoria_alteracoes`."""

    def __init__(self, db: Session):
        self.db = db
        self._faixas = list(db.scalars(select(ArquivoAuditoria).where(
            ArquivoAuditoria.tabela == "auditoria_alteracoes").order_by(ArquivoAuditoria.id_inicial)))
        self._cache: dict[int, dict[int, SimpleNamespace] | str] = {}

    def _carregar(self, arq: ArquivoAuditoria) -> dict[int, SimpleNamespace] | str:
        if arq.id in self._cache:
            return self._cache[arq.id]
        caminho = Path(arq.arquivo)
        if not caminho.exists():
            resultado: dict | str = f"arquivo {caminho.name} não encontrado"
        elif _sha256(caminho) != arq.sha256:
            resultado = f"arquivo {caminho.name} alterado (SHA-256 não confere)"
        else:
            resultado = {}
            with gzip.open(caminho, "rt", encoding="utf-8") as f:
                for texto in f:
                    d = json.loads(texto)
                    d["data_hora"] = datetime.fromisoformat(d["data_hora"])
                    resultado[d["id"]] = SimpleNamespace(**d)
        self._cache[arq.id] = resultado
        return resultado

    def linhas(self, ids: list[int]) -> tuple[list | None, str | None]:
        """(linhas arquivadas na ordem dos ids, problema). Sem arquivo que cubra os ids: (None, None)."""
        achadas: dict[int, SimpleNamespace] = {}
        for i in ids:
            arq = next((a for a in self._faixas if a.id_inicial <= i <= a.id_final), None)
            if arq is None:
                return None, None
            conteudo = self._carregar(arq)
            if isinstance(conteudo, str):
                return None, conteudo
            if i in conteudo:
                achadas[i] = conteudo[i]
        if len(achadas) != len(ids):
            return None, None
        return [achadas[i] for i in sorted(ids)], None
