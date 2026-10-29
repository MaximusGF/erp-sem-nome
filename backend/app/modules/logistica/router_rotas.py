"""Rotas HTTP de transportadoras, rotas e do painel de trânsito (`/api/logistica/...`)."""
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.cadastros.models import Parceiro
from app.modules.logistica import rotas
from app.modules.logistica.models_rotas import Rota, TransportadoraLogistica
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/logistica", tags=["Logística"])
ROT, TRA = "LOG_ROTAS", "LOG_TRANSPORTES"


class TransportadoraIn(BaseModel):
    parceiro_id: int
    rntrc: str | None = Field(default=None, max_length=12)
    modais: str = Field(default="RODOVIARIO", max_length=80)
    apolice_seguro: str | None = Field(default=None, max_length=40)
    validade_seguro: date | None = None
    ativa: bool = True
    observacao: str | None = Field(default=None, max_length=255)


class RotaIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=20)
    descricao: str = Field(min_length=3, max_length=120)
    filial_origem_id: int
    filial_destino_id: int | None = None
    uf_destino: str | None = Field(default=None, min_length=2, max_length=2)
    cidade_destino: str | None = Field(default=None, max_length=80)
    transportadora_id: int | None = None
    modal: str = "RODOVIARIO"
    prazo_dias: int = Field(default=1, ge=0, le=120)
    distancia_km: Decimal | None = Field(default=None, ge=0)
    ativa: bool = True


def _transportadora_out(db: Session, t: TransportadoraLogistica) -> dict:
    p = db.get(Parceiro, t.parceiro_id)
    return {k: getattr(t, k) for k in ("id", "parceiro_id", "rntrc", "modais", "apolice_seguro", "validade_seguro",
                                       "ativa", "observacao")} | {
        "nome": p.nome, "cnpj": p.cpf_cnpj,
        "seguro_vencido": bool(t.validade_seguro and t.validade_seguro < date.today())}


@router.get("/transportadoras")
def listar_transportadoras(ctx: Contexto = Depends(perm(ROT, "consultar")), db: Session = Depends(get_db)):
    st = select(TransportadoraLogistica).where(TransportadoraLogistica.coligada_id == ctx.coligada.id)
    return [_transportadora_out(db, t) for t in db.scalars(st.order_by(TransportadoraLogistica.id))]


@router.post("/transportadoras", status_code=201)
def incluir_transportadora(dados: TransportadoraIn, ctx: Contexto = Depends(perm(ROT, "incluir")),
                           db: Session = Depends(get_db)):
    t = rotas.salvar_transportadora(db, ctx.coligada.id, dados)
    db.commit()
    return _transportadora_out(db, t)


@router.put("/transportadoras/{id}")
def alterar_transportadora(id: int, dados: TransportadoraIn, ctx: Contexto = Depends(perm(ROT, "alterar")),
                           db: Session = Depends(get_db)):
    t = db.get(TransportadoraLogistica, id)
    if t is None or t.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Transportadora não encontrada")
    rotas.salvar_transportadora(db, ctx.coligada.id, dados, t)
    db.commit()
    return _transportadora_out(db, t)


@router.get("/rotas")
def listar_rotas(filial_origem_id: int | None = None, filial_destino_id: int | None = None,
                 ctx: Contexto = Depends(perm(ROT, "consultar")), db: Session = Depends(get_db)):
    st = select(Rota).where(Rota.coligada_id == ctx.coligada.id)
    if filial_origem_id:
        st = st.where(Rota.filial_origem_id == filial_origem_id)
    if filial_destino_id:
        st = st.where(Rota.filial_destino_id == filial_destino_id)
    return [rotas.visao_rota(db, r) for r in db.scalars(st.order_by(Rota.codigo))]


@router.post("/rotas", status_code=201)
def incluir_rota(dados: RotaIn, ctx: Contexto = Depends(perm(ROT, "incluir")), db: Session = Depends(get_db)):
    r = rotas.salvar_rota(db, ctx.coligada.id, dados)
    db.commit()
    return rotas.visao_rota(db, r)


@router.put("/rotas/{id}")
def alterar_rota(id: int, dados: RotaIn, ctx: Contexto = Depends(perm(ROT, "alterar")), db: Session = Depends(get_db)):
    r = db.get(Rota, id)
    if r is None or r.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Rota não encontrada")
    rotas.salvar_rota(db, ctx.coligada.id, dados, r)
    db.commit()
    return rotas.visao_rota(db, r)


@router.get("/transito")
def transito(ctx: Contexto = Depends(perm(TRA, "consultar")), db: Session = Depends(get_db)):
    """Transferências entre filiais, expedições e ordens de transporte em trânsito, com rota, previsão e atraso."""
    return rotas.transito(db, ctx.coligada.id, [f.id for f in ctx.filiais_permitidas])
