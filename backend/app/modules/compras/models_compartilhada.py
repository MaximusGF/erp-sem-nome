"""Compra compartilhada entre filiais da mesma coligada (caderno de compras, lane C).

Uma filial compradora consolida as requisições de várias filiais numa única requisição (e daí numa RFQ/OC). A
distribuição guarda quanto de cada produto vai para cada filial, com o local e a data de entrega; o recebimento é
feito pela filial de destino e a nota liberada rateia o título por filial.
"""
from datetime import date
from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped


class CompraCompartilhada(Timestamped, Base):
    __tablename__ = "cmp_compartilhadas"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_compradora_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    titulo: Mapped[str] = mapped_column(String(150))
    requisicao_id: Mapped[int] = mapped_column(ForeignKey("requisicoes.id"), unique=True)  # a consolidada
    status: Mapped[str] = mapped_column(String(10), default="ATIVA", index=True)  # ATIVA | CANCELADA
    motivo_cancelamento: Mapped[str | None] = mapped_column(String(255))
    criado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))

    itens: Mapped[list["CompraCompartilhadaItem"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="CompraCompartilhadaItem.id")


class CompraCompartilhadaItem(Base):
    """Distribuição: produto × filial de destino, com o local e a data de entrega pedida."""
    __tablename__ = "cmp_compartilhada_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    compartilhada_id: Mapped[int] = mapped_column(ForeignKey("cmp_compartilhadas.id", ondelete="CASCADE"),
                                                  index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    requisicao_origem_id: Mapped[int] = mapped_column(ForeignKey("requisicoes.id"))
    produto_id: Mapped[int | None] = mapped_column(ForeignKey("produtos.id"))
    descricao: Mapped[str] = mapped_column(String(200))
    unidade: Mapped[str] = mapped_column(String(6), default="UN")
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    local_id: Mapped[int | None] = mapped_column(ForeignKey("locais_estoque.id"))
    data_entrega: Mapped[date | None]


class RateioCompartilhado(Base):
    """Parte de cada filial no título da nota do fornecedor (pela quantidade aceita na filial × preço)."""
    __tablename__ = "cmp_compartilhada_rateios"

    id: Mapped[int] = mapped_column(primary_key=True)
    compartilhada_id: Mapped[int] = mapped_column(ForeignKey("cmp_compartilhadas.id"), index=True)
    nota_id: Mapped[int] = mapped_column(ForeignKey("cmp_notas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"))
    percentual: Mapped[Decimal] = mapped_column(Numeric(9, 4))
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    titulos: Mapped[str | None] = mapped_column(String(200))  # ids dos títulos a pagar gerados na filial
