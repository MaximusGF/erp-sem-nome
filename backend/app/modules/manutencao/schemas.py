"""Entradas da manutenção e facilities (Atlas ERP-0269 a ERP-0278)."""
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

Prioridade = Literal["BAIXA", "MEDIA", "ALTA", "EMERGENCIA"]
Periodicidade = Literal["SEMANAL", "QUINZENAL", "MENSAL", "BIMESTRAL", "TRIMESTRAL", "SEMESTRAL", "ANUAL"]


class ParametrosIn(BaseModel):
    custo_hora_padrao: Decimal = Field(default=Decimal(0), ge=0)
    conta_despesa_id: int | None = None
    conta_estoque_id: int | None = None
    natureza_pagar_id: int | None = None
    dias_antecedencia_preventiva: int = Field(default=7, ge=0, le=90)
    dias_alerta_garantia: int = Field(default=30, ge=0, le=365)


class MotivoIn(BaseModel):
    motivo: str = Field(min_length=3, max_length=255)


# ---- ERP-0269 equipamento ----------------------------------------------------------------------------------------

class PecaCompativelIn(BaseModel):
    produto_id: int
    quantidade_ideal: Decimal = Field(default=Decimal(0), ge=0)
    lead_time_dias: int | None = Field(default=None, ge=0, le=365)


class EquipamentoIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=20)
    descricao: str | None = Field(default=None, max_length=200)  # vazio: a do bem patrimonial
    tipo: Literal["EQUIPAMENTO", "INSTALACAO"] = "EQUIPAMENTO"
    bem_id: int | None = None
    unidade_fisica: str | None = Field(default=None, max_length=80)
    localizacao: str | None = Field(default=None, max_length=80)  # vazio: a do bem
    fabricante: str | None = Field(default=None, max_length=80)
    modelo: str | None = Field(default=None, max_length=80)
    numero_serie: str | None = Field(default=None, max_length=60)
    garantia_fim: date | None = None
    manual_tecnico: str | None = Field(default=None, max_length=255)
    criticidade: Literal["A", "B", "C"] = "B"
    centro_custo_id: int | None = None  # vazio: o do bem
    responsavel_id: int | None = None
    pecas: list[PecaCompativelIn] = []


# ---- ERP-0270 plano preventivo --------------------------------------------------------------------------------

class TarefaIn(BaseModel):
    etapa: int = Field(ge=1, le=999)
    descricao: str = Field(min_length=3, max_length=200)
    tempo_horas: Decimal = Field(gt=0)
    criterio_aceite: str = Field(min_length=3, max_length=200)


class PlanoIn(BaseModel):
    equipamento_id: int
    descricao: str = Field(min_length=3, max_length=120)
    periodicidade: Periodicidade
    proxima_execucao: date
    tempo_padrao_horas: Decimal = Field(gt=0)
    tecnico_equipe: str = Field(min_length=2, max_length=80)
    prioridade: Prioridade = "MEDIA"
    checklist: str = Field(min_length=3)
    materiais_estimados: str | None = None
    tarefas: list[TarefaIn] = Field(min_length=1)
    # claude-2 — V10 pacote B: gatilho por uso (vazio = só calendário)
    gatilho_uso_intervalo: Decimal | None = Field(default=None, gt=0)
    gatilho_uso_unidade: Literal["HORAS", "CICLOS", "KM"] | None = None


class LeituraIn(BaseModel):  # claude-2 — V10 pacote B
    data: date
    valor: Decimal = Field(ge=0)
    unidade: Literal["HORAS", "CICLOS", "KM"] = "HORAS"
    origem: Literal["MANUAL", "IMPORTADA"] = "MANUAL"
    observacao: str | None = Field(default=None, max_length=200)


class GerarPreventivasIn(BaseModel):
    ate: date | None = None  # vazio: hoje + antecedência do parâmetro
    plano_id: int | None = None


