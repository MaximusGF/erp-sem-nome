"""Entradas da gestão patrimonial (validação de forma; as regras de negócio ficam em `gestao.py`)."""
from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, model_validator

Valor = Decimal
TIPOS_CUSTO = Literal["MERCADORIA", "FRETE", "SEGURO", "IMPOSTO_NAO_RECUPERAVEL", "IMPOSTO_RECUPERAVEL", "INSTALACAO",
                      "MAO_DE_OBRA", "MATERIAL", "SERVICO", "OUTROS"]


class MotivoIn(BaseModel):
    motivo: str = Field(min_length=3, max_length=255)


class ParametrosIn(BaseModel):
    conta_contrapartida_aquisicao_id: int | None = None
    conta_obras_andamento_id: int | None = None
    conta_reserva_reavaliacao_id: int | None = None
    conta_perda_valor_id: int | None = None
    conta_receita_alienacao_id: int | None = None
    dias_alerta_seguro: int = Field(default=30, ge=0, le=365)
    exige_segregacao: bool = True


class BemInfoIn(BaseModel):
    responsavel: str | None = Field(default=None, max_length=80)
    situacao_uso: Literal["EM_USO", "OCIOSO", "EM_MANUTENCAO", "CEDIDO"] = "EM_USO"
    numero_serie: str | None = Field(default=None, max_length=60)
    observacao: str | None = Field(default=None, max_length=255)


# ---- aquisição e incorporação (ERP-0222) ---------------------------------------------------

class CustoIn(BaseModel):
    tipo: TIPOS_CUSTO
    documento: str = Field(min_length=1, max_length=60)
    data: date | None = None
    valor: Valor = Field(gt=0)
    elegivel: bool = True
    observacao: str | None = Field(default=None, max_length=200)

    @model_validator(mode="after")
    def _recuperavel(self):
        if self.tipo == "IMPOSTO_RECUPERAVEL" and self.elegivel:
            raise ValueError("Imposto recuperável não compõe o custo do bem (marque como não elegível)")
        return self


class AquisicaoIn(BaseModel):
    tipo: Literal["NOTA", "AVULSA", "OBRA"]
    descricao: str = Field(min_length=2, max_length=120)
    plaqueta: str = Field(min_length=1, max_length=16)
    quantidade: int = Field(default=1, ge=1, le=500)
    grupo_id: int
    conta_patrimonial_id: int | None = None
    fornecedor_id: int | None = None
    pedido_compra: str | None = Field(default=None, max_length=30)
    movimento_item_id: int | None = None
    nota_fiscal: str | None = Field(default=None, max_length=20)
    data_incorporacao: date
    data_inicio_depreciacao: date | None = None
    valor_residual: Valor = Field(default=Decimal(0), ge=0)
    centro_custo_id: int | None = None
    localizacao: str | None = Field(default=None, max_length=80)
    responsavel: str | None = Field(default=None, max_length=80)
    baixar_estoque: bool = False
    local_id: int | None = None
    gerar_titulo: bool = False
    vencimento: date | None = None
    observacao: str | None = None
    custos: list[CustoIn] = []

    @model_validator(mode="after")
    def _validar(self):
        if self.data_inicio_depreciacao and self.data_inicio_depreciacao < self.data_incorporacao:
            raise ValueError("Início da depreciação anterior à incorporação")
        if self.gerar_titulo and not self.vencimento:
            raise ValueError("Informe o vencimento do título a pagar")
        return self


# ---- plano de depreciação (ERP-0223) -------------------------------------------------------

class PlanoIn(BaseModel):
    bem_id: int
    natureza: Literal["DEPRECIACAO", "AMORTIZACAO", "EXAUSTAO"] = "DEPRECIACAO"
    metodo: Literal["LINEAR", "SOMA_DIGITOS", "UNIDADES"] = "LINEAR"
    data_inicio: date
    vida_util_meses: int = Field(ge=1, le=1200)
    periodicidade: Literal["MENSAL", "TRIMESTRAL", "ANUAL"] = "MENSAL"
    valor_residual: Valor = Field(default=Decimal(0), ge=0)
    unidades_totais: Valor | None = Field(default=None, gt=0)
    conta_despesa_id: int | None = None
    conta_acumulada_id: int | None = None
    livro_contabil: Literal["SOCIETARIO", "FISCAL", "GERENCIAL"] = "SOCIETARIO"
    observacao: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def _validar(self):
        if self.metodo == "UNIDADES" and not self.unidades_totais:
            raise ValueError("Método por unidades exige as unidades totais estimadas")
        if bool(self.conta_despesa_id) != bool(self.conta_acumulada_id):
            raise ValueError("Informe a conta de despesa e a conta acumulada, ou nenhuma (usa as do grupo)")
        return self


class ApontamentoIn(BaseModel):
    ano: int = Field(ge=2000, le=2100)
    mes: int = Field(ge=1, le=12)
    unidades: Valor = Field(ge=0)


# ---- transferência (ERP-0225) --------------------------------------------------------------

class TransferenciaIn(BaseModel):
    bens: list[int] = Field(min_length=1)
    data_efetiva: date
    filial_destino_id: int | None = None
    local_destino: str | None = Field(default=None, max_length=80)
    responsavel_destino: str | None = Field(default=None, max_length=80)
    centro_custo_destino_id: int | None = None
    termo_transferencia: str | None = None
    motivo: str = Field(min_length=3, max_length=255)


# ---- inventário (ERP-0226) -----------------------------------------------------------------

