from datetime import date
from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped

GRUPOS = ("ATIVO", "PASSIVO", "PATRIMONIO_LIQUIDO", "RECEITA", "CUSTO", "DESPESA")
GRUPOS_RESULTADO = ("RECEITA", "CUSTO", "DESPESA")
GRUPOS_DRE = ("RECEITA_BRUTA", "DEDUCOES", "CUSTOS", "DESPESAS_OPERACIONAIS", "RESULTADO_FINANCEIRO", "IR_CSLL")


class PlanoConta(Timestamped, Base):
    __tablename__ = "plano_contas"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(30), index=True)  # ex.: 1.1.01.001
    descricao: Mapped[str] = mapped_column(String(120))
    tipo: Mapped[str] = mapped_column(String(10))  # SINTETICA | ANALITICA
    natureza: Mapped[str] = mapped_column(String(8))  # DEVEDORA | CREDORA
    grupo: Mapped[str] = mapped_column(String(20))
    grupo_dre: Mapped[str | None] = mapped_column(String(25))
    codigo_referencial: Mapped[str | None] = mapped_column(String(30))  # plano referencial SPED ECD
    exige_centro_custo: Mapped[bool] = mapped_column(default=False)
    ativo: Mapped[bool] = mapped_column(default=True)

    @property
    def nivel(self) -> int:
        return self.codigo.count(".") + 1

    @property
    def codigo_pai(self) -> str | None:
        return self.codigo.rsplit(".", 1)[0] if "." in self.codigo else None


class CentroCusto(Timestamped, Base):
    __tablename__ = "centros_custo"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    descricao: Mapped[str] = mapped_column(String(80))
    ativo: Mapped[bool] = mapped_column(default=True)


class HistoricoPadrao(Timestamped, Base):
    __tablename__ = "historicos_padrao"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(10))
    texto: Mapped[str] = mapped_column(String(200))


class PeriodoContabil(Base):
    __tablename__ = "periodos_contabeis"
    __table_args__ = (UniqueConstraint("coligada_id", "ano", "mes"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"))
    ano: Mapped[int]
    mes: Mapped[int]
    fechado: Mapped[bool] = mapped_column(default=False)


class Lancamento(Timestamped, Base):
    __tablename__ = "lancamentos_contabeis"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int | None] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int]
    data: Mapped[date] = mapped_column(index=True)
    historico: Mapped[str] = mapped_column(String(250))
    origem: Mapped[str] = mapped_column(String(20), default="MANUAL")  # MANUAL | MOVIMENTO | BAIXA | FOLHA | ...
    origem_id: Mapped[int | None] = mapped_column(index=True)
    estornado: Mapped[bool] = mapped_column(default=False)
    estorno_de_id: Mapped[int | None] = mapped_column(ForeignKey("lancamentos_contabeis.id"))

    partidas: Mapped[list["Partida"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="Partida.id")

    @property
    def valor(self) -> Decimal:
        return sum((p.valor for p in self.partidas if p.tipo == "D"), Decimal(0))


class Partida(Base):
    __tablename__ = "partidas_contabeis"

    id: Mapped[int] = mapped_column(primary_key=True)
    lancamento_id: Mapped[int] = mapped_column(ForeignKey("lancamentos_contabeis.id", ondelete="CASCADE"), index=True)
    conta_id: Mapped[int] = mapped_column(ForeignKey("plano_contas.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(1))  # D | C
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    centro_custo_id: Mapped[int | None] = mapped_column(ForeignKey("centros_custo.id"))
    historico: Mapped[str | None] = mapped_column(String(250))

    conta: Mapped[PlanoConta] = relationship(lazy="joined")

    @property
    def conta_codigo(self) -> str:
        return self.conta.codigo

    @property
    def conta_descricao(self) -> str:
        return self.conta.descricao


class ParametroContabil(Base):
    """Contas usadas pela integração (ex.: CLIENTES, FORNECEDORES, JUROS_RECEBIDOS, RESULTADO_EXERCICIO)."""
    __tablename__ = "parametros_contabeis"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), primary_key=True)
    chave: Mapped[str] = mapped_column(String(40), primary_key=True)
    conta_id: Mapped[int] = mapped_column(ForeignKey("plano_contas.id"))


# TOTAL = valor da nota; PRODUTOS = produtos - desconto; CUSTO = CMV nas saídas / valor estocado nas entradas;
# *_CREDITO = impostos recuperáveis das entradas
CAMPOS_EVENTO = ("TOTAL", "PRODUTOS", "CUSTO", "ICMS", "ICMS_ST", "IPI", "PIS", "COFINS", "DIFAL", "FRETE",
                 "DESCONTO", "ICMS_CREDITO", "PIS_CREDITO", "COFINS_CREDITO")


class EventoContabil(Base):
    """Regra de contabilização de um tipo de movimento: D conta x C conta pelo valor do campo."""
    __tablename__ = "eventos_contabeis"

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    tipo_movimento_id: Mapped[int] = mapped_column(ForeignKey("tipos_movimento.id", ondelete="CASCADE"), index=True)
    sequencia: Mapped[int] = mapped_column(default=1)
    campo: Mapped[str] = mapped_column(String(15))
    conta_debito_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))
    debito_parametro: Mapped[str | None] = mapped_column(String(40))  # ex.: CLIENTES
    conta_credito_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))
    credito_parametro: Mapped[str | None] = mapped_column(String(40))
    historico: Mapped[str] = mapped_column(String(200), default="{tipo} {numero} - {parceiro}")


class OrcamentoContabil(Base):
    __tablename__ = "orcamentos_contabeis"
    __table_args__ = (UniqueConstraint("coligada_id", "conta_id", "centro_custo_id", "ano", "mes"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"))
    conta_id: Mapped[int] = mapped_column(ForeignKey("plano_contas.id"))
    centro_custo_id: Mapped[int | None] = mapped_column(ForeignKey("centros_custo.id"))
    ano: Mapped[int]
    mes: Mapped[int]
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
