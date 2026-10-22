from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, Timestamped


class AtlasAnotacao(Timestamped, Base):
    """Decisão da equipe sobre uma tela do catálogo: situação, responsável, prioridade e observação.

    O catálogo em si é imutável (vem das planilhas); o que muda ao longo do projeto é o que decidimos
    sobre cada tela. A anotação prevalece sobre a cobertura estimada em `cobertura.py`.
    """
    __tablename__ = "atlas_anotacoes"

    tela_id: Mapped[str] = mapped_column(String(12), unique=True, index=True)
    situacao: Mapped[str | None] = mapped_column(String(20))  # implementado, parcial, nao_iniciado, descartado
    responsavel: Mapped[str | None] = mapped_column(String(80))
    prioridade: Mapped[int | None]  # 1 = primeiro
    observacao: Mapped[str | None] = mapped_column(Text)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
