from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.common import Money, OrmModel
from app.modules.financeiro.models import FORMAS_PAGAMENTO

FormaPagamento = Literal[FORMAS_PAGAMENTO]  # type: ignore[valid-type]


class TipoDocumentoIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=10)
    descricao: str = Field(min_length=2, max_length=80)
    aplicacao: Literal["PAGAR", "RECEBER", "AMBOS"] = "AMBOS"
    ativo: bool = True


class TipoDocumentoOut(TipoDocumentoIn, OrmModel):
    id: int


class ParametroFinanceiroIn(BaseModel):
    juros_mes_padrao: Money = Field(default=Decimal(0), ge=0, le=100)
    multa_padrao: Money = Field(default=Decimal(0), ge=0, le=100)
    dias_carencia_padrao: int = Field(default=0, ge=0, le=365)
    calcula_encargos: bool = True
    fluxo_por_previsao: bool = True
    contabiliza_baixa_por: Literal["DATA_BAIXA", "DATA_ATUAL"] = "DATA_BAIXA"
    permite_baixa_futura: bool = False
    exige_natureza: bool = False
    aprova_estorno: bool = False
    aprova_acordo: bool = False
    aprova_baixa_lote: bool = False
    aprova_titulo_acima: Money | None = Field(default=None, gt=0)
    bloquear_duplicidade: bool = False


class ContaBancariaIn(BaseModel):
    descricao: str = Field(min_length=1, max_length=80)
    filial_id: int | None = None
    tipo: Literal["CAIXA", "CONTA_CORRENTE", "APLICACAO"] = "CONTA_CORRENTE"
    codigo_banco: str | None = Field(default=None, pattern=r"^\d{3}$")
    agencia: str | None = None
    conta: str | None = None
    saldo_inicial: Money = Decimal(0)
    data_saldo_inicial: date | None = None
    conta_contabil_id: int | None = None
    ativa: bool = True

    @model_validator(mode="after")
    def _banco(self):
        if self.tipo != "CAIXA" and not (self.codigo_banco and self.agencia and self.conta):
            raise ValueError("Conta corrente/aplicação exige banco, agência e conta")
        return self


class ContaBancariaOut(ContaBancariaIn, OrmModel):
    id: int
    data_fechamento: date | None
    saldo: Money = Decimal(0)
    saldo_nao_compensado: Money = Decimal(0)


class FechamentoContaIn(BaseModel):
    data_fechamento: date | None  # None reabre todo o período


class RateioIn(BaseModel):
    centro_custo_id: int
    percentual: Money = Field(gt=0, le=100)


class TituloIn(BaseModel):
    tipo: Literal["RECEBER", "PAGAR"]
    tipo_documento_id: int | None = None
    prefixo: str = Field(default="", max_length=5)
    numero: str = Field(min_length=1, max_length=20)
    parcela: int = Field(default=1, ge=1)
    numero_bancario: str | None = Field(default=None, max_length=30)
    parceiro_id: int
    natureza_id: int | None = None
    centro_custo_id: int | None = None
    conta_prevista_id: int | None = None
    emissao: date = Field(default_factory=date.today)
    vencimento: date
    data_previsao_baixa: date | None = None
    valor: Money = Field(gt=0)
    juros_mes: Money | None = Field(default=None, ge=0, le=100)
    multa_percentual: Money | None = Field(default=None, ge=0, le=100)
    dias_carencia: int | None = Field(default=None, ge=0, le=365)
    desconto_antecipacao: Money = Field(default=Decimal(0), ge=0)
    data_limite_desconto: date | None = None
    adiantamento: bool = False
    historico: str | None = Field(default=None, max_length=200)
    rateios: list[RateioIn] = []
    confirmar_duplicidade: bool = False  # inclui mesmo com título parecido (parâmetro bloquear_duplicidade)

    @model_validator(mode="after")
    def _validar(self):
        if self.vencimento < self.emissao:
            raise ValueError("Vencimento não pode ser anterior à emissão")
        self.data_previsao_baixa = self.data_previsao_baixa or self.vencimento
        if self.data_previsao_baixa < self.emissao:
            raise ValueError("Previsão de baixa não pode ser anterior à emissão")
        if self.desconto_antecipacao >= self.valor:
            raise ValueError("Desconto de antecipação deve ser menor que o valor")
        if self.desconto_antecipacao and not self.data_limite_desconto:
            raise ValueError("Informe a data limite do desconto de antecipação")
        if self.data_limite_desconto and self.data_limite_desconto > self.vencimento:
            raise ValueError("Data limite do desconto posterior ao vencimento")
        if self.rateios:
            if sum((r.percentual for r in self.rateios), Decimal(0)) != 100:
                raise ValueError("O rateio por centro de custo deve somar 100%")
            if len({r.centro_custo_id for r in self.rateios}) != len(self.rateios):
                raise ValueError("Centro de custo repetido no rateio")
        return self


class RateioOut(OrmModel):
    centro_custo_id: int
    percentual: Money
    valor: Money


