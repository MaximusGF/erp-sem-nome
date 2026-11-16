"""Rotas do briefing, desenvolvimento técnico, revisões, liberação e aceite (/api/engenharia)."""
from datetime import date
from decimal import Decimal
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.core.models import Usuario
from app.modules.engenharia import regras
from app.modules.engenharia import tecnico as tec
from app.modules.engenharia.models import AmbienteEngenharia
from app.modules.engenharia.tecnico_models import BriefingEngenharia, DesenvolvimentoTecnico, RevisaoEngenharia
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/engenharia", tags=["Engenharia — desenvolvimento técnico e revisões"])


class StakeholderIn(BaseModel):
    nome: str = Field(min_length=2, max_length=120)
    papel: str = Field(min_length=2, max_length=60)
    contato: str | None = None
    decisor: bool = False


class BriefingIn(BaseModel):
    estilo: str
    moradores: str
    necessidades: str
    restricoes: str | None = None
    orcamento_referencia: Decimal | None = None
    prazo_desejado: date | None = None
    stakeholders: list[StakeholderIn]
    versao: int | None = None


class EvidenciaIn(BaseModel):
    evidencia: str
    versao: int | None = None


class IniciarIn(BaseModel):
    ambiente_id: int
    projetista_id: int


class ItemIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=20)
    descricao: str = Field(min_length=2, max_length=150)
    material: str | None = None
    acabamento: str | None = None
    largura_mm: float | None = None
    altura_mm: float | None = None
    profundidade_mm: float | None = None
    eletrica: str | None = None
    observacao: str | None = None


class RevisaoIn(BaseModel):
    versao_descritivo: str | None = None
    itens: list[ItemIn]
    versao: int | None = None


class VersaoIn(BaseModel):
    versao: int | None = None


class MotivoIn(BaseModel):
    motivo: str
    versao: int | None = None


class ApontamentoIn(BaseModel):
    item: str = Field(min_length=1, max_length=120)
    gravidade: str
    localizacao: str = Field(min_length=2, max_length=150)
    descricao: str


class TratativaIn(BaseModel):
    estado: str
    tratativa: str


class ParecerIn(BaseModel):
    parecer: str
    versao: int | None = None


class AprovarIn(BaseModel):
    hash_documento: str
    parecer: str
    versao: int | None = None


class AceiteIn(BaseModel):
    revisao: int
    aceito: bool
    cliente_nome: str | None = None
    evidencia: str
    ressalvas: list[str] = []
    versao: int | None = None


class PendenciaIn(BaseModel):
    descricao: str
    prazo: date
    critica: bool = False


class ResolverIn(BaseModel):
    evidencia: str
    cancelar: bool = False


def _nome(db, uid):
    u = db.get(Usuario, uid) if uid else None
    return u.nome if u else None


def _briefing(db, b: BriefingEngenharia) -> dict:
    return {k: getattr(b, k) for k in ("id", "contrato_id", "numero", "estilo", "moradores", "necessidades", "restricoes",
                                       "orcamento_referencia", "prazo_desejado", "stakeholders", "status", "aprovado_em",
                                       "evidencia_aprovacao", "versao")} | {"aprovado_por": _nome(db, b.aprovado_por_id),
                                                                             "criado_por": _nome(db, b.criado_por_id)}


@router.get("/contratos/{id}/briefings")
def listar_briefings(id: int, ctx: Contexto = Depends(perm("ENG_BRIEFING", "consultar")), db: Session = Depends(get_db)):
    regras.contrato_visivel(db, ctx, id)
    return [_briefing(db, b) for b in db.scalars(select(BriefingEngenharia).where(BriefingEngenharia.contrato_id == id)
                                                 .order_by(BriefingEngenharia.numero.desc()))]


@router.post("/contratos/{id}/briefings", status_code=201)
def criar_briefing(id: int, dados: BriefingIn, ctx: Contexto = Depends(perm("ENG_BRIEFING", "alterar")), db: Session = Depends(get_db)):
    c = regras.contrato_visivel(db, ctx, id, editar=True)
    b = tec.salvar_briefing(db, ctx, c, dados)
    db.commit()
    return _briefing(db, b)


def _b(db, ctx, id, editar=False):
    b = db.get(BriefingEngenharia, id)
    if b is None:
        raise HTTPException(404, "Briefing não encontrado")
    return regras.contrato_visivel(db, ctx, b.contrato_id, editar=editar), b


