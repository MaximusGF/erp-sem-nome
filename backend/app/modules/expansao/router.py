"""Rotas dos domínios de expansão (/api/expansao): metadados, registros, grades, ações, anexos e opções."""
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.core.models import Usuario
from app.modules.expansao import definicoes_comercial, definicoes_gestao  # noqa: F401  (registram as entidades)
from app.modules.expansao import motor
from app.modules.expansao.motor import AnexoExpansao, ENTIDADES, EventoExpansao, RegistroExpansao
from app.modules.seguranca.service import Contexto, get_ctx

router = APIRouter(prefix="/expansao", tags=["Expansão — marketing, showroom, PLM, PMO, inovação, BPM e TI"])

# claude-2 — V10 pacote C3: consultas novas, antes das rotas genéricas /{tipo}/...
from app.modules.expansao.c3_rotas import router as _rotas_c3  # noqa: E402
router.include_router(_rotas_c3)

DOMINIOS = {"EXP_MARKETING": "Marketing e eventos", "EXP_SHOWROOM": "Operação de showroom", "EXP_PLM": "Desenvolvimento de produtos e PLM",
            "EXP_PMO": "PMO e estratégia", "EXP_INOVACAO": "Inovação e melhoria contínua", "EXP_BPM": "Redesenho de processos (BPM)",
            "EXP_TI": "Mudança e liberação de TI"}


class CriarIn(BaseModel):
    dados: dict
    responsavel_id: int | None = None
    filial_id: int | None = None


class AlterarIn(BaseModel):
    dados: dict
    versao: int | None = None
    responsavel_id: int | None = None


class ItemIn(BaseModel):
    dados: dict
    versao: int | None = None


class AcaoIn(BaseModel):
    versao: int | None = None
    motivo: str | None = None
    dados: dict = {}


def _campo(c: motor.Campo) -> dict:
    return {"nome": c.nome, "rotulo": c.rotulo, "tipo": c.tipo, "obrigatorio": c.obrigatorio, "opcoes": list(c.opcoes),
            "ref_tipo": c.ref_tipo, "minimo": c.minimo, "maximo": c.maximo, "ajuda": c.ajuda}


def _meta(e: motor.Entidade) -> dict:
    return {"tipo": e.tipo, "dominio": e.dominio, "dominio_nome": DOMINIOS.get(e.dominio), "nome": e.nome, "descricao": e.descricao,
            "regra": e.regra_texto, "por_filial": e.por_filial, "estados": list(e.estados), "inicial": e.inicial, "finais": list(e.finais),
            "editavel_em": list(e.editavel_em) if e.editavel_em is not None else None,
            "campos": [_campo(c) for c in e.campos],
            "grades": [{"nome": g.nome, "rotulo": g.rotulo, "campos": [_campo(c) for c in g.campos],
                        "editavel_em": list(g.editavel_em) if g.editavel_em is not None else None} for g in e.grades],
            "transicoes": [{"acao": t.acao, "rotulo": t.rotulo, "de": list(t.de), "para": t.para, "permissao": t.permissao,
                            "exige_motivo": t.exige_motivo, "minimo_motivo": t.minimo_motivo, "perigo": t.perigo, "evento": t.evento,
                            "campos": [_campo(c) for c in t.campos]} for t in e.transicoes]}


@router.get("/meta")
def meta(ctx: Contexto = Depends(get_ctx)):
    return [_meta(e) | {"pode": {a: ctx.pode(e.dominio, a) for a in ("consultar", "incluir", "alterar", "aprovar", "executar")}}
            for e in ENTIDADES.values() if ctx.pode(e.dominio, "consultar")]


def _e(ctx, tipo: str, acao: str = "consultar") -> motor.Entidade:
    e = motor.entidade(tipo)
    ctx.exigir(e.dominio, acao)
    return e


def _r(db, ctx, e: motor.Entidade, id: int) -> RegistroExpansao:
    r = db.get(RegistroExpansao, id)
    if r is None or r.tipo != e.tipo or r.coligada_id != ctx.coligada.id or (e.por_filial and r.filial_id not in ctx.filiais_ids):
        raise HTTPException(404, "Registro não encontrado")
    return r


def _nome(db, uid):
    u = db.get(Usuario, uid) if uid else None
    return u.nome if u else None


def _resumo(db, r: RegistroExpansao) -> dict:
    return {"id": r.id, "numero": r.numero, "titulo": r.titulo, "estado": r.estado, "responsavel": _nome(db, r.responsavel_id),
            "filial_id": r.filial_id, "atualizado_em": r.atualizado_em, "versao": r.versao}


