"""Entradas (Pydantic) das rotas de Estoque e WMS."""
from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

Qtd = Decimal


class ParametrosIn(BaseModel):
    conta_estoque_id: int | None = None
    conta_perdas_id: int | None = None
    conta_sobras_id: int | None = None
    conta_transito_id: int | None = None
    conta_reavaliacao_id: int | None = None
    conta_consumo_id: int | None = None
    tolerancia_inventario: Decimal = Field(default=Decimal(2), ge=0, le=100)
    dias_alerta_validade: int = Field(default=30, ge=0, le=3650)
    dias_reserva_padrao: int = Field(default=7, ge=1, le=365)


class ProdutoWmsIn(BaseModel):
    controla_lote: bool = False
    controla_validade: bool = False
    controla_serie: bool = False
    exige_inspecao: bool = False
    plano_inspecao_id: int | None = None
    volume_unitario: Decimal = Field(default=Decimal(0), ge=0)
    dias_garantia: int = Field(default=0, ge=0, le=3650)


class EnderecoIn(BaseModel):
    local_id: int
    zona: str = Field(min_length=1, max_length=20)
    rua: str = Field(min_length=1, max_length=5)
    modulo: str = Field(min_length=1, max_length=5)
    nivel: str = Field(min_length=1, max_length=5)
    posicao: str = Field(min_length=1, max_length=5)
    tipo: Literal["PICKING", "PULMAO", "RECEBIMENTO", "EXPEDICAO", "QUARENTENA"] = "PULMAO"
    capacidade_peso: Decimal = Field(default=Decimal(0), ge=0)
    capacidade_volume: Decimal = Field(default=Decimal(0), ge=0)
    estrategia_putaway: Literal["LIVRE", "FIXO", "MESMO_PRODUTO"] = "LIVRE"
    produto_fixo_id: int | None = None
    ativo: bool = True


class BloqueioIn(BaseModel):
    bloquear: bool
    motivo: str | None = Field(default=None, max_length=255)


class MoverIn(BaseModel):
    produto_id: int
    lote_id: int | None = None
    endereco_destino_id: int | None = None
    quantidade: Qtd = Field(gt=0)


class LoteIn(BaseModel):
    produto_id: int
    numero: str = Field(min_length=1, max_length=40)
    data_fabricacao: date | None = None
    data_validade: date | None = None
    fornecedor_id: int | None = None
    nf_origem: str | None = Field(default=None, max_length=20)
    documento_origem: str | None = Field(default=None, max_length=60)
    controle_qualidade: bool = False


class SituacaoLoteIn(BaseModel):
    status: Literal["LIBERADO", "BLOQUEADO"]
    motivo: str | None = Field(default=None, max_length=255)


class SerieIn(BaseModel):
    produto_id: int
    numero: str = Field(min_length=1, max_length=60)
    lote_id: int | None = None
    fornecedor_id: int | None = None
    nf_compra: str | None = Field(default=None, max_length=20)
    garantia_inicio: date | None = None
    garantia_fim: date | None = None
    local_id: int | None = None


class SituacaoSerieIn(BaseModel):
    situacao: Literal["EM_ESTOQUE", "BLOQUEADO", "BAIXADO", "DEVOLVIDO"]
    motivo: str = Field(min_length=3, max_length=255)


class ReservaItemIn(BaseModel):
    produto_id: int
    quantidade: Qtd = Field(gt=0)
    lote_id: int | None = None
    data_expiracao: date | None = None


class ReservaIn(BaseModel):
    origem_tipo: Literal["PEDIDO_VENDA", "FORMALIZACAO", "MANUAL"] = "MANUAL"
    movimento_id: int | None = None
    documento_ref: str | None = Field(default=None, max_length=80)
    parceiro_id: int | None = None
    local_id: int
    prioridade: int = Field(default=3, ge=1, le=5)
    data_expiracao: date | None = None
    liberacao_automatica: bool = True
    parcial: bool = False
    itens: list[ReservaItemIn] = Field(min_length=1)


class MotivoIn(BaseModel):
    motivo: str = Field(min_length=3, max_length=255)


class EntradaLinhaIn(BaseModel):
    produto_id: int
    quantidade: Qtd = Field(gt=0)
    custo_unitario: Decimal = Field(default=Decimal(0), ge=0)
    lote: str | None = Field(default=None, max_length=40)
    data_fabricacao: date | None = None
    data_validade: date | None = None
    series: list[str] | None = None
    endereco_id: int | None = None
    recebimento_item_id: int | None = None


