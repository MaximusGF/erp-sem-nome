"""claude-2 — 11/12/2026: tributos aproximados (Lei 12.741/2012) pela API "De Olho no Imposto" do IBPT, sem CSV.

Na venda a consumidor final, a nota informa o valor aproximado dos tributos, item a item, pela tabela do IBPT (uma
por UF, publicada a cada semestre). Antes era preciso baixar o CSV de cada UF e carregar no emissor; aqui o ERP
consulta a API do IBPT e guarda o resultado por NCM, UF, exceção e versão, com a vigência que o IBPT devolve:

- a rotina diária renova o que vence em até 7 dias e busca os NCMs dos produtos ativos que ainda não têm alíquota
  nas UFs das filiais (com limite por rodada, para não sobrecarregar a API);
- na emissão vale o que está guardado; NCM sem alíquota é consultado na hora (com tempo curto). Sem token ou com a
  API fora do ar, a nota sai sem o valor aproximado, mas nunca deixa de sair.

Contrato da API (o mesmo usado pelo NFePHP/sped-ibpt e pelo ACBr): GET https://apidoni.ibpt.org.br/api/v1/produtos
com token, cnpj, codigo (NCM), uf, ex, descricao, unidadeMedida, valor e gtin; resposta JSON com Codigo, UF, EX,
Descricao, Nacional, Estadual, Importado, Municipal, Tipo, VigenciaInicio, VigenciaFim (dd/mm/aaaa), Chave, Versao e
Fonte. Codigo vazio = NCM não encontrado. O token é gratuito e fica ligado ao CNPJ da empresa cadastrada no IBPT
(deolhonoimposto.ibpt.org.br › cadastrar empresa): variáveis IBPT_TOKEN e IBPT_CNPJ.
"""
from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import DateTime, Integer, Numeric, String, UniqueConstraint, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import q
from app.database import Base, get_db

log = logging.getLogger(__name__)
URL = "https://apidoni.ibpt.org.br/api/v1"
NACIONAIS = {"0", "3", "4", "5", "8"}  # origem da mercadoria: nacional (o resto usa a alíquota de importados)
TOLERANCIA_VENCIDA = timedelta(days=30)  # API fora do ar logo depois da virada: usa a versão anterior por até 30 dias
LIMITE_POR_RODADA = 300


class AliquotaIbpt(Base):
    __tablename__ = "fis_ibpt"
    __table_args__ = (UniqueConstraint("tipo", "codigo", "ex", "uf", "versao", name="uq_fis_ibpt"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    tipo: Mapped[str] = mapped_column(String(8), default="PRODUTO")  # PRODUTO (NCM) | SERVICO (LC 116)
    codigo: Mapped[str] = mapped_column(String(10), index=True)
    ex: Mapped[int] = mapped_column(Integer, default=0)
    uf: Mapped[str] = mapped_column(String(2), index=True)
    descricao: Mapped[str | None] = mapped_column(String(255))
    nacional: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)
    estadual: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)
    municipal: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)
    importado: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)
    vigencia_inicio: Mapped[date | None]
    vigencia_fim: Mapped[date | None] = mapped_column(index=True)
    versao: Mapped[str] = mapped_column(String(20))
    chave: Mapped[str | None] = mapped_column(String(20))
    fonte: Mapped[str | None] = mapped_column(String(80))
    consultado_em: Mapped[datetime] = mapped_column(DateTime)


def _cfg() -> tuple[str, str]:
    from app.config import settings
    return settings.ibpt_token, settings.ibpt_cnpj


def configurado() -> bool:
    token, cnpj = _cfg()
    return bool(token and len(cnpj) == 14)


def _data(s) -> date | None:
    try:
        return datetime.strptime(str(s).strip()[:10], "%d/%m/%Y").date() if s else None
    except ValueError:
        return None


def _dec(v) -> Decimal:
    try:
        return Decimal(str(v or 0)).quantize(Decimal("0.0001"))
    except Exception:  # noqa: BLE001
        return Decimal(0)


