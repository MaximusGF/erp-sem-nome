from datetime import date
from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped


class GrupoPatrimonial(Timestamped, Base):
    __tablename__ = "grupos_patrimoniais"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(10))
    descricao: Mapped[str] = mapped_column(String(80))
    taxa_anual: Mapped[Decimal] = mapped_column(Numeric(5, 2))  # ex.: 10% móveis, 20% veículos (IN RFB 1.700 anexo III)
    conta_ativo_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))
    conta_depreciacao_acumulada_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))
    conta_despesa_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))


class Bem(Timestamped, Base):
    __tablename__ = "bens"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    plaqueta: Mapped[str] = mapped_column(String(20), unique=True)
    descricao: Mapped[str] = mapped_column(String(120))
    grupo_id: Mapped[int] = mapped_column(ForeignKey("grupos_patrimoniais.id"))
    data_aquisicao: Mapped[date]
    data_inicio_depreciacao: Mapped[date]
    valor_aquisicao: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    valor_residual: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    taxa_anual: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))  # sobrepõe a do grupo
    fornecedor_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    numero_nota: Mapped[str | None] = mapped_column(String(20))
    centro_custo_id: Mapped[int | None] = mapped_column(ForeignKey("centros_custo.id"))
    localizacao: Mapped[str | None] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(8), default="ATIVO")  # ATIVO | BAIXADO
    data_baixa: Mapped[date | None]
    valor_venda: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    motivo_baixa: Mapped[str | None] = mapped_column(String(200))

    grupo: Mapped[GrupoPatrimonial] = relationship(lazy="joined")

    @property
    def taxa(self) -> Decimal:
        return self.taxa_anual if self.taxa_anual is not None else self.grupo.taxa_anual


class Depreciacao(Base):
    __tablename__ = "depreciacoes"
    __table_args__ = (UniqueConstraint("bem_id", "ano", "mes"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    bem_id: Mapped[int] = mapped_column(ForeignKey("bens.id"), index=True)
    calculo_id: Mapped[int] = mapped_column(ForeignKey("calculos_depreciacao.id", ondelete="CASCADE"), index=True)
    ano: Mapped[int]
    mes: Mapped[int]
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))


class CalculoDepreciacao(Base):
    __tablename__ = "calculos_depreciacao"
    __table_args__ = (UniqueConstraint("filial_id", "ano", "mes"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"))
    ano: Mapped[int]
    mes: Mapped[int]
    valor_total: Mapped[Decimal] = mapped_column(Numeric(15, 2))
