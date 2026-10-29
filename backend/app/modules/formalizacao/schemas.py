from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.common import Money, OrmModel

Fluxo = Literal["REVESTIMENTO", "PLANEJADOS", "MOBILIARIO", "DECORACAO", "METAIS", "SOB_MEDIDA"]
Origem = Literal["MANUAL", "SALESFORCE", "FOCCO", "OUTRO"]
OrigemAtendimento = Literal["ESTOQUE", "ENCOMENDA", "FABRICA", "MOSTRUARIO", "EXPOSICAO", "SERVICO"]
Setor = Literal["COMERCIAL", "FINANCEIRO", "CREDITO", "ESTOQUE", "COMPRAS", "FISCAL", "REVISAO_TECNICA",
                "LOGISTICA", "MONTAGEM", "POS_VENDA", "CADASTRO", "INTEGRACAO"]
TipoExecucao = Literal["ENTREGA", "MONTAGEM", "INSTALACAO", "ASSISTENCIA", "RETIRADA"]


class MarcaIn(BaseModel):
    codigo: str = Field(min_length=2, max_length=20, pattern=r"^[A-Z0-9_]+$")
    nome: str = Field(min_length=2, max_length=80)
    fluxo: Fluxo = "MOBILIARIO"
    coligada_id: int
    fornecedor_padrao_id: int | None = None
    sistema_origem: Origem = "MANUAL"
    exige_ambientes: bool | None = None
    exige_medicao: bool | None = None
    exige_revisao_tecnica: bool | None = None
    exige_montagem: bool | None = None
    exige_instalacao: bool | None = None
    exige_conferencia_lote: bool | None = None
    exige_medidas_item: bool | None = None
    exige_custo_para_margem: bool | None = None
    entrada_antes_da_compra: bool | None = None
    permite_mostruario: bool | None = None
    margem_minima: Money | None = Field(default=None, ge=0, le=100)
    ativo: bool = True


class MarcaOut(MarcaIn, OrmModel):
    id: int


class LojaIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=20)
    nome: str = Field(min_length=2, max_length=80)
    filial_id: int
    endereco: str | None = Field(default=None, max_length=200)
    responsavel_id: int | None = None
    ativo: bool = True


class LojaOut(LojaIn, OrmModel):
    id: int


class EspecificadorIn(BaseModel):
    parceiro_id: int
    papel: Literal["ARQUITETO", "ESPECIFICADOR", "ENGENHEIRO"] = "ESPECIFICADOR"
    percentual_indicado: Money | None = Field(default=None, ge=0, le=100)


class AmbienteIn(BaseModel):
    ordem: int = Field(default=1, ge=1, le=999)
    nome: str = Field(min_length=1, max_length=80)
    area_m2: Money | None = Field(default=None, gt=0)
    marca_id: int | None = None
    observacao: str | None = Field(default=None, max_length=255)


class DossieIn(BaseModel):
    cliente_id: int
    nome_projeto: str = Field(min_length=3, max_length=150)
    tipo_projeto: Literal["RESIDENCIAL", "CORPORATIVO", "REFORMA", "OUTRO"] = "RESIDENCIAL"
    endereco_obra: str | None = Field(default=None, max_length=200)
    cidade: str | None = Field(default=None, max_length=80)
    uf: str | None = Field(default=None, min_length=2, max_length=2)
    arquiteto_id: int | None = None
    responsavel_comercial_id: int | None = None
    previsao_conclusao: date | None = None
    observacao: str | None = None
    origem: Origem = "MANUAL"
    origem_externa_id: str | None = Field(default=None, max_length=80)
    especificadores: list[EspecificadorIn] = []
    ambientes: list[AmbienteIn] = []


