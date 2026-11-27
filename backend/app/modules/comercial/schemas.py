"""Entradas validadas do módulo comercial (Pydantic). As regras de negócio ficam no serviço."""
from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, model_validator

COMPETENCIA = r"^\d{4}-(0[1-9]|1[0-2])$"
Qtd = Field(gt=0, max_digits=15, decimal_places=4)


# ---- estrutura -------------------------------------------------------------------------------------------

class CanalIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=20)
    nome: str = Field(min_length=2, max_length=80)
    tipo: Literal["LOJA", "B2B", "ECOMMERCE", "REPRESENTANTE", "INSIDE_SALES", "MARKETPLACE"] = "LOJA"
    ativo: bool = True


class MembroIn(BaseModel):
    vendedor_id: int
    papel: Literal["VENDEDOR", "LIDER"] = "VENDEDOR"


class EquipeIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=20)
    nome: str = Field(min_length=2, max_length=80)
    canal_id: int | None = None
    regiao_id: int | None = None
    gerente_id: int | None = None
    ativo: bool = True
    membros: list[MembroIn] = []


class CarteiraIn(BaseModel):
    vendedor_id: int
    cliente_id: int
    inicio: date = Field(default_factory=date.today)
    motivo: str | None = Field(default=None, max_length=255)


class TransferenciaCarteiraIn(BaseModel):
    vendedor_id: int
    motivo: str = Field(min_length=5, max_length=255)


# ---- funil -----------------------------------------------------------------------------------------------

class LeadIn(BaseModel):
    nome: str = Field(min_length=2, max_length=150)
    empresa: str | None = Field(default=None, max_length=150)
    documento: str | None = Field(default=None, max_length=18)
    email: str | None = Field(default=None, max_length=160)
    telefone: str | None = Field(default=None, max_length=30)
    origem: Literal["SITE", "INDICACAO", "FEIRA", "REDES", "ARQUITETO", "LOJA", "OUTRO"] = "SITE"
    canal_id: int | None = None
    vendedor_id: int | None = None
    cliente_id: int | None = None
    interesse: str | None = Field(default=None, max_length=255)
    valor_estimado: Decimal = Field(default=Decimal(0), ge=0)
    moeda: Literal["BRL", "USD", "EUR"] = "BRL"
    data_operacao: date = Field(default_factory=date.today)
    observacao: str | None = Field(default=None, max_length=2000)


class AtividadeIn(BaseModel):
    tipo: Literal["LIGACAO", "EMAIL", "REUNIAO", "VISITA", "TAREFA", "WHATSAPP"]
    assunto: str = Field(min_length=3, max_length=160)
    data_prevista: date = Field(default_factory=date.today)
    data_realizada: date | None = None
    resultado: str | None = Field(default=None, max_length=255)
    hora_inicio: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    hora_fim: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    justificativa_sobreposicao: str | None = Field(default=None, max_length=255)


class ConcluirAtividadeIn(BaseModel):
    resultado: str = Field(min_length=3, max_length=255)
    data_realizada: date = Field(default_factory=date.today)


class MotivoIn(BaseModel):
    motivo: str = Field(min_length=5, max_length=255)


class ConverterLeadIn(BaseModel):
    cliente_id: int | None = None
    titulo: str | None = Field(default=None, max_length=150)
    data_fechamento_prevista: date | None = None


class ProdutoOportunidadeIn(BaseModel):
    produto_id: int
    quantidade: Decimal = Qtd
    preco_unitario: Decimal | None = Field(default=None, ge=0)
    desconto_percentual: Decimal = Field(default=Decimal(0), ge=0, lt=100)


class OportunidadeIn(BaseModel):
    titulo: str = Field(min_length=3, max_length=150)
    cliente_id: int
    vendedor_id: int | None = None
    equipe_id: int | None = None
    canal_id: int | None = None
    estagio_id: int | None = None
    valor_estimado: Decimal = Field(default=Decimal(0), ge=0)
    data_fechamento_prevista: date | None = None
    tabela_preco_id: int | None = None
    moeda: Literal["BRL", "USD", "EUR"] = "BRL"
    concorrente: str | None = Field(default=None, max_length=120)
    observacao: str | None = Field(default=None, max_length=2000)
    produtos: list[ProdutoOportunidadeIn] = []


