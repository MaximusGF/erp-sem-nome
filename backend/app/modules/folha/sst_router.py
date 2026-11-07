"""Rotas da CAT (S-2210) e das exposições a agentes nocivos (S-2240): /api/folha/cats e /api/folha/exposicoes."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.desenvolvimento.schemas_extra import (
    CatIn, EmitirCatIn, EncerrarExposicaoIn, ExposicaoIn, MotivoVersaoIn, VersaoIn,
)
from app.modules.folha import sst_registros as sst
from app.modules.folha.models import Funcionario
from app.modules.folha.rh_comum import funcionario_do_escopo
from app.modules.folha.sst_models import ComunicacaoAcidente, ExposicaoAgente
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/folha", tags=["RH — SST: CAT e exposições"])
SST, MED = "RH_SST", "RH_SST_MEDICO"


def _cat(db, ctx, c: ComunicacaoAcidente) -> dict:
    return sst.visao_cat(c, db.get(Funcionario, c.funcionario_id), ctx.pode(MED, "consultar"))


def _cat_do_escopo(db, ctx, id) -> ComunicacaoAcidente:
    c = db.get(ComunicacaoAcidente, id)
    if c is None or c.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "CAT não encontrada")
    return c


@router.get("/cats")
def listar_cats(funcionario_id: int | None = None, ctx: Contexto = Depends(perm(SST, "consultar")),
                db: Session = Depends(get_db)):
    stmt = select(ComunicacaoAcidente).where(ComunicacaoAcidente.filial_id.in_(ctx.filiais_ids))
    if funcionario_id:
        stmt = stmt.where(ComunicacaoAcidente.funcionario_id == funcionario_id)
    return [_cat(db, ctx, c) for c in db.scalars(stmt.order_by(ComunicacaoAcidente.id.desc()).limit(500))]


@router.get("/cats/{id}")
def obter_cat(id: int, ctx: Contexto = Depends(perm(SST, "consultar")), db: Session = Depends(get_db)):
    return _cat(db, ctx, _cat_do_escopo(db, ctx, id))


@router.post("/cats", status_code=201)
def criar_cat(dados: CatIn, ctx: Contexto = Depends(perm(SST, "incluir")), db: Session = Depends(get_db)):
    if not ctx.pode(MED, "consultar") and any(getattr(dados, k) for k in sst.CAMPOS_MEDICOS if k != "atendimento_internacao"):
        raise HTTPException(403, "Dados médicos da CAT só por quem tem acesso a dados médicos (SST médico)")
    c = sst.salvar_cat(db, funcionario_do_escopo(db, dados.funcionario_id, ctx), dados)
    db.commit()
    return _cat(db, ctx, c)


@router.put("/cats/{id}")
def alterar_cat(id: int, dados: CatIn, ctx: Contexto = Depends(perm(SST, "alterar")), db: Session = Depends(get_db)):
    c = _cat_do_escopo(db, ctx, id)
    if not ctx.pode(MED, "consultar"):  # quem não vê dados médicos não os apaga ao salvar
        for k in sst.CAMPOS_MEDICOS:
            setattr(dados, k, getattr(c, k))
    sst.salvar_cat(db, funcionario_do_escopo(db, c.funcionario_id, ctx), dados, c)
    db.commit()
    return _cat(db, ctx, c)


@router.post("/cats/{id}/emitir")
def emitir_cat(id: int, dados: EmitirCatIn, ctx: Contexto = Depends(perm(SST, "incluir")), db: Session = Depends(get_db)):
    c = sst.emitir_cat(db, _cat_do_escopo(db, ctx, id), dados.versao, dados.justificativa_atraso)
    db.commit()
    return _cat(db, ctx, c)


@router.post("/cats/{id}/cancelar")
def cancelar_cat(id: int, dados: MotivoVersaoIn, ctx: Contexto = Depends(perm(SST, "excluir")), db: Session = Depends(get_db)):
    c = sst.cancelar_cat(db, _cat_do_escopo(db, ctx, id), dados.versao, dados.motivo)
    db.commit()
    return _cat(db, ctx, c)


def _exposicao(db, e: ExposicaoAgente) -> dict:
    f = db.get(Funcionario, e.funcionario_id)
    return {k: getattr(e, k) for k in ("id", "funcionario_id", "inicio", "fim", "setor", "atividade", "agentes",
                                       "responsavel_nome", "responsavel_conselho", "responsavel_registro", "status",
                                       "substituida_por_id", "evento_id", "evento_fim_id", "versao")} | {"funcionario": f.nome}


def _exp_do_escopo(db, ctx, id) -> ExposicaoAgente:
    e = db.get(ExposicaoAgente, id)
    if e is None or e.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Exposição não encontrada")
    return e


@router.get("/exposicoes")
def listar_exposicoes(funcionario_id: int | None = None, status: str | None = None,
                      ctx: Contexto = Depends(perm(SST, "consultar")), db: Session = Depends(get_db)):
    stmt = select(ExposicaoAgente).where(ExposicaoAgente.filial_id.in_(ctx.filiais_ids))
    if funcionario_id:
        stmt = stmt.where(ExposicaoAgente.funcionario_id == funcionario_id)
    if status:
        stmt = stmt.where(ExposicaoAgente.status == status)
    return [_exposicao(db, e) for e in db.scalars(stmt.order_by(ExposicaoAgente.id.desc()).limit(500))]


@router.post("/exposicoes", status_code=201)
def criar_exposicao(dados: ExposicaoIn, ctx: Contexto = Depends(perm(SST, "incluir")), db: Session = Depends(get_db)):
    e = sst.salvar_exposicao(db, funcionario_do_escopo(db, dados.funcionario_id, ctx, ativo=True), dados)
    db.commit()
    return _exposicao(db, e)


@router.put("/exposicoes/{id}")
def alterar_exposicao(id: int, dados: ExposicaoIn, ctx: Contexto = Depends(perm(SST, "alterar")), db: Session = Depends(get_db)):
    e = _exp_do_escopo(db, ctx, id)
    sst.salvar_exposicao(db, funcionario_do_escopo(db, e.funcionario_id, ctx), dados, e)
    db.commit()
    return _exposicao(db, e)


@router.post("/exposicoes/{id}/ativar")
def ativar_exposicao(id: int, dados: VersaoIn, ctx: Contexto = Depends(perm(SST, "incluir")),
                     db: Session = Depends(get_db)):
    e = sst.ativar_exposicao(db, _exp_do_escopo(db, ctx, id), dados.versao)
    db.commit()
    return _exposicao(db, e)


@router.post("/exposicoes/{id}/encerrar")
def encerrar_exposicao(id: int, dados: EncerrarExposicaoIn, ctx: Contexto = Depends(perm(SST, "alterar")),
                       db: Session = Depends(get_db)):
    e = sst.encerrar_exposicao(db, _exp_do_escopo(db, ctx, id), dados.versao, dados.fim)
    db.commit()
    return _exposicao(db, e)


@router.post("/exposicoes/{id}/retificar", status_code=201)
def retificar_exposicao(id: int, dados: ExposicaoIn, ctx: Contexto = Depends(perm(SST, "alterar")), db: Session = Depends(get_db)):
    e = _exp_do_escopo(db, ctx, id)
    n = sst.retificar_exposicao(db, funcionario_do_escopo(db, e.funcionario_id, ctx), e, dados)
    db.commit()
    return _exposicao(db, n)
