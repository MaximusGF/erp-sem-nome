"""Entradas da API de Projetos e obras. Tipo, tamanho e domínio são validados aqui; as regras entre campos e
documentos (somatórios, estados, orçamento, segregação) ficam no serviço."""
from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from app.common import Money

TIPOS_PROJETO = ("OBRA", "IMPLANTACAO", "SERVICO", "INTERNO", "PD")
CATEGORIAS_DESPESA = ("MATERIAL", "SERVICO", "VIAGEM", "EQUIPAMENTO", "TERCEIROS", "OUTROS")
CATEGORIAS_RISCO = ("TECNICO", "PRAZO", "CUSTO", "FORNECEDOR", "SEGURANCA", "AMBIENTAL", "LEGAL", "CLIENTE")


class ParametrosIn(BaseModel):
    conta_custo_id: int | None = None
    conta_mao_obra_id: int | None = None
    conta_estoque_id: int | None = None
    conta_fornecedores_id: int | None = None
    conta_clientes_id: int | None = None
    conta_receita_id: int | None = None
    natureza_receber_id: int | None = None
    natureza_pagar_id: int | None = None
    prazo_faturamento_dias: int = Field(default=30, ge=0, le=365)
    capacidade_semanal_horas: Money = Field(default=Decimal(44), gt=0, le=168)
    limite_risco_alto: int = Field(default=15, ge=1, le=25)
    taxa_hora_padrao: Money = Field(default=Decimal(0), ge=0)
    permite_estouro_orcamento: bool = False


class MembroIn(BaseModel):
    funcionario_id: int
    funcao: str = Field(min_length=2, max_length=60)
    dedicacao_percentual: Money = Field(default=Decimal(100), gt=0, le=100)
    inicio: date
    fim: date | None = None


class ProjetoIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=20)
    nome: str = Field(min_length=3, max_length=150)
    tipo_projeto: Literal[TIPOS_PROJETO]
    cliente_id: int | None = None
    area_solicitante: str | None = Field(default=None, max_length=80)
    patrocinador: str = Field(min_length=2, max_length=120)
    gerente_id: int
    objetivo: str = Field(min_length=3)
    data_inicio: date
    fim_previsto: date
    local_execucao: str | None = Field(default=None, max_length=200)
    orcamento: Money = Field(gt=0)
    valor_contratado: Money = Field(default=Decimal(0), ge=0)
    prioridade: Literal["BAIXA", "MEDIA", "ALTA", "CRITICA"] = "MEDIA"
    moeda: Literal["BRL", "USD", "EUR"] = "BRL"
    centro_custo_id: int | None = None
    centro_resultado: str | None = Field(default=None, max_length=60)
    contrato_id: int | None = None
    local_estoque_id: int | None = None
    equipe: list[MembroIn] = []


class MotivoIn(BaseModel):
    motivo: str = Field(min_length=3, max_length=255)


class ConfirmarAlocacaoIn(BaseModel):
    """claude-2 — V10 pacote B (F28): justificativa do gestor quando a pessoa não é elegível ao requisito de competência."""
    justificativa_competencia: str | None = Field(default=None, max_length=255)


class DependenciaIn(BaseModel):
    antecessora_id: int
    tipo: Literal["FS", "SS", "FF", "SF"] = "FS"
    defasagem_dias: int = Field(default=0, ge=-365, le=365)


class AtividadeIn(BaseModel):
    projeto_id: int
    codigo: str = Field(min_length=1, max_length=20)
    pai_id: int | None = None
    descricao: str = Field(min_length=2)
    marco: bool = False
    entregavel: str = Field(min_length=2, max_length=150)
    esforco_previsto: Money = Field(default=Decimal(0), ge=0)
    custo_previsto: Money = Field(default=Decimal(0), ge=0)
    inicio_previsto: date | None = None
    fim_previsto: date | None = None
    dependencias: list[DependenciaIn] = []
    origem_tipo: str | None = Field(default=None, max_length=30)  # claude-2 — V10 B2 (AUT-035): ORDEM_COMPRA, ORDEM_SERVICO...
    origem_id: int | None = None


class ProgressoIn(BaseModel):
    data: date | None = None
    percentual_concluido: Money | None = Field(default=None, ge=0, le=100)


