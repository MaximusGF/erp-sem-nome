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


class Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


# ---- temporalidade (ERP-0403) ----

class ClasseIn(Entrada):
    codigo: str = Field(min_length=1, max_length=20, pattern=r"^[A-Za-z0-9._-]+$")
    nome: str = Field(min_length=3, max_length=120)
    descricao: str = Field(default="", max_length=4000)
    prazo_anos: int = Field(ge=0, le=100)
    evento_inicial: Literal["CRIACAO", "VALIDADE"] = "CRIACAO"
    destinacao: Literal["ELIMINAR", "GUARDA_PERMANENTE"] = "ELIMINAR"
    base_legal: str = Field(min_length=5, max_length=255)
    fiscal: bool = False
    ativo: bool = True


class VinculoClasseIn(MotivoIn):
    classe_id: int = Field(gt=0)


class LoteDescarteIn(Entrada):
    documentos: list[int] = Field(min_length=1, max_length=500)
    justificativa: str = Field(min_length=10, max_length=4000)
    classe_id: int | None = None


class ParecerIn(Entrada):
    parecer: str = Field(min_length=5, max_length=4000)


# ---- modelos e geração (ERP-0399 e ERP-0400) ----

class VariavelIn(Entrada):
    nome: str = Field(min_length=1, max_length=40, pattern=r"^[a-z][a-z0-9_]*$")
    fonte_dado: str = Field(min_length=3, max_length=60)
    obrigatorio: bool = True
    formato: Literal["TEXTO", "MAIUSCULO", "DATA", "MOEDA", "MOEDA_EXTENSO", "NUMERO", "CPF_CNPJ"] = "TEXTO"


class ModeloIn(Entrada):
    codigo: str = Field(min_length=2, max_length=30, pattern=r"^[A-Za-z0-9_-]+$")
    nome: str = Field(min_length=3, max_length=120)
    documento_tipo: Literal["CONTRATO", "RECIBO", "DECLARACAO", "TERMO", "CARTA", "PROCURACAO", "OUTRO"]
    entidade_origem: Literal["LIVRE", "PARCEIRO", "FUNCIONARIO", "TITULO", "MOVIMENTO"] = "LIVRE"
    tipo_saida: Literal["PDF", "TXT"] = "PDF"
    idioma: Literal["pt-BR", "en-US", "es-ES"] = "pt-BR"
    usar_logo: bool = True
    classificacao: Literal["INTERNO", "RESTRITO"] = "RESTRITO"
    classe_id: int | None = None
    corpo: str = Field(min_length=10, max_length=50000)
    variaveis: list[VariavelIn] = Field(min_length=1, max_length=100)


class GeracaoIn(Entrada):
    modelo_id: int = Field(gt=0)
    origem_id: int | None = None
    valores: dict[str, str] = Field(default_factory=dict, max_length=100)


class GeracaoLoteIn(Entrada):
    modelo_id: int = Field(gt=0)
    origem_ids: list[int] = Field(min_length=1, max_length=200)
    valores: dict[str, str] = Field(default_factory=dict, max_length=100)


# ---- assinaturas (ERP-0401) ----

class SignatarioIn(Entrada):
    ordem: int | None = Field(default=None, ge=1, le=99)
    nome: str = Field(min_length=3, max_length=150)
    email: str = Field(min_length=5, max_length=160, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    cpf: str | None = Field(default=None, max_length=14)
    papel: Literal["PARTE", "CONTRATANTE", "CONTRATADO", "TESTEMUNHA", "APROVADOR", "INTERVENIENTE",
                   "RESPONSAVEL_LEGAL"] = "PARTE"
    canal: Literal["INTERNO", "LINK"] = "INTERNO"
    usuario_id: int | None = None


class EnvelopeIn(Entrada):
    documento_id: int = Field(gt=0)
    versao: int | None = Field(default=None, ge=1)
    titulo: str = Field(min_length=3, max_length=180)
    mensagem: str = Field(default="", max_length=4000)
    fluxo: Literal["SEQUENCIAL", "PARALELO"] = "SEQUENCIAL"
    metodo_verificacao: Literal["LOGIN", "LINK_CPF", "CERTIFICADO_ICP"] = "LOGIN"
    prazo: date
    signatarios: list[SignatarioIn] = Field(min_length=1, max_length=30)


class AssinaturaExternaIn(Entrada):
    nome: str = Field(min_length=3, max_length=150)
    cpf: str | None = Field(default=None, max_length=14)
    aceite: bool


class RecusaIn(Entrada):
    motivo: str = Field(min_length=5, max_length=2000)


# ---- versões (ERP-0402) ----

class RestaurarIn(MotivoIn):
    categoria: Literal["CORRECAO", "ATUALIZACAO_LEGAL", "REVISAO_PERIODICA", "MELHORIA", "RESTAURACAO",
                       "OUTRO"] = "RESTAURACAO"
