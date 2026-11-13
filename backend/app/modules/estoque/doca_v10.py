"""Agenda de doca (V10 pacote A — AUT-021, V10-EST-01, F21).

Cada agendamento reserva uma doca da filial numa janela (início e fim) para um fornecedor e, se houver, uma OC.
Duas janelas ativas da mesma doca não se sobrepõem (422); janela cancelada libera a doca. A OC, quando informada,
precisa estar aberta e ser da filial; o fornecedor vem da OC. Estados: AGENDADA -> CHEGOU -> CONCLUIDA (ou CANCELADA).
A chegada pode ser registrada fora da janela: o agendamento mostra NO_PRAZO, ANTECIPADA ou ATRASADA.
"""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import ForeignKey, String, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, Timestamped, get_db
from app.modules.seguranca.service import Contexto, perm

ENT = "EST_ENTRADAS"
ATIVAS = ("AGENDADA", "CHEGOU")


class AgendaDoca(Timestamped, Base):
    __tablename__ = "est_agenda_doca_v10"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    doca: Mapped[str] = mapped_column(String(20), index=True)
    inicio: Mapped[datetime] = mapped_column(index=True)
    fim: Mapped[datetime]
    fornecedor_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    ordem_id: Mapped[int | None] = mapped_column(ForeignKey("ordens_compra.id"), index=True)
    status: Mapped[str] = mapped_column(String(10), default="AGENDADA", index=True)
    chegada_em: Mapped[datetime | None]
    observacao: Mapped[str | None] = mapped_column(String(200))
    criado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class AgendaIn(BaseModel):
    doca: str = Field(min_length=1, max_length=20)
    inicio: datetime
    fim: datetime
    ordem_id: int | None = None
    fornecedor_id: int | None = None
    observacao: str | None = Field(default=None, max_length=200)

    @model_validator(mode="after")
    def _janela(self):
        if self.fim <= self.inicio:
            raise ValueError("O fim da janela deve ser depois do início")
        if self.ordem_id is None and self.fornecedor_id is None:
            raise ValueError("Informe a OC ou o fornecedor da janela")
        return self


def conflito(db: Session, filial_id: int, doca: str, inicio: datetime, fim: datetime, exceto: int | None = None):
    st = select(AgendaDoca).where(AgendaDoca.filial_id == filial_id, AgendaDoca.doca == doca,
                                  AgendaDoca.status.in_(ATIVAS), AgendaDoca.inicio < fim, AgendaDoca.fim > inicio)
    if exceto:
        st = st.where(AgendaDoca.id != exceto)
    return db.scalar(st)


def agendar(db: Session, filial_id: int, dados: AgendaIn, usuario_id: int) -> AgendaDoca:
    from app.modules.compras.models import OC_ABERTAS, OrdemCompra
    fornecedor = dados.fornecedor_id
    if dados.ordem_id is not None:
        oc = db.get(OrdemCompra, dados.ordem_id)
        if oc is None or oc.filial_id != filial_id:
            raise RegraNegocio("OC não encontrada nesta filial")
        if oc.status not in OC_ABERTAS:
            raise RegraNegocio(f"OC {oc.status.lower()} não recebe agendamento de doca")
        if fornecedor is not None and fornecedor != oc.fornecedor_id:
            raise RegraNegocio("O fornecedor informado não é o da OC")
        fornecedor = oc.fornecedor_id
    doca = dados.doca.strip().upper()
    c = conflito(db, filial_id, doca, dados.inicio, dados.fim)
    if c is not None:
        raise RegraNegocio(f"Doca {doca} já reservada de {c.inicio:%d/%m %H:%M} a {c.fim:%H:%M} (agendamento {c.id})")
    a = AgendaDoca(filial_id=filial_id, doca=doca, inicio=dados.inicio, fim=dados.fim, fornecedor_id=fornecedor,
                   ordem_id=dados.ordem_id, observacao=dados.observacao, criado_por=usuario_id)
    db.add(a)
    db.flush()
    return a


def _out(db: Session, a: AgendaDoca) -> dict:
    from app.modules.cadastros.models import Parceiro
    from app.modules.compras.models import OrdemCompra
    f = db.get(Parceiro, a.fornecedor_id)
    oc = db.get(OrdemCompra, a.ordem_id) if a.ordem_id else None
    desvio = None
    if a.chegada_em is not None:
        desvio = ("NO_PRAZO" if a.inicio <= a.chegada_em <= a.fim
                  else "ANTECIPADA" if a.chegada_em < a.inicio else "ATRASADA")
    return {"id": a.id, "doca": a.doca, "inicio": a.inicio, "fim": a.fim, "status": a.status,
            "fornecedor_id": a.fornecedor_id, "fornecedor": f.nome if f else None, "ordem_id": a.ordem_id,
            "oc": oc.numero if oc else None, "chegada_em": a.chegada_em, "chegada": desvio,
            "observacao": a.observacao}


def _agendamento(db: Session, ctx: Contexto, id: int) -> AgendaDoca:
    a = db.get(AgendaDoca, id)
    if a is None or a.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Agendamento não encontrado")
    return a


router = APIRouter(prefix="/estoque/agenda-doca", tags=["Estoque — agenda de doca (V10)"])


@router.get("")
def listar(de: datetime | None = None, ate: datetime | None = None, doca: str | None = None,
           status: str | None = None, ctx: Contexto = Depends(perm(ENT, "consultar")), db: Session = Depends(get_db)):
    st = select(AgendaDoca).where(AgendaDoca.filial_id == ctx.exigir_filial().id)
    if de:
        st = st.where(AgendaDoca.fim >= de)
    if ate:
        st = st.where(AgendaDoca.inicio <= ate)
    if doca:
        st = st.where(AgendaDoca.doca == doca.strip().upper())
    if status:
        st = st.where(AgendaDoca.status == status.upper())
    return [_out(db, a) for a in db.scalars(st.order_by(AgendaDoca.inicio).limit(500))]


@router.post("", status_code=201)
def criar(dados: AgendaIn, ctx: Contexto = Depends(perm(ENT, "incluir")), db: Session = Depends(get_db)):
    a = agendar(db, ctx.exigir_filial().id, dados, ctx.usuario.id)
    db.commit()
    return _out(db, a)


@router.post("/{id}/chegada")
def chegada(id: int, ctx: Contexto = Depends(perm(ENT, "alterar")), db: Session = Depends(get_db)):
    a = _agendamento(db, ctx, id)
    if a.status != "AGENDADA":
        raise RegraNegocio(f"Agendamento {a.status.lower()} não registra chegada")
    a.status, a.chegada_em = "CHEGOU", datetime.now()
    db.commit()
    return _out(db, a)


@router.post("/{id}/concluir")
def concluir(id: int, ctx: Contexto = Depends(perm(ENT, "alterar")), db: Session = Depends(get_db)):
    a = _agendamento(db, ctx, id)
    if a.status != "CHEGOU":
        raise RegraNegocio("Só um agendamento com chegada registrada pode ser concluído")
    a.status = "CONCLUIDA"
    db.commit()
    return _out(db, a)


@router.post("/{id}/cancelar")
def cancelar(id: int, ctx: Contexto = Depends(perm(ENT, "cancelar")), db: Session = Depends(get_db)):
    a = _agendamento(db, ctx, id)
    if a.status not in ATIVAS:
        raise RegraNegocio(f"Agendamento {a.status.lower()} não pode ser cancelado")
    a.status = "CANCELADA"
    db.commit()
    return _out(db, a)