def _buscar(tipo: str, codigo: str, uf: str, ex: int, timeout: float) -> dict | None:
    """Uma consulta à API. None quando o código não existe na tabela; exceção quando a API falha."""
    import httpx
    token, cnpj = _cfg()
    params = {"token": token, "cnpj": cnpj, "codigo": codigo, "uf": uf}
    if tipo == "PRODUTO":
        params["ex"] = ex
    params.update({"descricao": "", "unidadeMedida": "", "valor": "0"})
    if tipo == "PRODUTO":
        params["gtin"] = ""
    r = httpx.get(f"{URL}/{'produtos' if tipo == 'PRODUTO' else 'servicos'}", params=params, timeout=timeout)
    r.raise_for_status()
    dados = r.json()
    if isinstance(dados, list):
        dados = dados[0] if dados else {}
    return dados if str(dados.get("Codigo") or "").strip() else None


def _guardar(db: Session, tipo: str, codigo: str, uf: str, ex: int, d: dict) -> AliquotaIbpt:
    versao = str(d.get("Versao") or "").strip()[:20] or "?"
    a = db.scalar(select(AliquotaIbpt).where(AliquotaIbpt.tipo == tipo, AliquotaIbpt.codigo == codigo, AliquotaIbpt.ex == ex,
                                             AliquotaIbpt.uf == uf, AliquotaIbpt.versao == versao))
    if a is None:
        a = AliquotaIbpt(tipo=tipo, codigo=codigo, ex=ex, uf=uf, versao=versao)
        db.add(a)
    a.descricao = str(d.get("Descricao") or "")[:255] or None
    a.nacional, a.estadual = _dec(d.get("Nacional")), _dec(d.get("Estadual"))
    a.municipal, a.importado = _dec(d.get("Municipal")), _dec(d.get("Importado"))
    a.vigencia_inicio, a.vigencia_fim = _data(d.get("VigenciaInicio")), _data(d.get("VigenciaFim"))
    a.chave, a.fonte = (str(d.get("Chave") or "")[:20] or None), (str(d.get("Fonte") or "")[:80] or None)
    a.consultado_em = datetime.now()
    db.flush()
    return a


def vigente(db: Session, codigo: str, uf: str, ex: int = 0, tipo: str = "PRODUTO", hoje: date | None = None,
            consultar: bool = True, timeout: float = 4.0) -> AliquotaIbpt | None:
    """A alíquota que vale hoje; sem ela guardada, consulta a API (se houver token). Nunca levanta exceção."""
    hoje = hoje or date.today()
    codigo = "".join(c for c in str(codigo or "") if c.isdigit())
    uf = (uf or "").upper()
    if not codigo or len(uf) != 2:
        return None
    base = select(AliquotaIbpt).where(AliquotaIbpt.tipo == tipo, AliquotaIbpt.codigo == codigo, AliquotaIbpt.ex == ex,
                                      AliquotaIbpt.uf == uf)
    atual = db.scalar(base.where((AliquotaIbpt.vigencia_inicio.is_(None)) | (AliquotaIbpt.vigencia_inicio <= hoje),
                                 (AliquotaIbpt.vigencia_fim.is_(None)) | (AliquotaIbpt.vigencia_fim >= hoje))
                      .order_by(AliquotaIbpt.vigencia_fim.desc()).limit(1))
    if atual is not None:
        return atual
    if consultar and configurado():
        try:
            with db.begin_nested():
                d = _buscar(tipo, codigo, uf, ex, timeout)
                if d is not None:
                    a = _guardar(db, tipo, codigo, uf, ex, d)
                    if a.vigencia_fim is None or a.vigencia_fim >= hoje:
                        return a
        except Exception as exc:  # noqa: BLE001 — API fora do ar não impede a nota
            log.warning("IBPT: falha ao consultar %s %s/%s: %s", tipo, codigo, uf, exc)
    # a versão anterior ainda serve por alguns dias (a nota com valor aproximado antigo é melhor que sem valor)
    return db.scalar(base.where(AliquotaIbpt.vigencia_fim >= hoje - TOLERANCIA_VENCIDA)
                     .order_by(AliquotaIbpt.vigencia_fim.desc()).limit(1))


def valores_item(a: AliquotaIbpt | None, valor: Decimal, origem: str | None) -> dict | None:
    """Federal (nacional ou importado, pela origem), estadual e municipal, em reais, sobre o valor do item."""
    if a is None or not valor:
        return None
    federal_pct = a.nacional if (origem or "0") in NACIONAIS else a.importado
    federal, estadual, municipal = (q(valor * p / 100) for p in (federal_pct, a.estadual, a.municipal))
    return {"federal": federal, "estadual": estadual, "municipal": municipal, "total": federal + estadual + municipal,
            "chave": a.chave, "versao": a.versao, "fonte": a.fonte}