class MoverIn(BaseModel):
    estagio_id: int


class GanharIn(BaseModel):
    condicao_pagamento_id: int
    tipo_movimento_id: int | None = None
    local_id: int | None = None


class PerderIn(BaseModel):
    motivo: str = Field(min_length=5, max_length=255)
    concorrente: str | None = Field(default=None, max_length=120)


class EstagioIn(BaseModel):
    nome: str = Field(min_length=2, max_length=40)
    ordem: int = Field(ge=1, le=99)
    probabilidade: Decimal = Field(ge=0, le=100)
    tipo: Literal["ABERTO", "GANHO", "PERDIDO"] = "ABERTO"
    ativo: bool = True


# ---- preço -----------------------------------------------------------------------------------------------

class PoliticaDescontoIn(BaseModel):
    nome: str = Field(min_length=3, max_length=80)
    escopo: Literal["GERAL", "PRODUTO", "GRUPO", "CANAL"] = "GERAL"
    produto_id: int | None = None
    grupo_estoque_id: int | None = None
    canal_id: int | None = None
    desconto_livre: Decimal = Field(ge=0, lt=100)
    desconto_maximo: Decimal = Field(ge=0, lt=100)
    margem_minima: Decimal | None = Field(default=None, ge=-100, lt=100)
    vigencia_inicio: date | None = None
    vigencia_fim: date | None = None
    ativo: bool = True

    @model_validator(mode="after")
    def _validar(self):
        if self.desconto_livre > self.desconto_maximo:
            raise ValueError("Desconto livre não pode passar do desconto máximo")
        if self.vigencia_inicio and self.vigencia_fim and self.vigencia_fim < self.vigencia_inicio:
            raise ValueError("Fim da vigência anterior ao início")
        exigido = {"PRODUTO": self.produto_id, "GRUPO": self.grupo_estoque_id, "CANAL": self.canal_id}
        if self.escopo != "GERAL" and not exigido[self.escopo]:
            raise ValueError(f"Escopo {self.escopo} exige o {self.escopo.lower()} da política")
        return self


class AlcadaIn(BaseModel):
    nivel: int = Field(ge=1, le=9)
    descricao: str = Field(min_length=3, max_length=80)
    ate_percentual: Decimal = Field(gt=0, lt=100)
    aprovador_id: int | None = None
    ativo: bool = True


class AvaliarDescontoIn(BaseModel):
    produto_id: int
    desconto_percentual: Decimal = Field(ge=0, lt=100)
    preco_unitario: Decimal | None = Field(default=None, ge=0)
    canal_id: int | None = None
    vendedor_id: int | None = None


class ItemOrcamentoIn(BaseModel):
    produto_id: int
    quantidade: Decimal = Qtd
    preco_tabela: Decimal | None = Field(default=None, ge=0, description="Ignorado: o preço vigente da tabela/produto é sempre buscado no servidor")
    desconto_percentual: Decimal = Field(default=Decimal(0), ge=0, lt=100)
    configuracao_id: int | None = Field(default=None, description="V10-COM-02: configuração FECHADA do configurador (preço vem dela)")


class FichaArquitetoIn(BaseModel):
    preferencias: str | None = Field(default=None, max_length=2000)
    proximo_contato: date | None = None
    autoriza_dados: bool = False


class LevarConfiguracaoIn(BaseModel):
    configuracao_id: int


class OrcamentoIn(BaseModel):
    cliente_id: int
    oportunidade_id: int | None = None
    vendedor_id: int | None = None
    canal_id: int | None = None
    tabela_preco_id: int | None = None
    condicao_pagamento_id: int | None = None
    data_operacao: date = Field(default_factory=date.today)
    validade: date
    moeda: Literal["BRL", "USD", "EUR"] = "BRL"
    valor_frete: Decimal = Field(default=Decimal(0), ge=0)
    observacao: str | None = Field(default=None, max_length=2000)
    itens: list[ItemOrcamentoIn] = Field(min_length=1, max_length=500)


class ConverterOrcamentoIn(BaseModel):
    tipo_movimento_id: int | None = None
    local_id: int | None = None