class EntradaIn(BaseModel):
    tipo_entrada: Literal["RECEBIMENTO_COMPRA", "AVULSA", "BONIFICACAO", "DEVOLUCAO_INTERNA"]
    recebimento_id: int | None = None
    fornecedor_id: int | None = None
    documento_origem: str | None = Field(default=None, max_length=60)
    data: date | None = None
    local_id: int | None = None
    anexos: str | None = Field(default=None, max_length=500)
    observacao: str | None = Field(default=None, max_length=500)
    linhas: list[EntradaLinhaIn] = Field(default_factory=list)


class RequisicaoLinhaIn(BaseModel):
    produto_id: int
    quantidade: Qtd = Field(gt=0)
    lote_id: int | None = None


class RequisicaoIn(BaseModel):
    data: date | None = None
    destino: str = Field(min_length=2, max_length=80)
    local_id: int
    centro_custo_id: int | None = None
    conta_despesa_id: int | None = None
    responsavel_retirada: str | None = Field(default=None, max_length=80)
    ordem_producao: str | None = Field(default=None, max_length=30)
    linhas: list[RequisicaoLinhaIn] = Field(min_length=1)


class AtenderIn(BaseModel):
    responsavel_retirada: str = Field(min_length=2, max_length=80)


class ContagemIn(BaseModel):
    item_id: int
    quantidade: Qtd = Field(ge=0)
    lote_verificado: str | None = Field(default=None, max_length=40)
    serie_verificada: str | None = None
    dano_identificado: str | None = Field(default=None, max_length=255)
    foto: str | None = Field(default=None, max_length=255)


class ContagensIn(BaseModel):
    contagens: list[ContagemIn] = Field(min_length=1)


class AceiteDivergenciaIn(BaseModel):
    justificativa: str = Field(min_length=10, max_length=500)
    comprovante: str | None = Field(default=None, max_length=255)


class SeparacaoLinhaIn(BaseModel):
    produto_id: int
    quantidade: Qtd = Field(gt=0)


class SeparacaoIn(BaseModel):
    origem_tipo: Literal["PEDIDO_VENDA", "RESERVA", "MANUAL"] = "PEDIDO_VENDA"
    movimento_id: int | None = None
    reserva_id: int | None = None
    documento_ref: str | None = Field(default=None, max_length=80)
    local_id: int | None = None
    prioridade: int = Field(default=3, ge=1, le=5)
    operador_id: int | None = None
    linhas: list[SeparacaoLinhaIn] = Field(default_factory=list)


class ColetaIn(BaseModel):
    linha_id: int
    quantidade_separada: Qtd = Field(ge=0)
    lote_coletado_id: int | None = None
    endereco_coletado_id: int | None = None
    motivo_falta: str | None = Field(default=None, max_length=255)


class ColetasIn(BaseModel):
    coletas: list[ColetaIn] = Field(min_length=1)


class VolumeItemIn(BaseModel):
    produto_id: int
    quantidade: Qtd = Field(gt=0)
    series: list[str] | None = None


class VolumeIn(BaseModel):
    id_volume: str | None = Field(default=None, max_length=30)
    tipo_caixa: str = Field(min_length=1, max_length=30)
    peso: Decimal = Field(gt=0)
    altura: Decimal = Field(gt=0)
    largura: Decimal = Field(gt=0)
    comprimento: Decimal = Field(gt=0)
    itens: list[VolumeItemIn] = Field(min_length=1)


class ExpedicaoIn(BaseModel):
    separacao_id: int
    embalagem: str | None = Field(default=None, max_length=60)
    transportadora_id: int | None = None
    rota_id: int | None = None  # rota da logística: transportadora padrão e prazo de entrega
    peso_liquido: Decimal = Field(default=Decimal(0), ge=0)
    volumes: list[VolumeIn] = Field(default_factory=list)


class FecharExpedicaoIn(BaseModel):
    comprovante_conferencia: str = Field(min_length=3, max_length=255)


class DespacharIn(BaseModel):
    transportadora_id: int | None = None  # vazio = a da rota da expedição
    codigo_rastreio: str | None = Field(default=None, max_length=40)


