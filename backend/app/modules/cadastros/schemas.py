import re
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.common import (
    UFS, Money, OrmModel, cnpj_valido, cpf_valido, gtin_valido, ie_valida, so_alfanumerico, so_digitos,
)


class CodigoDescricaoIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=10)
    descricao: str = Field(min_length=1, max_length=80)


class CodigoDescricaoOut(CodigoDescricaoIn, OrmModel):
    id: int


class ParceiroIn(BaseModel):
    coligada_id: int | None = None
    tipo_pessoa: Literal["F", "J"]
    cpf_cnpj: str
    nome: str = Field(min_length=2, max_length=150)
    nome_fantasia: str | None = None
    contribuinte_icms: Literal[1, 2, 9] = 9
    inscricao_estadual: str | None = None
    consumidor_final: bool = True
    email: str | None = Field(default=None, max_length=160)
    telefone: str | None = None
    cep: str | None = None
    logradouro: str | None = None
    numero: str | None = None
    complemento: str | None = None
    bairro: str | None = None
    cidade: str | None = None
    uf: str
    codigo_ibge: str | None = None
    grupo_id: int | None = None
    regiao_id: int | None = None
    eh_cliente: bool = True
    eh_fornecedor: bool = False
    limite_credito: Money = Field(default=Decimal(0), ge=0)
    dias_tolerancia_atraso: int = Field(default=0, ge=0)
    bloqueado: bool = False
    ativo: bool = True

    @model_validator(mode="after")
    def _validar(self):
        doc = so_alfanumerico(self.cpf_cnpj)
        if self.tipo_pessoa == "F" and not cpf_valido(doc):
            raise ValueError("CPF inválido")
        if self.tipo_pessoa == "J" and not cnpj_valido(doc):
            raise ValueError("CNPJ inválido")
        self.cpf_cnpj = doc
        self.uf = self.uf.upper()
        if self.uf not in UFS:
            raise ValueError("UF inválida")
        if not (self.eh_cliente or self.eh_fornecedor):
            raise ValueError("Marque o parceiro como cliente e/ou fornecedor")
        ie = (self.inscricao_estadual or "").strip().upper()
        # Regras do indIEDest (NT 2015.003): 1 exige IE; 2 é contribuinte isento; 9 não informa IE
        if self.contribuinte_icms == 1:
            if not ie or ie == "ISENTO":
                raise ValueError("Contribuinte do ICMS deve ter inscrição estadual")
            if not ie_valida(ie, self.uf):
                raise ValueError(f"Inscrição estadual inválida para {self.uf}")
            self.inscricao_estadual = so_digitos(ie) if not ie.startswith("P") else ie
        elif self.contribuinte_icms == 2:
            self.inscricao_estadual = "ISENTO"
        else:
            if ie and ie != "ISENTO" and not ie_valida(ie, self.uf):
                raise ValueError(f"Inscrição estadual inválida para {self.uf}")
            self.inscricao_estadual = so_digitos(ie) or None
        if self.contribuinte_icms == 9:
            self.consumidor_final = True  # não contribuinte é sempre consumidor final
        if self.cep:
            self.cep = so_digitos(self.cep)
            if len(self.cep) != 8:
                raise ValueError("CEP deve ter 8 dígitos")
        if self.codigo_ibge and not re.fullmatch(r"\d{7}", self.codigo_ibge):
            raise ValueError("Código IBGE do município deve ter 7 dígitos")
        if self.email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", self.email):
            raise ValueError("E-mail inválido")
        return self


class ParceiroOut(ParceiroIn, OrmModel):
    id: int


