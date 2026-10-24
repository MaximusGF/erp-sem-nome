"""Fila de resolução cadastral das integrações e spans do trace distribuído."""
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class PendenciaCadastral(Base):
    """Referência que o sistema de origem mandou e o ERP não reconhece (parceiro, natureza, centro de custo,
    filial). As operações que esperam por ela ficam PENDENTES; resolver cria o mapeamento e reprocessa todas."""
    __tablename__ = "int_pendencias_cadastrais"
    __table_args__ = (UniqueConstraint("sistema_id", "entidade", "id_externo", name="uq_pendencia_cadastral"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    sistema_id: Mapped[int] = mapped_column(ForeignKey("int_sistemas.id"), index=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    entidade: Mapped[str] = mapped_column(String(30))  # PARCEIRO | NATUREZA | CENTRO_CUSTO | FILIAL
    id_externo: Mapped[str] = mapped_column(String(80))
    mensagem: Mapped[str] = mapped_column(String(300))
    sugestao: Mapped[str] = mapped_column(Text, default="{}")  # o que se sabe da origem (documento, papel)
    estado: Mapped[str] = mapped_column(String(10), default="ABERTA", index=True)  # ABERTA | RESOLVIDA | DESCARTADA
    registro_id: Mapped[int | None]
    resolvido_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    resolvido_em: Mapped[datetime | None] = mapped_column(DateTime)
    criado_em: Mapped[datetime] = mapped_column(DateTime)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime)


class OperacaoPendencia(Base):
    __tablename__ = "int_operacao_pendencias"
    __table_args__ = (UniqueConstraint("operacao_id", "pendencia_id", name="uq_operacao_pendencia"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    operacao_id: Mapped[int] = mapped_column(ForeignKey("int_operacoes.id", ondelete="CASCADE"), index=True)
    pendencia_id: Mapped[int] = mapped_column(ForeignKey("int_pendencias_cadastrais.id", ondelete="CASCADE"), index=True)


class SpanTrace(Base):
    """Trecho de um trace W3C (traceparent): requisição recebida, operação, evento publicado, webhook entregue."""
    __tablename__ = "int_spans"

    id: Mapped[int] = mapped_column(primary_key=True)
    trace_id: Mapped[str] = mapped_column(String(32), index=True)
    span_id: Mapped[str] = mapped_column(String(16), index=True)
    parent_span_id: Mapped[str | None] = mapped_column(String(16))
    nome: Mapped[str] = mapped_column(String(200))
    tipo: Mapped[str] = mapped_column(String(14))  # HTTP_ENTRADA | OPERACAO | EVENTO | WEBHOOK | HTTP_SAIDA
    inicio: Mapped[datetime] = mapped_column(DateTime, index=True)
    fim: Mapped[datetime | None] = mapped_column(DateTime)
    duracao_ms: Mapped[int | None]
    status: Mapped[str] = mapped_column(String(5), default="OK")  # OK | ERRO
    atributos: Mapped[str] = mapped_column(Text, default="{}")
    referencia: Mapped[str | None] = mapped_column(String(60), index=True)  # OPERACAO:12, EVENTO:3...
