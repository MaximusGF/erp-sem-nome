from datetime import date
from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped
from app.modules.cadastros.models import Produto


class LocalEstoque(Timestamped, Base):
    __tablename__ = "locais_estoque"
    __table_args__ = (UniqueConstraint("filial_id", "codigo"),)

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"))
    codigo: Mapped[str] = mapped_column(String(10))
    descricao: Mapped[str] = mapped_column(String(80))
    ativo: Mapped[bool] = mapped_column(default=True)


class SaldoEstoque(Base):
    __tablename__ = "saldos_estoque"
    __table_args__ = (UniqueConstraint("produto_id", "local_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), index=True)
    local_id: Mapped[int] = mapped_column(ForeignKey("locais_estoque.id"), index=True)
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    custo_medio: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)

    produto: Mapped[Produto] = relationship(lazy="joined")
    local: Mapped[LocalEstoque] = relationship(lazy="joined")

    @property
    def valor(self) -> Decimal:
        return (self.quantidade * self.custo_medio).quantize(Decimal("0.01"))


class Kardex(Base):
    """Ficha de estoque: cada entrada/saída com saldo e custo médio resultantes."""
    __tablename__ = "kardex"

    id: Mapped[int] = mapped_column(primary_key=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), index=True)
    local_id: Mapped[int] = mapped_column(ForeignKey("locais_estoque.id"), index=True)
    data: Mapped[date] = mapped_column(index=True)
    tipo: Mapped[str] = mapped_column(String(1))  # E | S
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    custo_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    saldo_quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    custo_medio: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    movimento_id: Mapped[int | None] = mapped_column(index=True)
    movimento_item_id: Mapped[int | None]
    estorno: Mapped[bool] = mapped_column(default=False)
    historico: Mapped[str] = mapped_column(String(200))
