"""Fluxo de caixa diário (claude-2) — API em /api/financeiro/fluxo-diario."""
from datetime import date, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.common import Money
from app.database import get_db
from app.modules.fluxo_diario import service as svc
from app.modules.seguranca.service import Contexto, get_ctx

router = APIRouter(prefix="/financeiro/fluxo-diario", tags=["Fluxo de caixa diário"])


class AvulsoIn(BaseModel):
    filial_id: int
    natureza_id: int | None = None
    parceiro_id: int | None = None
    conta_bancaria_id: int | None = None
    descricao: str = Field(min_length=2, max_length=200)
    documento: str | None = Field(default=None, max_length=40)
    valor: Money = Field(gt=0)
    observacao: str | None = Field(default=None, max_length=500)


class AlterarIn(BaseModel):
    natureza_id: int | None = None
    parceiro_id: int | None = None
    conta_bancaria_id: int | None = None
    descricao: str | None = Field(default=None, min_length=2, max_length=200)
    documento: str | None = Field(default=None, max_length=40)
    valor: Money | None = Field(default=None, gt=0)
    observacao: str | None = Field(default=None, max_length=500)


class AdiarIn(BaseModel):
    para: date
    motivo: str = Field(min_length=3, max_length=300)


class MotivoIn(BaseModel):
    motivo: str = Field(min_length=3, max_length=300)


class TransferenciaIn(BaseModel):
    conta_origem_id: int
    conta_destino_id: int
    valor: Money = Field(gt=0)
    modalidade: Literal["CAIXA", "EMPRESTIMO"] | None = None  # obrigatório entre empresas diferentes
    historico: str | None = Field(default=None, max_length=200)
    observacao: str | None = Field(default=None, max_length=500)


class FecharIn(BaseModel):
    observacao: str | None = Field(default=None, max_length=2000)


class CopiarIn(BaseModel):
    origem: date


class MensagemIn(BaseModel):
    texto: str = Field(min_length=1, max_length=4000)
    item_id: int | None = None


def _dia(db: Session, data: date):
    d = svc.dia_por_data(db, data)
    if d is None:
        raise HTTPException(404, f"Fluxo de {data:%d/%m/%Y} ainda não foi montado")
    return d


@router.get("/dias/{data}")
def ver(data: date, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    alc = svc.alcance(db, ctx.usuario)
    r = svc.visao(db, data, ctx.usuario, alc)
    db.commit()
    return r


@router.post("/dias/{data}/abrir")
def abrir(data: date, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    """Monta o dia (ou atualiza com os títulos que passaram a vencer nele)."""
    alc = svc.alcance(db, ctx.usuario)
    svc.abrir(db, data, ctx.usuario, alc)
    db.commit()
    return svc.visao(db, data, ctx.usuario, alc)


@router.post("/dias/{data}/itens", status_code=201)
def incluir(data: date, dados: AvulsoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    alc = svc.alcance(db, ctx.usuario)
    i = svc.incluir_avulso(db, _dia(db, data), ctx.usuario, alc, dados)
    db.commit()
    return svc.item_saida(db, i, data)


@router.put("/itens/{id}")
def alterar(id: int, dados: AlterarIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    alc = svc.alcance(db, ctx.usuario)
    i = svc.alterar(db, id, alc, dados)
    db.commit()
    return svc.item_saida(db, i, svc._item(db, id, alc)[1].data)


def _acao(nome):
    def rota(id: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
        alc = svc.alcance(db, ctx.usuario)
        if nome == "autorizar":
            i = svc.autorizar(db, id, ctx.usuario, alc, True)
        elif nome == "desautorizar":
            i = svc.autorizar(db, id, ctx.usuario, alc, False)
        else:
            i = svc.pagar(db, id, ctx.usuario, alc)
        db.commit()
        return svc.item_saida(db, i, svc._item(db, id, alc)[1].data)
    return rota


router.post("/itens/{id}/autorizar")(_acao("autorizar"))
router.post("/itens/{id}/desautorizar")(_acao("desautorizar"))
router.post("/itens/{id}/pagar")(_acao("pagar"))


@router.post("/itens/{id}/adiar")
def adiar(id: int, dados: AdiarIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    alc = svc.alcance(db, ctx.usuario)
    i = svc.adiar(db, id, ctx.usuario, alc, dados.para, dados.motivo)
    db.commit()
    return svc.item_saida(db, i, svc._item(db, id, alc)[1].data)


@router.post("/itens/{id}/cancelar")
def cancelar(id: int, dados: MotivoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    alc = svc.alcance(db, ctx.usuario)
    i = svc.cancelar(db, id, ctx.usuario, alc, dados.motivo)
    db.commit()
    return svc.item_saida(db, i, svc._item(db, id, alc)[1].data)


@router.post("/dias/{data}/transferencias", status_code=201)
def transferir(data: date, dados: TransferenciaIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    alc = svc.alcance(db, ctx.usuario)
    i = svc.transferir(db, _dia(db, data), ctx.usuario, alc, dados)
    db.commit()
    return svc.item_saida(db, i, data)


@router.post("/dias/{data}/fechar")
def fechar(data: date, dados: FecharIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    alc = svc.alcance(db, ctx.usuario)
    svc.fechar(db, _dia(db, data), ctx.usuario, alc, dados.observacao)
    db.commit()
    return svc.visao(db, data, ctx.usuario, alc)


@router.post("/dias/{data}/copiar")
def copiar(data: date, dados: CopiarIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    alc = svc.alcance(db, ctx.usuario)
    n = svc.copiar(db, _dia(db, data), dados.origem, ctx.usuario, alc)
    db.commit()
    return {"copiados": n}


@router.get("/historico")
def historico(de: date | None = None, ate: date | None = None, ctx: Contexto = Depends(get_ctx),
              db: Session = Depends(get_db)):
    alc = svc.alcance(db, ctx.usuario)
    ate = ate or date.today()
    return svc.historico(db, de or ate - timedelta(days=60), ate, alc)


@router.get("/dias/{data}/mensagens")
def mensagens(data: date, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    svc.alcance(db, ctx.usuario)
    d = svc.dia_por_data(db, data)
    return svc.mensagens(db, d) if d else []


@router.post("/dias/{data}/mensagens", status_code=201)
def enviar(data: date, dados: MensagemIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    svc.alcance(db, ctx.usuario)
    svc.enviar_mensagem(db, _dia(db, data), ctx.usuario, dados.texto, dados.item_id)
    db.commit()
    return svc.mensagens(db, _dia(db, data))
