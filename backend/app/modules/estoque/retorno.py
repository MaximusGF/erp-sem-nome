"""Inspeção de retorno (v5 IJPN-07-08 e 06-08): devolução de venda não aumenta o estoque vendável sem inspeção.

A quantidade que volta pela devolução entra no saldo físico (fiscal e contábil seguem o fluxo do movimento), mas
fica **retida** — fora do disponível — até a inspeção: liberar (volta a ser vendável) ou rejeitar (sai do estoque
como descarte, pelo custo médio, com o laudo no histórico). Quem inspeciona registra laudo; cada retorno é decidido
uma vez.
"""
from datetime import date, datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, Text, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import ZERO, RegraNegocio
from app.database import Base, get_db
from app.modules.seguranca.service import Contexto, perm


class InspecaoRetorno(Base):
    __tablename__ = "est_inspecoes_retorno"

    id: Mapped[int] = mapped_column(primary_key=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    local_id: Mapped[int] = mapped_column(ForeignKey("locais_estoque.id"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), index=True)
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    movimento_id: Mapped[int] = mapped_column(ForeignKey("movimentos.id"), index=True)
    parceiro_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    motivo_devolucao: Mapped[str | None] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(String(10), default="PENDENTE")  # PENDENTE | LIBERADO | BAIXADO
    laudo: Mapped[str | None] = mapped_column(Text)
    inspetor_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    decidido_em: Mapped[datetime | None] = mapped_column(DateTime)
    criado_em: Mapped[datetime] = mapped_column(DateTime)


def quantidade_retida(db: Session, produto_id: int, local_id: int) -> Decimal:
    return db.scalar(select(func.coalesce(func.sum(InspecaoRetorno.quantidade), 0)).where(
        InspecaoRetorno.produto_id == produto_id, InspecaoRetorno.local_id == local_id,
        InspecaoRetorno.estado == "PENDENTE")) or ZERO


def reter_devolucao(db: Session, mov, motivo: str | None = None) -> int:
    """Chamado ao gerar a devolução de venda: cada entrada física do movimento vira uma inspeção pendente."""
    from app.modules.estoque.models import Kardex
    n = 0
    for k in db.scalars(select(Kardex).where(Kardex.movimento_id == mov.id, Kardex.tipo == "E", Kardex.estorno.is_(False))):
        db.add(InspecaoRetorno(filial_id=mov.filial_id, local_id=k.local_id, produto_id=k.produto_id, quantidade=k.quantidade,
                               movimento_id=mov.id, parceiro_id=mov.parceiro_id, motivo_devolucao=(motivo or "")[:2000] or None,
                               estado="PENDENTE", criado_em=datetime.now()))
        n += 1
    db.flush()
    return n


def decidir(db: Session, i: InspecaoRetorno, liberar: bool, laudo: str, usuario_id: int) -> InspecaoRetorno:
    if i.estado != "PENDENTE":
        raise RegraNegocio("Retorno já inspecionado")
    if len((laudo or "").strip()) < 15:
        raise RegraNegocio("Laudo da inspeção: 15+ caracteres")
    i.laudo, i.inspetor_id, i.decidido_em = laudo.strip(), usuario_id, datetime.now()
    if liberar:
        i.estado = "LIBERADO"
    else:
        from app.modules.cadastros.models import Produto
        from app.modules.estoque import service as estoque
        i.estado = "BAIXADO"  # sai da retenção antes da baixa (a baixa forçada não depende do disponível)
        db.flush()
        estoque.baixar(db, produto=db.get(Produto, i.produto_id), local_id=i.local_id, data=date.today(), quantidade=i.quantidade,
                       historico=f"Retorno rejeitado na inspeção {i.id}: {laudo.strip()}", forcar=True,
                       documento=("INSPECAO_RETORNO", i.id, None, "Descarte de retorno rejeitado"))
    db.flush()
    return i


router = APIRouter(prefix="/estoque", tags=["Estoque — inspeção de retorno (v5 07-08)"])


class DecisaoIn(BaseModel):
    liberar: bool
    laudo: str = Field(min_length=15)


def _saida(db, i: InspecaoRetorno) -> dict:
    from app.modules.cadastros.models import Parceiro, Produto
    from app.modules.core.models import Usuario
    p, c = db.get(Produto, i.produto_id), db.get(Parceiro, i.parceiro_id) if i.parceiro_id else None
    u = db.get(Usuario, i.inspetor_id) if i.inspetor_id else None
    return {"id": i.id, "produto_id": i.produto_id, "produto": f"{p.codigo} — {p.descricao}" if p else None, "local_id": i.local_id,
            "quantidade": i.quantidade, "movimento_id": i.movimento_id, "cliente": c.nome if c else None, "motivo_devolucao": i.motivo_devolucao,
            "estado": i.estado, "laudo": i.laudo, "inspetor": u.nome if u else None, "decidido_em": i.decidido_em, "criado_em": i.criado_em}


@router.get("/inspecoes-retorno")
def listar(estado: str | None = None, ctx: Contexto = Depends(perm("QUA_INSPECOES", "consultar")), db: Session = Depends(get_db)):
    st = select(InspecaoRetorno).where(InspecaoRetorno.filial_id.in_(ctx.filiais_ids))
    if estado:
        st = st.where(InspecaoRetorno.estado == estado)
    return [_saida(db, i) for i in db.scalars(st.order_by(InspecaoRetorno.id.desc()).limit(500))]


@router.post("/inspecoes-retorno/{id}/decidir")
def decidir_rota(id: int, dados: DecisaoIn, ctx: Contexto = Depends(perm("QUA_INSPECOES", "alterar")), db: Session = Depends(get_db)):
    i = db.get(InspecaoRetorno, id)
    if i is None or i.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Inspeção não encontrada")
    decidir(db, i, dados.liberar, dados.laudo, ctx.usuario.id)
    db.commit()
    return _saida(db, i)
