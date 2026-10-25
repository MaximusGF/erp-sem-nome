"""Schemas das compras (requisições, alçadas, cotações, ordens de compra)."""
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from app.common import Money, OrmModel


# ---- Alçadas de aprovação ----------------------------------------------------

class AlcadaIn(BaseModel):
    ordem: int = Field(ge=1, le=20)
    descricao: str = Field(min_length=2, max_length=80)
    valor_minimo: Money = Field(default=Decimal(0), ge=0)
    perfil_id: int | None = None
    aprovador_id: int | None = None
    ativo: bool = True
    quorum: int = Field(default=1, ge=1, le=10)
    substituto_id: int | None = None
    substituto_ate: date | None = None


class AlcadaOut(AlcadaIn, OrmModel):
    id: int
    coligada_id: int


# ---- Requisição --------------------------------------------------------------

class RequisicaoItemIn(BaseModel):
    produto_id: int | None = None
    descricao: str = Field(min_length=1, max_length=200)
    unidade: str = Field(default="UN", min_length=1, max_length=6)
    quantidade: Money = Field(gt=0)
    valor_estimado: Money = Field(default=Decimal(0), ge=0)


class RequisicaoIn(BaseModel):
    titulo: str = Field(min_length=2, max_length=150)
    setor: str | None = Field(default=None, max_length=80)
    categoria: str | None = Field(default=None, max_length=80)
    justificativa: str | None = None
    urgente: bool = False
    data_necessidade: date | None = None
    observacao: str | None = None
    prioridade: Literal["BAIXA", "MEDIA", "ALTA", "URGENTE"] = "MEDIA"
    tipo_necessidade: Literal["MATERIAL", "SERVICO", "ATIVO"] = "MATERIAL"
    modalidade: Literal["SPOT", "CONTRATO"] = "SPOT"
    categoria_id: int | None = None
    centro_custo_id: int | None = None
    natureza_id: int | None = None
    comprador_id: int | None = None
    itens: list[RequisicaoItemIn] = Field(min_length=1)


class DecisaoIn(BaseModel):
    observacao: str | None = Field(default=None, max_length=255)


class CancelamentoIn(BaseModel):
    motivo: str = Field(min_length=2, max_length=255)


# ---- Cotação -----------------------------------------------------------------

class CotacaoItemIn(BaseModel):
    requisicao_item_id: int
    preco_unitario: Money = Field(ge=0)
    aliquota_ipi: Decimal = Field(default=Decimal(0), ge=0, le=100)
    aliquota_icms: Decimal = Field(default=Decimal(0), ge=0, le=100)


class CotacaoIn(BaseModel):
    fornecedor_id: int
    condicao_pagamento_id: int | None = None
    prazo_entrega_dias: int = Field(default=0, ge=0, le=3650)
    valor_frete: Money = Field(default=Decimal(0), ge=0)
    observacao: str | None = Field(default=None, max_length=255)
    validade: date | None = None
    moeda: str = Field(default="BRL", min_length=3, max_length=3)
    forma_pagamento: str | None = Field(default=None, max_length=40)
    condicoes_garantia: str | None = Field(default=None, max_length=255)
    itens: list[CotacaoItemIn] = Field(min_length=1)


# ---- Ordem de compra ---------------------------------------------------------

class EmitirOrdemIn(BaseModel):
    data_emissao: date | None = None  # vazio = hoje
    natureza_id: int | None = None
    condicao_pagamento_id: int | None = None  # vazio = a da cotação vencedora
    gerar_titulo: bool = True  # False = o título sai da nota conferida em três vias
    local_id: int | None = None  # almoxarifado de entrega
    taxa_cambio: Decimal | None = Field(default=None, gt=0)  # proposta em moeda estrangeira


# ---- Saídas ------------------------------------------------------------------

class RequisicaoItemOut(OrmModel):
    id: int
    item: int
    produto_id: int | None
    descricao: str
    unidade: str
    quantidade: Money
    valor_estimado: Money
    quantidade_atendida_estoque: Money = Decimal(0)
    origem_requisicao_id: int | None = None