@router.put("/briefings/{id}")
def alterar_briefing(id: int, dados: BriefingIn, ctx: Contexto = Depends(perm("ENG_BRIEFING", "alterar")), db: Session = Depends(get_db)):
    c, b = _b(db, ctx, id, True)
    tec.salvar_briefing(db, ctx, c, dados, b)
    db.commit()
    return _briefing(db, b)


@router.post("/briefings/{id}/aprovar")
def aprovar_briefing(id: int, dados: EvidenciaIn, ctx: Contexto = Depends(perm("ENG_BRIEFING", "aprovar")), db: Session = Depends(get_db)):
    c, b = _b(db, ctx, id, True)
    tec.aprovar_briefing(db, ctx, c, b, dados.versao, dados.evidencia)
    db.commit()
    return _briefing(db, b)


# ---- desenvolvimento ----------------------------------------------------------------------------

def _desenvolvimento(db, ctx, d: DesenvolvimentoTecnico) -> dict:
    a = db.get(AmbienteEngenharia, d.ambiente_id)
    b = db.get(BriefingEngenharia, d.briefing_id)
    return {
        "id": d.id, "contrato_id": d.contrato_id, "ambiente_id": a.id, "ambiente": a.nome, "briefing": b.numero,
        "projetista_id": d.projetista_id, "projetista": _nome(db, d.projetista_id), "status": d.status,
        "revisao_atual": d.revisao_atual, "aprovada_numero": d.aprovada_numero, "aprovada_hash": d.aprovada_hash,
        "liberado_em": d.liberado_em, "liberado_por": _nome(db, d.liberado_por_id), "entregue_em": d.entregue_em,
        "aceito_em": d.aceito_em, "aceite_cliente_nome": d.aceite_cliente_nome, "aceite_evidencia": d.aceite_evidencia,
        "ressalvas": d.ressalvas, "motivo": d.motivo, "versao": d.versao,
        "sou_projetista": ctx.usuario.id == d.projetista_id,
        "posso_conferir": ctx.pode("ENG_TECNICO", "conferir") and ctx.usuario.id != d.projetista_id,
        "revisoes": [{"id": r.id, "numero": r.numero, "versao_descritivo": r.versao_descritivo, "motivo": r.motivo,
                      "documento_nome": r.documento_nome, "documento_tamanho": r.documento_tamanho,
                      "documento_sha256": r.documento_sha256, "itens": r.itens, "autor": _nome(db, r.autor_id),
                      "status": r.status, "submetida_em": r.submetida_em, "revisor": _nome(db, r.revisor_id),
                      "decidida_em": r.decidida_em, "parecer": r.parecer, "hash_aprovado": r.hash_aprovado,
                      "apontamentos": [{"id": x.id, "item": x.item, "gravidade": x.gravidade, "localizacao": x.localizacao,
                                        "descricao": x.descricao, "estado": x.estado, "tratativa": x.tratativa,
                                        "tratado_por": _nome(db, x.tratado_por_id), "registrado_por": _nome(db, x.registrado_por_id)}
                                       for x in r.apontamentos]} for r in d.revisoes],
        "pendencias": [{"id": p.id, "descricao": p.descricao, "prazo": p.prazo, "critica": p.critica, "estado": p.estado,
                        "evidencia": p.evidencia, "registrada_por": _nome(db, p.registrada_por_id)} for p in d.pendencias],
    }


@router.get("/contratos/{id}/desenvolvimentos")
def listar_desenvolvimentos(id: int, ctx: Contexto = Depends(perm("ENG_TECNICO", "consultar")), db: Session = Depends(get_db)):
    regras.contrato_visivel(db, ctx, id)
    return [_desenvolvimento(db, ctx, d) for d in db.scalars(select(DesenvolvimentoTecnico).where(
        DesenvolvimentoTecnico.contrato_id == id).order_by(DesenvolvimentoTecnico.id))]


