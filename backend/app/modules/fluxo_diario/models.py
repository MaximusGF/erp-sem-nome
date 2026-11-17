"""Fluxo de caixa diário (claude-2): a mesa do diretor financeiro sobre o financeiro do ERP.

Substitui a planilha diária (uma aba por dia, categorias × empresas). Nada aqui é dinheiro paralelo: todo pagamento
vira baixa de título (ou título + baixa, quando ainda não estava lançado) e toda transferência vira movimento
bancário — o fluxo guarda a decisão do dia, a conversa da equipe e o retrato do fechamento.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

ABERTO, FECHADO = "ABERTO", "FECHADO"
# situação do item no dia
PENDENTE, AUTORIZADO, PAGO, ADIADO, CANCELADO = "PENDENTE", "AUTORIZADO", "PAGO", "ADIADO", "CANCELADO"
TITULO, AVULSO, TRANSFERENCIA = "TITULO", "AVULSO", "TRANSFERENCIA"
CAIXA, EMPRESTIMO = "CAIXA", "EMPRESTIMO"


class FluxoDia(Base):
    __tablename__ = "fg_fluxo_dias"

    id: Mapped[int] = mapped_column(primary_key=True)
    data: Mapped[date] = mapped_column(Date, unique=True, index=True)
    estado: Mapped[str] = mapped_column(String(10), default=ABERTO)
    aberto_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    aberto_em: Mapped[datetime] = mapped_column(DateTime)
    fechado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    fechado_em: Mapped[datetime | None] = mapped_column(DateTime)
    observacao: Mapped[str | None] = mapped_column(Text)
    resumo: Mapped[str | None] = mapped_column(Text)  # JSON gravado no fechamento (histórico do dia)


class FluxoItem(Base):
    __tablename__ = "fg_fluxo_itens"
    __table_args__ = (UniqueConstraint("dia_id", "titulo_id", name="uq_fluxo_dia_titulo"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    dia_id: Mapped[int] = mapped_column(ForeignKey("fg_fluxo_dias.id", ondelete="CASCADE"), index=True)
    tipo: Mapped[str] = mapped_column(String(14))
    situacao: Mapped[str] = mapped_column(String(12), default=PENDENTE)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"))
    natureza_id: Mapped[int | None] = mapped_column(ForeignKey("naturezas_financeiras.id"))
    titulo_id: Mapped[int | None] = mapped_column(ForeignKey("titulos.id"))
    parceiro_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    conta_bancaria_id: Mapped[int | None] = mapped_column(ForeignKey("contas_bancarias.id"))
    conta_destino_id: Mapped[int | None] = mapped_column(ForeignKey("contas_bancarias.id"))
    modalidade: Mapped[str | None] = mapped_column(String(12))  # transferência entre empresas: CAIXA | EMPRESTIMO
    descricao: Mapped[str] = mapped_column(String(200))
    documento: Mapped[str | None] = mapped_column(String(40))
    vencimento: Mapped[date | None] = mapped_column(Date)
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    observacao: Mapped[str | None] = mapped_column(String(500))
    adiado_para: Mapped[date | None] = mapped_column(Date)
    resultado: Mapped[str | None] = mapped_column(Text)  # JSON com os ids gerados (baixa, título, movimentos)
    incluido_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    incluido_em: Mapped[datetime] = mapped_column(DateTime)
    decidido_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    decidido_em: Mapped[datetime | None] = mapped_column(DateTime)


class FluxoMensagem(Base):
    """Conversa do dia entre o diretor financeiro e a equipe (todos com acesso ao fluxo veem; @email avisa)."""
    __tablename__ = "fg_fluxo_mensagens"

    id: Mapped[int] = mapped_column(primary_key=True)
    dia_id: Mapped[int] = mapped_column(ForeignKey("fg_fluxo_dias.id", ondelete="CASCADE"), index=True)
    item_id: Mapped[int | None] = mapped_column(ForeignKey("fg_fluxo_itens.id"))
    autor_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    texto: Mapped[str] = mapped_column(Text)
    criada_em: Mapped[datetime] = mapped_column(DateTime)
