from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class DocumentoIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    titulo: str = Field(min_length=3, max_length=180)
    tipo: str = Field(min_length=2, max_length=60)
    area: str = Field(default="", max_length=80)
    tags: str = Field(default="", max_length=255)
    classificacao: Literal["INTERNO", "RESTRITO"] = "RESTRITO"
    validade: date | None = None
    reter_ate: date
    base_retencao: str = Field(min_length=5, max_length=255)


class MotivoIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    motivo: str = Field(min_length=5, max_length=255)


class RetencaoIn(MotivoIn):
    reter_ate: date
    base_retencao: str = Field(min_length=5, max_length=255)
    legal_hold: bool


class AcessoIn(BaseModel):
    usuario_id: int = Field(gt=0)
    papel: Literal["LEITOR", "EDITOR", "REVISOR"]
