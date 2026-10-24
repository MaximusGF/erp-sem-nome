from datetime import date, datetime

from sqlalchemy import ForeignKey, LargeBinary, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, Timestamped


class Documento(Timestamped, Base):
    __tablename__ = "doc_documentos"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    proprietario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    titulo: Mapped[str] = mapped_column(String(180))
    tipo: Mapped[str] = mapped_column(String(60))
    area: Mapped[str] = mapped_column(String(80), default="")
    tags: Mapped[str] = mapped_column(String(255), default="")
    classificacao: Mapped[str] = mapped_column(String(12), default="RESTRITO")
    estado: Mapped[str] = mapped_column(String(16), default="RASCUNHO", index=True)
    versao_atual: Mapped[int] = mapped_column(default=0)
    versao_publicada: Mapped[int | None]
    validade: Mapped[date | None]
    reter_ate: Mapped[date]
    base_retencao: Mapped[str] = mapped_column(String(255))
    legal_hold: Mapped[bool] = mapped_column(default=False)
    descarte_solicitado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class Versao(Base):
    __tablename__ = "doc_versoes"
    __table_args__ = (UniqueConstraint("documento_id", "numero"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    documento_id: Mapped[int] = mapped_column(ForeignKey("doc_documentos.id"), index=True)
    numero: Mapped[int]
    nome: Mapped[str] = mapped_column(String(180))
    mime: Mapped[str] = mapped_column(String(100))
    tamanho: Mapped[int]
    sha256: Mapped[str] = mapped_column(String(64))
    conteudo: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    motivo: Mapped[str] = mapped_column(String(255))
    editor_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    criado_em: Mapped[datetime]
    aprovado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_em: Mapped[datetime | None]


class Acesso(Base):
    __tablename__ = "doc_acessos"
    __table_args__ = (UniqueConstraint("documento_id", "usuario_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    documento_id: Mapped[int] = mapped_column(ForeignKey("doc_documentos.id"), index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    papel: Mapped[str] = mapped_column(String(10))


class Evento(Base):
    __tablename__ = "doc_eventos"

    id: Mapped[int] = mapped_column(primary_key=True)
    documento_id: Mapped[int] = mapped_column(ForeignKey("doc_documentos.id"), index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    acao: Mapped[str] = mapped_column(String(35))
    versao: Mapped[int]
    mensagem: Mapped[str] = mapped_column(Text)
    data: Mapped[datetime]