class MarcoIn(BaseModel):
    projeto_id: int
    atividade_id: int | None = None
    descricao: str = Field(min_length=2)
    data_alvo: date
    criterio_aceite: str = Field(min_length=2, max_length=255)


class AtingirMarcoIn(BaseModel):
    data: date | None = None
    evidencia: str = Field(min_length=2, max_length=255)


class SemanaIn(BaseModel):
    semana: date
    horas: Money = Field(gt=0, le=168)
    centro_custo_id: int | None = None


class AlocacaoIn(BaseModel):
    projeto_id: int
    atividade_id: int | None = None
    papel: str = Field(min_length=2, max_length=60)
    funcionario_id: int
    horas_previstas: Money = Field(gt=0)
    taxa_custo: Money | None = Field(default=None, ge=0)
    observacao: str | None = Field(default=None, max_length=255)
    semanas: list[SemanaIn] = Field(min_length=1)


class EventoHorasIn(BaseModel):
    horas: Money = Field(gt=0, le=24)
    descricao: str = Field(min_length=2, max_length=255)
    conta_custo_id: int | None = None


class ApontamentoIn(BaseModel):
    projeto_id: int
    atividade_id: int
    funcionario_id: int
    data_trabalho: date
    horas_efetivas: Money = Field(gt=0, le=24)
    tipo_apontamento: Literal["NORMAL", "EXTRA", "DESLOCAMENTO", "RETRABALHO"] = "NORMAL"
    atividade_executada: str = Field(min_length=3, max_length=255)
    taxa_aprovada: Money | None = Field(default=None, ge=0)
    eventos: list[EventoHorasIn] = []


class DespesaItemIn(BaseModel):
    documento: str = Field(min_length=1, max_length=60)
    tipo: Literal[CATEGORIAS_DESPESA]
    descricao: str | None = Field(default=None, max_length=200)
    valor: Money = Field(gt=0)


class DespesaIn(BaseModel):
    projeto_id: int
    atividade_id: int | None = None
    origem: str = Field(min_length=2, max_length=80)
    categoria: Literal[CATEGORIAS_DESPESA]
    fornecedor_id: int | None = None
    documento_fiscal: str | None = Field(default=None, max_length=60)
    data_competencia: date
    vencimento: date | None = None
    itens: list[DespesaItemIn] = Field(min_length=1)


class ConsumoLinhaIn(BaseModel):
    produto_id: int
    quantidade: Money = Field(gt=0)
    lote_id: int | None = None


class ConsumoIn(BaseModel):
    projeto_id: int
    atividade_id: int | None = None
    local_id: int | None = None
    data: date
    responsavel: str = Field(min_length=2, max_length=120)
    linhas: list[ConsumoLinhaIn] = Field(min_length=1)


class RequisicaoItemIn(BaseModel):
    produto_id: int | None = None
    descricao: str = Field(min_length=1, max_length=200)
    unidade: str = Field(default="UN", min_length=1, max_length=6)
    quantidade: Money = Field(gt=0)
    valor_estimado: Money = Field(default=Decimal(0), ge=0)


class RequisicaoCompraIn(BaseModel):
    atividade_id: int | None = None
    titulo: str | None = Field(default=None, max_length=150)
    justificativa: str = Field(min_length=3)
    data_necessidade: date | None = None
    prioridade: Literal["BAIXA", "MEDIA", "ALTA", "URGENTE"] = "MEDIA"
    tipo_necessidade: Literal["MATERIAL", "SERVICO", "ATIVO"] = "MATERIAL"
    natureza_id: int | None = None
    enviar_aprovacao: bool = False
    itens: list[RequisicaoItemIn] = Field(min_length=1)


class MedicaoItemIn(BaseModel):
    servico: str = Field(min_length=2, max_length=120)
    unidade: str = Field(default="UN", min_length=1, max_length=6)
    qtd_contratada: Money = Field(gt=0)
    qtd_medida: Money = Field(gt=0)
    preco_unitario: Money = Field(gt=0)


