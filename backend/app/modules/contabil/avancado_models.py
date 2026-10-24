"""Contabilidade avançada: dimensões livres, eventos de baixa e encargos, reconhecimento de receita (CPC 47) e
espelhos intercompany da consolidação."""
from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped


# ---- dimensões livres -----------------------------------------------------------------------------

class DimensaoContabil(Timestamped, Base):
    """Eixo de análise além do centro de custo: projeto, unidade de negócio, canal, contrato..."""
    __tablename__ = "ctb_dimensoes"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo", name="uq_dimensao"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    descricao: Mapped[str] = mapped_column(String(80))
    obrigatoria_em: Mapped[str] = mapped_column(String(300), default="")  # prefixos de conta, separados por vírgula
    ativa: Mapped[bool] = mapped_column(default=True)

    valores: Mapped[list["ValorDimensao"]] = relationship(cascade="all, delete-orphan", order_by="ValorDimensao.codigo",
                                                          lazy="selectin")

    def obrigatoria_para(self, codigo_conta: str) -> bool:
        return any(codigo_conta.startswith(p.strip()) for p in self.obrigatoria_em.split(",") if p.strip())


class ValorDimensao(Base):
    __tablename__ = "ctb_dimensao_valores"
    __table_args__ = (UniqueConstraint("dimensao_id", "codigo", name="uq_dimensao_valor"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    dimensao_id: Mapped[int] = mapped_column(ForeignKey("ctb_dimensoes.id", ondelete="CASCADE"), index=True)
    codigo: Mapped[str] = mapped_column(String(30))
    descricao: Mapped[str] = mapped_column(String(120))
    ativo: Mapped[bool] = mapped_column(default=True)


class PartidaDimensao(Base):
    __tablename__ = "ctb_partida_dimensoes"
    __table_args__ = (UniqueConstraint("partida_id", "dimensao_id", name="uq_partida_dimensao"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    partida_id: Mapped[int] = mapped_column(ForeignKey("partidas_contabeis.id", ondelete="CASCADE"), index=True)
    dimensao_id: Mapped[int] = mapped_column(ForeignKey("ctb_dimensoes.id"), index=True)
    valor_id: Mapped[int] = mapped_column(ForeignKey("ctb_dimensao_valores.id"), index=True)


# ---- eventos de baixa e encargos ------------------------------------------------------------------

CAMPOS_BAIXA = ("PRINCIPAL", "JUROS", "MULTA", "DESCONTO")


class EventoBaixa(Timestamped, Base):
    """Conta de cada componente da baixa (principal, juros, multa, desconto) por tipo de título, natureza e forma.

    O mais específico vence (natureza + forma > natureza > forma > geral); sem evento, vale o parâmetro contábil."""
    __tablename__ = "ctb_eventos_baixa"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    tipo_titulo: Mapped[str] = mapped_column(String(7))  # RECEBER | PAGAR
    natureza_id: Mapped[int | None] = mapped_column(ForeignKey("naturezas_financeiras.id"))
    forma_pagamento: Mapped[str | None] = mapped_column(String(18))
    campo: Mapped[str] = mapped_column(String(10))  # PRINCIPAL | JUROS | MULTA | DESCONTO
    conta_id: Mapped[int] = mapped_column(ForeignKey("plano_contas.id"))
    centro_custo_id: Mapped[int | None] = mapped_column(ForeignKey("centros_custo.id"))
    historico: Mapped[str | None] = mapped_column(String(200))  # {verbo} {titulo} {parceiro} {campo}
    ativo: Mapped[bool] = mapped_column(default=True)


# ---- reconhecimento de receita (CPC 47 / IFRS 15) -------------------------------------------------

class ContratoReceita(Timestamped, Base):
    __tablename__ = "ctb_contratos_receita"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"))
    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    numero: Mapped[str] = mapped_column(String(30))
    descricao: Mapped[str] = mapped_column(String(160))
    valor_total: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    data_contrato: Mapped[date] = mapped_column(Date)
    conta_receita_id: Mapped[int] = mapped_column(ForeignKey("plano_contas.id"))  # resultado
    conta_diferida_id: Mapped[int] = mapped_column(ForeignKey("plano_contas.id"))  # passivo de contrato
    conta_ativo_contrato_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))  # receita antes da fatura
    centro_custo_id: Mapped[int | None] = mapped_column(ForeignKey("centros_custo.id"))
    estado: Mapped[str] = mapped_column(String(10), default="ATIVO")  # ATIVO | CONCLUIDO | CANCELADO
    faturado: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    reconhecido: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)

    obrigacoes: Mapped[list["ObrigacaoDesempenho"]] = relationship(
        cascade="all, delete-orphan", order_by="ObrigacaoDesempenho.id", lazy="selectin")


class ObrigacaoDesempenho(Base):
    __tablename__ = "ctb_obrigacoes_desempenho"

    id: Mapped[int] = mapped_column(primary_key=True)
    contrato_id: Mapped[int] = mapped_column(ForeignKey("ctb_contratos_receita.id", ondelete="CASCADE"), index=True)
    descricao: Mapped[str] = mapped_column(String(160))
    preco_individual: Mapped[Decimal] = mapped_column(Numeric(15, 2))  # preço de venda isolado (base da alocação)
    preco_alocado: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    metodo: Mapped[str] = mapped_column(String(10))  # LINEAR (ao longo do tempo) | PERCENTUAL | PONTO
    inicio: Mapped[date | None] = mapped_column(Date)
    fim: Mapped[date | None] = mapped_column(Date)
    percentual_concluido: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)
    concluida_em: Mapped[date | None] = mapped_column(Date)
    reconhecido: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)


class ReconhecimentoReceita(Base):
    __tablename__ = "ctb_reconhecimentos_receita"

    id: Mapped[int] = mapped_column(primary_key=True)
    contrato_id: Mapped[int] = mapped_column(ForeignKey("ctb_contratos_receita.id", ondelete="CASCADE"), index=True)
    obrigacao_id: Mapped[int | None] = mapped_column(ForeignKey("ctb_obrigacoes_desempenho.id"))
    tipo: Mapped[str] = mapped_column(String(12))  # FATURAMENTO | RECONHECIMENTO | ESTORNO
    data: Mapped[date] = mapped_column(Date)
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    titulo_id: Mapped[int | None] = mapped_column(ForeignKey("titulos.id"))
    lancamento_id: Mapped[int | None] = mapped_column(ForeignKey("lancamentos_contabeis.id"))
    historico: Mapped[str] = mapped_column(String(200))


# ---- espelhos intercompany da consolidação --------------------------------------------------------

class EspelhoConsolidacao(Timestamped, Base):
    """Par intercompany casado: o saldo a receber de uma coligada e o a pagar da outra, eliminados juntos."""
    __tablename__ = "ctb_espelhos_consolidacao"

    grupo: Mapped[str] = mapped_column(String(30), index=True)
    data_base: Mapped[date] = mapped_column(Date, index=True)
    coligada_credora_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"))
    coligada_devedora_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"))
    conta_receber: Mapped[str] = mapped_column(String(30))  # código da conta na credora
    conta_pagar: Mapped[str] = mapped_column(String(30))  # código da conta na devedora
    saldo_receber: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    saldo_pagar: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    eliminado: Mapped[Decimal] = mapped_column(Numeric(15, 2))  # menor dos dois: o resto fica como divergência
    diferenca: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    situacao: Mapped[str] = mapped_column(String(10))  # CONCILIADO | DIVERGENTE
    detalhes: Mapped[str] = mapped_column(Text, default="[]")  # títulos de cada lado
    justificativa: Mapped[str | None] = mapped_column(String(300))
