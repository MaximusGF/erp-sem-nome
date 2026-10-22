import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.common import CODIGO_UF, UFS, OrmModel, cnpj_valido, ie_valida, so_alfanumerico, so_digitos


class ColigadaIn(BaseModel):
    codigo: int = Field(ge=1, le=9999)
    razao_social: str = Field(min_length=2, max_length=150)
    nome_fantasia: str | None = None
    cnpj: str
    ativa: bool = True

    @field_validator("cnpj")
    @classmethod
    def _cnpj(cls, v: str) -> str:
        if not cnpj_valido(v):
            raise ValueError("CNPJ inválido")
        return so_alfanumerico(v)


class ColigadaOut(ColigadaIn, OrmModel):
    id: int


class FilialIn(BaseModel):
    coligada_id: int
    codigo: str = Field(min_length=1, max_length=4)
    razao_social: str = Field(min_length=2, max_length=150)
    nome_fantasia: str | None = None
    cnpj: str
    inscricao_estadual: str | None = None
    inscricao_municipal: str | None = None
    crt: Literal[1, 2, 3] = 3
    regime_pis_cofins: Literal["CUMULATIVO", "NAO_CUMULATIVO"] = "CUMULATIVO"
    contribuinte_ipi: bool = False
    cep: str | None = None
    logradouro: str | None = None
    numero: str | None = None
    complemento: str | None = None
    bairro: str | None = None
    cidade: str = Field(min_length=2, max_length=80)
    uf: str
    codigo_ibge: str
    telefone: str | None = None
    email: str | None = None
    ambiente_nfe: Literal[1, 2] = 2
    ativa: bool = True

    @model_validator(mode="after")
    def _validar(self):
        self.uf = self.uf.upper()
        if self.uf not in UFS:
            raise ValueError("UF inválida")
        if not cnpj_valido(self.cnpj):
            raise ValueError("CNPJ inválido")
        self.cnpj = so_alfanumerico(self.cnpj)
        if self.inscricao_estadual and not ie_valida(self.inscricao_estadual, self.uf):
            raise ValueError(f"Inscrição estadual inválida para {self.uf}")
        if self.inscricao_estadual and self.inscricao_estadual.upper() != "ISENTO":
            self.inscricao_estadual = so_digitos(self.inscricao_estadual)
        if not re.fullmatch(r"\d{7}", self.codigo_ibge or ""):
            raise ValueError("Código IBGE do município deve ter 7 dígitos")
        if self.codigo_ibge[:2] != CODIGO_UF[self.uf]:
            raise ValueError("Código IBGE não pertence à UF informada")
        if self.cep:
            self.cep = so_digitos(self.cep)
            if len(self.cep) != 8:
                raise ValueError("CEP deve ter 8 dígitos")
        if self.crt in (1, 2) and self.regime_pis_cofins == "NAO_CUMULATIVO":
            raise ValueError("Optante do Simples Nacional não apura PIS/COFINS não cumulativo")
        return self


class FilialOut(FilialIn, OrmModel):
    id: int
