"""Entradas (Pydantic) das rotas de Produção e MRP."""
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

Qtd = Decimal


class ParametrosIn(BaseModel):
    conta_materiais_id: int | None = None
    conta_processo_id: int | None = None
    conta_acabados_id: int | None = None
    conta_mao_obra_id: int | None = None
    conta_indiretos_id: int | None = None
    conta_variacao_id: int | None = None
    tolerancia_consumo: Decimal = Field(default=Decimal(10), ge=0, le=100)
    tolerancia_producao: Decimal = Field(default=Decimal(10), ge=0, le=100)


class MotivoIn(BaseModel):
    motivo: str = Field(min_length=3, max_length=255)


# ---- engenharia -----------------------------------------------------------------------

class CentroIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=20)
    descricao: str = Field(min_length=2, max_length=80)
    planta: str | None = Field(default=None, max_length=40)
    horas_dia: Decimal = Field(default=Decimal(8), gt=0, le=24)
    recursos: int = Field(default=1, ge=1, le=999)
    eficiencia: Decimal = Field(default=Decimal(100), gt=0, le=200)
    dias_semana: str = Field(default="12345", pattern=r"^[1-7]{1,7}$")
    custo_hora: Decimal = Field(default=Decimal(0), ge=0)
    custo_indireto_hora: Decimal = Field(default=Decimal(0), ge=0)
    centro_custo_id: int | None = None
    ativo: bool = True


class FichaItemIn(BaseModel):
    componente_id: int
    quantidade: Qtd = Field(gt=0)
    unidade: str = Field(default="UN", min_length=1, max_length=6)
    perda_percentual: Decimal = Field(default=Decimal(0), ge=0, lt=100)
    substituto_id: int | None = None


class FichaIn(BaseModel):
    produto_id: int
    validade_inicio: date
    validade_fim: date | None = None
    quantidade_base: Qtd = Field(default=Decimal(1), gt=0)
    unidade: str = Field(default="UN", min_length=1, max_length=6)
    rendimento_esperado: Decimal = Field(default=Decimal(100), gt=0, le=100)
    metodo_producao: Literal["DISCRETA", "LOTE", "CONTINUA"] = "DISCRETA"
    planta: str | None = Field(default=None, max_length=40)
    observacao: str | None = None
    itens: list[FichaItemIn] = Field(min_length=1)


class RoteiroOperacaoIn(BaseModel):
    sequencia: int = Field(ge=1, le=9999)
    descricao: str = Field(min_length=2, max_length=80)
    centro_trabalho_id: int
    tempo_setup: Decimal = Field(default=Decimal(0), ge=0)
    tempo_ciclo: Decimal = Field(default=Decimal(0), ge=0)
    inspecao: bool = False


class RoteiroIn(BaseModel):
    produto_id: int
    validade_inicio: date
    quantidade_referencia: Qtd = Field(default=Decimal(1), gt=0)
    observacao: str | None = None
    operacoes: list[RoteiroOperacaoIn] = Field(min_length=1)


class CustoPadraoIn(BaseModel):
    produto_id: int
    local_id: int | None = None  # custo médio dos componentes neste local (senão, último custo do cadastro)
    observacao: str | None = Field(default=None, max_length=500)


# ---- planejamento ---------------------------------------------------------------------

class PlanejamentoIn(BaseModel):
    origem: Literal["AUTO", "FABRICAR", "COMPRAR"] = "AUTO"
    politica_lote: Literal["L4L", "FIXO", "MINIMO"] = "L4L"
    lote: Qtd = Field(default=Decimal(0), ge=0)
    lote_multiplo: Qtd = Field(default=Decimal(0), ge=0)
    lead_time_dias: int = Field(default=0, ge=0, le=730)
    estoque_seguranca: Qtd = Field(default=Decimal(0), ge=0)
    familia: str | None = Field(default=None, max_length=40)


class SemanaIn(BaseModel):
    semana: date
    demanda_prevista: Qtd = Field(default=Decimal(0), ge=0)
    quantidade_fabricar: Qtd = Field(default=Decimal(0), ge=0)


class PlanoMestreIn(BaseModel):
    produto_id: int
    local_id: int
    familia: str | None = Field(default=None, max_length=40)
    planta: str | None = Field(default=None, max_length=40)
    centro_gargalo_id: int | None = None
    observacao: str | None = None
    semanas: list[SemanaIn] = Field(min_length=1, max_length=104)


class DemandaIn(BaseModel):
    produto_id: int
    origem: Literal["PEDIDO", "PREVISAO"] = "PREVISAO"
    quantidade: Qtd = Field(gt=0)
    data: date
    referencia: str | None = Field(default=None, max_length=60)