class MedicaoIn(BaseModel):
    projeto_id: int
    contrato_id: int | None = None
    atividade_id: int | None = None
    periodo_inicio: date
    periodo_fim: date
    percentual_fisico_medido: Money = Field(ge=0, le=100)
    unidade: str = Field(default="UN", min_length=1, max_length=6)
    evidencia: str | None = Field(default=None, max_length=255)
    fiscal_responsavel_id: int
    itens: list[MedicaoItemIn] = Field(min_length=1)


class FaturarIn(BaseModel):
    vencimento: date | None = None


class MudancaItemIn(BaseModel):
    entregavel: str = Field(min_length=2, max_length=150)
    atividade_id: int | None = None
    custo_delta: Money
    prazo_delta: int = Field(default=0, ge=-3650, le=3650)


class MudancaIn(BaseModel):
    projeto_id: int
    solicitante: str = Field(min_length=2, max_length=120)
    descricao: str = Field(min_length=3)
    justificativa: str = Field(min_length=3)
    risco: str | None = Field(default=None, max_length=255)
    aprovacao_patrocinador: str | None = Field(default=None, max_length=120)
    itens: list[MudancaItemIn] = Field(min_length=1)


class PlanoRiscoIn(BaseModel):
    acao: str = Field(min_length=2, max_length=200)
    responsavel_id: int
    prazo: date
    evidencia: str | None = Field(default=None, max_length=255)
    concluido: bool = False


class RiscoIn(BaseModel):
    projeto_id: int
    tipo: Literal["RISCO", "IMPEDIMENTO"] = "RISCO"
    titulo: str = Field(min_length=3, max_length=150)
    categoria: Literal[CATEGORIAS_RISCO]
    probabilidade: int = Field(ge=1, le=5)
    impacto: int = Field(ge=1, le=5)
    responsavel_id: int
    plano_resposta: str = Field(min_length=3)
    prazo_acao: date
    planos: list[PlanoRiscoIn] = []


class CheckpointIn(BaseModel):
    criterio: str = Field(min_length=2, max_length=200)
    evidencia: str = Field(min_length=2, max_length=255)
    resultado: Literal["PENDENTE", "CONFORME", "NAO_CONFORME"] = "PENDENTE"


class EntregaIn(BaseModel):
    projeto_id: int
    atividade_id: int | None = None
    entregavel: str = Field(min_length=2, max_length=150)
    versao: str = Field(min_length=1, max_length=20)
    data_entrega: date
    responsavel_entrega_id: int
    aceitador: str = Field(min_length=2, max_length=120)
    criterio_aceite: str = Field(min_length=2, max_length=255)
    termo_assinado: str | None = Field(default=None, max_length=255)
    pendencias: str | None = None
    checkpoints: list[CheckpointIn] = Field(min_length=1)


class ResultadoCheckpointIn(BaseModel):
    id: int
    resultado: Literal["PENDENTE", "CONFORME", "NAO_CONFORME"]


class RessalvaIn(BaseModel):  # claude-2 — V10 B2 (V10-PROJ-05)
    descricao: str = Field(min_length=5, max_length=255)
    responsavel_id: int | None = None
    prazo: date


class AceiteIn(BaseModel):
    ressalvas: list[RessalvaIn] = []  # claude-2 — V10 B2 (V10-PROJ-05): punch list com prazo e responsável
    resultados: list[ResultadoCheckpointIn] = []
    termo_assinado: str | None = Field(default=None, max_length=255)
    pendencias: str | None = None
    com_ressalva: bool = False
    data: date | None = None


class LicaoIn(BaseModel):
    tema: str = Field(min_length=2, max_length=120)
    ocorrencia: str = Field(min_length=2)
    acao_futura: str = Field(min_length=2)


class EncerramentoIn(BaseModel):
    projeto_id: int
    pendencias: str = Field(min_length=2)
    termo_encerramento: str = Field(min_length=2, max_length=255)
    data_encerramento: date
    resultados_entregues: str = Field(min_length=2)
    aprovador_id: int
    licoes: list[LicaoIn] = Field(min_length=1)


class ImportacaoIn(BaseModel):
    entidade: Literal["PROJETOS", "ATIVIDADES"]
    arquivo: str = Field(default="carga.csv", max_length=120)
    conteudo: str = Field(min_length=1)
    simular: bool = True
