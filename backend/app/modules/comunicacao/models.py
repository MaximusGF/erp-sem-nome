"""Chat interno com menções por e-mail (@fulano@empresa.com.br).

Só quem é mencionado entra na conversa e recebe o aviso. Quem sai informa o motivo, que fica no
histórico da conversa como uma mensagem de saída.
"""
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

MENSAGEM, ENTRADA, SAIDA = "MENSAGEM", "ENTRADA", "SAIDA"


class Conversa(Base):
    __tablename__ = "chat_conversas"

    id: Mapped[int] = mapped_column(primary_key=True)
    titulo: Mapped[str] = mapped_column(String(120))
    dossie_id: Mapped[int | None] = mapped_column(ForeignKey("cml_dossies.id"), index=True)  # contexto opcional
    eng_contrato_id: Mapped[int | None] = mapped_column(ForeignKey("eng_contratos.id"), index=True)  # chat por contrato
    criada_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    criada_em: Mapped[datetime] = mapped_column(DateTime)
    ultima_mensagem_em: Mapped[datetime] = mapped_column(DateTime, index=True)


class ParticipanteChat(Base):
    __tablename__ = "chat_participantes"
    __table_args__ = (UniqueConstraint("conversa_id", "usuario_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    conversa_id: Mapped[int] = mapped_column(ForeignKey("chat_conversas.id", ondelete="CASCADE"), index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    entrou_em: Mapped[datetime] = mapped_column(DateTime)
    adicionado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    saiu_em: Mapped[datetime | None] = mapped_column(DateTime)  # preenchido = fora da conversa
    motivo_saida: Mapped[str | None] = mapped_column(String(255))
    lido_ate_id: Mapped[int | None]  # última mensagem lida


class MensagemChat(Base):
    __tablename__ = "chat_mensagens"

    id: Mapped[int] = mapped_column(primary_key=True)
    conversa_id: Mapped[int] = mapped_column(ForeignKey("chat_conversas.id", ondelete="CASCADE"), index=True)
    autor_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    tipo: Mapped[str] = mapped_column(String(10), default=MENSAGEM)  # MENSAGEM | ENTRADA | SAIDA
    texto: Mapped[str] = mapped_column(Text)
    mencoes: Mapped[str | None] = mapped_column(String(500))  # e-mails mencionados, separados por vírgula
    criada_em: Mapped[datetime] = mapped_column(DateTime)