class CenarioIn(BaseModel):
    nome: str = Field(min_length=1, max_length=60)
    produto_id: int
    quantidade: Decimal = Qtd
    preco_unitario: Decimal | None = Field(default=None, ge=0, description="Vazio = tabela − desconto")
    desconto_percentual: Decimal = Field(default=Decimal(0), ge=0, lt=100)
    custo_unitario: Decimal | None = Field(default=None, ge=0, description="Vazio = custo do produto")
    aliquota_tributos: Decimal | None = Field(default=None, ge=0, lt=100)
    comissao_percentual: Decimal | None = Field(default=None, ge=0, lt=100)
    frete: Decimal = Field(default=Decimal(0), ge=0)


class SimulacaoIn(BaseModel):
    descricao: str = Field(min_length=3, max_length=150)
    cliente_id: int | None = None
    uf_destino: str | None = Field(default=None, min_length=2, max_length=2)
    canal_id: int | None = None
    tabela_preco_id: int | None = None
    vendedor_id: int | None = None
    observacao: str | None = Field(default=None, max_length=2000)
    cenarios: list[CenarioIn] = Field(min_length=1, max_length=20)


class MetaIn(BaseModel):
    competencia: str = Field(pattern=COMPETENCIA)
    vendedor_id: int | None = None
    equipe_id: int | None = None
    indicador: Literal["FATURAMENTO", "MARGEM", "PEDIDOS", "NOVOS_CLIENTES"] = "FATURAMENTO"
    valor_meta: Decimal = Field(gt=0)
    observacao: str | None = Field(default=None, max_length=255)


# ---- operação --------------------------------------------------------------------------------------------

class ReservaIn(BaseModel):
    cliente_id: int
    produto_id: int
    local_id: int
    quantidade: Decimal = Qtd
    validade: date
    motivo: str | None = Field(default=None, max_length=255)


class ProrrogarIn(BaseModel):
    validade: date
    motivo: str = Field(min_length=5, max_length=255)


class ConsumirReservaIn(BaseModel):
    movimento_id: int


class SeparacaoIn(BaseModel):
    movimento_id: int
    separador: str | None = Field(default=None, max_length=120)
    observacao: str | None = Field(default=None, max_length=255)


class QuantidadeItemIn(BaseModel):
    item_id: int
    quantidade: Decimal = Field(ge=0, max_digits=15, decimal_places=4)
    divergencia: str | None = Field(default=None, max_length=255)


class ApontarSeparacaoIn(BaseModel):
    separador: str | None = Field(default=None, max_length=120)
    itens: list[QuantidadeItemIn] = Field(min_length=1)


class ConferirSeparacaoIn(BaseModel):
    conferente: str = Field(min_length=2, max_length=120)
    itens: list[QuantidadeItemIn] = Field(min_length=1)


class FaturarAgrupadoIn(BaseModel):
    pedidos: list[int] = Field(min_length=2, max_length=50)
    data: date = Field(default_factory=date.today)


class NotaCargaIn(BaseModel):
    nota_id: int
    volumes: int = Field(default=1, ge=1, le=9999)
    peso: Decimal | None = Field(default=None, ge=0, description="Vazio = peso bruto dos produtos")


class CargaIn(BaseModel):
    data_prevista: date
    transportadora_id: int | None = None
    veiculo: str | None = Field(default=None, max_length=20)
    motorista: str | None = Field(default=None, max_length=120)
    capacidade_kg: Decimal | None = Field(default=None, gt=0)
    observacao: str | None = Field(default=None, max_length=255)
    notas: list[NotaCargaIn] = Field(min_length=1, max_length=200)


class ConferenciaCargaIn(BaseModel):
    nota_id: int
    volumes_conferidos: int = Field(ge=0)


class ExpedirIn(BaseModel):
    lacre: str | None = Field(default=None, max_length=30)
    conferencias: list[ConferenciaCargaIn] = []


class EntregaIn(BaseModel):
    nota_id: int
    recebedor: str = Field(min_length=2, max_length=120)
    ocorrencia: str | None = Field(default=None, max_length=255)


class ItemTrocaIn(BaseModel):
    item_origem_id: int
    quantidade: Decimal = Qtd
    produto_novo_id: int
    quantidade_nova: Decimal = Qtd
    preco_novo: Decimal | None = Field(default=None, gt=0, description="Vazio = preço de venda do produto novo")


