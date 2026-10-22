from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.common import Money, OrmModel, cfop_valido, so_digitos


class TipoMovimentoIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=10)
    descricao: str = Field(min_length=2, max_length=80)
    classe: Literal["COMPRA", "VENDA", "ESTOQUE"]
    tipo_parceiro: Literal["CLIENTE", "FORNECEDOR", "NENHUM"] = "CLIENTE"
    efeito_estoque: Literal["NENHUM", "ENTRADA", "SAIDA", "TRANSFERENCIA"] = "NENHUM"
    efeito_financeiro: Literal["NENHUM", "RECEBER", "PAGAR"] = "NENHUM"
    efeito_fiscal: Literal["NENHUM", "ENTRADA", "SAIDA"] = "NENHUM"
    emite_nfe: bool = False
    modelo: Literal["55", "65"] = "55"
    serie: str = Field(default="1", pattern=r"^\d{1,3}$")
    documento_terceiro: bool = False
    calcula_impostos: bool = False
    devolucao: bool = False
    tipo_origem_devolucao_id: int | None = None
    tipo_destino_id: int | None = None
    exige_aprovacao: bool = False
    verifica_credito: bool = False
    permite_estoque_negativo: bool = False
    usa_preco: Literal["VENDA", "CUSTO"] = "VENDA"
    natureza_operacao: str = Field(default="", max_length=60)
    cfop_interno: str | None = None
    cfop_interestadual: str | None = None
    natureza_id: int | None = None
    ativo: bool = True

    @field_validator("cfop_interno", "cfop_interestadual", mode="before")
    @classmethod
    def _vazio(cls, v):
        return so_digitos(v) or None

    @model_validator(mode="after")
    def _validar(self):
        erros = []
        if self.efeito_financeiro == "RECEBER" and self.tipo_parceiro != "CLIENTE" and not self.devolucao:
            erros.append("Contas a receber exige parceiro do tipo cliente")
        if self.efeito_financeiro == "PAGAR" and self.tipo_parceiro != "FORNECEDOR" and not self.devolucao:
            erros.append("Contas a pagar exige parceiro do tipo fornecedor")
        if self.emite_nfe and (self.efeito_fiscal == "NENHUM" or self.documento_terceiro):
            erros.append("Emissão de NF-e exige efeito fiscal e emissão própria")
        if self.emite_nfe and self.tipo_parceiro == "NENHUM":
            erros.append("NF-e exige destinatário")
        if self.documento_terceiro and (self.efeito_fiscal != "ENTRADA" or self.tipo_parceiro != "FORNECEDOR"):
            erros.append("Documento de terceiro é uma entrada fiscal de fornecedor")
        if self.devolucao:
            if not self.tipo_origem_devolucao_id:
                erros.append("Informe o tipo de movimento de origem da devolução")
            if not (self.cfop_interno and self.cfop_interestadual):
                erros.append("Devolução exige CFOP interno e interestadual")
            if self.tipo_destino_id:
                erros.append("Devolução não pode ser faturada")
        if self.efeito_estoque == "TRANSFERENCIA" and (self.tipo_parceiro != "NENHUM" or
                                                       self.efeito_financeiro != "NENHUM"):
            erros.append("Transferência entre locais não tem parceiro nem financeiro")
        if self.tipo_destino_id and (self.efeito_estoque, self.efeito_financeiro, self.efeito_fiscal) != (
                "NENHUM", "NENHUM", "NENHUM"):
            erros.append("Somente documentos sem efeitos (pedidos) podem ser faturados para outro tipo")
        operacao = self.efeito_fiscal if self.efeito_fiscal != "NENHUM" else None
        for nome, cfop, inter in (("interno", self.cfop_interno, False),
                                  ("interestadual", self.cfop_interestadual, True)):
            if cfop and not cfop_valido(cfop, operacao, inter):
                erros.append(f"CFOP {nome} {cfop} incompatível com a operação")
        if erros:
            raise ValueError("; ".join(erros))
        return self


class TipoMovimentoOut(TipoMovimentoIn, OrmModel):
    id: int


class ItemTabelaIn(BaseModel):
    produto_id: int
    preco: Money = Field(ge=0)


class ItemTabelaOut(ItemTabelaIn, OrmModel):
    id: int
    produto_descricao: str


class TabelaPrecoIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=10)
    descricao: str = Field(min_length=1, max_length=80)
    vigencia_inicio: date | None = None
    vigencia_fim: date | None = None
    ativa: bool = True
    itens: list[ItemTabelaIn] = []

    @model_validator(mode="after")
    def _vigencia(self):
        if self.vigencia_inicio and self.vigencia_fim and self.vigencia_fim < self.vigencia_inicio:
            raise ValueError("Fim da vigência anterior ao início")
        ids = [i.produto_id for i in self.itens]
        if len(ids) != len(set(ids)):
            raise ValueError("Produto repetido na tabela de preço")
        return self


class TabelaPrecoOut(OrmModel):
    id: int
    codigo: str
    descricao: str
    vigencia_inicio: date | None
    vigencia_fim: date | None
    ativa: bool
    itens: list[ItemTabelaOut]