class TituloOut(OrmModel):
    id: int
    filial_id: int
    tipo: str
    tipo_documento_id: int | None
    prefixo: str
    numero: str
    parcela: int
    numero_bancario: str | None
    parceiro_id: int
    parceiro_nome: str
    natureza_id: int | None
    centro_custo_id: int | None
    conta_prevista_id: int | None
    emissao: date
    vencimento: date
    data_previsao_baixa: date
    data_baixa: date | None
    valor: Money
    saldo: Money
    valor_baixado: Money
    juros_baixados: Money
    multa_baixada: Money
    desconto_baixado: Money
    juros_mes: Money
    multa_percentual: Money
    dias_carencia: int
    desconto_antecipacao: Money
    data_limite_desconto: date | None
    adiantamento: bool
    status: str
    origem: str
    origem_id: int | None
    acordo_id: int | None
    historico: str | None
    data_cancelamento: date | None
    motivo_cancelamento: str | None


class BaixaIn(BaseModel):
    conta_bancaria_id: int
    data: date = Field(default_factory=date.today)
    data_contabilizacao: date | None = None
    forma_pagamento: FormaPagamento = "OUTROS"
    numero_documento: str | None = Field(default=None, max_length=30)
    valor: Money = Field(gt=0, description="Principal abatido do saldo do título")
    juros: Money = Field(default=Decimal(0), ge=0)
    multa: Money = Field(default=Decimal(0), ge=0)
    desconto: Money = Field(default=Decimal(0), ge=0)
    compensar: bool = Field(default=True, description="Compensa o extrato na data da baixa")
    historico: str | None = Field(default=None, max_length=200)


class BaixaOut(OrmModel):
    id: int
    titulo_id: int
    tipo: str
    forma_pagamento: str
    numero_documento: str | None
    conta_bancaria_id: int | None
    lote_id: int | None
    data: date
    data_contabilizacao: date | None
    valor: Money
    juros: Money
    multa: Money
    desconto: Money
    valor_movimento: Money
    historico: str | None
    estornada: bool
    data_estorno: date | None
    motivo_estorno: str | None


class TituloDetalhe(TituloOut):
    baixas: list[BaixaOut]
    rateios: list[RateioOut]


class EstornoIn(BaseModel):
    data: date = Field(description="Data do estorno no extrato e na contabilidade")
    motivo: str = Field(min_length=5, max_length=200)


class CancelamentoIn(BaseModel):
    motivo: str = Field(min_length=5, max_length=200)
    data: date = Field(default_factory=date.today)


class ItemLoteIn(BaseModel):
    titulo_id: int
    valor: Money | None = Field(default=None, gt=0, description="Vazio = saldo integral")
    juros: Money | None = Field(default=None, ge=0, description="Vazio = calculado pelos encargos")
    multa: Money | None = Field(default=None, ge=0)
    desconto: Money | None = Field(default=None, ge=0)


class BaixaLoteIn(BaseModel):
    conta_bancaria_id: int
    data: date = Field(default_factory=date.today)
    forma_pagamento: FormaPagamento = "OUTROS"
    numero_documento: str | None = None
    compensar: bool = True
    agrupar_extrato: bool = Field(default=False, description="Um único lançamento no extrato com o total do lote")
    itens: list[ItemLoteIn] = Field(min_length=1, max_length=1000)


class AcordoIn(BaseModel):
    titulos: list[int] = Field(min_length=1)
    data: date = Field(default_factory=date.today)
    juros: Money = Field(default=Decimal(0), ge=0)
    desconto: Money = Field(default=Decimal(0), ge=0)
    vencimentos: list[date] = Field(min_length=1, max_length=120, description="Uma data por nova parcela")
    observacao: str | None = Field(default=None, max_length=250)


class MovimentoIn(BaseModel):
    conta_bancaria_id: int
    data: date = Field(default_factory=date.today)
    tipo: Literal["CREDITO", "DEBITO"]
    valor: Money = Field(gt=0)
    historico: str = Field(min_length=1, max_length=200)
    numero_documento: str | None = Field(default=None, max_length=30)
    natureza_id: int | None = None
    compensado: bool = True
    conta_contabil_id: int | None = Field(default=None, description="Contrapartida contábil (opcional)")


class MovimentoOut(OrmModel):
    id: int
    conta_bancaria_id: int
    data: date
    tipo: str
    valor: Money
    historico: str
    numero_documento: str | None
    natureza_id: int | None
    origem: str
    baixa_id: int | None
    lote_id: int | None
    estorno_de_id: int | None
    estornado: bool
    compensado: bool
    data_compensacao: date | None
    conciliado: bool


class CompensacaoIn(BaseModel):
    compensado: bool
    data_compensacao: date | None = None


class TransferenciaIn(BaseModel):
    conta_origem_id: int
    conta_destino_id: int
    data: date = Field(default_factory=date.today)
    valor: Money = Field(gt=0)
    historico: str | None = None

    @model_validator(mode="after")
    def _contas(self):
        if self.conta_origem_id == self.conta_destino_id:
            raise ValueError("Conta de origem e destino devem ser diferentes")
        return self


class FluxoDia(BaseModel):
    data: date
    receber: Money
    pagar: Money
    saldo: Money


class FluxoCaixa(BaseModel):
    saldo_atual: Money
    nao_compensado: Money
    atrasado_receber: Money
    atrasado_pagar: Money
    dias: list[FluxoDia]
