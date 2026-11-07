from datetime import date, time

from pydantic import BaseModel, Field


class AulaIn(BaseModel):
    ordem: int = Field(ge=1)
    titulo: str = Field(min_length=3, max_length=150)
    duracao_min: int = Field(ge=1, le=600)


class CursoIn(BaseModel):
    codigo: str = Field(min_length=2, max_length=20)
    nome: str = Field(min_length=3, max_length=150)
    descricao: str
    modalidade: str
    carga_horaria: float
    competencia_id: int | None = None
    nota_minima: float = 7
    frequencia_minima: float = 75
    validade_meses: int | None = Field(default=None, ge=1, le=120)
    aulas: list[AulaIn] = []
    versao: int | None = None


class EtapaIn(BaseModel):
    ordem: int
    curso_id: int
    dependencia_ordem: int | None = None
    obrigatoria: bool = True
    prazo_dias: int = 30


class TrilhaIn(BaseModel):
    codigo: str = Field(min_length=2, max_length=20)
    nome: str = Field(min_length=3, max_length=150)
    publico_cargo_id: int | None = None
    competencia_id: int
    vigencia_inicio: date
    etapas: list[EtapaIn]
    versao: int | None = None


class MatricularIn(BaseModel):
    funcionarios: list[int] = Field(min_length=1)
    data: date | None = None


class ResultadoEtapaIn(BaseModel):
    frequencia: float
    nota: float | None = None
    evidencia: str | None = None
    versao: int | None = None


class MotivoVersaoIn(BaseModel):
    motivo: str = ""
    versao: int | None = None


class VersaoIn(BaseModel):
    versao: int | None = None


class DemandaIn(BaseModel):
    cargo_id: int | None = None
    competencia_id: int
    nivel_minimo: int
    quantidade: int
    acao: str | None = None


class PlanoIn(BaseModel):
    filial_id: int
    periodo: str
    responsavel_id: int
    cenario: str = "BASE"
    observacao: str | None = None
    demandas: list[DemandaIn]
    versao: int | None = None


class RequisitoCarreiraIn(BaseModel):
    competencia_id: int
    nivel: int


class TrilhaCarreiraIn(BaseModel):
    nome: str = Field(min_length=3, max_length=150)
    cargo_origem_id: int
    cargo_destino_id: int
    tempo_minimo_meses: int = Field(default=12, ge=0, le=240)
    requisitos: list[RequisitoCarreiraIn]
    ativa: bool = True


class InteresseIn(BaseModel):
    trilha_id: int
    funcionario_id: int | None = None  # vazio = o próprio colaborador
    motivacao: str


class AvaliacaoMobilidadeIn(BaseModel):
    resultado: str
    parecer: str
    versao: int | None = None


class ItemModeloIn(BaseModel):
    descricao: str = Field(max_length=200)
    area: str
    prazo_dias: int = 0
    critico: bool = False
    exige_evidencia: bool = False


class ModeloOnboardingIn(BaseModel):
    nome: str = Field(min_length=3, max_length=120)
    cargo_id: int | None = None
    itens: list[ItemModeloIn]
    ativo: bool = True


class IniciarOnboardingIn(BaseModel):
    funcionario_id: int
    modelo_id: int
    padrinho_id: int | None = None
    inicio: date


class DesignarIn(BaseModel):
    responsavel_id: int
    versao: int | None = None


class ConcluirItemIn(BaseModel):
    evidencia: str | None = None
    versao: int | None = None


class AvaliacaoOnboardingIn(BaseModel):
    nota: int
    comentario: str | None = None


class CriterioIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=20)
    nome: str = Field(min_length=3, max_length=120)
    peso: float
    competencia_id: int | None = None


class CicloDesempenhoIn(BaseModel):
    codigo: str = Field(min_length=2, max_length=20)
    nome: str = Field(min_length=3, max_length=120)
    inicio: date
    fim: date
    criterios: list[CriterioIn]


class CriteriosIn(BaseModel):
    criterios: list[CriterioIn]
    versao: int | None = None


class ParticipanteIn(BaseModel):
    funcionario_id: int
    gestor_id: int


class ParticipantesIn(BaseModel):
    participantes: list[ParticipanteIn] = Field(min_length=1)


class NotaIn(BaseModel):
    codigo: str
    nota: int
    comentario: str | None = None


class NotasIn(BaseModel):
    notas: list[NotaIn]
    versao: int | None = None


class TextoIn(BaseModel):
    texto: str
    versao: int | None = None


class CienciaIn(BaseModel):
    comentario: str | None = None


class VinculoIn(BaseModel):
    filial_id: int
    tipo: str
    inicio: date
    fim: date | None = None
    observacao: str | None = None


class PapelIn(BaseModel):
    papel: str = Field(max_length=60)
    inicio: date
    fim: date | None = None
    publicavel: bool = True


class FimIn(BaseModel):
    fim: date


class CompetenciaVagaIn(BaseModel):
    competencia_id: int
    nivel_minimo: int
    eliminatoria: bool = False


class PerfilVagaIn(BaseModel):
    itens: list[CompetenciaVagaIn]


class BaseLegalIn(BaseModel):
    base_legal: str
    finalidade: str
    banco_talentos: bool = False
    retencao_ate: date


# ---- SST ---------------------------------------------------------------------------------------

class CatIn(BaseModel):
    funcionario_id: int
    tipo_cat: str = "INICIAL"
    cat_origem_id: int | None = None
    tipo_acidente: str
    data_acidente: date
    hora_acidente: time | None = None
    horas_trabalhadas: str | None = None
    houve_afastamento: bool = False
    obito: bool = False
    data_obito: date | None = None
    local_tipo: str
    local_descricao: str = Field(min_length=3, max_length=200)
    parte_corpo: str = Field(min_length=2, max_length=80)
    lateralidade: str = "NAO_APLICA"
    agente_causador: str = Field(min_length=2, max_length=120)
    situacao_geradora: str = Field(min_length=2, max_length=200)
    descricao: str
    testemunhas: list[str] = []
    atendimento_data: date | None = None
    atendimento_internacao: bool = False
    medico_nome: str | None = None
    medico_crm: str | None = None
    cid: str | None = None
    natureza_lesao: str | None = None
    diagnostico: str | None = None
    dias_afastamento: int | None = None
    versao: int | None = None


class EmitirCatIn(BaseModel):
    justificativa_atraso: str | None = None
    versao: int | None = None


class AgenteIn(BaseModel):
    codigo: str
    descricao: str = Field(min_length=2, max_length=150)
    avaliacao: str = "QUALITATIVA"
    intensidade: float | None = None
    limite: float | None = None
    unidade: str | None = None
    epc: str | None = None
    epi: str | None = None
    ca_epi: str | None = None
    eficaz: bool = True


class ExposicaoIn(BaseModel):
    funcionario_id: int
    inicio: date
    setor: str = Field(min_length=2, max_length=120)
    atividade: str = Field(min_length=5)
    agentes: list[AgenteIn]
    responsavel_nome: str = Field(min_length=3, max_length=120)
    responsavel_conselho: str
    responsavel_registro: str = Field(min_length=2, max_length=20)
    versao: int | None = None


class EncerrarExposicaoIn(BaseModel):
    fim: date
    versao: int | None = None