class ProdutoIn(BaseModel):
    coligada_id: int | None = None
    codigo: str = Field(min_length=1, max_length=30)
    descricao: str = Field(min_length=2, max_length=120)
    tipo: Literal["PRODUTO", "SERVICO"] = "PRODUTO"
    grupo_id: int | None = None
    unidade: str = Field(default="UN", min_length=1, max_length=6)
    ncm: str | None = None
    cest: str | None = None
    origem: int = Field(default=0, ge=0, le=8)
    gtin: str | None = None
    peso_liquido: Money = Field(default=Decimal(0), ge=0)
    peso_bruto: Money = Field(default=Decimal(0), ge=0)
    preco_venda: Money = Field(default=Decimal(0), ge=0)
    custo: Money = Field(default=Decimal(0), ge=0)
    controla_estoque: bool = True
    estoque_minimo: Money = Field(default=Decimal(0), ge=0)
    ativo: bool = True

    @field_validator("ncm", "cest", "gtin", mode="before")
    @classmethod
    def _vazio(cls, v):
        return (v or "").strip() or None

    @model_validator(mode="after")
    def _validar(self):
        self.unidade = self.unidade.upper()
        if self.tipo == "PRODUTO":
            if not self.ncm or not re.fullmatch(r"\d{8}", so_digitos(self.ncm)):
                raise ValueError("Produto exige NCM com 8 dígitos")
            self.ncm = so_digitos(self.ncm)
        else:
            self.controla_estoque = False
            self.ncm = "00000000" if not self.ncm else so_digitos(self.ncm)  # serviços usam NCM 00000000
        if self.cest and not re.fullmatch(r"\d{7}", so_digitos(self.cest)):
            raise ValueError("CEST deve ter 7 dígitos")
        if self.cest:
            self.cest = so_digitos(self.cest)
        if self.gtin and not gtin_valido(self.gtin):
            raise ValueError("GTIN/EAN inválido (dígito verificador não confere)")
        if self.peso_bruto and self.peso_liquido > self.peso_bruto:
            raise ValueError("Peso líquido maior que o peso bruto")
        return self


class ProdutoOut(ProdutoIn, OrmModel):
    id: int


class ProdutoFornecedorIn(BaseModel):
    parceiro_id: int
    codigo_fornecedor: str = Field(min_length=1, max_length=60)
    produto_id: int
    fator_conversao: Money = Field(default=Decimal(1), gt=0)


class ProdutoFornecedorOut(ProdutoFornecedorIn, OrmModel):
    id: int


class CondicaoPagamentoIn(BaseModel):
    coligada_id: int | None = None
    codigo: str = Field(min_length=1, max_length=10)
    descricao: str = Field(min_length=1, max_length=80)
    dias: str = Field(description="Dias de cada parcela separados por vírgula. Ex.: 0 ou 30,60,90")
    meio_pagamento: Literal["01", "02", "03", "04", "05", "10", "11", "12", "13", "15", "16", "17", "18", "19",
                            "90", "99"] = "15"
    ativo: bool = True

    @field_validator("dias")
    @classmethod
    def _dias(cls, v: str) -> str:
        v = v.replace(" ", "")
        if not re.fullmatch(r"\d{1,4}(,\d{1,4}){0,47}", v):
            raise ValueError("Informe os dias separados por vírgula (ex.: 30,60,90)")
        dias = [int(d) for d in v.split(",")]
        if dias != sorted(dias) or len(set(dias)) != len(dias):
            raise ValueError("Os dias das parcelas devem ser crescentes e sem repetição")
        return v


class CondicaoPagamentoOut(CondicaoPagamentoIn, OrmModel):
    id: int


class NaturezaIn(BaseModel):
    coligada_id: int | None = None
    codigo: str = Field(min_length=1, max_length=15)
    descricao: str = Field(min_length=1, max_length=80)
    tipo: Literal["RECEITA", "DESPESA"]
    conta_contabil_id: int | None = None
    ativo: bool = True


class NaturezaOut(NaturezaIn, OrmModel):
    id: int


class VendedorIn(BaseModel):
    coligada_id: int | None = None
    nome: str = Field(min_length=1, max_length=120)
    email: str | None = None
    comissao_percentual: Money = Field(default=Decimal(0), ge=0, le=100)
    desconto_maximo: Money = Field(default=Decimal(100), ge=0, le=100)
    ativo: bool = True


class VendedorOut(VendedorIn, OrmModel):
    id: int
