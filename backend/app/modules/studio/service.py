"""claude-2 — Studio de projetos (IJP Design Studio, fase F1 — fundação), dentro do ERP.

O que esta camada garante (especificação: CORE-01 a CORE-05, CAD3-06, capítulo 2.4 e estados ST-01 a ST-06):
  - projeto de interiores com cliente do cadastro único (ou referência provisória), local da obra, responsável e,
    opcionalmente, a obra de Projetos e obras; código e revisão 1 criados na mesma transação, com chave de
    idempotência;
  - revisões com estados RASCUNHO → EM_ANALISE → APROVADA ou DEVOLVIDA; aprovada é imutável e a anterior fica
    SUBSTITUIDA; devolver ou pedir mudança abre uma revisão filha em rascunho, copiando o conteúdo;
  - toda alteração da cena é um comando com versão de base: versão divergente → 409 sem gravar nada; o mesmo
    comando repetido devolve o mesmo resultado; payload diferente com a mesma chave → 409; desfazer aplica o
    comando inverso registrado;
  - hash canônico do conteúdo da revisão no envio e na decisão (quem aprova, aprova exatamente o que viu);
  - arquivos do projeto no armazenamento (disco local ou bucket S3), com SHA-256 e remoção só por desvínculo.

Os ambientes 3D (módulo ambientes3d) são o conteúdo da revisão nesta fase; a planta, os móveis e a captura
continuam editados no editor de ambientes, que agora respeita o estado da revisão.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import ForeignKey, String, Text, UniqueConstraint, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, Timestamped, get_db
from app.modules.seguranca.service import Contexto, perm
from app.modules.studio import armazenamento as arm

STATUS_PROJETO = ("ABERTO", "EM_ANDAMENTO", "SUSPENSO", "ENCERRADO", "ARQUIVADO")
STATUS_REVISAO = ("RASCUNHO", "EM_ANALISE", "APROVADA", "DEVOLVIDA", "SUBSTITUIDA")
FINALIDADES = ("FOTO", "PLANTA", "MEDICAO", "CONTRATO", "MODELO_3D", "RENDER", "DOCUMENTO", "OUTRO")
ARQUIVO_MAX_MB = 100


class ProjetoStudio(Timestamped, Base):
    __tablename__ = "stu_projetos"
    __table_args__ = (UniqueConstraint("filial_id", "codigo", name="uq_stu_projeto_codigo"),)

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    nome: Mapped[str] = mapped_column(String(150))
    descricao: Mapped[str | None] = mapped_column(Text)
    cliente_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"), index=True)
    cliente_provisorio: Mapped[str | None] = mapped_column(String(150))   # cliente ainda sem cadastro
    local_obra: Mapped[str | None] = mapped_column(Text)                  # JSON: cep, logradouro, numero, bairro, cidade, uf
    responsavel_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    obra_id: Mapped[int | None] = mapped_column(ForeignKey("prj_projetos.id"))  # Projetos e obras, quando houver
    dossie_id: Mapped[int | None] = mapped_column(ForeignKey("cml_dossies.id"), index=True)  # dossiê comercial (One Stop Shop)
    status: Mapped[str] = mapped_column(String(12), default="ABERTO", index=True)
    versao: Mapped[int] = mapped_column(default=1)                        # controle otimista do cadastro
    revisao_rascunho_id: Mapped[int | None] = mapped_column(ForeignKey("stu_revisoes.id", use_alter=True))
    revisao_aprovada_id: Mapped[int | None] = mapped_column(ForeignKey("stu_revisoes.id", use_alter=True))
    arquivado_em: Mapped[datetime | None]
    motivo_arquivamento: Mapped[str | None] = mapped_column(String(300))
    chave_idempotencia: Mapped[str | None] = mapped_column(String(80), unique=True)
    hash_criacao: Mapped[str | None] = mapped_column(String(64))
    origem_projeto_id: Mapped[int | None] = mapped_column(ForeignKey("stu_projetos.id"))  # duplicado de
    criado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class RevisaoStudio(Timestamped, Base):
    __tablename__ = "stu_revisoes"
    __table_args__ = (UniqueConstraint("projeto_id", "sequencia", name="uq_stu_revisao_seq"),)

    projeto_id: Mapped[int] = mapped_column(ForeignKey("stu_projetos.id"), index=True)
    sequencia: Mapped[int]
    revisao_pai_id: Mapped[int | None] = mapped_column(ForeignKey("stu_revisoes.id"))
    status: Mapped[str] = mapped_column(String(12), default="RASCUNHO")
    versao_cena: Mapped[int] = mapped_column(default=1)
    motivo: Mapped[str | None] = mapped_column(String(300))
    hash_conteudo: Mapped[str | None] = mapped_column(String(64))
    enviada_em: Mapped[datetime | None]
    enviada_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    decidida_em: Mapped[datetime | None]
    decidida_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    motivo_decisao: Mapped[str | None] = mapped_column(String(500))
    criada_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class ComandoStudio(Timestamped, Base):
    __tablename__ = "stu_comandos"

    revisao_id: Mapped[int] = mapped_column(ForeignKey("stu_revisoes.id"), index=True)
    comando_id: Mapped[str] = mapped_column(String(64), unique=True)
    tipo: Mapped[str] = mapped_column(String(40))
    dados: Mapped[str] = mapped_column(Text)
    hash_dados: Mapped[str] = mapped_column(String(64))
    inverso: Mapped[str | None] = mapped_column(Text)        # comando que desfaz este (JSON: tipo, dados)
    versao_base: Mapped[int]
    versao_resultado: Mapped[int]
    resultado: Mapped[str | None] = mapped_column(Text)
    desfeito: Mapped[bool] = mapped_column(default=False)
    desfaz_comando_id: Mapped[int | None] = mapped_column(ForeignKey("stu_comandos.id"))
    autor_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class ArquivoStudio(Timestamped, Base):
    __tablename__ = "stu_arquivos"

    projeto_id: Mapped[int] = mapped_column(ForeignKey("stu_projetos.id"), index=True)
    revisao_id: Mapped[int | None] = mapped_column(ForeignKey("stu_revisoes.id"))
    nome: Mapped[str] = mapped_column(String(200))
    finalidade: Mapped[str] = mapped_column(String(12))
    mime: Mapped[str] = mapped_column(String(100))
    tamanho: Mapped[int]
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    chave: Mapped[str] = mapped_column(String(200))
    destino: Mapped[str] = mapped_column(String(8))         # local | s3
    status: Mapped[str] = mapped_column(String(10), default="ATIVO")   # ATIVO | REMOVIDO
    motivo_remocao: Mapped[str | None] = mapped_column(String(300))
    enviado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


# ---- utilitários ---------------------------------------------------------------------------------------------------

def _conflito(codigo: str, mensagem: str, **extra) -> HTTPException:
    """409 no formato de erro de validação (lista com msg), que a tela do ERP já sabe exibir; `type` leva o código."""
    return HTTPException(409, [{"loc": ["body"], "msg": mensagem, "type": codigo, **extra}])


def _agora() -> datetime:
    return datetime.now().replace(microsecond=0)


def _hash_json(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def _projeto(db: Session, ctx, id: int) -> ProjetoStudio:
    p = db.get(ProjetoStudio, id)
    if p is None or p.filial_id not in (ctx.filiais_ids or []):
        raise RegraNegocio("Projeto não encontrado")
    return p


def _revisao(db: Session, ctx, id: int) -> tuple[RevisaoStudio, ProjetoStudio]:
    r = db.get(RevisaoStudio, id)
    if r is None:
        raise RegraNegocio("Revisão não encontrada")
    return r, _projeto(db, ctx, r.projeto_id)


def _ambientes(db: Session, revisao_id: int):
    from app.modules.ambientes3d.service import Ambiente3D
    return list(db.scalars(select(Ambiente3D).where(Ambiente3D.studio_revisao_id == revisao_id).order_by(Ambiente3D.id)))


def hash_revisao(db: Session, revisao_id: int) -> str:
    from app.modules.ambientes3d.service import conteudo_canonico
    conteudo = sorted((conteudo_canonico(db, a) for a in _ambientes(db, revisao_id)), key=lambda c: (c["nome"], _hash_json(c)))
    return _hash_json(conteudo)


def _editavel(r: RevisaoStudio) -> None:
    if r.status != "RASCUNHO":
        raise RegraNegocio(f"A revisão {r.sequencia} está {r.status.replace('_', ' ').lower()} e não pode ser alterada: "
                           "peça uma nova revisão")


def registrar_edicao_direta(db: Session, ctx, revisao_id: int, descricao: str) -> None:
    """Chamado pelo editor de ambientes antes de alterar um ambiente do Studio: confere a revisão e conta a edição
    na versão da cena (fica no histórico, sem desfazer automático)."""
    r = db.get(RevisaoStudio, revisao_id)
    if r is None:
        return
    _editavel(r)
    db.add(ComandoStudio(revisao_id=r.id, comando_id=uuid.uuid4().hex, tipo="ambiente.editar",
                         dados=json.dumps({"descricao": descricao[:200]}, ensure_ascii=False), hash_dados="",
                         versao_base=r.versao_cena, versao_resultado=r.versao_cena + 1, autor_id=ctx.usuario.id))
    r.versao_cena += 1


def _nova_revisao(db: Session, ctx, p: ProjetoStudio, base: RevisaoStudio | None, motivo: str | None) -> RevisaoStudio:
    from app.modules.ambientes3d.service import copiar
    seq = (db.scalar(select(func.max(RevisaoStudio.sequencia)).where(RevisaoStudio.projeto_id == p.id)) or 0) + 1
    r = RevisaoStudio(projeto_id=p.id, sequencia=seq, revisao_pai_id=base.id if base else None, status="RASCUNHO",
                      motivo=(motivo or None) and motivo[:300], criada_por_id=ctx.usuario.id)
    db.add(r)
    db.flush()
    if base is not None:
        for a in _ambientes(db, base.id):
            copiar(db, ctx, a, r.id)
    p.revisao_rascunho_id = r.id
    return r


# ---- projeto (CORE-01, CORE-02, CORE-03) ---------------------------------------------------------------------------

def _validar_cliente(db: Session, ctx, cliente_id: int | None, provisorio: str | None) -> None:
    from app.modules.cadastros.models import Parceiro
    if cliente_id is None and not (provisorio or "").strip():
        raise RegraNegocio("Informe o cliente do cadastro ou um nome provisório")
    if cliente_id is not None:
        c = db.get(Parceiro, cliente_id)
        if c is None or (c.coligada_id not in (None, ctx.coligada.id)):
            raise RegraNegocio("Cliente não encontrado")


def _validar_dossie(db: Session, dossie_id: int | None, cliente_id: int | None) -> None:
    if dossie_id is None:
        return
    from app.modules.formalizacao.models import DossieProjeto
    d = db.get(DossieProjeto, dossie_id)
    if d is None:
        raise RegraNegocio("Dossiê comercial não encontrado")
    if cliente_id is not None and d.cliente_id != cliente_id:
        raise RegraNegocio("O dossiê é de outro cliente")


def criar_projeto(db: Session, ctx, dados: "ProjetoIn", chave: str | None) -> ProjetoStudio:
    from app.modules.core.service import proximo_numero
    filial_id = dados.filial_id or (ctx.filial.id if ctx.filial else None)
    if filial_id is None or filial_id not in (ctx.filiais_ids or []):
        raise RegraNegocio("Selecione uma filial do seu acesso")
    chave = chave or dados.chave_idempotencia
    h = _hash_json(dados.model_dump(exclude={"chave_idempotencia"}))
    if chave:
        existente = db.scalar(select(ProjetoStudio).where(ProjetoStudio.chave_idempotencia == chave))
        if existente is not None:
            if existente.hash_criacao != h:
                raise _conflito("CHAVE_REPETIDA", "Esta chave de idempotência já foi usada com outros dados")
            return existente
    _validar_cliente(db, ctx, dados.cliente_id, dados.cliente_provisorio)
    if dados.obra_id is not None:
        from app.modules.projetos.models import Projeto as Obra
        o = db.get(Obra, dados.obra_id)
        if o is None:
            raise RegraNegocio("Obra não encontrada em Projetos e obras")
    _validar_dossie(db, dados.dossie_id, dados.cliente_id)
    n = proximo_numero(db, filial_id, "STUDIO_PROJETO")
    p = ProjetoStudio(filial_id=filial_id, dossie_id=dados.dossie_id, codigo=f"ST{_agora():%y}-{n:04d}", nome=dados.nome.strip(),
                      descricao=dados.descricao, cliente_id=dados.cliente_id,
                      cliente_provisorio=(dados.cliente_provisorio or "").strip() or None,
                      local_obra=json.dumps(dados.local_obra, ensure_ascii=False) if dados.local_obra else None,
                      responsavel_id=dados.responsavel_id or ctx.usuario.id, obra_id=dados.obra_id,
                      chave_idempotencia=chave, hash_criacao=h, criado_por_id=ctx.usuario.id)
    db.add(p)
    db.flush()
    _nova_revisao(db, ctx, p, None, "Revisão inicial")
    return p


def duplicar_projeto(db: Session, ctx, p: ProjetoStudio) -> ProjetoStudio:
    """Novo projeto a partir do conteúdo mais recente, sem aprovações (CORE-01)."""
    from app.modules.core.service import proximo_numero
    base_id = p.revisao_rascunho_id or p.revisao_aprovada_id
    base = db.get(RevisaoStudio, base_id) if base_id else None
    n = proximo_numero(db, p.filial_id, "STUDIO_PROJETO")
    novo = ProjetoStudio(filial_id=p.filial_id, codigo=f"ST{_agora():%y}-{n:04d}", nome=f"Cópia de {p.nome}"[:150],
                         descricao=p.descricao, cliente_id=p.cliente_id, cliente_provisorio=p.cliente_provisorio,
                         local_obra=p.local_obra, responsavel_id=ctx.usuario.id, obra_id=p.obra_id, dossie_id=p.dossie_id,
                         origem_projeto_id=p.id, criado_por_id=ctx.usuario.id)
    db.add(novo)
    db.flush()
    _nova_revisao(db, ctx, novo, base, f"Duplicado de {p.codigo}")
    return novo


# ---- comandos (capítulo 2.4, CAD3-06) ------------------------------------------------------------------------------

def _cmd_ambiente_criar(db: Session, ctx, r: RevisaoStudio, p: ProjetoStudio, d: dict) -> tuple[dict, dict]:
    from app.modules.ambientes3d.service import criar
    nome = str(d.get("nome") or "").strip()
    if not 3 <= len(nome) <= 120:
        raise RegraNegocio("Nome do ambiente: de 3 a 120 caracteres")
    largura, profundidade = float(d.get("largura", 4)), float(d.get("profundidade", 3))
    pe = float(d.get("pe_direito", 2.7))
    if not (1 <= largura <= 50 and 1 <= profundidade <= 50 and 2 <= pe <= 8):
        raise RegraNegocio("Medidas fora do permitido (lados de 1 a 50 m, pé-direito de 2 a 8 m)")
    planta = {"vertices": [[0, 0], [largura, 0], [largura, profundidade], [0, profundidade]], "pe_direito": pe,
              "aberturas": [{"id": "porta-1", "tipo": "PORTA", "parede": 0, "inicio": 0.3, "largura": 0.8, "altura": 2.1,
                             "peitoril": 0}]}
    a = criar(db, ctx, nome, str(d.get("tipo") or "SALA"), p.filial_id, planta)
    a.studio_revisao_id, a.parceiro_id = r.id, p.cliente_id
    return {"ambiente_id": a.id}, {"tipo": "ambiente.remover", "dados": {"ambiente_id": a.id}}


def _ambiente_da_revisao(db: Session, r: RevisaoStudio, d: dict, na_revisao: bool = True):
    from app.modules.ambientes3d.service import Ambiente3D
    a = db.get(Ambiente3D, int(d.get("ambiente_id") or 0))
    if a is None or (na_revisao and a.studio_revisao_id != r.id):
        raise RegraNegocio("Ambiente não pertence a esta revisão")
    return a


def _cmd_ambiente_renomear(db: Session, ctx, r, p, d: dict) -> tuple[dict, dict]:
    a = _ambiente_da_revisao(db, r, d)
    nome = str(d.get("nome") or "").strip()
    if not 3 <= len(nome) <= 120:
        raise RegraNegocio("Nome do ambiente: de 3 a 120 caracteres")
    antigo, a.nome = a.nome, nome
    return {"ambiente_id": a.id}, {"tipo": "ambiente.renomear", "dados": {"ambiente_id": a.id, "nome": antigo}}


def _cmd_ambiente_remover(db: Session, ctx, r, p, d: dict) -> tuple[dict, dict]:
    a = _ambiente_da_revisao(db, r, d)
    a.studio_revisao_id = None  # desvinculado, não apagado: desfazer traz de volta com tudo
    return {"ambiente_id": a.id}, {"tipo": "ambiente.restaurar", "dados": {"ambiente_id": a.id}}


def _cmd_ambiente_restaurar(db: Session, ctx, r, p, d: dict) -> tuple[dict, dict]:
    a = _ambiente_da_revisao(db, r, d, na_revisao=False)
    removido = any(json.loads(c.dados).get("ambiente_id") == a.id for c in db.scalars(
        select(ComandoStudio).where(ComandoStudio.revisao_id == r.id, ComandoStudio.tipo == "ambiente.remover")))
    if a.studio_revisao_id is not None or not removido:
        raise RegraNegocio("Só volta à revisão um ambiente que foi removido dela")
    a.studio_revisao_id = r.id
    return {"ambiente_id": a.id}, {"tipo": "ambiente.remover", "dados": {"ambiente_id": a.id}}


def _cmd_ambiente_importar(db: Session, ctx, r, p, d: dict) -> tuple[dict, dict]:
    """Traz para a revisão um ambiente avulso (do editor de ambientes) ou uma cópia de ambiente de outro projeto."""
    from app.modules.ambientes3d.service import copiar
    a = _ambiente_da_revisao(db, r, d, na_revisao=False)
    if a.filial_id != p.filial_id:
        raise RegraNegocio("O ambiente é de outra filial")
    if a.studio_revisao_id is None and not d.get("copiar"):
        a.studio_revisao_id = r.id
        alvo = a
    else:
        alvo = copiar(db, ctx, a, r.id)
    return {"ambiente_id": alvo.id}, {"tipo": "ambiente.remover", "dados": {"ambiente_id": alvo.id}}


COMANDOS = {
    "ambiente.criar": _cmd_ambiente_criar,
    "ambiente.renomear": _cmd_ambiente_renomear,
    "ambiente.remover": _cmd_ambiente_remover,
    "ambiente.restaurar": _cmd_ambiente_restaurar,
    "ambiente.importar": _cmd_ambiente_importar,
}


def executar_comando(db: Session, ctx, revisao_id: int, comando_id: str, tipo: str, dados: dict, versao_base: int,
                     validar: bool = False, desfaz: ComandoStudio | None = None) -> dict:
    r, p = _revisao(db, ctx, revisao_id)
    h = _hash_json({"tipo": tipo, "dados": dados})
    anterior = db.scalar(select(ComandoStudio).where(ComandoStudio.comando_id == comando_id))
    if anterior is not None and not validar:
        if anterior.revisao_id != r.id or anterior.hash_dados != h:
            raise _conflito("CHAVE_REPETIDA", "Este comando já foi usado com outros dados")
        return {"versao": anterior.versao_resultado, "repetido": True, **json.loads(anterior.resultado or "{}")}
    if tipo not in COMANDOS:
        raise RegraNegocio(f"Comando desconhecido: {tipo}")
    _editavel(r)
    if p.status == "ARQUIVADO":
        raise RegraNegocio("Projeto arquivado: reative para alterar")
    if versao_base != r.versao_cena:
        raise _conflito("VERSAO_CONFLITO", f"A revisão mudou (versão {r.versao_cena}; a tela tinha a {versao_base}): recarregue",
                        versao_atual=r.versao_cena)
    if validar:  # executa num ponto de salvamento e desfaz: nada fica gravado
        ponto = db.begin_nested()
        try:
            COMANDOS[tipo](db, ctx, r, p, dados)
            db.flush()
        finally:
            ponto.rollback()
        return {"valido": True, "versao_prevista": r.versao_cena + 1}
    resultado, inverso = COMANDOS[tipo](db, ctx, r, p, dados)  # erro: a requisição não faz commit, nada fica
    db.flush()
    c = ComandoStudio(revisao_id=r.id, comando_id=comando_id, tipo=tipo, dados=json.dumps(dados, ensure_ascii=False),
                      hash_dados=h, inverso=json.dumps(inverso, ensure_ascii=False) if inverso else None,
                      versao_base=r.versao_cena, versao_resultado=r.versao_cena + 1,
                      resultado=json.dumps(resultado, ensure_ascii=False), autor_id=ctx.usuario.id,
                      desfaz_comando_id=desfaz.id if desfaz else None)
    db.add(c)
    if desfaz is not None:
        desfaz.desfeito = True
    r.versao_cena += 1
    if p.status == "ABERTO":
        p.status = "EM_ANDAMENTO"
    db.flush()
    return {"versao": r.versao_cena, **resultado}


def desfazer(db: Session, ctx, revisao_id: int, versao_base: int) -> dict:
    r, _ = _revisao(db, ctx, revisao_id)
    ultimo = db.scalar(select(ComandoStudio).where(ComandoStudio.revisao_id == r.id, ComandoStudio.inverso.is_not(None),
                                                   ComandoStudio.desfeito.is_(False), ComandoStudio.desfaz_comando_id.is_(None))
                       .order_by(ComandoStudio.id.desc()))
    if ultimo is None:
        raise RegraNegocio("Nada para desfazer nesta revisão")
    inv = json.loads(ultimo.inverso)
    return executar_comando(db, ctx, r.id, uuid.uuid4().hex, inv["tipo"], inv["dados"], versao_base, desfaz=ultimo)


# ---- fluxo da revisão (ST-03 a ST-06) ------------------------------------------------------------------------------

def _avisar(db: Session, usuario_id: int, p: ProjetoStudio, titulo: str, mensagem: str, r: RevisaoStudio,
            severidade: str = "INFO") -> None:
    """Aviso no sino do ERP (notificações do workflow)."""
    from app.modules.workflow.notificacoes import notificar
    notificar(db, usuario_id, "STUDIO_REVISAO", titulo, mensagem, link=f"/studio/projetos/{p.id}",
              chave=f"stu-rev-{r.id}-{r.status}", severidade=severidade, origem_tipo="stu_revisoes", origem_id=r.id)


def enviar(db: Session, ctx, r: RevisaoStudio) -> None:
    _editavel(r)
    if not _ambientes(db, r.id):
        raise RegraNegocio("A revisão não tem nenhum ambiente")
    r.status, r.hash_conteudo = "EM_ANALISE", hash_revisao(db, r.id)
    r.enviada_em, r.enviada_por_id = _agora(), ctx.usuario.id
    p = db.get(ProjetoStudio, r.projeto_id)
    if p.responsavel_id != ctx.usuario.id:
        _avisar(db, p.responsavel_id, p, f"Revisão {r.sequencia} enviada para análise", f"{p.codigo} · {p.nome}", r)


def decidir(db: Session, ctx, r: RevisaoStudio, p: ProjetoStudio, decisao: str, motivo: str | None, hash_visto: str) -> RevisaoStudio | None:
    if r.status != "EM_ANALISE":
        raise RegraNegocio("Só se decide uma revisão em análise")
    if hash_visto != r.hash_conteudo or hash_revisao(db, r.id) != r.hash_conteudo:
        raise _conflito("CONTEUDO_MUDOU", "O conteúdo não é o que foi enviado: recarregue")
    if r.enviada_por_id == ctx.usuario.id and not ctx.usuario.admin:
        raise RegraNegocio("Quem enviou a revisão não pode decidir sobre ela")
    r.decidida_em, r.decidida_por_id = _agora(), ctx.usuario.id
    r.motivo_decisao = (motivo or "").strip()[:500] or None
    if r.enviada_por_id and r.enviada_por_id != ctx.usuario.id:
        _avisar(db, r.enviada_por_id, p, f"Revisão {r.sequencia} {'aprovada' if decisao == 'APROVAR' else 'devolvida'}",
                f"{p.codigo} · {p.nome}" + (f": {r.motivo_decisao}" if r.motivo_decisao else ""), r,
                "INFO" if decisao == "APROVAR" else "ATENCAO")
    if decisao == "APROVAR":
        if p.revisao_aprovada_id:
            antiga = db.get(RevisaoStudio, p.revisao_aprovada_id)
            if antiga is not None and antiga.status == "APROVADA":
                antiga.status = "SUBSTITUIDA"
        r.status = "APROVADA"
        p.revisao_aprovada_id, p.revisao_rascunho_id = r.id, None
        return None
    if len((motivo or "").strip()) < 5:
        raise RegraNegocio("Para devolver, explique o motivo (pelo menos 5 caracteres)")
    r.status = "DEVOLVIDA"
    return _nova_revisao(db, ctx, p, r, f"Ajustes pedidos na revisão {r.sequencia}: {motivo.strip()}")


def pedir_mudanca(db: Session, ctx, p: ProjetoStudio, motivo: str) -> RevisaoStudio:
    """Revisão filha a partir da aprovada (ST-06): a aprovada continua intocada."""
    if p.revisao_rascunho_id:
        raise RegraNegocio("Já existe uma revisão em rascunho neste projeto")
    em_analise = db.scalar(select(RevisaoStudio).where(RevisaoStudio.projeto_id == p.id, RevisaoStudio.status == "EM_ANALISE"))
    if em_analise is not None:
        raise RegraNegocio(f"A revisão {em_analise.sequencia} está em análise: decida antes de abrir outra")
    if not p.revisao_aprovada_id:
        raise RegraNegocio("O projeto ainda não tem revisão aprovada")
    if len((motivo or "").strip()) < 5:
        raise RegraNegocio("Explique a mudança pedida (pelo menos 5 caracteres)")
    return _nova_revisao(db, ctx, p, db.get(RevisaoStudio, p.revisao_aprovada_id), motivo.strip())


# ---- comparação (CORE-05) ------------------------------------------------------------------------------------------

def comparar(db: Session, de: RevisaoStudio, para: RevisaoStudio) -> list[dict]:
    from app.modules.ambientes3d import geometria as geo
    from app.modules.ambientes3d.service import conteudo_canonico

    def mapa(r):
        return {c["nome"]: c for c in (conteudo_canonico(db, a) for a in _ambientes(db, r.id))}

    a, b = mapa(de), mapa(para)
    out = []
    for nome in sorted(set(a) | set(b)):
        if nome not in a:
            out.append({"ambiente": nome, "situacao": "INCLUIDO", "mudancas": []})
            continue
        if nome not in b:
            out.append({"ambiente": nome, "situacao": "REMOVIDO", "mudancas": []})
            continue
        x, y, m = a[nome], b[nome], []
        ax, ay = geo.area(x["planta"]["vertices"]), geo.area(y["planta"]["vertices"])
        if abs(ax - ay) > 1e-4:
            m.append({"campo": "Área (m²)", "antes": round(ax, 2), "depois": round(ay, 2)})
        if x["planta"].get("pe_direito") != y["planta"].get("pe_direito"):
            m.append({"campo": "Pé-direito (m)", "antes": x["planta"].get("pe_direito"), "depois": y["planta"].get("pe_direito")})
        if x["planta"]["vertices"] != y["planta"]["vertices"] and abs(ax - ay) <= 1e-4:
            m.append({"campo": "Forma da planta", "antes": "anterior", "depois": "alterada"})
        if x["planta"].get("aberturas") != y["planta"].get("aberturas"):
            m.append({"campo": "Portas e janelas", "antes": len(x["planta"].get("aberturas") or []),
                      "depois": len(y["planta"].get("aberturas") or [])})
        for k in sorted(set(x["materiais"]) | set(y["materiais"])):
            if x["materiais"].get(k) != y["materiais"].get(k):
                m.append({"campo": f"Material: {k}", "antes": x["materiais"].get(k), "depois": y["materiais"].get(k)})
        if x["itens"] != y["itens"]:
            m.append({"campo": "Móveis", "antes": len(x["itens"]), "depois": len(y["itens"]),
                      "detalhe": "quantidade, posição, giro ou acabamento alterados"})
        if x["captura"] != y["captura"]:
            m.append({"campo": "Captura real", "antes": "anterior" if x["captura"] else "sem", "depois": "alterada" if y["captura"] else "sem"})
        if x["nivel_medida"] != y["nivel_medida"]:
            m.append({"campo": "Nível de medida", "antes": x["nivel_medida"], "depois": y["nivel_medida"]})
        out.append({"ambiente": nome, "situacao": "ALTERADO" if m else "IGUAL", "mudancas": m})
    return out


# ---- arquivos (CORE-04) --------------------------------------------------------------------------------------------

def guardar_arquivo(db: Session, ctx, p: ProjetoStudio, nome: str, dados: bytes, mime: str, finalidade: str) -> ArquivoStudio:
    if finalidade not in FINALIDADES:
        raise RegraNegocio(f"Finalidade deve ser uma de: {', '.join(FINALIDADES)}")
    if not dados:
        raise RegraNegocio("Arquivo vazio")
    if len(dados) > ARQUIVO_MAX_MB * 1024 * 1024:
        raise RegraNegocio(f"Arquivo maior que {ARQUIVO_MAX_MB} MB")
    if p.status == "ARQUIVADO":
        raise RegraNegocio("Projeto arquivado: reative para enviar arquivos")
    sha = hashlib.sha256(dados).hexdigest()
    from app.modules.core.service import coligada_da_filial
    chave = arm.chave_para(coligada_da_filial(db, p.filial_id), sha)
    dest = arm.destino()
    dest.gravar(chave, dados, mime)
    nome = (nome or "arquivo").replace("\\", "/").split("/")[-1][:200]
    f = ArquivoStudio(projeto_id=p.id, revisao_id=p.revisao_rascunho_id, nome=nome, finalidade=finalidade,
                      mime=(mime or "application/octet-stream")[:100], tamanho=len(dados), sha256=sha, chave=chave,
                      destino=dest.nome, enviado_por_id=ctx.usuario.id)
    db.add(f)
    db.flush()
    return f


def remover_arquivo(db: Session, f: ArquivoStudio, motivo: str) -> None:
    """Remove o vínculo; o conteúdo fica guardado (evidência). Arquivo de revisão aprovada não sai."""
    if f.status != "ATIVO":
        raise RegraNegocio("Arquivo já removido")
    if f.revisao_id:
        r = db.get(RevisaoStudio, f.revisao_id)
        if r is not None and r.status in ("EM_ANALISE", "APROVADA", "SUBSTITUIDA"):
            raise RegraNegocio("Arquivo de revisão enviada ou aprovada não pode ser removido")
    if len((motivo or "").strip()) < 5:
        raise RegraNegocio("Explique a remoção (pelo menos 5 caracteres)")
    f.status, f.motivo_remocao = "REMOVIDO", motivo.strip()[:300]


# ---- saída ---------------------------------------------------------------------------------------------------------

def _nome_usuario(db: Session, uid: int | None) -> str | None:
    if not uid:
        return None
    from app.modules.core.models import Usuario
    u = db.get(Usuario, uid)
    return u.nome if u else None


def _revisao_out(db: Session, r: RevisaoStudio) -> dict:
    return {"id": r.id, "sequencia": r.sequencia, "status": r.status, "versao_cena": r.versao_cena, "motivo": r.motivo,
            "revisao_pai_id": r.revisao_pai_id, "hash_conteudo": r.hash_conteudo, "criada_em": r.criado_em,
            "enviada_em": r.enviada_em, "enviada_por": _nome_usuario(db, r.enviada_por_id),
            "decidida_em": r.decidida_em, "decidida_por": _nome_usuario(db, r.decidida_por_id),
            "motivo_decisao": r.motivo_decisao}


def _cliente_nome(db: Session, p: ProjetoStudio) -> str:
    if p.cliente_id:
        from app.modules.cadastros.models import Parceiro
        c = db.get(Parceiro, p.cliente_id)
        return c.nome if c else "?"
    return f"{p.cliente_provisorio} (provisório)"


def _dossie_codigo(db: Session, dossie_id: int | None) -> str | None:
    if not dossie_id:
        return None
    from app.modules.formalizacao.models import DossieProjeto
    d = db.get(DossieProjeto, dossie_id)
    return f"{d.codigo} · {d.nome_projeto}" if d else None


def resumo(db: Session, p: ProjetoStudio) -> dict:
    return {"id": p.id, "codigo": p.codigo, "nome": p.nome, "status": p.status, "cliente": _cliente_nome(db, p),
            "responsavel": _nome_usuario(db, p.responsavel_id), "atualizado_em": p.atualizado_em,
            "revisao_rascunho_id": p.revisao_rascunho_id, "revisao_aprovada_id": p.revisao_aprovada_id}


def detalhe(db: Session, p: ProjetoStudio) -> dict:
    from app.modules.ambientes3d import geometria as geo
    revisoes = list(db.scalars(select(RevisaoStudio).where(RevisaoStudio.projeto_id == p.id).order_by(RevisaoStudio.sequencia.desc())))
    atual = next((r for r in revisoes if r.status in ("RASCUNHO", "EM_ANALISE")), None) or \
        next((r for r in revisoes if r.status == "APROVADA"), None)
    ambientes = []
    if atual is not None:
        for a in _ambientes(db, atual.id):
            v = json.loads(a.planta)["vertices"]
            ambientes.append({"id": a.id, "nome": a.nome, "tipo": a.tipo, "area": round(geo.area(v), 2),
                              "nivel_medida": a.nivel_medida})
    arquivos = [{"id": f.id, "nome": f.nome, "finalidade": f.finalidade, "tamanho_mb": round(f.tamanho / 1e6, 2),
                 "mime": f.mime, "sha256": f.sha256, "status": f.status, "motivo_remocao": f.motivo_remocao,
                 "revisao_id": f.revisao_id, "enviado_em": f.criado_em, "enviado_por": _nome_usuario(db, f.enviado_por_id)}
                for f in db.scalars(select(ArquivoStudio).where(ArquivoStudio.projeto_id == p.id).order_by(ArquivoStudio.id.desc()))]
    return {**resumo(db, p), "descricao": p.descricao, "cliente_id": p.cliente_id, "cliente_provisorio": p.cliente_provisorio,
            "local_obra": json.loads(p.local_obra) if p.local_obra else None, "responsavel_id": p.responsavel_id,
            "obra_id": p.obra_id, "dossie_id": p.dossie_id, "dossie": _dossie_codigo(db, p.dossie_id), "filial_id": p.filial_id, "versao": p.versao, "arquivado_em": p.arquivado_em,
            "motivo_arquivamento": p.motivo_arquivamento, "criado_em": p.criado_em,
            "revisoes": [_revisao_out(db, r) for r in revisoes], "revisao_atual": _revisao_out(db, atual) if atual else None,
            "ambientes": ambientes, "arquivos": arquivos}


# ---- API ------------------------------------------------------------------------------------------------------------

router = APIRouter(prefix="/studio", tags=["Studio de projetos"])

LER = perm("STU_PROJETOS", "consultar")
INCLUIR = perm("STU_PROJETOS", "incluir")
ALTERAR = perm("STU_PROJETOS", "alterar")
ENVIAR = perm("STU_PROJETOS", "enviar")
APROVAR = perm("STU_PROJETOS", "aprovar")
ARQUIVAR = perm("STU_PROJETOS", "arquivar")
CENA = perm("STU_CENA", "alterar")
ARQ_LER = perm("STU_ARQUIVOS", "consultar")
ARQ_INCLUIR = perm("STU_ARQUIVOS", "incluir")
ARQ_EXCLUIR = perm("STU_ARQUIVOS", "excluir")


def _erro(fn):
    try:
        return fn()
    except RegraNegocio as e:
        raise HTTPException(422, str(e))


class ProjetoIn(BaseModel):
    nome: str = Field(min_length=3, max_length=150)
    descricao: str | None = Field(default=None, max_length=4000)
    cliente_id: int | None = None
    cliente_provisorio: str | None = Field(default=None, max_length=150)
    local_obra: dict | None = None
    responsavel_id: int | None = None
    obra_id: int | None = None
    dossie_id: int | None = None
    filial_id: int | None = None
    chave_idempotencia: str | None = Field(default=None, max_length=80)  # alternativa ao cabeçalho Idempotency-Key


class ProjetoEdicaoIn(ProjetoIn):
    versao: int


class MotivoIn(BaseModel):
    motivo: str = Field(min_length=5, max_length=300)


class ComandoIn(BaseModel):
    comando_id: str = Field(min_length=8, max_length=64)
    tipo: str = Field(max_length=40)
    dados: dict = {}
    versao_base: int


class VersaoIn(BaseModel):
    versao_base: int


class DecisaoIn(BaseModel):
    decisao: str = Field(pattern="^(APROVAR|DEVOLVER)$")
    motivo: str | None = Field(default=None, max_length=500)
    hash_conteudo: str = Field(min_length=64, max_length=64)


@router.get("/projetos")
def listar(busca: str | None = None, status: str | None = None, arquivados: bool = False,
           ctx: Contexto = Depends(LER), db: Session = Depends(get_db)):
    q = select(ProjetoStudio).where(ProjetoStudio.filial_id.in_(ctx.filiais_ids or [0]))
    if status:
        q = q.where(ProjetoStudio.status == status)
    elif not arquivados:
        q = q.where(ProjetoStudio.status != "ARQUIVADO")
    if busca:
        termo = f"%{busca.strip()}%"
        q = q.where(ProjetoStudio.nome.ilike(termo) | ProjetoStudio.codigo.ilike(termo) | ProjetoStudio.cliente_provisorio.ilike(termo))
    return [resumo(db, p) for p in db.scalars(q.order_by(ProjetoStudio.atualizado_em.desc(), ProjetoStudio.id.desc()).limit(200))]


@router.post("/projetos", status_code=201)
def novo(dados: ProjetoIn, idempotency_key: str | None = Header(default=None, max_length=80),
         ctx: Contexto = Depends(INCLUIR), db: Session = Depends(get_db)):
    p = _erro(lambda: criar_projeto(db, ctx, dados, idempotency_key))
    db.commit()
    return detalhe(db, p)


@router.get("/projetos/{id}")
def ver(id: int, ctx: Contexto = Depends(LER), db: Session = Depends(get_db)):
    return detalhe(db, _erro(lambda: _projeto(db, ctx, id)))


@router.put("/projetos/{id}")
def editar(id: int, dados: ProjetoEdicaoIn, ctx: Contexto = Depends(ALTERAR), db: Session = Depends(get_db)):
    p = _erro(lambda: _projeto(db, ctx, id))
    if dados.versao != p.versao:
        raise _conflito("VERSAO_CONFLITO", "O projeto foi alterado por outra pessoa: recarregue", versao_atual=p.versao)
    _erro(lambda: _validar_cliente(db, ctx, dados.cliente_id, dados.cliente_provisorio))
    p.nome, p.descricao = dados.nome.strip(), dados.descricao
    p.cliente_id, p.cliente_provisorio = dados.cliente_id, (dados.cliente_provisorio or "").strip() or None
    p.local_obra = json.dumps(dados.local_obra, ensure_ascii=False) if dados.local_obra else None
    _erro(lambda: _validar_dossie(db, dados.dossie_id, dados.cliente_id))
    p.responsavel_id, p.obra_id, p.dossie_id = dados.responsavel_id or p.responsavel_id, dados.obra_id, dados.dossie_id
    p.versao += 1
    db.commit()
    return detalhe(db, p)


@router.post("/projetos/{id}/duplicar", status_code=201)
def duplicar(id: int, ctx: Contexto = Depends(INCLUIR), db: Session = Depends(get_db)):
    novo_p = _erro(lambda: duplicar_projeto(db, ctx, _projeto(db, ctx, id)))
    db.commit()
    return detalhe(db, novo_p)


@router.post("/projetos/{id}/arquivar")
def arquivar(id: int, dados: MotivoIn, ctx: Contexto = Depends(ARQUIVAR), db: Session = Depends(get_db)):
    p = _erro(lambda: _projeto(db, ctx, id))
    if p.status == "ARQUIVADO":
        raise HTTPException(422, "Projeto já arquivado")
    p.status, p.arquivado_em, p.motivo_arquivamento = "ARQUIVADO", _agora(), dados.motivo.strip()
    p.versao += 1
    db.commit()
    return detalhe(db, p)


@router.post("/projetos/{id}/reativar")
def reativar(id: int, ctx: Contexto = Depends(ARQUIVAR), db: Session = Depends(get_db)):
    p = _erro(lambda: _projeto(db, ctx, id))
    if p.status != "ARQUIVADO":
        raise HTTPException(422, "Projeto não está arquivado")
    p.status, p.arquivado_em = "EM_ANDAMENTO", None
    p.versao += 1
    db.commit()
    return detalhe(db, p)


@router.post("/projetos/{id}/revisoes", status_code=201)
def nova_revisao(id: int, dados: MotivoIn, ctx: Contexto = Depends(ALTERAR), db: Session = Depends(get_db)):
    p = _erro(lambda: _projeto(db, ctx, id))
    _erro(lambda: pedir_mudanca(db, ctx, p, dados.motivo))
    db.commit()
    return detalhe(db, p)


@router.post("/revisoes/{id}/comandos")
def comando(id: int, dados: ComandoIn, ctx: Contexto = Depends(CENA), db: Session = Depends(get_db)):
    r = _erro(lambda: executar_comando(db, ctx, id, dados.comando_id, dados.tipo, dados.dados, dados.versao_base))
    db.commit()
    return r


@router.post("/revisoes/{id}/comandos/validar")
def validar_comando(id: int, dados: ComandoIn, ctx: Contexto = Depends(CENA), db: Session = Depends(get_db)):
    r = _erro(lambda: executar_comando(db, ctx, id, dados.comando_id, dados.tipo, dados.dados, dados.versao_base, validar=True))
    db.rollback()
    return r


@router.post("/revisoes/{id}/desfazer")
def desfazer_api(id: int, dados: VersaoIn, ctx: Contexto = Depends(CENA), db: Session = Depends(get_db)):
    r = _erro(lambda: desfazer(db, ctx, id, dados.versao_base))
    db.commit()
    return r


@router.get("/revisoes/{id}/comandos")
def historico(id: int, ctx: Contexto = Depends(LER), db: Session = Depends(get_db)):
    r, _ = _erro(lambda: _revisao(db, ctx, id))
    return [{"id": c.id, "tipo": c.tipo, "dados": json.loads(c.dados), "versao_resultado": c.versao_resultado,
             "desfeito": c.desfeito, "desfaz": c.desfaz_comando_id, "pode_desfazer": bool(c.inverso) and not c.desfeito and not c.desfaz_comando_id,
             "autor": _nome_usuario(db, c.autor_id), "em": c.criado_em}
            for c in db.scalars(select(ComandoStudio).where(ComandoStudio.revisao_id == r.id).order_by(ComandoStudio.id.desc()))]


@router.post("/revisoes/{id}/enviar")
def enviar_api(id: int, ctx: Contexto = Depends(ENVIAR), db: Session = Depends(get_db)):
    r, p = _erro(lambda: _revisao(db, ctx, id))
    _erro(lambda: enviar(db, ctx, r))
    db.commit()
    return detalhe(db, p)


@router.post("/revisoes/{id}/decidir")
def decidir_api(id: int, dados: DecisaoIn, ctx: Contexto = Depends(APROVAR), db: Session = Depends(get_db)):
    r, p = _erro(lambda: _revisao(db, ctx, id))
    _erro(lambda: decidir(db, ctx, r, p, dados.decisao, dados.motivo, dados.hash_conteudo))
    db.commit()
    return detalhe(db, p)


@router.get("/revisoes/{id}/comparar/{outra}")
def comparar_api(id: int, outra: int, ctx: Contexto = Depends(LER), db: Session = Depends(get_db)):
    r1, p1 = _erro(lambda: _revisao(db, ctx, id))
    r2, p2 = _erro(lambda: _revisao(db, ctx, outra))
    if p1.id != p2.id:
        raise HTTPException(422, "As revisões são de projetos diferentes")
    return {"de": r1.sequencia, "para": r2.sequencia, "ambientes": comparar(db, r1, r2)}


@router.post("/projetos/{id}/arquivos", status_code=201)
def enviar_arquivo(id: int, arquivo: UploadFile = File(...), finalidade: str = Form("OUTRO"),
                   ctx: Contexto = Depends(ARQ_INCLUIR), db: Session = Depends(get_db)):
    p = _erro(lambda: _projeto(db, ctx, id))
    dados = arquivo.file.read(ARQUIVO_MAX_MB * 1024 * 1024 + 1)
    _erro(lambda: guardar_arquivo(db, ctx, p, arquivo.filename or "arquivo", dados, arquivo.content_type or "", finalidade))
    db.commit()
    return detalhe(db, p)


@router.get("/arquivos/{id}/baixar")
def baixar_arquivo(id: int, ctx: Contexto = Depends(ARQ_LER), db: Session = Depends(get_db)):
    f = db.get(ArquivoStudio, id)
    if f is None:
        raise HTTPException(404, "Arquivo não encontrado")
    _erro(lambda: _projeto(db, ctx, f.projeto_id))
    if f.status != "ATIVO":
        raise HTTPException(404, "Arquivo removido do projeto")
    dest = arm.destino()
    if isinstance(dest, arm.S3):
        return RedirectResponse(dest.url(f.chave, 300), status_code=302)
    if not dest.existe(f.chave):
        raise HTTPException(404, "Conteúdo do arquivo não encontrado no armazenamento")
    return FileResponse(dest.caminho(f.chave), media_type=f.mime, filename=f.nome)


@router.post("/arquivos/{id}/remover")
def remover_arquivo_api(id: int, dados: MotivoIn, ctx: Contexto = Depends(ARQ_EXCLUIR), db: Session = Depends(get_db)):
    f = db.get(ArquivoStudio, id)
    if f is None:
        raise HTTPException(404, "Arquivo não encontrado")
    p = _erro(lambda: _projeto(db, ctx, f.projeto_id))
    _erro(lambda: remover_arquivo(db, f, dados.motivo))
    db.commit()
    return detalhe(db, p)


@router.get("/ambientes-avulsos")
def ambientes_avulsos(ctx: Contexto = Depends(LER), db: Session = Depends(get_db)):
    """Ambientes do editor que ainda não pertencem a nenhum projeto (podem ser importados)."""
    from app.modules.ambientes3d.service import Ambiente3D
    q = select(Ambiente3D).where(Ambiente3D.filial_id.in_(ctx.filiais_ids or [0]), Ambiente3D.studio_revisao_id.is_(None))
    return [{"id": a.id, "nome": a.nome, "tipo": a.tipo, "ficticio": a.ficticio} for a in db.scalars(q.order_by(Ambiente3D.id.desc()).limit(100))]


def revisao_do_ambiente(db: Session, revisao_id: int | None) -> dict | None:
    """Para o editor de ambientes mostrar de qual projeto e revisão o ambiente faz parte."""
    if not revisao_id:
        return None
    r = db.get(RevisaoStudio, revisao_id)
    if r is None:
        return None
    p = db.get(ProjetoStudio, r.projeto_id)
    return {"projeto_id": p.id, "codigo": p.codigo, "projeto": p.nome, "revisao": r.sequencia, "status": r.status,
            "editavel": r.status == "RASCUNHO"}
