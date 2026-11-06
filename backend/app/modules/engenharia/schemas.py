from datetime import date, time
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

Etapa = Literal["VISTORIA", "MEDICAO"]
SimNao = Literal["SIM", "NAO", ""] | None


class ContratoIn(BaseModel):
    cliente_id: int
    numero_contrato: str | None = Field(default=None, max_length=40)
    tipo_venda: Literal["NORMAL", "FUTURA"] = "NORMAL"
    quantidade_ambientes: int | None = Field(default=None, ge=0, le=200)
    consultor_id: int | None = None
    projetista_id: int | None = None
    especificador: str | None = Field(default=None, max_length=120)
    em_obra: bool | None = None
    endereco_montagem: str | None = Field(default=None, max_length=250)
    responsavel_obra: str | None = Field(default=None, max_length=120)
    contato_obra: str | None = Field(default=None, max_length=80)
    reaproveitamento: str | None = Field(default=None, max_length=250)
    fechamento_outras_lojas: str | None = Field(default=None, max_length=250)
    espessura_bancada: str | None = Field(default=None, max_length=40)
    observacao: str | None = None
    dossie_id: int | None = None


class ContratoAlteracaoIn(ContratoIn):
    versao: int


class RespostaIn(BaseModel):
    item_id: int
    resposta: SimNao = None
    observacao: str | None = Field(default=None, max_length=255)


class EletroIn(BaseModel):
    tipo_eletro_id: int
    modelo: str | None = Field(default=None, max_length=120)


class AmbienteIn(BaseModel):
    id: int | None = None
    nome: str = Field(max_length=80)
    valor: Decimal | None = Field(default=None, ge=0)
    previsao: date | None = None
    observacao: str | None = None
    reaproveitamento: str | None = Field(default=None, max_length=250)
    respostas: list[RespostaIn] = []
    eletros: list[EletroIn] = []


class AmbientesIn(BaseModel):
    versao: int
    ambientes: list[AmbienteIn]


class TextoIn(BaseModel):
    descricao: str = Field(min_length=1)


class ReaberturaIn(BaseModel):
    tipo: Literal["MEDICAO", "VISTORIA_E_MEDICAO"]
    motivo: str


class ValidacaoDocumentoIn(BaseModel):
    aprovado: bool
    observacao: str | None = Field(default=None, max_length=255)


class SolicitacaoIn(BaseModel):
    etapa: Etapa
    ambiente_ids: list[int]
    data_desejada: date
    hora_desejada: time
    justificativa: str | None = None
    desvio_id: int | None = None
    origem_id: int | None = None
    observacao: str | None = None


class DecisaoIn(BaseModel):
    aprovar: bool
    parecer: str | None = None
    versao: int | None = None


class LiberacaoDecisaoIn(DecisaoIn):
    gerar_medicao: bool = True


class ConfirmacaoIn(BaseModel):
    data: date
    hora: time
    conferente_id: int
    etapa: Etapa | None = None
    versao: int


class ReagendamentoIn(BaseModel):
    categoria: str
    motivo: str
    data: date
    hora: time
    conferente_id: int | None = None
    etapa: Etapa | None = None
    versao: int


class MotivoVersaoIn(BaseModel):
    motivo: str
    versao: int | None = None


class ItemTecnicoIn(BaseModel):
    item_id: int
    resposta: SimNao = None
    observacao: str | None = Field(default=None, max_length=255)
    motivo_reprovacao: str | None = Field(default=None, max_length=255)


class MedidaIn(BaseModel):
    item_id: int | None = None
    titulo: str = Field(max_length=80)
    valor_mm: Decimal = Field(ge=0, le=100000)


class ExecucaoIn(BaseModel):
    versao: int | None = None
    resultado: Literal["CONFORME", "NAO_CONFORME", "PENDENTE", "NAO_REALIZADO"] | None = None
    motivo_nao_realizado: str | None = None
    pendencias: str | None = None
    pendencia_impeditiva: bool = False
    observacao: str | None = None
    acesso_tipo: str | None = Field(default=None, max_length=20)
    acesso_pavimento: str | None = Field(default=None, max_length=20)
    acesso_elevador: bool | None = None
    acesso_escada: bool | None = None
    acesso_porta_largura_mm: int | None = Field(default=None, ge=0, le=10000)
    acesso_observacao: str | None = Field(default=None, max_length=255)
    itens: list[ItemTecnicoIn] = []
    medidas: list[MedidaIn] = []


class VersaoIn(BaseModel):
    versao: int


class JustificativaIn(BaseModel):
    justificativa: str


class PassagemIntegralIn(BaseModel):
    data: date
    observacao: str | None = None


class PassagemParcialIn(BaseModel):
    ambiente_ids: list[int]
    justificativa: str


class AgendarLoteIn(BaseModel):
    data: date
    observacao: str | None = None
    versao: int


class AlteracaoIn(BaseModel):
    ambiente_id: int
    categoria: str
    descricao: str
    data: date | None = None
    evidencia: str | None = Field(default=None, max_length=255)
    impacto: str | None = None


class EstadoIn(BaseModel):
    estado: Literal["EM_ANALISE", "APLICADA", "DESCARTADA"]
    versao: int


class DesvioIn(BaseModel):
    tipo: str
    motivo: str
    justificativa: str
    prioridade: Literal["MEDIA", "ALTA", "CRITICA"] = "MEDIA"
    prazo_normal: date | None = None
    prazo_especial: date | None = None
    ambientes_afetados: str | None = None
    etapa_afetada: str = "OUTRA"
    impacto_agenda: str | None = None
    fila_ultrapassada: int = Field(default=0, ge=0)
    impacto_avaliado: bool = False
    responsavel_id: int | None = None
    versao: int | None = None


class ProjetistaIn(BaseModel):
    nome: str = Field(max_length=120)
    email: str | None = Field(default=None, max_length=160)
    ativo: bool = True


class EletroCatalogoIn(BaseModel):
    nome: str = Field(min_length=2, max_length=80)
    ativo: bool = True


class ItemChecklistIn(BaseModel):
    contexto: Literal["EM_OBRA", "SEM_OBRA"]
    descricao: str = Field(min_length=3, max_length=200)
    ordem: int = Field(default=1, ge=1, le=999)
    ativo: bool = True


class ConfiguracaoIn(BaseModel):
    dias_regulares: list[int] = Field(min_length=1)
    capacidade_medicao: int = Field(ge=1, le=20)
    capacidade_vistoria: int = Field(ge=1, le=20)
    antecedencia_dias_uteis: int = Field(ge=0, le=30)
    documentos_visita: list[str]
    emails_habilitados: bool = True