class InventarioIn(BaseModel):
    campanha: str = Field(min_length=2, max_length=80)
    data_corte: date
    metodo_coleta: Literal["PLAQUETA", "CODIGO_BARRAS", "QRCODE", "RFID", "MANUAL"] = "PLAQUETA"
    equipe_conferente: str = Field(min_length=2, max_length=200)
    localizacao_filtro: str | None = Field(default=None, max_length=80)
    centro_custo_id: int | None = None


class ColetaIn(BaseModel):
    tombo: str = Field(min_length=1, max_length=20)
    local_fisico: str = Field(min_length=1, max_length=80)
    avariado: bool = False
    responsavel: str | None = Field(default=None, max_length=80)
    evidencia: str | None = Field(default=None, max_length=255)
    observacao: str | None = Field(default=None, max_length=255)


class ColetasIn(BaseModel):
    coletas: list[ColetaIn] = Field(min_length=1)


class ConcluirInventarioIn(BaseModel):
    aplicar_localizacao: bool = False


# ---- ajustes e reavaliações (ERP-0227) -----------------------------------------------------

class AjusteIn(BaseModel):
    bem_id: int
    tipo_alteracao: Literal["BENFEITORIA", "REAVALIACAO", "IMPAIRMENT", "REVERSAO_IMPAIRMENT", "REVISAO_VIDA_UTIL",
                            "REVISAO_RESIDUAL"]
    data_vigencia: date
    laudo: str | None = Field(default=None, max_length=255)
    justificativa: str = Field(min_length=5)
    valor_proposto: Valor | None = Field(default=None, ge=0)
    nova_vida_util_meses: int | None = Field(default=None, ge=1, le=1200)
    novo_valor_residual: Valor | None = Field(default=None, ge=0)
    conta_contrapartida_id: int | None = None


# ---- baixa e alienação (ERP-0228) ----------------------------------------------------------

class BaixaIn(BaseModel):
    bem_id: int
    tipo_baixa: Literal["VENDA", "DOACAO", "SINISTRO", "FURTO", "PERDA", "OBSOLESCENCIA", "SUCATA"]
    data_baixa: date
    comprador_id: int | None = None
    preco_venda: Valor = Field(default=Decimal(0), ge=0)
    documento_fiscal: str | None = Field(default=None, max_length=44)
    movimento_id: int | None = None
    gerar_titulo: bool = False
    vencimento: date | None = None
    motivo: str = Field(min_length=3, max_length=255)


# ---- seguros (ERP-0230) --------------------------------------------------------------------

class CoberturaIn(BaseModel):
    bem_id: int
    valor_segurado: Valor = Field(gt=0)
    risco: str = Field(min_length=2, max_length=40)
    franquia: Valor = Field(default=Decimal(0), ge=0)


class SeguroIn(BaseModel):
    apolice: str = Field(min_length=1, max_length=30)
    seguradora: str = Field(min_length=2, max_length=120)
    seguradora_id: int | None = None
    inicio_vigencia: date
    fim_vigencia: date
    franquia: Valor = Field(default=Decimal(0), ge=0)
    premio_total: Valor = Field(gt=0)
    parcelas: int = Field(default=1, ge=1, le=12)
    cobertura: str = Field(min_length=2, max_length=200)
    beneficiario: str | None = Field(default=None, max_length=120)
    gerar_titulos: bool = False
    primeiro_vencimento: date | None = None
    coberturas: list[CoberturaIn] = Field(min_length=1)

    @model_validator(mode="after")
    def _validar(self):
        if self.fim_vigencia <= self.inicio_vigencia:
            raise ValueError("Fim da vigência deve ser posterior ao início")
        if self.gerar_titulos and not (self.seguradora_id and self.primeiro_vencimento):
            raise ValueError("Para gerar os títulos do prêmio informe a seguradora cadastrada e o 1º vencimento")
        return self


class RenovarSeguroIn(BaseModel):
    apolice: str = Field(min_length=1, max_length=30)
    premio_total: Valor | None = Field(default=None, gt=0)


# ---- manutenção do patrimônio (ERP-0229) ---------------------------------------------------

class ServicoManutencaoIn(BaseModel):
    tarefa: str = Field(min_length=2, max_length=200)
    responsavel: str = Field(min_length=2, max_length=80)
    prazo: date | None = None


class ManutencaoIn(BaseModel):
    bem_id: int
    tipo: Literal["PREVENTIVA", "CORRETIVA"]
    periodicidade: Literal["NENHUMA", "MENSAL", "BIMESTRAL", "TRIMESTRAL", "SEMESTRAL", "ANUAL"] = "NENHUMA"
    equipe: str = Field(min_length=2, max_length=120)
    data_programada: date
    pecas_previstas: str | None = None
    custo_estimado: Valor = Field(default=Decimal(0), ge=0)
    servicos: list[ServicoManutencaoIn] = Field(min_length=1)


class ExecucaoServicoIn(BaseModel):
    id: int
    status: Literal["PENDENTE", "CONCLUIDO", "CANCELADO"]
    observacao: str | None = Field(default=None, max_length=255)


class ExecucaoIn(BaseModel):
    servicos: list[ExecucaoServicoIn] = Field(min_length=1)


class ConcluirManutencaoIn(BaseModel):
    data_conclusao: date
    custo_real: Valor = Field(ge=0)
    resultado: str = Field(min_length=3)
    valor_capitalizar: Valor = Field(default=Decimal(0), ge=0)


# ---- importação de bens (caderno de importações: "patrimônio") ------------------------------

class ImportacaoIn(BaseModel):
    arquivo: str = Field(default="bens.csv", max_length=120)
    conteudo: str = Field(min_length=1)
    simular: bool = True