class TrocaIn(BaseModel):
    nota_origem_id: int
    motivo: str = Field(min_length=5, max_length=255)
    observacao: str | None = Field(default=None, max_length=255)
    itens: list[ItemTrocaIn] = Field(min_length=1, max_length=100)


class ContratoIn(BaseModel):
    cliente_id: int
    formalizacao_id: int | None = None
    objeto: str = Field(min_length=5, max_length=255)
    valor_mensal: Decimal = Field(gt=0)
    inicio: date
    fim: date
    indice: Literal["IPCA", "IGPM", "INPC", "FIXO", "NENHUM"] = "IPCA"
    percentual_fixo: Decimal | None = Field(default=None, ge=0, lt=100)
    periodicidade_meses: int = Field(default=12, ge=1, le=60)
    renovacao_automatica: bool = False
    prazo_renovacao_meses: int = Field(default=12, ge=1, le=120)
    aviso_previo_dias: int = Field(default=30, ge=0, le=365)

    @model_validator(mode="after")
    def _validar(self):
        if self.fim <= self.inicio:
            raise ValueError("Fim do contrato deve ser posterior ao início")
        if self.indice == "FIXO" and self.percentual_fixo is None:
            raise ValueError("Reajuste fixo exige o percentual")
        return self


class ReajusteIn(BaseModel):
    data: date = Field(default_factory=date.today)
    percentual: Decimal | None = Field(default=None, ge=-50, le=100,
                                       description="Vazio = índice acumulado do período (Tesouraria → Índices)")
    justificativa: str | None = Field(default=None, max_length=255)


class RenovarIn(BaseModel):
    valor_mensal: Decimal | None = Field(default=None, gt=0)
    meses: int | None = Field(default=None, ge=1, le=120)


class PoliticaGarantiaIn(BaseModel):
    produto_id: int | None = None
    grupo_estoque_id: int | None = None
    prazo_dias: int = Field(ge=1, le=3650)
    base: Literal["EMISSAO", "ENTREGA"] = "EMISSAO"
    cobertura: str = Field(min_length=5, max_length=2000)
    exclusoes: str | None = Field(default=None, max_length=2000)
    ativo: bool = True

    @model_validator(mode="after")
    def _validar(self):
        if bool(self.produto_id) == bool(self.grupo_estoque_id):
            raise ValueError("Informe o produto ou o grupo de estoque (um dos dois)")
        return self


class GerarGarantiasIn(BaseModel):
    nota_id: int


class AcionarGarantiaIn(BaseModel):
    problema: str = Field(min_length=5, max_length=500)
    data: date = Field(default_factory=date.today)


# ---- comissões e catálogo --------------------------------------------------------------------------------

class ApurarComissoesIn(BaseModel):
    competencia: str = Field(pattern=COMPETENCIA)


class PagarComissoesIn(BaseModel):
    lancamentos: list[int] = Field(min_length=1)
    favorecido_id: int
    vencimento: date


class AjusteComissaoIn(BaseModel):
    competencia: str = Field(pattern=COMPETENCIA)
    vendedor_id: int
    valor: Decimal
    motivo: str = Field(min_length=5, max_length=60)


class ItemCatalogoIn(BaseModel):
    produto_id: int
    preco: Decimal | None = Field(default=None, gt=0)
    quantidade_minima: Decimal = Field(default=Decimal(1), gt=0)
    multiplo: Decimal = Field(default=Decimal(1), gt=0)
    destaque: bool = False
    ativo: bool = True


class CatalogoIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=20)
    nome: str = Field(min_length=3, max_length=120)
    canal_id: int | None = None
    tabela_preco_id: int | None = None
    condicao_pagamento_id: int | None = None
    vigencia_inicio: date | None = None
    vigencia_fim: date | None = None
    pedido_minimo: Decimal = Field(default=Decimal(0), ge=0)
    itens: list[ItemCatalogoIn] = []
    clientes: list[int] = []


class ItemPedidoB2BIn(BaseModel):
    produto_id: int
    quantidade: Decimal = Qtd


class PedidoB2BIn(BaseModel):
    cliente_id: int
    itens: list[ItemPedidoB2BIn] = Field(min_length=1, max_length=500)
