import re
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.common import Money, OrmModel
from app.modules.contabil.models import CAMPOS_EVENTO, GRUPOS, GRUPOS_DRE


class PlanoContaIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=30)
    descricao: str = Field(min_length=2, max_length=120)
    tipo: Literal["SINTETICA", "ANALITICA"]
    natureza: Literal["DEVEDORA", "CREDORA"]
    grupo: Literal[GRUPOS]  # type: ignore[valid-type]
    grupo_dre: Literal[GRUPOS_DRE] | None = None  # type: ignore[valid-type]
    codigo_referencial: str | None = None
    exige_centro_custo: bool = False
    ativo: bool = True

    @model_validator(mode="after")
    def _validar(self):
        if not re.fullmatch(r"\d+(\.\d+)*", self.codigo):
            raise ValueError("Código da conta deve ser numérico com níveis separados por ponto (ex.: 1.1.01.001)")
        return self


class PlanoContaOut(PlanoContaIn, OrmModel):
    id: int
    nivel: int


class CentroCustoIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=20)
    descricao: str = Field(min_length=1, max_length=80)
    ativo: bool = True


class CentroCustoOut(CentroCustoIn, OrmModel):
    id: int


class HistoricoIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=10)
    texto: str = Field(min_length=1, max_length=200)


class HistoricoOut(HistoricoIn, OrmModel):
    id: int


class PartidaIn(BaseModel):
    conta_id: int
    tipo: Literal["D", "C"]
    valor: Money = Field(gt=0)
    centro_custo_id: int | None = None
    historico: str | None = Field(default=None, max_length=250)
    dimensoes: dict[int, int] | None = None  # {dimensao_id: valor_id}


class PartidaOut(PartidaIn, OrmModel):
    id: int
    conta_codigo: str
    conta_descricao: str


class LancamentoIn(BaseModel):
    data: date
    historico: str = Field(min_length=1, max_length=250)
    partidas: list[PartidaIn] = Field(min_length=2)


class LancamentoOut(OrmModel):
    id: int
    filial_id: int | None
    numero: int
    data: date
    historico: str
    origem: str
    origem_id: int | None
    estornado: bool
    estorno_de_id: int | None
    valor: Money
    partidas: list[PartidaOut]


class ParametroIn(BaseModel):
    chave: str = Field(min_length=1, max_length=40, pattern=r"^[A-Z_]+$")
    conta_id: int


class ParametroOut(ParametroIn, OrmModel):
    pass


class EventoIn(BaseModel):
    tipo_movimento_id: int
    sequencia: int = 1
    campo: Literal[CAMPOS_EVENTO]  # type: ignore[valid-type]
    conta_debito_id: int | None = None
    debito_parametro: str | None = None
    conta_credito_id: int | None = None
    credito_parametro: str | None = None
    historico: str = Field(default="{tipo} {numero} - {parceiro}", max_length=200)

    @model_validator(mode="after")
    def _validar(self):
        if bool(self.conta_debito_id) == bool(self.debito_parametro):
            raise ValueError("Informe a conta de débito OU o parâmetro de débito")
        if bool(self.conta_credito_id) == bool(self.credito_parametro):
            raise ValueError("Informe a conta de crédito OU o parâmetro de crédito")
        return self


class EventoOut(EventoIn, OrmModel):
    id: int


class OrcamentoIn(BaseModel):
    conta_id: int
    centro_custo_id: int | None = None
    ano: int = Field(ge=2000, le=2100)
    mes: int = Field(ge=1, le=12)
    valor: Money


class OrcamentoOut(OrcamentoIn, OrmModel):
    id: int


class PeriodoIn(BaseModel):
    ano: int = Field(ge=2000, le=2100)
    mes: int = Field(ge=1, le=12)
    fechado: bool


class PeriodoOut(PeriodoIn, OrmModel):
    id: int
    coligada_id: int


class ApuracaoIn(BaseModel):
    data: date