class ImpostosInformados(BaseModel):
    """Valores da nota do fornecedor (entradas de terceiros); substituem o cálculo pela regra."""
    bc_icms: Money = Decimal(0)
    aliq_icms: Money = Decimal(0)
    valor_icms: Money = Decimal(0)
    bc_icms_st: Money = Decimal(0)
    valor_icms_st: Money = Decimal(0)
    aliq_ipi: Money = Decimal(0)
    valor_ipi: Money = Decimal(0)

    @model_validator(mode="after")
    def _conferir(self):
        if abs(self.bc_icms * self.aliq_icms / 100 - self.valor_icms) > Decimal("0.02"):
            raise ValueError("Valor do ICMS informado não confere com base x alíquota")
        return self


class ItemIn(BaseModel):
    produto_id: int
    quantidade: Decimal = Field(gt=0, max_digits=15, decimal_places=4)
    preco_unitario: Money | None = Field(default=None, ge=0, description="Vazio = preço da tabela/produto")
    desconto_percentual: Money = Field(default=Decimal(0), ge=0, lt=100)
    impostos: ImpostosInformados | None = None


class MovimentoIn(BaseModel):
    tipo_id: int
    data_emissao: date = Field(default_factory=date.today)
    data_entrada_saida: date | None = None
    parceiro_id: int | None = None
    vendedor_id: int | None = None
    condicao_pagamento_id: int | None = None
    tabela_preco_id: int | None = None
    natureza_id: int | None = None
    local_id: int | None = None
    local_destino_id: int | None = None
    numero: int | None = Field(default=None, ge=1, le=999999999, description="Somente documentos de terceiros")
    serie: str | None = Field(default=None, pattern=r"^\d{1,3}$")
    chave_acesso: str | None = None
    valor_frete: Money = Field(default=Decimal(0), ge=0)
    valor_seguro: Money = Field(default=Decimal(0), ge=0)
    valor_outras: Money = Field(default=Decimal(0), ge=0)
    modalidade_frete: Literal[0, 1, 2, 3, 4, 9] = 9
    observacao: str | None = Field(default=None, max_length=2000)
    itens: list[ItemIn] = Field(min_length=1, max_length=990)  # NF-e admite até 990 itens


class ItemOut(OrmModel):
    id: int
    item: int
    produto_id: int
    produto_codigo: str
    produto_descricao: str
    item_origem_id: int | None
    quantidade: Money
    quantidade_atendida: Money
    quantidade_devolvida: Money
    preco_unitario: Money
    valor_bruto: Money
    desconto_percentual: Money
    valor_desconto: Money
    valor_frete: Money
    valor_seguro: Money
    valor_outras: Money
    cfop: str | None
    cst_icms: str | None
    origem: int
    bc_icms: Money
    aliq_icms: Money
    red_bc_icms: Money
    valor_icms: Money
    credito_icms: Money
    mva_st: Money
    bc_icms_st: Money
    aliq_icms_st: Money
    valor_icms_st: Money
    cst_ipi: str | None
    aliq_ipi: Money
    valor_ipi: Money
    cst_pis: str | None
    aliq_pis: Money
    valor_pis: Money
    cst_cofins: str | None
    aliq_cofins: Money
    valor_cofins: Money
    valor_difal: Money
    valor_fcp_destino: Money
    valor_cbs: Money
    valor_ibs: Money
    valor_total: Money
    custo_unitario: Money


class MovimentoResumo(OrmModel):
    id: int
    filial_id: int
    tipo_id: int
    tipo_codigo: str
    tipo_descricao: str
    numero: int | None
    serie: str | None
    chave_acesso: str | None
    data_emissao: date
    data_entrada_saida: date
    parceiro_id: int | None
    parceiro_nome: str | None
    vendedor_id: int | None
    condicao_pagamento_id: int | None
    tabela_preco_id: int | None
    natureza_id: int | None
    local_id: int | None
    local_destino_id: int | None
    movimento_origem_id: int | None
    modalidade_frete: int
    status: str
    observacao: str | None
    valor_produtos: Money
    valor_desconto: Money
    valor_frete: Money
    valor_seguro: Money
    valor_outras: Money
    bc_icms: Money
    valor_icms: Money
    bc_icms_st: Money
    valor_icms_st: Money
    valor_ipi: Money
    valor_pis: Money
    valor_cofins: Money
    valor_difal: Money
    valor_fcp_destino: Money
    valor_cbs: Money
    valor_ibs: Money
    valor_total: Money
    valor_custo: Money
    data_conclusao: datetime | None
    status_nfe: str
    protocolo_nfe: str | None
    cstat_nfe: str | None
    motivo_nfe: str | None
    data_autorizacao: datetime | None
    data_cancelamento: datetime | None
    motivo_cancelamento: str | None


class MovimentoOut(MovimentoResumo):
    itens: list[ItemOut]


class ItemAtender(BaseModel):
    item_id: int
    quantidade: Decimal = Field(gt=0)


class AtenderIn(BaseModel):
    data: date = Field(default_factory=date.today)
    itens: list[ItemAtender] = Field(default=[], description="Vazio = todo o saldo pendente")
    # recebimento de pedido de compra: dados da nota do fornecedor
    numero: int | None = Field(default=None, ge=1, le=999999999)
    serie: str | None = Field(default=None, pattern=r"^\d{1,3}$")
    chave_acesso: str | None = None
    data_emissao: date | None = None


class CancelarIn(BaseModel):
    motivo: str = Field(min_length=15, max_length=255, description="Justificativa (15 a 255 caracteres, como na SEFAZ)")