class OcorrenciaIn(BaseModel):
    tipo: Literal["COLETA", "EM_TRANSITO", "TENTATIVA", "AVARIA", "DEVOLVIDO"]
    descricao: str = Field(min_length=3, max_length=255)


class EntregaIn(BaseModel):
    recebedor: str = Field(min_length=2, max_length=80)
    comprovante_entrega: str = Field(min_length=3, max_length=255)


class InventarioIn(BaseModel):
    tipo: Literal["GERAL", "ROTATIVO"] = "ROTATIVO"
    plano_contagem: str = Field(min_length=3, max_length=120)
    data: date | None = None
    local_id: int
    areas_incluidas: list[str] | None = None
    produtos: list[int] | None = None
    tolerancia_percentual: Decimal | None = Field(default=None, ge=0, le=100)


class ContagemInventarioIn(BaseModel):
    item_id: int
    quantidade: Qtd = Field(ge=0)


class ContagensInventarioIn(BaseModel):
    contagens: list[ContagemInventarioIn] = Field(min_length=1)


class AjusteItemIn(BaseModel):
    produto_id: int
    lote_id: int | None = None
    endereco_id: int | None = None
    qtd_aceita: Qtd = Field(ge=0)
    conta_contabil_id: int | None = None


class AjusteIn(BaseModel):
    local_id: int
    competencia_contabil: date | None = None
    motivo: str = Field(min_length=5, max_length=255)
    itens: list[AjusteItemIn] = Field(min_length=1)


class DecisaoIn(BaseModel):
    aprovar: bool
    parecer: str | None = Field(default=None, max_length=255)


class CriterioIn(BaseModel):
    criterio: str = Field(min_length=2, max_length=80)
    unidade: str | None = Field(default=None, max_length=10)
    minimo: Decimal | None = None
    maximo: Decimal | None = None


class PlanoInspecaoIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=20)
    descricao: str = Field(min_length=3, max_length=120)
    amostra_percentual: Decimal = Field(default=Decimal(10), gt=0, le=100)
    ativo: bool = True
    criterios: list[CriterioIn] = Field(min_length=1)


class EnsaioIn(BaseModel):
    criterio: str = Field(min_length=2, max_length=80)
    valor_medido: Decimal


class InspecaoIn(BaseModel):
    lote_id: int
    plano_id: int | None = None
    amostra: Decimal | None = Field(default=None, gt=0)
    recebimento_ref: str | None = Field(default=None, max_length=60)


class ResultadoInspecaoIn(BaseModel):
    ensaios: list[EnsaioIn] = Field(min_length=1)
    nao_conformidade: str | None = Field(default=None, max_length=500)


class DecisaoInspecaoIn(BaseModel):
    decisao: Literal["LIBERAR", "LIBERAR_COM_DESVIO", "REJEITAR"]
    justificativa: str | None = Field(default=None, max_length=500)


class ParametroReposicaoIn(BaseModel):
    produto_id: int
    local_id: int
    estoque_minimo: Decimal = Field(ge=0)
    estoque_maximo: Decimal = Field(gt=0)
    estoque_seguranca: Decimal = Field(default=Decimal(0), ge=0)
    ponto_pedido: Decimal | None = Field(default=None, ge=0)
    lead_time_dias: int = Field(default=7, ge=0, le=365)
    ativo: bool = True


class GerarRequisicaoIn(BaseModel):
    sugestoes: list[int] = Field(min_length=1)
    titulo: str = Field(default="Reposição de estoque", min_length=3, max_length=150)
    data_necessidade: date | None = None


class ReavaliacaoIn(BaseModel):
    produto_id: int
    local_id: int
    custo_recalculado: Decimal = Field(ge=0)
    conta_contrapartida_id: int | None = None
    competencia: date | None = None
    motivo: str = Field(min_length=10, max_length=255)


class TransferenciaItemIn(BaseModel):
    produto_id: int
    quantidade: Qtd = Field(gt=0)
    lote_id: int | None = None


class TransferenciaIn(BaseModel):
    local_origem_id: int
    filial_destino_id: int
    local_destino_id: int
    transportadora_id: int | None = None
    rota_id: int | None = None  # rota da logística entre as duas filiais
    motivo: str | None = Field(default=None, max_length=255)
    itens: list[TransferenciaItemIn] = Field(min_length=1)