def _detalhe(db, e: motor.Entidade, r: RegistroExpansao) -> dict:
    eventos = db.scalars(select(EventoExpansao).where(EventoExpansao.registro_id == r.id).order_by(EventoExpansao.id))
    anexos = db.scalars(select(AnexoExpansao).where(AnexoExpansao.registro_id == r.id).order_by(AnexoExpansao.id))
    return {**_resumo(db, r), "tipo": e.tipo, "dados": r.dados, "responsavel_id": r.responsavel_id, "criado_por": _nome(db, r.criado_por_id),
            "grades": {g.nome: motor.itens(r, g.nome) for g in e.grades},
            "eventos": [{"em": x.em, "usuario": _nome(db, x.usuario_id), "acao": x.acao, "de": x.de, "para": x.para, "detalhe": x.detalhe}
                        for x in eventos],
            "anexos": [{"id": a.id, "nome": a.nome, "tamanho": a.tamanho, "sha256": a.sha256, "enviado_por": _nome(db, a.enviado_por_id),
                        "enviado_em": a.enviado_em} for a in anexos]}


@router.get("/{tipo}")
def listar(tipo: str, estado: str | None = None, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    e = _e(ctx, tipo)
    stmt = select(RegistroExpansao).where(RegistroExpansao.tipo == tipo, RegistroExpansao.coligada_id == ctx.coligada.id)
    if e.por_filial:
        stmt = stmt.where(RegistroExpansao.filial_id.in_(ctx.filiais_ids))
    if estado:
        stmt = stmt.where(RegistroExpansao.estado == estado)
    return [_resumo(db, r) for r in db.scalars(stmt.order_by(RegistroExpansao.id.desc()).limit(500))]


@router.get("/{tipo}/opcoes")
def opcoes(tipo: str, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    """Lista curta para campos de referência (número, título e estado)."""
    e = motor.entidade(tipo)
    if not ctx.pode(e.dominio, "consultar") and not any(ctx.pode(d, "consultar") for d in DOMINIOS):
        raise HTTPException(403, "Sem permissão")
    stmt = select(RegistroExpansao).where(RegistroExpansao.tipo == tipo, RegistroExpansao.coligada_id == ctx.coligada.id)
    return [{"id": r.id, "rotulo": f"{r.numero} — {r.titulo}", "estado": r.estado} for r in db.scalars(stmt.order_by(RegistroExpansao.id.desc()).limit(500))]


@router.post("/{tipo}", status_code=201)
def criar(tipo: str, dados: CriarIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    e = _e(ctx, tipo, "incluir")
    r = motor.criar(db, ctx, e, dados.dados, dados.responsavel_id, dados.filial_id)
    db.commit()
    return _detalhe(db, e, r)


@router.get("/{tipo}/{id}")
def obter(tipo: str, id: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    e = _e(ctx, tipo)
    return _detalhe(db, e, _r(db, ctx, e, id))


@router.put("/{tipo}/{id}")
def alterar(tipo: str, id: int, dados: AlterarIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    e = _e(ctx, tipo, "alterar")
    r = motor.alterar(db, ctx, e, _r(db, ctx, e, id), dados.dados, dados.versao, dados.responsavel_id)
    db.commit()
    return _detalhe(db, e, r)


@router.post("/{tipo}/{id}/itens/{grade}", status_code=201)
def incluir_item(tipo: str, id: int, grade: str, dados: ItemIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    e = _e(ctx, tipo, "alterar")
    r = _r(db, ctx, e, id)
    motor.incluir_item(db, ctx, e, r, grade, dados.dados, dados.versao)
    db.commit()
    return _detalhe(db, e, r)


@router.put("/{tipo}/{id}/itens/{item_id}")
def alterar_item(tipo: str, id: int, item_id: int, dados: ItemIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    e = _e(ctx, tipo, "alterar")
    r = _r(db, ctx, e, id)
    motor.alterar_item(db, ctx, e, r, item_id, dados.dados, dados.versao)
    db.commit()
    return _detalhe(db, e, r)


@router.post("/{tipo}/{id}/acoes/{acao}")
def acao(tipo: str, id: int, acao: str, dados: AcaoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    e = _e(ctx, tipo)
    r = motor.executar(db, ctx, e, _r(db, ctx, e, id), acao, dados.versao, dados.motivo, dados.dados)
    db.commit()
    return _detalhe(db, e, r)


@router.post("/{tipo}/{id}/anexos", status_code=201)
async def anexar(tipo: str, id: int, arquivo: UploadFile = File(...), ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    e = _e(ctx, tipo, "alterar")
    r = _r(db, ctx, e, id)
    try:
        motor.anexar(db, ctx, r, arquivo.filename or "arquivo", arquivo.content_type or "", await arquivo.read(20 * 1024 * 1024 + 1))
    finally:
        await arquivo.close()
    db.commit()
    return _detalhe(db, e, r)


@router.get("/anexos/{id}/arquivo")
def baixar(id: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    a = db.get(AnexoExpansao, id)
    if a is None:
        raise HTTPException(404, "Anexo não encontrado")
    r = db.get(RegistroExpansao, a.registro_id)
    e = _e(ctx, r.tipo)
    _r(db, ctx, e, r.id)
    return Response(a.conteudo, media_type=a.tipo, headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(a.nome)}",
                                                            "X-Content-Type-Options": "nosniff"})