class RequisicaoAprovacaoOut(OrmModel):
    ordem: int
    descricao: str
    decisao: str
    usuario_id: int | None
    data_hora: datetime | None
    observacao: str | None


class VotoOut(OrmModel):
    ordem: int
    usuario_id: int
    substituindo_id: int | None
    decisao: str
    parecer: str | None
    data_hora: datetime


class CotacaoItemOut(OrmModel):
    id: int
    requisicao_item_id: int
    preco_unitario: Money
    valor_total: Money
    aliquota_ipi: Decimal = Decimal(0)
    aliquota_icms: Decimal = Decimal(0)
    frete_alocado: Money = Decimal(0)
    adjudicado: bool = False


class CotacaoOut(OrmModel):
    id: int
    fornecedor_id: int
    condicao_pagamento_id: int | None
    prazo_entrega_dias: int
    valor_frete: Money
    valor_total: Money
    observacao: str | None
    vencedora: bool
    rfq_id: int | None = None
    rodada: int = 1
    tipo: str = "COTACAO"
    situacao: str = "VALIDA"
    validade: date | None = None
    moeda: str = "BRL"
    forma_pagamento: str | None = None
    condicoes_garantia: str | None = None
    arquivo_nome: str | None = None
    valor_ipi: Money = Decimal(0)
    valor_icms: Money = Decimal(0)
    itens: list[CotacaoItemOut]


class OrdemItemOut(OrmModel):
    id: int
    item: int
    requisicao_item_id: int | None
    produto_id: int | None
    descricao: str
    unidade: str
    quantidade: Money
    preco_unitario: Money
    aliquota_ipi: Decimal
    aliquota_icms: Decimal
    data_prevista: date | None
    quantidade_recebida: Money
    quantidade_aceita: Money
    quantidade_rejeitada: Money
    quantidade_faturada: Money
    quantidade_devolvida: Money
    quantidade_encerrada: Money
    saldo_pendente: Money


class OrdemCompraOut(OrmModel):
    id: int
    numero: int
    filial_id: int
    requisicao_id: int
    cotacao_id: int
    fornecedor_id: int
    condicao_pagamento_id: int | None
    natureza_id: int | None
    data_emissao: date
    valor_total: Money
    status: str
    emitida_por: int | None
    confirmacao: str = "PENDENTE"
    data_prometida: date | None = None
    local_id: int | None = None
    modalidade: str = "SPOT"
    contrato_id: int | None = None
    moeda: str = "BRL"
    taxa_cambio: Decimal = Decimal(1)
    valor_frete: Money = Decimal(0)
    valor_ipi: Money = Decimal(0)
    motivo_encerramento: str | None = None
    titulo_na_emissao: bool = False
    itens: list[OrdemItemOut] = []


class RequisicaoOut(OrmModel):
    id: int
    numero: int
    filial_id: int
    titulo: str
    setor: str | None
    categoria: str | None
    urgente: bool
    data_necessidade: date | None
    solicitante_id: int
    status: str
    nivel_atual: int
    valor_estimado: Money
    cotacao_vencedora_id: int | None
    ordem_compra_id: int | None
    prioridade: str = "MEDIA"
    tipo_necessidade: str = "MATERIAL"
    modalidade: str = "SPOT"
    categoria_id: int | None = None
    centro_custo_id: int | None = None
    natureza_id: int | None = None
    comprador_id: int | None = None
    triagem: str = "PENDENTE"
    decisao_triagem: str | None = None
    consolidada_em_id: int | None = None
    contrato_id: int | None = None


class RequisicaoDetalhe(RequisicaoOut):
    justificativa: str | None
    observacao: str | None
    motivo_reprovacao: str | None
    motivo_devolucao: str | None = None
    alternativa_atendimento: str | None = None
    itens: list[RequisicaoItemOut]
    aprovacoes: list[RequisicaoAprovacaoOut]
    votos: list[VotoOut] = []
    cotacoes: list[CotacaoOut] = []
    ordem_compra: OrdemCompraOut | None = None
    ordens: list[OrdemCompraOut] = []