class ItemIn(BaseModel):
    ambiente_id: int | None = None
    produto_id: int | None = None
    descricao: str | None = Field(default=None, max_length=200)
    acabamento: str | None = Field(default=None, max_length=80)
    unidade: str | None = Field(default=None, max_length=6)
    quantidade: Money = Field(gt=0)
    quantidade_por_embalagem: Money | None = Field(default=None, gt=0)
    embalagens: Money | None = Field(default=None, gt=0)
    lote: str | None = Field(default=None, max_length=30)
    tonalidade: str | None = Field(default=None, max_length=30)
    largura_cm: Money | None = Field(default=None, gt=0)
    altura_cm: Money | None = Field(default=None, gt=0)
    profundidade_cm: Money | None = Field(default=None, gt=0)
    acionamento: str | None = Field(default=None, max_length=40)
    medidas_aprovadas: bool = False
    preco_tabela: Money | None = Field(default=None, ge=0)
    preco_negociado: Money | None = Field(default=None, ge=0)
    desconto_percentual: Money = Field(default=Decimal(0), ge=0, lt=100)
    custo_unitario: Money | None = Field(default=None, ge=0)
    tributos_estimados: Money = Field(default=Decimal(0), ge=0)
    frete_rateado: Money = Field(default=Decimal(0), ge=0)
    origem_atendimento: OrigemAtendimento = "ESTOQUE"
    fornecedor_id: int | None = None
    condicao_peca: str | None = Field(default=None, max_length=40)
    autorizacao_mostruario: str | None = Field(default=None, max_length=120)
    previsao_entrega: date | None = None
    observacao: str | None = Field(default=None, max_length=255)
    external_quote_line_id: str | None = Field(default=None, max_length=80)

    @model_validator(mode="after")
    def _validar(self):
        if not self.produto_id and not (self.descricao or "").strip():
            raise ValueError("Informe o produto do catálogo ou descreva o item")
        return self


class FormalizacaoIn(BaseModel):
    dossie_id: int
    marca_id: int
    loja_id: int | None = None
    cliente_id: int
    contratante_id: int | None = None
    responsavel_financeiro_id: int | None = None
    destinatario_id: int | None = None
    contato_obra: str | None = Field(default=None, max_length=120)
    origem: Origem = "MANUAL"
    origem_externa_id: str | None = Field(default=None, max_length=80)
    orcamento_externo_id: int | None = None
    tabela_preco_id: int | None = None
    condicao_pagamento_id: int | None = None
    valor_frete: Money = Field(default=Decimal(0), ge=0)
    valor_entrada: Money = Field(default=Decimal(0), ge=0)
    parcelas: int = Field(default=1, ge=1, le=360)
    data_necessidade: date | None = None
    previsao_entrega: date | None = None
    endereco_entrega: str | None = Field(default=None, max_length=200)
    tipo_documento: Literal["VENDA", "ADITIVO", "COMPLEMENTAR"] = "VENDA"
    observacao: str | None = None
    itens: list[ItemIn] = Field(min_length=1, max_length=500)


class ParecerIn(BaseModel):
    parecer: str | None = Field(default=None, max_length=255)


class LiberacaoFinanceiraIn(ParecerIn):
    entrada_confirmada: bool = False


class MotivoIn(BaseModel):
    motivo: str = Field(min_length=5, max_length=255)


class CancelamentoIn(MotivoIn):
    autorizacao: str | None = Field(default=None, max_length=120)


class MargemIn(BaseModel):
    justificativa: str = Field(min_length=10, max_length=255)


class ConferenciaIn(BaseModel):
    documentacao_ok: bool = True
    observacao: str | None = Field(default=None, max_length=255)


class ContratoIn(BaseModel):
    numero: str = Field(min_length=1, max_length=40)
    modelo: str | None = Field(default=None, max_length=60)
    sistema_dono: Literal["ERP", "FOCCO", "SALESFORCE", "OUTRO"] = "ERP"
    assinantes: str | None = Field(default=None, max_length=255)
    assinado_em: date | None = None


class AssinaturaIn(BaseModel):
    assinado_em: date | None = None


class MedicaoIn(BaseModel):
    ambiente_id: int | None = None
    data_prevista: date | None = None
    data_execucao: date | None = None
    responsavel: str | None = Field(default=None, max_length=120)
    medidas: dict | None = None
    situacao: Literal["PREVISTA", "EXECUTADA", "APROVADA", "REFEITA"] = "EXECUTADA"
    observacao: str | None = Field(default=None, max_length=255)