class MrpIn(BaseModel):
    local_id: int
    data_base: date | None = None
    horizonte_dias: int = Field(default=30, ge=1, le=730)
    considerar_pedidos: bool = True
    considerar_mps: bool = True
    considerar_ordens: bool = True
    considerar_compras: bool = True
    considerar_formalizacoes: bool = False  # claude-2 — V10 pacote B: formalizações liberadas (encomenda) como demanda
    observacao: str | None = None
    demandas: list[DemandaIn] = Field(default_factory=list)


class ConverterIn(BaseModel):
    recomendacoes: list[int] = Field(default_factory=list)  # vazio = todas as sugeridas
    titulo_requisicao: str = Field(default="Necessidades do MRP", min_length=2, max_length=150)


# ---- execução -------------------------------------------------------------------------

class OrdemIn(BaseModel):
    produto_id: int
    quantidade: Qtd = Field(gt=0)
    ficha_id: int | None = None  # vazio = versão ativa vigente
    roteiro_id: int | None = None
    planta: str | None = Field(default=None, max_length=40)
    data_inicio_prevista: date
    data_fim_prevista: date
    local_origem_id: int
    local_destino_id: int
    centro_custo_id: int | None = None
    prioridade: Literal["BAIXA", "NORMAL", "ALTA", "URGENTE"] = "NORMAL"
    observacao: str | None = None
    projeto_id: int | None = None  # claude-2 — V10 pacote B (F22): projeto/obra que a OP atende


class LiberarIn(BaseModel):
    parcial: bool = False  # reserva só o disponível quando faltar saldo


class RequisicaoItemIn(BaseModel):
    componente_id: int
    quantidade: Qtd = Field(gt=0)
    lote_id: int | None = None


class RequisicaoIn(BaseModel):
    ordem_id: int
    tipo: Literal["REQUISICAO", "DEVOLUCAO"] = "REQUISICAO"
    local_id: int | None = None  # vazio = almoxarifado da OP
    local_aplicacao: str | None = Field(default=None, max_length=80)
    data_retirada: date | None = None
    operador: str | None = Field(default=None, max_length=80)
    justificativa_excesso: str | None = Field(default=None, max_length=255)
    itens: list[RequisicaoItemIn] = Field(min_length=1)


class ConsumoIn(BaseModel):
    componente_id: int
    quantidade: Qtd = Field(gt=0)
    lote_id: int | None = None


class ApontamentoIn(BaseModel):
    ordem_id: int
    operacao_id: int | None = None
    centro_trabalho_id: int | None = None  # só para OP sem roteiro
    operador: str = Field(min_length=2, max_length=80)
    funcionario_id: int | None = None  # claude-2 — V10 D2: identidade do operador para SST
    data_inicio: datetime
    data_fim: datetime
    quantidade_boa: Qtd = Field(default=Decimal(0), ge=0)
    quantidade_refugo: Qtd = Field(default=Decimal(0), ge=0)
    horas_maquina: Decimal | None = Field(default=None, ge=0)
    parada_minutos: int = Field(default=0, ge=0)
    justificativa_perda: str | None = Field(default=None, max_length=255)
    finaliza_operacao: bool = False
    observacao: str | None = Field(default=None, max_length=500)
    numero_serie: str | None = Field(default=None, max_length=60)  # claude-2 — V10-PROD-03
    consumos: list[ConsumoIn] = Field(default_factory=list)


class ApontamentoAlterarIn(BaseModel):
    operador: str = Field(min_length=2, max_length=80)
    justificativa_perda: str | None = Field(default=None, max_length=255)
    observacao: str | None = Field(default=None, max_length=500)


class OcorrenciaIn(BaseModel):
    motivo: str = Field(min_length=2, max_length=120)
    duracao_minutos: int = Field(default=0, ge=0)
    custo: Decimal = Field(default=Decimal(0), ge=0)


MotivoParada = Literal["SETUP", "MANUTENCAO", "QUEBRA", "FALTA_MATERIAL", "FALTA_OPERADOR", "QUALIDADE",
                       "ENERGIA", "OUTROS"]


class ParadaIn(BaseModel):
    centro_trabalho_id: int
    ordem_id: int | None = None
    equipamento: str | None = Field(default=None, max_length=80)
    equipamento_id: int | None = None  # claude-2 — V10 pacote B: equipamento da Manutenção (QUEBRA abre solicitação)
    inicio: datetime
    fim: datetime | None = None
    planejada: bool = False
    categoria_perda: Literal["DISPONIBILIDADE", "PERFORMANCE", "QUALIDADE"] = "DISPONIBILIDADE"
    motivo_parada: MotivoParada
    responsavel_tratamento: str | None = Field(default=None, max_length=80)
    ocorrencias: list[OcorrenciaIn] = Field(default_factory=list)


class EncerrarParadaIn(BaseModel):
    fim: datetime


class TratarParadaIn(BaseModel):
    responsavel_tratamento: str = Field(min_length=2, max_length=80)
    tratativa: str = Field(min_length=5)