# ---- ERP-0271 solicitação ------------------------------------------------------------------------------------------

class EvidenciaIn(BaseModel):
    arquivo: str = Field(min_length=3, max_length=255)
    categoria: Literal["FOTO", "VIDEO", "DOCUMENTO"] = "FOTO"
    data: date


class SolicitacaoIn(BaseModel):
    solicitante: str | None = Field(default=None, max_length=80)  # vazio: o usuário
    local: str = Field(min_length=2, max_length=80)
    equipamento_id: int
    descricao_defeito: str = Field(min_length=5)
    impacto_operacao: Literal["SEM_IMPACTO", "PARCIAL", "PARADO"]
    prioridade: Prioridade
    prazo_desejado: date
    evidencias: list[EvidenciaIn] = []


class GerarOrdemIn(BaseModel):
    equipe_designada: str = Field(min_length=2, max_length=80)
    inicio_previsto: datetime
    fim_previsto: datetime
    tipo: Literal["CORRETIVA", "PREDITIVA"] = "CORRETIVA"
    custo_estimado: Decimal | None = Field(default=None, ge=0)


# ---- ERP-0272 ordem de manutenção --------------------------------------------------------------------------------

class OperacaoIn(BaseModel):
    atividade: str = Field(min_length=3, max_length=200)
    tecnico: str = Field(min_length=2, max_length=80)
    horas: Decimal = Field(gt=0)


class PecaOrdemIn(BaseModel):
    produto_id: int
    local_id: int
    quantidade: Decimal = Field(gt=0)


class OrdemIn(BaseModel):
    tipo: Literal["PREVENTIVA", "CORRETIVA", "PREDITIVA"]
    equipamento_id: int
    solicitacao_id: int | None = None
    descricao_servico: str = Field(min_length=5)
    equipe_designada: str = Field(min_length=2, max_length=80)
    prioridade: Prioridade = "MEDIA"
    inicio_previsto: datetime
    fim_previsto: datetime
    custo_estimado: Decimal | None = Field(default=None, ge=0)
    contrato_id: int | None = None
    fornecedor_id: int | None = None
    valor_terceiros: Decimal = Field(default=Decimal(0), ge=0)
    vencimento_terceiros: date | None = None
    documento_terceiros: str | None = Field(default=None, max_length=40)
    operacoes: list[OperacaoIn] = []
    pecas: list[PecaOrdemIn] = []


class OperacaoStatusIn(BaseModel):
    id: int
    status: Literal["PENDENTE", "CONCLUIDA", "CANCELADA"]
    observacao: str | None = Field(default=None, max_length=255)


class ConcluirOrdemIn(BaseModel):
    resultado: str = Field(min_length=5)
    operacoes: list[OperacaoStatusIn] = []
    # v5 19-05: o equipamento só é liberado depois do teste funcional e da inspeção final
    teste_funcional_ok: bool = False
    inspecao_final: str | None = Field(default=None, max_length=500)


# ---- ERP-0273 execução -------------------------------------------------------------------------------------------

class ConsumoIn(BaseModel):
    produto_id: int
    lote_id: int | None = None
    quantidade: Decimal = Field(gt=0)
    local_id: int


class ApontamentoIn(BaseModel):
    tecnico: str = Field(min_length=2, max_length=80)
    check_in: datetime
    check_out: datetime
    diagnostico: str = Field(min_length=5)
    servico_executado: str = Field(min_length=3, max_length=255)
    pecas_utilizadas: str | None = Field(default=None, max_length=500)
    horas_trabalhadas: Decimal | None = Field(default=None, gt=0)  # vazio: check-out − check-in
    evidencia_foto: str | None = Field(default=None, max_length=255)
    consumos: list[ConsumoIn] = []


# ---- ERP-0274 parada ---------------------------------------------------------------------------------------------

class EventoParadaIn(BaseModel):
    data: datetime
    descricao: str = Field(min_length=3, max_length=500)
    tempo_minutos: int = Field(ge=0)


