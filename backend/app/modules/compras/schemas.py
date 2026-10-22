"""Schemas das compras improdutivas (requisições, alçadas, cotações, ordens de compra)."""
from datetime import date, datetime
from decimal import Decimal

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
    itens: list[RequisicaoItemIn] = Field(min_length=1)


class DecisaoIn(BaseModel):
    observacao: str | None = Field(default=None, max_length=255)


class CancelamentoIn(BaseModel):
    motivo: str = Field(min_length=2, max_length=255)


# ---- Cotação -----------------------------------------------------------------

class CotacaoItemIn(BaseModel):
    requisicao_item_id: int
    preco_unitario: Money = Field(ge=0)


class CotacaoIn(BaseModel):
    fornecedor_id: int
    condicao_pagamento_id: int | None = None
    prazo_entrega_dias: int = Field(default=0, ge=0, le=3650)
    valor_frete: Money = Field(default=Decimal(0), ge=0)
    observacao: str | None = Field(default=None, max_length=255)
    itens: list[CotacaoItemIn] = Field(min_length=1)


# ---- Ordem de compra ---------------------------------------------------------

class EmitirOrdemIn(BaseModel):
    data_emissao: date | None = None  # vazio = hoje
    natureza_id: int | None = None
    condicao_pagamento_id: int | None = None  # vazio = a da cotação vencedora
    gerar_titulo: bool = True


# ---- Saídas ------------------------------------------------------------------

class RequisicaoItemOut(OrmModel):
    id: int
    item: int
    produto_id: int | None
    descricao: str
    unidade: str
    quantidade: Money
    valor_estimado: Money


class RequisicaoAprovacaoOut(OrmModel):
    ordem: int
    descricao: str
    decisao: str
    usuario_id: int | None
    data_hora: datetime | None
    observacao: str | None


class CotacaoItemOut(OrmModel):
    id: int
    requisicao_item_id: int
    preco_unitario: Money
    valor_total: Money


class CotacaoOut(OrmModel):
    id: int
    fornecedor_id: int
    condicao_pagamento_id: int | None
    prazo_entrega_dias: int
    valor_frete: Money
    valor_total: Money
    observacao: str | None
    vencedora: bool
    itens: list[CotacaoItemOut]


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


class RequisicaoDetalhe(RequisicaoOut):
    justificativa: str | None
    observacao: str | None
    motivo_reprovacao: str | None
    itens: list[RequisicaoItemOut]
    aprovacoes: list[RequisicaoAprovacaoOut]
    cotacoes: list[CotacaoOut] = []
    ordem_compra: OrdemCompraOut | None = None
