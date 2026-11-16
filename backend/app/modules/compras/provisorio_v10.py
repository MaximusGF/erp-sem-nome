"""Recebimento provisório sem nota fiscal (V10 pacote A — AUT-021, V10-EST-01).

A carga chega antes da nota: o pré-recebimento é conferido normalmente e marcado como PROVISÓRIO. Enquanto a nota
fiscal não for informada o aceite é recusado — portanto não há entrada no estoque nem lançamento financeiro (o
financeiro só nasce da nota liberada nas três vias). Informar a nota libera o aceite, que segue o fluxo de sempre.
"""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import ForeignKey, String, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, Timestamped, get_db
from app.modules.compras.models_p2p import Recebimento
from app.modules.seguranca.service import Contexto, perm

REC = "CMP_RECEBIMENTOS"


class RecebimentoProvisorio(Timestamped, Base):
    __tablename__ = "cmp_recebimentos_provisorios_v10"

    recebimento_id: Mapped[int] = mapped_column(ForeignKey("cmp_recebimentos.id", ondelete="CASCADE"), unique=True)
    motivo: Mapped[str] = mapped_column(String(200))
    criado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    nota_recebida_em: Mapped[datetime | None]


def pendente(db: Session, rec_id: int) -> RecebimentoProvisorio | None:
    return db.scalar(select(RecebimentoProvisorio).where(RecebimentoProvisorio.recebimento_id == rec_id,
                                                         RecebimentoProvisorio.nota_recebida_em.is_(None)))


def exigir_nota(db: Session, rec: Recebimento) -> None:
    """Gancho do aceite: recebimento provisório sem nota não entra no estoque."""
    if pendente(db, rec.id) is not None:
        raise RegraNegocio("Recebimento provisório: a entrada fica bloqueada até a nota fiscal do fornecedor chegar "
                           "(informe a nota no recebimento)")


def marcar(db: Session, rec: Recebimento, motivo: str, usuario_id: int) -> RecebimentoProvisorio:
    if rec.status != "EM_CONFERENCIA":
        raise RegraNegocio(f"Recebimento {rec.status.lower()} não pode ficar provisório")
    if (rec.nota_fiscal or "").strip():
        raise RegraNegocio("O recebimento já tem nota fiscal: não é provisório")
    if db.scalar(select(RecebimentoProvisorio.id).where(RecebimentoProvisorio.recebimento_id == rec.id)):
        raise RegraNegocio("Recebimento já marcado como provisório")
    p = RecebimentoProvisorio(recebimento_id=rec.id, motivo=motivo.strip(), criado_por=usuario_id)
    db.add(p)
    db.flush()
    return p


def informar_nota(db: Session, rec: Recebimento, nota: str) -> Recebimento:
    p = pendente(db, rec.id)
    if p is None:
        raise RegraNegocio("O recebimento não está provisório (ou a nota já foi informada)")
    if rec.status != "EM_CONFERENCIA":
        raise RegraNegocio(f"Recebimento {rec.status.lower()}")
    rec.nota_fiscal, p.nota_recebida_em = nota.strip(), datetime.now()
    db.flush()
    return rec


class ProvisorioIn(BaseModel):
    motivo: str = Field(min_length=5, max_length=200)


class NotaIn(BaseModel):
    nota_fiscal: str = Field(min_length=1, max_length=20)


router = APIRouter(prefix="/compras", tags=["Compras — recebimento provisório (V10)"])


def _rec(db: Session, ctx: Contexto, id: int) -> Recebimento:
    r = db.get(Recebimento, id)
    if r is None or r.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Recebimento não encontrado")
    return r


def _out(db: Session, r: Recebimento) -> dict:
    p = db.scalar(select(RecebimentoProvisorio).where(RecebimentoProvisorio.recebimento_id == r.id))
    return {"id": r.id, "numero": r.numero, "ordem_id": r.ordem_id, "status": r.status, "nota_fiscal": r.nota_fiscal,
            "provisorio": p is not None, "aguardando_nota": p is not None and p.nota_recebida_em is None,
            "motivo": p.motivo if p else None}


@router.get("/recebimentos-provisorios")
def listar(ctx: Contexto = Depends(perm(REC, "consultar")), db: Session = Depends(get_db)):
    st = select(Recebimento).join(RecebimentoProvisorio, RecebimentoProvisorio.recebimento_id == Recebimento.id).where(
        Recebimento.filial_id.in_(ctx.filiais_ids), RecebimentoProvisorio.nota_recebida_em.is_(None),
        Recebimento.status == "EM_CONFERENCIA")
    return [_out(db, r) for r in db.scalars(st.order_by(Recebimento.id.desc()).limit(200))]


@router.post("/recebimentos/{id}/provisorio")
def marcar_rota(id: int, dados: ProvisorioIn, ctx: Contexto = Depends(perm(REC, "incluir")),
                db: Session = Depends(get_db)):
    r = _rec(db, ctx, id)
    marcar(db, r, dados.motivo, ctx.usuario.id)
    db.commit()
    return _out(db, r)


@router.post("/recebimentos/{id}/nota")
def nota_rota(id: int, dados: NotaIn, ctx: Contexto = Depends(perm(REC, "incluir")), db: Session = Depends(get_db)):
    r = informar_nota(db, _rec(db, ctx, id), dados.nota_fiscal)
    db.commit()
    return _out(db, r)