class RevisaoIn(BaseModel):
    situacao: Literal["APROVADA", "DIVERGENTE"]
    divergencias: str | None = Field(default=None, max_length=2000)
    valor_divergencia: Money | None = Field(default=None, ge=0)
    exige_aditivo: bool = False


class PedidoFornecedorIn(BaseModel):
    item: int = Field(ge=1)
    identificador: str | None = Field(default=None, max_length=40)  # obrigatório fora do ERP; no ERP é o nº da OC
    sistema_dono: Literal["ERP", "FOCCO", "FORNECEDOR", "OUTRO"] = "ERP"
    fornecedor_id: int | None = None
    quantidade: Money = Field(gt=0)
    previsao: date | None = None
    # pedido no ERP: vira OC de verdade pelo Compras
    condicao_pagamento_id: int | None = None
    preco_unitario: Money | None = Field(default=None, gt=0)  # sem ele, o custo unitário do item
    local_id: int | None = None


class TituloExternoIn(BaseModel):
    identificador: str = Field(min_length=1, max_length=80)
    sistema_dono: Literal["FOCCO", "SALESFORCE", "OUTRO"] = "FOCCO"
    valor: Money = Field(gt=0)
    vencimento: date | None = None


class PedidoVendaIn(BaseModel):
    tipo_movimento_id: int | None = None
    local_id: int | None = None


class AgendamentoIn(BaseModel):
    tipo: TipoExecucao = "ENTREGA"
    ambiente_id: int | None = None
    etapa: int = Field(default=1, ge=1, le=99)
    data_prevista: date | None = None
    janela: str | None = Field(default=None, max_length=40)
    prestador: str | None = Field(default=None, max_length=120)
    transportadora_id: int | None = None
    observacao: str | None = Field(default=None, max_length=255)


class ItemExecucaoIn(BaseModel):
    item: int = Field(ge=1)
    quantidade_entregue: Money = Field(gt=0)
    quantidade_aceita: Money = Field(ge=0)
    quantidade_avariada: Money = Field(default=Decimal(0), ge=0)


class ExecucaoIn(BaseModel):
    data_execucao: date | None = None
    ocorrencia: str | None = Field(default=None, max_length=255)
    evidencia: str | None = Field(default=None, max_length=255)
    itens: list[ItemExecucaoIn] = Field(min_length=1, max_length=500)


class AceiteIn(BaseModel):
    aceite_cliente: str = Field(min_length=3, max_length=120)
    evidencia: str | None = Field(default=None, max_length=255)


class PoliticaComissaoIn(BaseModel):
    marca_id: int | None = None
    papel: Literal["VENDEDOR", "GERENTE", "EQUIPE", "ESPECIFICADOR", "ARQUITETO"]
    percentual: Money = Field(gt=0, le=100)
    base_calculo: Literal["VALOR_LIQUIDO", "MARGEM"] = "VALOR_LIQUIDO"
    gatilho: Literal["FORMALIZACAO", "RECEBIMENTO", "ENTREGA"] = "FORMALIZACAO"
    margem_minima: Money | None = Field(default=None, ge=0, le=100)
    ativo: bool = True


class PoliticaComissaoOut(PoliticaComissaoIn, OrmModel):
    id: int


class ImportacaoOrcamentoIn(BaseModel):
    origem: Literal["SALESFORCE", "FOCCO", "OUTRO"]
    sistema_id: int | None = None
    payload: dict


class RascunhoDoOrcamentoIn(BaseModel):
    dossie_id: int | None = None
    loja_id: int | None = None
    condicao_pagamento_id: int | None = None


class ResolucaoPendenciaIn(BaseModel):
    resolucao: str = Field(min_length=3, max_length=255)
    devolver_para: Setor | None = None


class PendenciaIn(BaseModel):
    setor: Setor
    tipo: str = Field(min_length=3, max_length=40)
    descricao: str = Field(min_length=3, max_length=255)
    proxima_acao: str | None = Field(default=None, max_length=255)
    criticidade: Literal["BAIXA", "MEDIA", "ALTA", "CRITICA"] = "MEDIA"
    responsavel_id: int | None = None
    prazo: date | None = None