class ParadaIn(BaseModel):
    equipamento_id: int
    tipo: Literal["NAO_PLANEJADA", "PLANEJADA"] = "NAO_PLANEJADA"
    inicio: datetime
    fim: datetime | None = None
    causa_provavel: str = Field(min_length=3)
    impacto_servico: str = Field(min_length=3, max_length=200)
    producao_perdida: Decimal | None = Field(default=None, ge=0)
    responsavel_id: int | None = None
    ordem_id: int | None = None
    eventos: list[EventoParadaIn] = []


class EncerrarParadaIn(BaseModel):
    fim: datetime
    causa_provavel: str | None = None
    producao_perdida: Decimal | None = Field(default=None, ge=0)


# ---- ERP-0275 peças e ferramentas -----------------------------------------------------------------------------

class PecaIn(BaseModel):
    tipo: Literal["PECA", "FERRAMENTA"] = "PECA"
    equipamento_id: int | None = None
    produto_id: int
    local_id: int
    estoque_minimo: Decimal = Field(ge=0)
    quantidade_reposicao: Decimal | None = Field(default=None, gt=0)


class ReposicaoIn(BaseModel):
    quantidade: Decimal | None = Field(default=None, gt=0)  # vazio: a de reposição ou o que falta para o mínimo
    data_necessidade: date | None = None
    justificativa: str | None = None
    enviar_aprovacao: bool = True


# ---- ERP-0276 contrato ----------------------------------------------------------------------------------------

class ContratoIn(BaseModel):
    prestador_id: int
    escopo: str = Field(min_length=5)
    unidades_cobertas: str = Field(min_length=2, max_length=200)
    periodicidade: Literal["MENSAL", "TRIMESTRAL", "SEMESTRAL", "ANUAL"] = "MENSAL"
    modalidade: Literal["FIXO", "POR_CHAMADO", "MISTO"] = "FIXO"
    sla_resposta_horas: int = Field(gt=0)
    sla_solucao_horas: int = Field(gt=0)
    vigencia_inicio: date
    vigencia_fim: date
    valor_fixo: Decimal | None = Field(default=None, ge=0)
    valor_chamado: Decimal | None = Field(default=None, ge=0)
    natureza_id: int | None = None
    equipamentos: list[int] = []


class ChamadoIn(BaseModel):
    ticket: str = Field(min_length=1, max_length=40)
    ordem_id: int | None = None
    abertura: datetime


class ChamadoAtualizarIn(BaseModel):
    resposta_em: datetime | None = None
    solucao_em: datetime | None = None


class MedicaoIn(BaseModel):
    competencia: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    vencimento: date
    glosa: Decimal = Field(default=Decimal(0), ge=0)


# ---- ERP-0277 inspeção de facilities ----------------------------------------------------------------------------

class ItemInspecaoIn(BaseModel):
    criterio: str = Field(min_length=3, max_length=200)


class InspecaoIn(BaseModel):
    unidade: str = Field(min_length=2, max_length=80)
    local: str = Field(min_length=2, max_length=80)
    equipamento_id: int | None = None
    checklist: str = Field(min_length=3, max_length=120)
    tecnico: str = Field(min_length=2, max_length=80)
    data: date
    itens: list[ItemInspecaoIn] = Field(min_length=1)


class ResultadoItemIn(BaseModel):
    id: int
    resultado: Literal["CONFORME", "NAO_CONFORME", "NAO_APLICAVEL"]
    foto: str | None = Field(default=None, max_length=255)
    observacao: str | None = Field(default=None, max_length=255)


class ConcluirInspecaoIn(BaseModel):
    itens: list[ResultadoItemIn]
    risco_detectado: Literal["NENHUM", "BAIXO", "MEDIO", "ALTO", "CRITICO"] | None = None
    plano_de_adequacao: str | None = None