@router.get("/desenvolvimentos")
def fila_desenvolvimentos(status: str | None = None, ctx: Contexto = Depends(perm("ENG_TECNICO", "consultar")),
                          db: Session = Depends(get_db)):
    from app.modules.engenharia.models import ContratoEngenharia
    stmt = (select(DesenvolvimentoTecnico).join(ContratoEngenharia, ContratoEngenharia.id == DesenvolvimentoTecnico.contrato_id)
            .where(ContratoEngenharia.coligada_id == ctx.coligada.id))
    if status:
        stmt = stmt.where(DesenvolvimentoTecnico.status == status)
    if not ctx.pode("ENG_CONTRATOS", "ver_todos"):
        stmt = stmt.where((ContratoEngenharia.consultor_id == ctx.usuario.id) | (DesenvolvimentoTecnico.projetista_id == ctx.usuario.id))
    return [_desenvolvimento(db, ctx, d) | {"contrato": db.get(ContratoEngenharia, d.contrato_id).numero_contrato}
            for d in db.scalars(stmt.order_by(DesenvolvimentoTecnico.id.desc()).limit(300))]


@router.post("/contratos/{id}/desenvolvimentos", status_code=201)
def iniciar_desenvolvimento(id: int, dados: IniciarIn, ctx: Contexto = Depends(perm("ENG_TECNICO", "desenvolver")),
                            db: Session = Depends(get_db)):
    c = regras.contrato_visivel(db, ctx, id)
    d = tec.iniciar(db, ctx, c, dados.ambiente_id, dados.projetista_id)
    db.commit()
    return _desenvolvimento(db, ctx, d)


def _d(db, ctx, id) -> DesenvolvimentoTecnico:
    d = db.get(DesenvolvimentoTecnico, id)
    if d is None:
        raise HTTPException(404, "Desenvolvimento não encontrado")
    regras.contrato_visivel(db, ctx, d.contrato_id)
    return d


def _cmd(db, ctx, id, fn):
    d = _d(db, ctx, id)
    fn(d)
    db.commit()
    db.refresh(d)
    return _desenvolvimento(db, ctx, d)


@router.get("/desenvolvimentos/{id}")
def obter_desenvolvimento(id: int, ctx: Contexto = Depends(perm("ENG_TECNICO", "consultar")), db: Session = Depends(get_db)):
    return _desenvolvimento(db, ctx, _d(db, ctx, id))


@router.put("/desenvolvimentos/{id}/revisao")
def salvar_revisao(id: int, dados: RevisaoIn, ctx: Contexto = Depends(perm("ENG_TECNICO", "desenvolver")), db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda d: tec.salvar_revisao(db, ctx, d, dados))


@router.post("/desenvolvimentos/{id}/documento", status_code=201)
async def anexar_documento(id: int, arquivo: UploadFile = File(...), ctx: Contexto = Depends(perm("ENG_TECNICO", "desenvolver")),
                           db: Session = Depends(get_db)):
    d = _d(db, ctx, id)
    try:
        conteudo = await arquivo.read(tec.LIMITE + 1)
        tec.anexar_documento(db, ctx, d, arquivo.filename or "documento", arquivo.content_type or "", conteudo)
    finally:
        await arquivo.close()
    db.commit()
    return _desenvolvimento(db, ctx, d)


@router.get("/revisoes/{id}/documento")
def baixar_documento(id: int, ctx: Contexto = Depends(perm("ENG_TECNICO", "consultar")), db: Session = Depends(get_db)):
    r = db.get(RevisaoEngenharia, id)
    if r is None or not r.documento_sha256:
        raise HTTPException(404, "Documento não encontrado")
    _d(db, ctx, r.desenvolvimento_id)
    return Response(r.documento, media_type=r.documento_tipo or "application/octet-stream", headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(r.documento_nome)}", "X-Content-Type-Options": "nosniff",
        "X-Documento-SHA256": r.documento_sha256})


@router.post("/desenvolvimentos/{id}/submeter")
def submeter(id: int, dados: VersaoIn, ctx: Contexto = Depends(perm("ENG_TECNICO", "desenvolver")), db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda d: tec.submeter(db, ctx, d, dados.versao))


@router.post("/desenvolvimentos/{id}/apontamentos", status_code=201)
def apontar(id: int, dados: ApontamentoIn, ctx: Contexto = Depends(perm("ENG_TECNICO", "conferir")), db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda d: tec.apontar(db, ctx, d, dados))


