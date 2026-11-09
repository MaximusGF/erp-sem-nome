from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class NivelIn(BaseModel):
    nivel: int = Field(ge=1, le=10)
    nome: str = Field(min_length=2, max_length=60)
    descricao: str


class EscalaIn(BaseModel):
    codigo: str = Field(min_length=2, max_length=20)
    nome: str = Field(min_length=3, max_length=120)
    niveis: list[NivelIn]


class IndicadorIn(BaseModel):
    nivel: int
    comportamento: str


class CompetenciaIn(BaseModel):
    codigo: str = Field(min_length=2, max_length=20)
    nome: str = Field(min_length=3, max_length=120)
    categoria: Literal["TECNICA", "COMPORTAMENTAL", "GESTAO", "NORMATIVA"]
    descricao: str
    escala_codigo: str
    publicavel: bool = True
    validade_meses: int | None = Field(default=None, ge=1, le=120)
    indicadores: list[IndicadorIn] = []
    versao: int | None = None


class StatusIn(BaseModel):
    ativa: bool
    versao: int | None = None


class PerfilItemIn(BaseModel):
    competencia_id: int
    nivel_esperado: int


class PerfilCargoIn(BaseModel):
    itens: list[PerfilItemIn]


class ProficienciaIn(BaseModel):
    funcionario_id: int
    competencia_id: int
    nivel: int
    origem: Literal["INICIAL", "CERTIFICACAO", "DESEMPENHO"]
    metodo: str
    evidencias: str
    data: date


class MotivoIn(BaseModel):
    motivo: str = ""
    versao: int | None = None


class CicloIn(BaseModel):
    codigo: str = Field(min_length=2, max_length=20)
    nome: str = Field(min_length=3, max_length=120)
    inicio: date
    fim: date


class AcaoIn(BaseModel):
    id: int | None = None
    tipo: str
    descricao: str
    responsavel_id: int
    prazo: date
    treinamento_id: int | None = None
    obrigatoria: bool = True


class PDIIn(BaseModel):
    funcionario_id: int
    gestor_id: int | None = None  # vazio: o chefe da área no organograma
    ciclo_id: int
    competencia_id: int
    nivel_alvo: int
    objetivo: str
    indicador: str
    inicio: date
    fim: date
    avaliacao_origem_id: int | None = None
    requisito_id: int | None = None
    acoes: list[AcaoIn] = []
    versao: int | None = None


class VersaoIn(BaseModel):
    versao: int | None = None


class PactoIn(BaseModel):
    versao: int | None = None
    justificativa: str | None = None  # ciência presencial registrada pelo RH


class ConcluirAcaoIn(BaseModel):
    conclusao: date
    evidencia: str | None = None
    versao: int | None = None


class CorrigirEvidenciaIn(BaseModel):
    evidencia: str
    motivo: str
    versao: int | None = None


class CheckinIn(BaseModel):
    data: date
    participantes: str
    feedback: str
    proximos_passos: str


class AvaliacaoIn(BaseModel):
    metodo: str
    nivel_observado: int
    evidencias: str
    data: date
    versao: int | None = None


class ReplanejarIn(BaseModel):
    motivo: str
    novo_fim: date
    ciclo_id: int | None = None
    versao: int | None = None


class RequisitoIn(BaseModel):
    projeto_id: int
    competencia_id: int
    nivel_minimo: int
    quantidade: int = 1
    periodo_inicio: date
    periodo_fim: date
    justificativa: str


class MeuPDIIn(BaseModel):
    """Proposta do próprio colaborador: o gestor vem do organograma e revisa antes do pacto."""
    ciclo_id: int
    competencia_id: int
    nivel_alvo: int
    objetivo: str
    indicador: str
    inicio: date
    fim: date
    acoes: list[AcaoIn] = []
    versao: int | None = None


class LotePDIIn(BaseModel):
    """Geração em lote pelo RH: um PDI em rascunho para cada pessoa, com o gestor do organograma."""
    ciclo_id: int
    competencia_id: int
    nivel_alvo: int
    objetivo: str
    indicador: str
    inicio: date
    fim: date
    departamento_id: int | None = None
    funcionario_ids: list[int] = []
    somente_lacuna: bool = True  # pula quem já comprovou o nível-alvo
