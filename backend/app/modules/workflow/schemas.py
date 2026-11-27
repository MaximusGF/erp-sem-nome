from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.common import Money, OrmModel


class NivelAlcadaIn(BaseModel):
    sequencia: int = Field(ge=1, le=99)
    descricao: str = Field(min_length=2, max_length=80)
    perfil_id: int | None = None
    aprovador_id: int | None = None
    chefe_area: bool = False  # aprovador = chefe da área do solicitante no organograma
    valor_minimo: Money = Field(default=Decimal(0), ge=0)
    valor_limite: Money | None = Field(default=None, gt=0)
    centro_custo_id: int | None = None
    natureza_id: int | None = None
    sla_horas: int | None = Field(default=None, ge=1, le=8760)
    ativo: bool = True

    @model_validator(mode="after")
    def _validar(self):
        if not self.perfil_id and not self.aprovador_id and not self.chefe_area:
            raise ValueError("Informe o perfil, o aprovador ou 'chefe da área' no nível")
        if self.valor_limite is not None and self.valor_limite <= self.valor_minimo:
            raise ValueError("Valor limite deve ser maior que o valor mínimo")
        return self


class NivelAlcadaOut(NivelAlcadaIn, OrmModel):
    id: int


class ProcessoIn(BaseModel):
    codigo: str = Field(min_length=2, max_length=30, pattern=r"^[A-Z0-9_]+$")
    versao: int = Field(default=1, ge=1, le=999)
    descricao: str = Field(min_length=2, max_length=120)
    entidade: str = Field(min_length=2, max_length=40)
    exige_motivo_rejeicao: bool = True
    segregacao_solicitante: bool = True
    sla_horas_padrao: int = Field(default=48, ge=1, le=8760)
    escalonar_no_vencimento: bool = True
    ativo: bool = True
    niveis: list[NivelAlcadaIn] = []

    @model_validator(mode="after")
    def _sequencias(self):
        seqs = [n.sequencia for n in self.niveis]
        if len(set(seqs)) != len(seqs):
            raise ValueError("Sequência repetida entre os níveis de alçada")
        return self


class ProcessoOut(OrmModel):
    id: int
    codigo: str
    versao: int
    descricao: str
    entidade: str
    exige_motivo_rejeicao: bool
    segregacao_solicitante: bool
    sla_horas_padrao: int
    escalonar_no_vencimento: bool
    ativo: bool
    niveis: list[NivelAlcadaOut] = []


class TarefaOut(OrmModel):
    id: int
    sequencia: int
    descricao: str
    perfil_id: int | None
    aprovador_id: int | None
    estado: str
    prazo: datetime | None
    decidido_em: datetime | None
    decidido_por_id: int | None
    por_delegacao_de_id: int | None
    comentario: str | None
    escalonada_de_id: int | None


class EventoOut(OrmModel):
    id: int
    data: datetime
    estado_anterior: str | None
    acao: str
    estado_posterior: str
    usuario_id: int | None
    motivo: str | None
    tarefa_id: int | None


class InstanciaOut(OrmModel):
    id: int
    processo_id: int
    coligada_id: int
    filial_id: int | None
    documento_tipo: str
    documento_id: int
    documento_numero: str | None
    descricao: str
    valor: Money
    estado: str
    solicitante_id: int
    sequencia_atual: int
    aberta_em: datetime
    encerrada_em: datetime | None
    motivo: str | None
    tarefas: list[TarefaOut] = []
    eventos: list[EventoOut] = []


class DecisaoIn(BaseModel):
    decisao: Literal["APROVAR", "REJEITAR", "DEVOLVER"]
    comentario: str | None = Field(default=None, max_length=255)
    versao_documento: str | None = Field(default=None, max_length=64)  # V10-MEU-01: confere o que o aprovador viu


class DelegacaoIn(BaseModel):
    usuario_origem_id: int
    substituto_id: int
    processo_id: int | None = None
    inicio: date
    fim: date
    limite_valor: Money | None = Field(default=None, gt=0)
    justificativa: str = Field(min_length=5, max_length=255)
    ativa: bool = True

    @model_validator(mode="after")
    def _validar(self):
        if self.fim < self.inicio:
            raise ValueError("Fim da delegação anterior ao início")
        if self.substituto_id == self.usuario_origem_id:
            raise ValueError("O substituto deve ser outro usuário")
        return self


class DelegacaoOut(DelegacaoIn, OrmModel):
    id: int
    estado: str | None = None
    criada_por_id: int | None = None
    aprovada_por_id: int | None = None
    revogada_por_id: int | None = None
    revogada_em: datetime | None = None
    motivo_revogacao: str | None = None
    coligada_id: int


class ExcecaoIn(BaseModel):
    regra: str = Field(min_length=3, max_length=60)
    documento_tipo: str | None = Field(default=None, max_length=40)
    documento_id: int | None = None
    justificativa: str = Field(min_length=10)
    validade: date
    limite_valor: Money | None = Field(default=None, gt=0)
    evidencia: str | None = Field(default=None, max_length=255)


class ExcecaoOut(ExcecaoIn, OrmModel):
    id: int
    coligada_id: int
    solicitante_id: int
    aprovador_id: int | None
    usada_em: datetime | None
    revogada: bool


class SimulacaoIn(BaseModel):
    codigo_processo: str
    valor: Money = Field(ge=0)
    centro_custo_id: int | None = None
    natureza_id: int | None = None