@router.post("/desenvolvimentos/{id}/apontamentos/{apontamento_id}/tratar")
def tratar_apontamento(id: int, apontamento_id: int, dados: TratativaIn, ctx: Contexto = Depends(perm("ENG_TECNICO", "consultar")),
                       db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda d: tec.tratar_apontamento(db, ctx, d, apontamento_id, dados))


@router.post("/desenvolvimentos/{id}/devolver")
def devolver(id: int, dados: ParecerIn, ctx: Contexto = Depends(perm("ENG_TECNICO", "conferir")), db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda d: tec.devolver(db, ctx, d, dados.versao, dados.parecer))


@router.post("/desenvolvimentos/{id}/nova-revisao")
def nova_revisao(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm("ENG_TECNICO", "desenvolver")), db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda d: tec.nova_revisao(db, ctx, d, dados.versao, dados.motivo))


@router.post("/desenvolvimentos/{id}/mudanca")
def mudanca_apos_aceite(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm("ENG_TECNICO", "consultar")), db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda d: tec.nova_revisao(db, ctx, d, dados.versao, dados.motivo, apos_aceite=True))


# claude-2 — V10 pacote B2 (AUT-034)
@router.get("/desenvolvimentos/{id}/impacto")
def impacto_da_revisao(id: int, ctx: Contexto = Depends(perm("ENG_TECNICO", "consultar")), db: Session = Depends(get_db)):
    from app.modules.engenharia import impacto
    from app.modules.engenharia.models import ContratoEngenharia
    d = _d(db, ctx, id)
    return impacto.analisar(db, db.get(ContratoEngenharia, d.contrato_id), db.get(AmbienteEngenharia, d.ambiente_id))


@router.get("/desenvolvimentos/{id}/revisoes/{numero}/diff")
def diff_revisao(id: int, numero: int, ctx: Contexto = Depends(perm("ENG_TECNICO", "consultar")), db: Session = Depends(get_db)):
    return tec.diff(_d(db, ctx, id), numero)


@router.post("/desenvolvimentos/{id}/aprovar")
def aprovar(id: int, dados: AprovarIn, ctx: Contexto = Depends(perm("ENG_TECNICO", "conferir")), db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda d: tec.aprovar(db, ctx, d, dados.versao, dados.hash_documento, dados.parecer))


@router.post("/desenvolvimentos/{id}/liberar")
def liberar(id: int, dados: VersaoIn, ctx: Contexto = Depends(perm("ENG_TECNICO", "liberar")), db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda d: tec.liberar(db, ctx, d, dados.versao))


@router.post("/desenvolvimentos/{id}/entregar")
def entregar(id: int, dados: VersaoIn, ctx: Contexto = Depends(perm("ENG_TECNICO", "liberar")), db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda d: tec.entregar_para_aceite(db, ctx, d, dados.versao))


@router.post("/desenvolvimentos/{id}/aceite")
def aceite(id: int, dados: AceiteIn, ctx: Contexto = Depends(perm("ENG_TECNICO", "aceite")), db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda d: tec.registrar_aceite(db, ctx, d, dados))


@router.post("/desenvolvimentos/{id}/cancelar")
def cancelar(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm("ENG_TECNICO", "consultar")), db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda d: tec.cancelar(db, ctx, d, dados.versao, dados.motivo))


@router.post("/desenvolvimentos/{id}/pendencias", status_code=201)
def incluir_pendencia(id: int, dados: PendenciaIn, ctx: Contexto = Depends(perm("ENG_TECNICO", "consultar")), db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda d: tec.incluir_pendencia(db, ctx, d, dados))


@router.post("/desenvolvimentos/{id}/pendencias/{pendencia_id}/resolver")
def resolver_pendencia(id: int, pendencia_id: int, dados: ResolverIn, ctx: Contexto = Depends(perm("ENG_TECNICO", "consultar")),
                       db: Session = Depends(get_db)):
    return _cmd(db, ctx, id, lambda d: tec.resolver_pendencia(db, ctx, d, pendencia_id, dados.evidencia, dados.cancelar))


@router.get("/desenvolvimentos/{id}/eventos-dominio")
def eventos_dominio(id: int, ctx: Contexto = Depends(perm("ENG_TECNICO", "consultar")), db: Session = Depends(get_db)):
    from app.modules.integracoes.dominio import eventos_do_agregado
    d = _d(db, ctx, id)
    return [e for r in d.revisoes for e in eventos_do_agregado(db, "technical_review", r.id)]
