"""Rotas das compras compartilhadas entre filiais (`/api/compras/compartilhadas`)."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.compras import compartilhada
from app.modules.compras.models import OrdemCompra
from app.modules.compras.models_compartilhada import CompraCompartilhada
from app.modules.compras.router_p2p import RecebimentoIn, _rec_out
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/compras/compartilhadas", tags=["Compras"])
CMP = "CMP_COMPARTILHADAS"


class DestinoIn(BaseModel):
    filial_id: int
    local_id: int | None = None
    data_entrega: date | None = None


class CompartilhadaIn(BaseModel):
    titulo: str = Field(min_length=3, max_length=150)
    requisicoes: list[int] = Field(min_length=2, max_length=200)
    destinos: list[DestinoIn] = []


class RecebimentoFilialIn(RecebimentoIn):
    filial_id: int  # filial que recebe a sua parte


class MotivoIn(BaseModel):
    motivo: str = Field(min_length=5, max_length=255)


def _filiais(ctx: Contexto) -> list[int]:
    return [f.id for f in ctx.filiais_permitidas]


def _comp(db: Session, id: int, ctx: Contexto) -> CompraCompartilhada:
    c = db.get(CompraCompartilhada, id)
    if c is None or c.coligada_id != ctx.coligada.id or not (
            {i.filial_id for i in c.itens} | {c.filial_compradora_id}) & set(_filiais(ctx)):
        raise HTTPException(404, "Compra compartilhada não encontrada")
    return c


@router.get("")
def listar(status: str | None = None, ctx: Contexto = Depends(perm(CMP, "consultar")), db: Session = Depends(get_db)):
    st = select(CompraCompartilhada).where(CompraCompartilhada.coligada_id == ctx.coligada.id)
    if status:
        st = st.where(CompraCompartilhada.status == status)
    permitidas = set(_filiais(ctx))
    return [compartilhada.visao(db, c, detalhe=False) for c in db.scalars(st.order_by(CompraCompartilhada.id.desc()))
            if ({i.filial_id for i in c.itens} | {c.filial_compradora_id}) & permitidas]


@router.post("", status_code=201)
def criar(dados: CompartilhadaIn, ctx: Contexto = Depends(perm(CMP, "incluir")), db: Session = Depends(get_db)):
    destinos = {d.filial_id: d.model_dump() for d in dados.destinos}
    c = compartilhada.criar(db, ctx.exigir_filial(), dados.requisicoes, dados.titulo, destinos, ctx.usuario.id,
                            _filiais(ctx))
    db.commit()
    return compartilhada.visao(db, c)


@router.get("/candidatas")
def candidatas(ctx: Contexto = Depends(perm(CMP, "consultar")), db: Session = Depends(get_db)):
    """Requisições aprovadas, spot e sem cotação nas filiais permitidas da coligada (podem entrar numa compra)."""
    from app.modules.compras.models import APROVADA, Cotacao, Requisicao
    from app.modules.core.models import Filial
    filiais = {f.id: f for f in db.scalars(select(Filial).where(Filial.coligada_id == ctx.coligada.id,
                                                               Filial.id.in_(_filiais(ctx))))}
    st = select(Requisicao).where(Requisicao.filial_id.in_(filiais), Requisicao.status == APROVADA,
                                  Requisicao.modalidade == "SPOT", Requisicao.triagem != "DEVOLVIDA",
                                  Requisicao.id.not_in(select(Cotacao.requisicao_id)))
    return [{"id": r.id, "numero": r.numero, "titulo": r.titulo, "filial_id": r.filial_id,
             "filial": filiais[r.filial_id].codigo, "valor_estimado": r.valor_estimado,
             "data_necessidade": r.data_necessidade,
             "itens": [{"descricao": i.descricao, "quantidade": i.quantidade_comprar, "unidade": i.unidade}
                       for i in r.itens]}
            for r in db.scalars(st.order_by(Requisicao.filial_id, Requisicao.numero).limit(300))]


@router.get("/{id}")
def obter(id: int, ctx: Contexto = Depends(perm(CMP, "consultar")), db: Session = Depends(get_db)):
    return compartilhada.visao(db, _comp(db, id, ctx))


@router.post("/{id}/recebimentos", status_code=201)
def receber(id: int, dados: RecebimentoFilialIn, ctx: Contexto = Depends(perm(CMP, "receber")),
            db: Session = Depends(get_db)):
    """A filial de destino confere a sua parte da OC; o aceite é o de sempre (`/compras/recebimentos/{id}/aceitar`)."""
    c = _comp(db, id, ctx)
    if dados.filial_id not in _filiais(ctx):
        raise HTTPException(404, "Filial de destino não permitida ao usuário")
    oc = db.get(OrdemCompra, dados.ordem_id)
    if oc is None or oc.requisicao_id != c.requisicao_id:
        raise HTTPException(404, "OC não encontrada nesta compra compartilhada")
    r = compartilhada.receber(db, c, oc, dados.filial_id, dados, ctx.usuario.id)
    db.commit()
    return _rec_out(db, r)


@router.post("/{id}/cancelar")
def cancelar(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(CMP, "cancelar")), db: Session = Depends(get_db)):
    c = compartilhada.cancelar(db, _comp(db, id, ctx), dados.motivo)
    db.commit()
    return compartilhada.visao(db, c)
