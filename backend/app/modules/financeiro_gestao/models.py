"""Gestão financeira complementar (Atlas ERP-0096, 0105, 0112, 0113, 0114, 0115).

Módulo próprio para não mexer nas tabelas e serviços do Financeiro já estáveis. Cada registro daqui
gera ou se liga a títulos do módulo Financeiro — quem movimenta dinheiro continua sendo o Financeiro.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped

PROGRAMADA, PAGA, CANCELADA_PROG = "PROGRAMADA", "PAGA", "CANCELADA"
ATIVO, LIQUIDADO, CANCELADO_EMP = "ATIVO", "LIQUIDADO", "CANCELADO"
ABERTA, ENVIADA, APROVADA, REPROVADA = "ABERTA", "ENVIADA", "APROVADA", "REPROVADA"


class ProgramacaoPagamento(Timestamped, Base):
    """Agendamento de pagamento de um título a pagar, executado pelo Financeiro na data programada."""
    __tablename__ = "fg_programacoes"

    titulo_id: Mapped[int] = mapped_column(ForeignKey("titulos.id"), index=True)
    conta_bancaria_id: Mapped[int] = mapped_column(ForeignKey("contas_bancarias.id"))
    data_programada: Mapped[date] = mapped_column(Date, index=True)
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    estado: Mapped[str] = mapped_column(String(12), default=PROGRAMADA, index=True)
    baixa_id: Mapped[int | None] = mapped_column(ForeignKey("baixas.id"))
    observacao: Mapped[str | None] = mapped_column(String(255))


class OcorrenciaCobranca(Timestamped, Base):
    """Registro de cobrança de um título a receber: contato, aviso, negociação, protesto."""
    __tablename__ = "fg_cobranca"

    titulo_id: Mapped[int] = mapped_column(ForeignKey("titulos.id"), index=True)
    data: Mapped[date] = mapped_column(Date)
    tipo: Mapped[str] = mapped_column(String(12))  # CONTATO | AVISO | NEGOCIACAO | PROTESTO | OUTRA
    descricao: Mapped[str] = mapped_column(String(255))
    proxima_acao: Mapped[date | None] = mapped_column(Date)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class PagamentoRecorrente(Timestamped, Base):
    """Modelo de despesa que se repete todo mês (aluguel, contrato, mensalidade)."""
    __tablename__ = "fg_recorrentes"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    natureza_id: Mapped[int | None] = mapped_column(ForeignKey("naturezas_financeiras.id"))
    descricao: Mapped[str] = mapped_column(String(120))
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    dia_vencimento: Mapped[int]
    inicio: Mapped[date] = mapped_column(Date)
    fim: Mapped[date | None] = mapped_column(Date)
    ativa: Mapped[bool] = mapped_column(default=True)
    ultima_competencia: Mapped[str | None] = mapped_column(String(7))  # AAAA-MM já gerada


class Emprestimo(Timestamped, Base):
    """Empréstimo ou financiamento com tabela Price; cada parcela vira um título a pagar."""
    __tablename__ = "fg_emprestimos"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    credor_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    natureza_id: Mapped[int | None] = mapped_column(ForeignKey("naturezas_financeiras.id"))
    descricao: Mapped[str] = mapped_column(String(120))
    valor_principal: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    taxa_mensal: Mapped[Decimal] = mapped_column(Numeric(9, 6))  # fração ao mês: 0,015 = 1,5%
    parcelas: Mapped[int]
    inicio: Mapped[date] = mapped_column(Date)
    estado: Mapped[str] = mapped_column(String(10), default=ATIVO, index=True)
    criado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    criado_em_ts: Mapped[datetime | None] = mapped_column(DateTime)


class PrestacaoContas(Timestamped, Base):
    """Prestação de contas de um adiantamento: despesas com comprovante, aprovação e saldo a devolver."""
    __tablename__ = "fg_prestacoes"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    titulo_id: Mapped[int] = mapped_column(ForeignKey("titulos.id"), index=True)  # o adiantamento
    responsavel_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    estado: Mapped[str] = mapped_column(String(10), default=ABERTA, index=True)
    valor_adiantado: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    valor_gasto: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    saldo_devolver: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    motivo_reprovacao: Mapped[str | None] = mapped_column(String(255))
    observacao: Mapped[str | None] = mapped_column(Text)

    itens: Mapped[list["ItemPrestacao"]] = relationship(
        cascade="all, delete-orphan", order_by="ItemPrestacao.id", lazy="selectin")


class ItemPrestacao(Base):
    __tablename__ = "fg_prestacao_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    prestacao_id: Mapped[int] = mapped_column(ForeignKey("fg_prestacoes.id", ondelete="CASCADE"), index=True)
    data: Mapped[date] = mapped_column(Date)
    descricao: Mapped[str] = mapped_column(String(200))
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    comprovante: Mapped[str | None] = mapped_column(String(255))