def texto_nota(totais: dict) -> str:
    municipal = f" e R$ {totais['municipal']:.2f} Municipal" if totais["municipal"] else ""
    chave = f" {totais['chave']}" if totais.get("chave") else ""
    versao = f" {totais['versao']}" if totais.get("versao") else ""
    return (f"Trib aprox R$ {totais['federal']:.2f} Federal, R$ {totais['estadual']:.2f} Estadual{municipal}"
            f" (Lei 12.741/2012). Fonte: IBPT{chave}{versao}")


def rotina(db: Session, limite: int = LIMITE_POR_RODADA, hoje: date | None = None) -> str:
    """Diária: renova o que vence em até 7 dias e busca os NCMs dos produtos ativos nas UFs das filiais."""
    if not configurado():
        return "IBPT: sem token (IBPT_TOKEN e IBPT_CNPJ); notas saem sem o valor aproximado dos tributos"
    from app.modules.cadastros.models import Produto
    from app.modules.core.models import Filial
    hoje = hoje or date.today()
    ufs = sorted({f.uf for f in db.scalars(select(Filial).where(Filial.ativa)) if f.uf})
    ncms = sorted({"".join(c for c in (n or "") if c.isdigit()) for n in db.scalars(
        select(Produto.ncm).where(Produto.ativo.is_(True), Produto.ncm.is_not(None)).distinct())} - {""})
    feitos = falhas = 0
    for uf in ufs:
        for ncm in ncms:
            if feitos + falhas >= limite:
                break
            a = db.scalar(select(AliquotaIbpt).where(AliquotaIbpt.tipo == "PRODUTO", AliquotaIbpt.codigo == ncm,
                                                     AliquotaIbpt.ex == 0, AliquotaIbpt.uf == uf)
                          .order_by(AliquotaIbpt.vigencia_fim.desc()).limit(1))
            if a is not None and (a.vigencia_fim is None or a.vigencia_fim > hoje + timedelta(days=7)):
                continue
            try:
                with db.begin_nested():
                    d = _buscar("PRODUTO", ncm, uf, 0, 10.0)
                    if d is not None:
                        _guardar(db, "PRODUTO", ncm, uf, 0, d)
                feitos += 1
            except Exception as exc:  # noqa: BLE001
                falhas += 1
                log.warning("IBPT: falha em %s/%s: %s", ncm, uf, exc)
    db.flush()
    return f"IBPT: {feitos} consulta(s), {falhas} falha(s), {len(ncms)} NCM(s) em {len(ufs)} UF(s)"


# ---- tela: situação da tabela ---------------------------------------------------------------------------------------

router = APIRouter()


@router.get("/ibpt")
def situacao(db: Session = Depends(get_db)):
    """O que a tela de tabelas oficiais mostra: token configurado, versões em uso e o que falta."""
    from app.modules.cadastros.models import Produto
    hoje = date.today()
    por_uf = db.execute(select(AliquotaIbpt.uf, AliquotaIbpt.versao, func.count(AliquotaIbpt.id), func.max(AliquotaIbpt.vigencia_fim),
                               func.max(AliquotaIbpt.consultado_em))
                        .where(AliquotaIbpt.vigencia_fim >= hoje).group_by(AliquotaIbpt.uf, AliquotaIbpt.versao)).all()
    com = set(db.scalars(select(AliquotaIbpt.codigo).where(AliquotaIbpt.vigencia_fim >= hoje)))
    ncms = {"".join(c for c in (n or "") if c.isdigit()) for n in db.scalars(
        select(Produto.ncm).where(Produto.ativo.is_(True), Produto.ncm.is_not(None)).distinct())} - {""}
    return {"configurado": configurado(), "automatico": True,
            "como_configurar": None if configurado() else
            "Cadastre a empresa em deolhonoimposto.ibpt.org.br (gratuito), copie o token e informe IBPT_TOKEN e IBPT_CNPJ "
            "nas variáveis do servidor. Daí em diante a tabela se atualiza sozinha.",
            "tabelas": [{"uf": uf, "versao": v, "ncms": n, "vigente_ate": fim, "atualizada_em": em} for uf, v, n, fim, em in por_uf],
            "ncms_produtos": len(ncms), "ncms_sem_aliquota": len(ncms - com)}


@router.post("/ibpt/atualizar")
def atualizar(db: Session = Depends(get_db)):
    r = rotina(db)
    db.commit()
    return {"resultado": r, **situacao(db)}
