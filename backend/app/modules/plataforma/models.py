"""Plataforma: histórico da central de parâmetros, motor de regras genérico e tabelas de referência."""
from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped


class AlteracaoParametro(Base):
    """Cada mudança feita pela central de parâmetros: seção, chave, valor anterior e novo, quem e quando."""
    __tablename__ = "plt_parametros_alteracoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    secao: Mapped[str] = mapped_column(String(20))
    chave: Mapped[str] = mapped_column(String(60))
    valor_anterior: Mapped[str | None] = mapped_column(Text)
    valor_novo: Mapped[str | None] = mapped_column(Text)
    motivo: Mapped[str | None] = mapped_column(String(300))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    data_hora: Mapped[datetime] = mapped_column(DateTime, index=True)


class RegraGenerica(Timestamped, Base):
    """Regra de negócio configurável: se as condições valem no evento, bloqueia, avisa ou exige aprovação."""
    __tablename__ = "plt_regras"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo", name="uq_regra_generica"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(30))
    descricao: Mapped[str] = mapped_column(String(160))
    evento: Mapped[str] = mapped_column(String(30), index=True)  # TITULO_INCLUIR | BAIXA_INCLUIR | LANCAMENTO_MANUAL
    condicoes: Mapped[str] = mapped_column(Text)  # JSON [{campo, operador, valor}]
    combinacao: Mapped[str] = mapped_column(String(7), default="TODAS")  # TODAS | QUALQUER
    acao: Mapped[str] = mapped_column(String(16))  # BLOQUEAR | AVISAR | EXIGIR_APROVACAO
    mensagem: Mapped[str] = mapped_column(String(300))
    prioridade: Mapped[int] = mapped_column(default=0)
    vigencia_inicio: Mapped[date | None] = mapped_column(Date)
    vigencia_fim: Mapped[date | None] = mapped_column(Date)
    ativo: Mapped[bool] = mapped_column(default=True)


class ExecucaoRegra(Base):
    """Toda vez que uma regra disparou: evento, resultado e o contexto avaliado (trilha para auditoria)."""
    __tablename__ = "plt_regras_execucoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    regra_id: Mapped[int] = mapped_column(ForeignKey("plt_regras.id", ondelete="CASCADE"), index=True)
    evento: Mapped[str] = mapped_column(String(30))
    acao: Mapped[str] = mapped_column(String(16))
    contexto: Mapped[str] = mapped_column(Text)
    usuario_id: Mapped[int | None]
    data_hora: Mapped[datetime] = mapped_column(DateTime, index=True)


class TabelaReferencia(Timestamped, Base):
    """Tabela de domínio (códigos oficiais ou da empresa) com colunas livres e vigência por item."""
    __tablename__ = "plt_tabelas"

    codigo: Mapped[str] = mapped_column(String(30), unique=True)
    descricao: Mapped[str] = mapped_column(String(160))
    colunas: Mapped[str] = mapped_column(Text, default="[]")  # JSON: nomes das colunas extras
    sistema: Mapped[bool] = mapped_column(default=False)  # oficial: não se exclui
    fonte: Mapped[str | None] = mapped_column(String(160))

    itens: Mapped[list["ItemTabela"]] = relationship(cascade="all, delete-orphan", order_by="ItemTabela.chave", lazy="selectin")


class ItemTabela(Base):
    __tablename__ = "plt_tabela_itens"
    __table_args__ = (UniqueConstraint("tabela_id", "chave", "vigencia_inicio", name="uq_item_tabela"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    tabela_id: Mapped[int] = mapped_column(ForeignKey("plt_tabelas.id", ondelete="CASCADE"), index=True)
    chave: Mapped[str] = mapped_column(String(40))
    descricao: Mapped[str] = mapped_column(String(300))
    valores: Mapped[str] = mapped_column(Text, default="{}")
    vigencia_inicio: Mapped[date] = mapped_column(Date, default=date(2000, 1, 1))
    vigencia_fim: Mapped[date | None] = mapped_column(Date)
    ativo: Mapped[bool] = mapped_column(default=True)
