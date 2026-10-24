"""Portal do solicitante: a jornada de quem precisa comprar, sem precisar entender os módulos técnicos.

Atlas ERP-0025 a ERP-0036. Uma solicitação é a porta de entrada; conforme o tipo, ela termina em
requisição de compra (que segue para cotação e pedido), em título a pagar (despesa, pagamento, reembolso)
ou em atendimento pelo próprio estoque — sempre com a linha do tempo visível ao solicitante.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped

# tipos de solicitação
COMPRA, DESPESA, PAGAMENTO, REEMBOLSO = "COMPRA", "DESPESA", "PAGAMENTO", "REEMBOLSO"
TIPOS = (COMPRA, DESPESA, PAGAMENTO, REEMBOLSO)
# estados
RASCUNHO, EM_APROVACAO, APROVADA, REPROVADA, DEVOLVIDA = (
    "RASCUNHO", "EM_APROVACAO", "APROVADA", "REPROVADA", "DEVOLVIDA")
EM_COMPRAS, EM_FINANCEIRO, ATENDIDA, RECEBIDA, ENCERRADA, CANCELADA = (
    "EM_COMPRAS", "EM_FINANCEIRO", "ATENDIDA", "RECEBIDA", "ENCERRADA", "CANCELADA")
PRIORIDADES = ("NORMAL", "URGENTE", "EMERGENCIA")


class Solicitacao(Timestamped, Base):
    __tablename__ = "por_solicitacoes"
    __table_args__ = (UniqueConstraint("coligada_id", "numero"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    tipo: Mapped[str] = mapped_column(String(10), index=True)
    estado: Mapped[str] = mapped_column(String(14), default=RASCUNHO, index=True)
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    departamento_id: Mapped[int | None] = mapped_column(ForeignKey("departamentos.id"))
    centro_custo_id: Mapped[int | None] = mapped_column(ForeignKey("centros_custo.id"))
    natureza_id: Mapped[int | None] = mapped_column(ForeignKey("naturezas_financeiras.id"))
    titulo: Mapped[str] = mapped_column(String(150))
    justificativa: Mapped[str] = mapped_column(Text)
    prioridade: Mapped[str] = mapped_column(String(11), default="NORMAL")
    motivo_urgencia: Mapped[str | None] = mapped_column(String(255))
    risco_nao_atendimento: Mapped[str | None] = mapped_column(String(255))
    data_necessidade: Mapped[date | None]
    endereco_entrega: Mapped[str | None] = mapped_column(String(200))
    local_entrega_id: Mapped[int | None] = mapped_column(ForeignKey("locais_estoque.id"))
    fornecedor_sugerido_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    # despesa / pagamento / reembolso
    favorecido_nome: Mapped[str | None] = mapped_column(String(120))
    favorecido_documento: Mapped[str | None] = mapped_column(String(14))
    documento_numero: Mapped[str | None] = mapped_column(String(30))
    vencimento: Mapped[date | None]
    data_ocorrencia: Mapped[date | None]
    comprovante: Mapped[str | None] = mapped_column(String(255))  # referência/URI da evidência
    valor_estimado: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_aprovado: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    moeda: Mapped[str] = mapped_column(String(3), default="BRL")
    # resultados
    requisicao_id: Mapped[int | None] = mapped_column(ForeignKey("requisicoes.id"))
    titulo_financeiro_id: Mapped[int | None] = mapped_column(ForeignKey("titulos.id"))
    atendida_por_estoque: Mapped[bool] = mapped_column(default=False)
    observacao: Mapped[str | None] = mapped_column(Text)
    motivo_recusa: Mapped[str | None] = mapped_column(String(255))
    enviada_em: Mapped[datetime | None] = mapped_column(DateTime)
    encerrada_em: Mapped[datetime | None] = mapped_column(DateTime)

    itens: Mapped[list["SolicitacaoItem"]] = relationship(
        cascade="all, delete-orphan", order_by="SolicitacaoItem.item", lazy="selectin")
    rateios: Mapped[list["SolicitacaoRateio"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin")
    eventos: Mapped[list["SolicitacaoEvento"]] = relationship(
        cascade="all, delete-orphan", order_by="SolicitacaoEvento.id", lazy="selectin")


class SolicitacaoItem(Base):
    __tablename__ = "por_solicitacao_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    solicitacao_id: Mapped[int] = mapped_column(ForeignKey("por_solicitacoes.id", ondelete="CASCADE"),
                                                index=True)
    item: Mapped[int]
    produto_id: Mapped[int | None] = mapped_column(ForeignKey("produtos.id"))
    descricao: Mapped[str] = mapped_column(String(200))  # obrigatória quando não há produto cadastrado
    unidade: Mapped[str] = mapped_column(String(6), default="UN")
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    valor_estimado: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    centro_custo_id: Mapped[int | None] = mapped_column(ForeignKey("centros_custo.id"))
    data_necessidade: Mapped[date | None]
    marca_preferida: Mapped[str | None] = mapped_column(String(60))
    aceita_substituto: Mapped[bool] = mapped_column(default=True)
    observacao: Mapped[str | None] = mapped_column(String(255))
    # resultado da consulta de estoque feita no envio (informativo para o comprador)
    saldo_disponivel: Mapped[Decimal | None] = mapped_column(Numeric(15, 4))
    quantidade_recebida: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    quantidade_aceita: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    quantidade_avariada: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)


class SolicitacaoRateio(Base):
    __tablename__ = "por_solicitacao_rateios"

    id: Mapped[int] = mapped_column(primary_key=True)
    solicitacao_id: Mapped[int] = mapped_column(ForeignKey("por_solicitacoes.id", ondelete="CASCADE"),
                                                index=True)
    centro_custo_id: Mapped[int] = mapped_column(ForeignKey("centros_custo.id"))
    percentual: Mapped[Decimal] = mapped_column(Numeric(7, 4))
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)


class SolicitacaoEvento(Base):
    """Linha do tempo que o solicitante vê (ERP-0033/0034): estado, responsável e o que mudou."""
    __tablename__ = "por_solicitacao_eventos"

    id: Mapped[int] = mapped_column(primary_key=True)
    solicitacao_id: Mapped[int] = mapped_column(ForeignKey("por_solicitacoes.id", ondelete="CASCADE"),
                                                index=True)
    data: Mapped[datetime] = mapped_column(DateTime)
    estado: Mapped[str] = mapped_column(String(24))
    etapa: Mapped[str] = mapped_column(String(60))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    mensagem: Mapped[str | None] = mapped_column(String(255))
    visivel_solicitante: Mapped[bool] = mapped_column(default=True)


class ConfirmacaoRecebimento(Timestamped, Base):
    """Confirmação do solicitante de que o material/serviço chegou (ERP-0035)."""
    __tablename__ = "por_recebimentos"

    solicitacao_id: Mapped[int] = mapped_column(ForeignKey("por_solicitacoes.id"), index=True)
    item_id: Mapped[int | None] = mapped_column(ForeignKey("por_solicitacao_itens.id"))
    data_recebimento: Mapped[date]
    quantidade_entregue: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    quantidade_aceita: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    quantidade_avariada: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    resultado: Mapped[str] = mapped_column(String(12), default="ACEITO")  # ACEITO|DIVERGENTE|RECUSADO
    observacao_divergencia: Mapped[str | None] = mapped_column(String(255))
    evidencia: Mapped[str | None] = mapped_column(String(255))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class ItemCarrinho(Base):
    """Carrinho do portal (ERP-0028): fica guardado por usuário até virar solicitação."""
    __tablename__ = "por_carrinho_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    produto_id: Mapped[int | None] = mapped_column(ForeignKey("produtos.id"))
    descricao: Mapped[str | None] = mapped_column(String(200))
    unidade: Mapped[str | None] = mapped_column(String(6))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    valor_estimado: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    observacao: Mapped[str | None] = mapped_column(String(255))
    criado_em: Mapped[datetime] = mapped_column(DateTime)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime)
