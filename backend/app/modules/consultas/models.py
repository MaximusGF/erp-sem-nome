from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, Timestamped


class ConsultaSQL(Timestamped, Base):
    """Sentença SQL salva (somente leitura), com parâmetros `:nome` e variáveis `:$CODCOLIGADA`, `:$CODFILIAL`."""
    __tablename__ = "consultas_sql"

    coligada_id: Mapped[int | None] = mapped_column(ForeignKey("coligadas.id"))  # vazio = todas
    codigo: Mapped[str] = mapped_column(String(30), unique=True)
    titulo: Mapped[str] = mapped_column(String(120))
    sistema: Mapped[str] = mapped_column(String(12), default="GLOBAIS")
    sentenca: Mapped[str] = mapped_column(Text)
    perfis: Mapped[str | None] = mapped_column(String(500))  # ids de perfis autorizados (vazio = quem tem permissão)
    criado_por: Mapped[int | None]


class CuboVisao(Timestamped, Base):
    """Visão salva de um cubo (dimensões, medidas e filtros escolhidos)."""
    __tablename__ = "cubo_visoes"

    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"))
    cubo: Mapped[str] = mapped_column(String(40))
    nome: Mapped[str] = mapped_column(String(80))
    configuracao: Mapped[str] = mapped_column(Text)  # JSON
    compartilhada: Mapped[bool] = mapped_column(default=False)