class MedicaoIn(BaseModel):
    caracteristica: str = Field(min_length=1, max_length=80)
    valor: Decimal | None = None
    limite_inferior: Decimal | None = None
    limite_superior: Decimal | None = None


class InspecaoIn(BaseModel):
    ordem_id: int
    operacao_id: int
    ponto_controle: str = Field(min_length=2, max_length=80)
    amostra: int = Field(default=1, ge=1, le=100000)
    parametro_medido: str | None = Field(default=None, max_length=80)
    limite_especificacao: str | None = Field(default=None, max_length=80)
    inspetor: str | None = Field(default=None, max_length=80)
    evidencia: str | None = Field(default=None, max_length=255)
    observacao: str | None = Field(default=None, max_length=500)
    medicoes: list[MedicaoIn] = Field(min_length=1)


class ResultadoMedicaoIn(BaseModel):
    medicao_id: int
    valor: Decimal


class RegistrarInspecaoIn(BaseModel):
    inspetor: str = Field(min_length=2, max_length=80)
    evidencia: str | None = Field(default=None, max_length=255)
    observacao: str | None = Field(default=None, max_length=500)
    valores: list[ResultadoMedicaoIn] = Field(default_factory=list)


class EntradaIn(BaseModel):
    ordem_id: int
    quantidade: Qtd = Field(gt=0)
    lote: str | None = Field(default=None, max_length=40)
    data_producao: date | None = None
    data_validade: date | None = None
    local_id: int | None = None  # vazio = depósito de destino da OP
    observacao: str | None = Field(default=None, max_length=500)


class ObservacaoIn(BaseModel):
    observacao: str | None = Field(default=None, max_length=500)


# ---- custos, retrabalho e encerramento ------------------------------------------------

Natureza = Literal["ENERGIA", "TERCEIROS", "DEPRECIACAO", "MANUTENCAO", "OUTROS"]


class CustoAdicionalIn(BaseModel):
    ordem_id: int
    natureza: Natureza
    valor: Decimal = Field(gt=0)
    data: date | None = None
    conta_credito_id: int | None = None
    historico: str | None = Field(default=None, max_length=255)


class CustoAdicionalAlterarIn(BaseModel):
    natureza: Natureza
    historico: str | None = Field(default=None, max_length=255)


class RateioIn(BaseModel):
    natureza: Natureza
    base_rateio: Literal["HORAS", "QUANTIDADE"] = "HORAS"
    valor: Decimal = Field(gt=0)
    data: date | None = None
    conta_credito_id: int | None = None
    historico: str | None = Field(default=None, max_length=255)
    ordens: list[int] = Field(min_length=1)


class EtapaIn(BaseModel):
    sequencia: int = Field(ge=1, le=999)
    etapa: str = Field(min_length=2, max_length=80)
    data_prevista: date | None = None
    equipe: str = Field(min_length=2, max_length=80)
    centro_trabalho_id: int | None = None
    horas_previstas: Decimal = Field(default=Decimal(0), ge=0)


class RetrabalhoIn(BaseModel):
    ordem_origem_id: int
    lote_afetado: str | None = Field(default=None, max_length=40)
    local_id: int | None = None  # vazio = depósito de destino da OP
    quantidade: Qtd = Field(gt=0)
    motivo_retrabalho: str = Field(min_length=3, max_length=255)
    plano_correcao: str = Field(min_length=5)
    custo_extra_estimado: Decimal = Field(default=Decimal(0), ge=0)
    exige_inspecao_final: bool = True
    aprovador_id: int
    etapas: list[EtapaIn] = Field(min_length=1)


class DecisaoIn(BaseModel):
    aprovar: bool
    motivo: str | None = Field(default=None, max_length=255)


class EtapaResultadoIn(BaseModel):
    etapa_id: int
    horas_realizadas: Decimal = Field(ge=0)
    resultado: str = Field(min_length=2, max_length=120)


class EtapasResultadoIn(BaseModel):
    etapas: list[EtapaResultadoIn] = Field(min_length=1)


class ConcluirRetrabalhoIn(BaseModel):
    resultado_inspecao: Literal["APROVADO", "REPROVADO"] | None = None
    quantidade_recuperada: Qtd = Field(ge=0)
    quantidade_sucata: Qtd = Field(default=Decimal(0), ge=0)


class PendenciaIn(BaseModel):
    tipo: Literal["SALDO_ABERTO", "RESERVA", "APONTADO_SEM_ENTRADA", "DOCUMENTO", "OUTRA"] = "OUTRA"
    descricao: str = Field(min_length=3, max_length=500)
    responsavel: str = Field(min_length=2, max_length=80)


class EncerramentoIn(BaseModel):
    ordem_id: int
    data_fechamento: date | None = None
    aprovacao_producao: str = Field(min_length=2, max_length=80)
    observacao: str | None = Field(default=None, max_length=500)
    pendencias: list[PendenciaIn] = Field(default_factory=list)
