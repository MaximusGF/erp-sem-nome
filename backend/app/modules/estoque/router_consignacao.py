"""Rotas da consignação recebida e enviada (`/api/estoque/consignacoes`)."""
from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.estoque import consignacao
from app.modules.estoque.models_consignacao import Consignacao
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/estoque/consignacoes", tags=["Estoque"])
CSG = "EST_CONSIGNACAO"


class DocumentoIn(BaseModel):
    """NF do consignante (documento de terceiro), na entrada e na compra do consignado."""
    numero: int = Field(ge=1, le=999999999)
    serie: str = Field(pattern=r"^\d{1,3}$")
    chave_acesso: str | None = Field(default=None, max_length=44)


class ItemConsignacaoIn(BaseModel):
    produto_id: int
    quantidade: Decimal = Field(gt=0, max_digits=15, decimal_places=4)
    preco_unitario: Decimal = Field(gt=0, max_digits=15, decimal_places=4)


class ConsignacaoIn(BaseModel):
    tipo: Literal["ENVIADA", "RECEBIDA"]
    parceiro_id: int
    local_id: int
    prazo: date | None = None
    condicao_pagamento_id: int | None = None
    observacao: str | None = Field(default=None, max_length=500)
    documento: DocumentoIn | None = None  # recebida: a NF de remessa do consignante (1917/2917)
    itens: list[ItemConsignacaoIn] = Field(min_length=1, max_length=500)


class ItemOperacaoIn(BaseModel):
    item_id: int
    quantidade: Decimal = Field(gt=0, max_digits=15, decimal_places=4)
    preco_unitario: Decimal | None = Field(default=None, gt=0)  # vazio = preço da consignação


class OperacaoIn(BaseModel):
    itens: list[ItemOperacaoIn] = Field(min_length=1, max_length=500)
    documento: DocumentoIn | None = None
    consumir: bool = False  # recebida: uso (entra e já sai como consumo) em vez de compra para estoque


class ConfigIn(BaseModel):
    tipo_remessa_id: int | None = None
    tipo_retorno_id: int | None = None
    tipo_venda_id: int | None = None
    tipo_entrada_id: int | None = None
    tipo_devolucao_id: int | None = None
    tipo_compra_id: int | None = None


def _filiais(ctx: Contexto) -> list[int]:
    return [f.id for f in ctx.filiais_permitidas]


def _consignacao(db: Session, id: int, ctx: Contexto) -> Consignacao:
    c = db.get(Consignacao, id)
    if c is None or c.filial_id not in _filiais(ctx):
        raise HTTPException(404, "Consignação não encontrada")
    return c


def _filial(db: Session, c: Consignacao):
    from app.modules.core.models import Filial
    return db.get(Filial, c.filial_id)


def _doc(dados: OperacaoIn | ConsignacaoIn) -> dict:
    return dados.documento.model_dump() if dados.documento else {}


@router.get("/config")
def ver_config(ctx: Contexto = Depends(perm(CSG, "consultar")), db: Session = Depends(get_db)):
    cfg = consignacao.config(db, ctx.coligada.id)
    db.commit()
    return {k: getattr(cfg, k) for k in ConfigIn.model_fields}


@router.put("/config")
def salvar_config(dados: ConfigIn, ctx: Contexto = Depends(perm(CSG, "alterar")), db: Session = Depends(get_db)):
    cfg = consignacao.config(db, ctx.coligada.id)
    for k, v in dados.model_dump().items():
        setattr(cfg, k, v)
    consignacao.validar_config(db, cfg)
    db.commit()
    return {k: getattr(cfg, k) for k in ConfigIn.model_fields}


@router.get("/saldos")
def saldos(tipo: Literal["ENVIADA", "RECEBIDA"] = "ENVIADA", ctx: Contexto = Depends(perm(CSG, "consultar")),
           db: Session = Depends(get_db)):
    """Saldo por parceiro: enviada = nosso estoque em poder do cliente; recebida = estoque do fornecedor conosco."""
    return consignacao.saldos(db, _filiais(ctx), tipo)


@router.get("")
def listar(tipo: str | None = None, status: str | None = None, parceiro_id: int | None = None,
           ctx: Contexto = Depends(perm(CSG, "consultar")), db: Session = Depends(get_db)):
    st = select(Consignacao).where(Consignacao.filial_id.in_(_filiais(ctx)))
    if tipo:
        st = st.where(Consignacao.tipo == tipo)
    if status:
        st = st.where(Consignacao.status == status)
    if parceiro_id:
        st = st.where(Consignacao.parceiro_id == parceiro_id)
    return [consignacao.visao(db, c, detalhe=False) for c in db.scalars(st.order_by(Consignacao.id.desc()).limit(500))]


@router.post("", status_code=201)
def abrir(dados: ConsignacaoIn, ctx: Contexto = Depends(perm(CSG, "incluir")), db: Session = Depends(get_db)):
    dados.documento = _doc(dados) or None
    c = consignacao.abrir(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return consignacao.visao(db, c)


@router.get("/{id}")
def obter(id: int, ctx: Contexto = Depends(perm(CSG, "consultar")), db: Session = Depends(get_db)):
    return consignacao.visao(db, _consignacao(db, id, ctx))


@router.post("/{id}/retorno")
def retorno(id: int, dados: OperacaoIn, ctx: Contexto = Depends(perm(CSG, "movimentar")),
            db: Session = Depends(get_db)):
    c = _consignacao(db, id, ctx)
    consignacao.retornar(db, _filial(db, c), c, dados.itens, _doc(dados), ctx.usuario.id)
    db.commit()
    return consignacao.visao(db, c)


@router.post("/{id}/faturamento")
def faturamento(id: int, dados: OperacaoIn, ctx: Contexto = Depends(perm(CSG, "movimentar")),
                db: Session = Depends(get_db)):
    c = _consignacao(db, id, ctx)
    consignacao.faturar(db, _filial(db, c), c, dados.itens, ctx.usuario.id)
    db.commit()
    return consignacao.visao(db, c)


@router.post("/{id}/devolucao")
def devolucao(id: int, dados: OperacaoIn, ctx: Contexto = Depends(perm(CSG, "movimentar")),
              db: Session = Depends(get_db)):
    c = _consignacao(db, id, ctx)
    consignacao.devolver(db, _filial(db, c), c, dados.itens, ctx.usuario.id)
    db.commit()
    return consignacao.visao(db, c)


@router.post("/{id}/compra")
def compra(id: int, dados: OperacaoIn, ctx: Contexto = Depends(perm(CSG, "movimentar")),
           db: Session = Depends(get_db)):
    c = _consignacao(db, id, ctx)
    consignacao.comprar(db, _filial(db, c), c, dados.itens, _doc(dados), dados.consumir, ctx.usuario.id)
    db.commit()
    return consignacao.visao(db, c)
