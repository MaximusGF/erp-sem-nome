from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class CampoPessoal(Entrada):
    entidade: str = Field(min_length=2, max_length=100)
    campo: str = Field(min_length=2, max_length=100)
    classificacao: str = Field(min_length=2, max_length=100)
    acesso_permitido: str = Field(min_length=2, max_length=255)


class TratamentoIn(Entrada):
    processo_tratamento: str = Field(min_length=3, max_length=180)
    area_responsavel: str = Field(min_length=2, max_length=120)
    classificacao_risco: Literal["NAO_AVALIADO", "BAIXO", "MEDIO", "ALTO", "CRITICO"] = "NAO_AVALIADO"
    data_revisao: date | None = None
    sistema: str = Field(min_length=2, max_length=100)
    categoria_titulares: str = Field(min_length=3, max_length=255)
    categoria_dados: str = Field(min_length=3, max_length=4000)
    finalidade: str = Field(min_length=5, max_length=4000)
    base_legal: str = Field(min_length=3, max_length=255)
    compartilhamentos: str = Field(default="", max_length=4000)
    medidas_protecao: str = Field(min_length=5, max_length=4000)
    retencao: str = Field(min_length=5, max_length=4000)
    campos_pessoais: list[CampoPessoal] = Field(default_factory=list, max_length=200)


class TratamentoEdicao(TratamentoIn):
    versao: int = Field(ge=1)


class AcaoIn(Entrada):
    versao: int = Field(ge=1)
    motivo: str = Field(min_length=5, max_length=4000)
    evidencia: str = Field(default="", max_length=500)


class ConsentimentoIn(Entrada):
    tratamento_id: int = Field(gt=0)
    titular_identificado: str = Field(min_length=3, max_length=180)
    finalidade: str = Field(min_length=5, max_length=4000)
    versao_aviso: str = Field(min_length=1, max_length=80)
    meio_captura: str = Field(min_length=2, max_length=100)


class ConsentimentoEdicao(ConsentimentoIn):
    versao: int = Field(ge=1)


class SolicitacaoIn(Entrada):
    tratamento_id: int = Field(gt=0)
    titular_identificado: str = Field(min_length=3, max_length=180)
    tipo_solicitacao: Literal["ACESSO", "CORRECAO", "ELIMINACAO", "PORTABILIDADE", "INFORMACAO", "REVOGACAO", "OUTRO"]
    canal: str = Field(min_length=2, max_length=100)
    descricao: str = Field(min_length=5, max_length=4000)
    data_recebimento: date
    prazo_resposta: date | None = None
    sistema_envolvido: str = Field(min_length=2, max_length=100)

    @model_validator(mode="after")
    def prazo(self):
        if self.prazo_resposta and self.prazo_resposta < self.data_recebimento:
            raise ValueError("Prazo de resposta não pode anteceder o recebimento")
        return self


class SolicitacaoEdicao(SolicitacaoIn):
    versao: int = Field(ge=1)


class ProvidenciaIn(Entrada):
    versao: int = Field(ge=1)
    sistema: str = Field(min_length=2, max_length=100)
    acao: str = Field(min_length=5, max_length=2000)


class AtendimentoIn(AcaoIn):
    decisao: Literal["ATENDIDA", "INDEFERIDA"] = "ATENDIDA"


class IncidenteIn(Entrada):
    tratamento_id: int = Field(gt=0)
    incidente: str = Field(min_length=5, max_length=200)
    data_ciencia: date
    tipo_exposicao: str = Field(min_length=3, max_length=160)
    titulares_potencialmente_afetados: int | None = Field(default=None, ge=0)
    risco_relevante: str = Field(default="A avaliar", min_length=3, max_length=4000)


class IncidenteEdicao(IncidenteIn):
    versao: int = Field(ge=1)
