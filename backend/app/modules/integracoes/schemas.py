"""Contratos das integrações. As rotas inbound usam exatamente o JSON do briefing (camelCase)."""
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.common import Money, OrmModel


# ---- cadastro ----------------------------------------------------------------------

class SistemaIn(BaseModel):
    codigo: str = Field(min_length=2, max_length=30, pattern=r"^[A-Za-z0-9_.-]+$")
    nome: str = Field(min_length=2, max_length=120)
    tipo: Literal["ERP", "CRM", "FISCAL", "RH", "BANCO", "OUTRO"] = "OUTRO"
    responsavel: str | None = Field(default=None, max_length=120)
    observacao: str | None = None
    ativo: bool = True


class SistemaOut(SistemaIn, OrmModel):
    id: int


class ChaveApiIn(BaseModel):
    sistema_id: int
    nome: str = Field(min_length=2, max_length=80)
    escopos: list[str] = Field(min_length=1, description="operações autorizadas, ou ['*']")
    filial_id: int | None = None
    ip_allowlist: str | None = Field(default=None, max_length=300)
    vigencia_inicio: date | None = None
    vigencia_fim: date | None = None
    limite_por_minuto: int = Field(default=120, ge=1, le=10000)

    @model_validator(mode="after")
    def _vigencia(self):
        if self.vigencia_inicio and self.vigencia_fim and self.vigencia_fim < self.vigencia_inicio:
            raise ValueError("Fim da vigência anterior ao início")
        return self


class ChaveApiOut(OrmModel):
    id: int
    sistema_id: int
    nome: str
    prefixo: str
    coligada_id: int
    filial_id: int | None
    escopos: str
    ip_allowlist: str | None
    vigencia_inicio: date | None
    vigencia_fim: date | None
    limite_por_minuto: int
    ultimo_uso: datetime | None
    ativa: bool
    revogada_em: datetime | None


class ChaveCriadaOut(BaseModel):
    chave: ChaveApiOut
    credencial: str = Field(description="Mostrada uma única vez; o ERP guarda apenas o hash")


class WebhookIn(BaseModel):
    sistema_id: int
    url: str = Field(min_length=8, max_length=300, pattern=r"^https://")
    eventos: list[str] = Field(min_length=1, description="tipos assinados, ou ['*']")
    segredo: str = Field(min_length=12, max_length=120)
    timeout_segundos: int = Field(default=10, ge=1, le=120)
    max_tentativas: int = Field(default=5, ge=1, le=20)
    ativa: bool = True


class WebhookOut(OrmModel):
    id: int
    sistema_id: int
    url: str
    eventos: str
    timeout_segundos: int
    max_tentativas: int
    ativa: bool


class OperacaoOut(OrmModel):
    id: int
    sistema_id: int
    coligada_id: int
    tipo: str
    idempotency_key: str
    external_id: str | None
    correlation_id: str
    estado: str
    documento_tipo: str | None
    documento_id: int | None
    documento_ids: str | None
    resultado: str | None
    erro: str | None
    tentativas: int
    duracao_ms: int | None
    recebida_em: datetime
    concluida_em: datetime | None


class EventoSaidaOut(OrmModel):
    id: int
    tipo: str
    chave_agregado: str
    payload: str
    estado: str
    tentativas: int
    proxima_tentativa: datetime | None
    ultima_resposta: str | None
    criado_em: datetime
    entregue_em: datetime | None


class ReferenciaIn(BaseModel):
    sistema_id: int
    entidade: str = Field(min_length=2, max_length=30)
    id_externo: str = Field(min_length=1, max_length=80)
    registro_id: int


class ReferenciaOut(ReferenciaIn, OrmModel):
    id: int
    criado_em: datetime


class ConciliacaoIn(BaseModel):
    sistema_id: int
    entidade: str
    ids_externos: list[str] = Field(max_length=5000)


# ---- contratos inbound (ERP-0330 e ERP-0331) ---------------------------------------

class ParcelaApiIn(BaseModel):
    numero: int = Field(ge=1, le=999)
    vencimento: date
    valor: Money = Field(gt=0)


class RateioApiIn(BaseModel):
    centroCustoId: str
    percentual: Money = Field(gt=0, le=100)


class AprovacaoOrigemIn(BaseModel):
    referencia: str | None = Field(default=None, max_length=60)
    evidenciaUrl: str | None = Field(default=None, max_length=300)


class TituloInboundIn(BaseModel):
    """Contrato do briefing: cria um título a pagar/receber a partir de um sistema externo."""
    model_config = ConfigDict(populate_by_name=True)

    externalId: str = Field(min_length=1, max_length=80)
    sistemaOrigem: str | None = Field(default=None, max_length=60)
    empresaId: str | None = Field(default=None, max_length=40)
    filialId: str = Field(min_length=1, max_length=40)
    tipo: Literal["PAGAR", "RECEBER"] = "PAGAR"
    fornecedorId: str | None = Field(default=None, max_length=80)
    clienteId: str | None = Field(default=None, max_length=80)
    documento: str = Field(min_length=1, max_length=20)
    tipoDocumento: str | None = Field(default=None, max_length=10)
    dataEmissao: date = Field(default_factory=date.today)
    naturezaId: str | None = Field(default=None, max_length=30)
    centroCustoId: str | None = Field(default=None, max_length=30)
    competencia: date | None = None
    moeda: str = Field(default="BRL", pattern=r"^[A-Z]{3}$")
    valorOriginal: Money = Field(gt=0)
    historico: str | None = Field(default=None, max_length=200)
    parcelas: list[ParcelaApiIn] = Field(default_factory=list, max_length=360)
    rateios: list[RateioApiIn] = Field(default_factory=list, max_length=50)
    aprovacaoOrigem: AprovacaoOrigemIn | None = None

    @model_validator(mode="after")
    def _validar(self):
        if self.moeda != "BRL":
            raise ValueError("Somente BRL é aceito nesta versão da API")
        if not self.parcelas:
            raise ValueError("Informe ao menos uma parcela com vencimento e valor")
        if len({p.numero for p in self.parcelas}) != len(self.parcelas):
            raise ValueError("Número de parcela repetido")
        soma = sum((p.valor for p in self.parcelas), Decimal(0))
        if soma != self.valorOriginal:
            raise ValueError(f"Soma das parcelas ({soma}) diferente do valor original ({self.valorOriginal})")
        if any(p.vencimento < self.dataEmissao for p in self.parcelas):
            raise ValueError("Parcela com vencimento anterior à emissão")
        if self.rateios and sum((r.percentual for r in self.rateios), Decimal(0)) != 100:
            raise ValueError("O rateio deve somar 100%")
        if self.tipo == "PAGAR" and not self.fornecedorId:
            raise ValueError("Título a pagar exige fornecedorId")
        if self.tipo == "RECEBER" and not self.clienteId:
            raise ValueError("Título a receber exige clienteId")
        return self

    @property
    def parceiro_externo(self) -> str:
        return (self.fornecedorId if self.tipo == "PAGAR" else self.clienteId) or ""


class ItemRequisicaoApiIn(BaseModel):
    skuExterno: str | None = Field(default=None, max_length=60)
    descricao: str = Field(min_length=2, max_length=200)
    quantidade: Money = Field(gt=0)
    unidade: str = Field(default="UN", max_length=6)
    precoEstimado: Money = Field(default=Decimal(0), ge=0)


class RequisicaoInboundIn(BaseModel):
    """Contrato do briefing para compras: a necessidade entra como requisição, não como pedido."""
    requestExternalId: str = Field(min_length=1, max_length=80)
    sistemaOrigem: str | None = Field(default=None, max_length=60)
    filialId: str = Field(min_length=1, max_length=40)
    solicitanteExternoId: str | None = Field(default=None, max_length=80)
    titulo: str = Field(min_length=2, max_length=150)
    categoria: str | None = Field(default=None, max_length=80)
    dataNecessidade: date | None = None
    urgente: bool = False
    justificativa: str | None = None
    centroCustoId: str | None = Field(default=None, max_length=30)
    itens: list[ItemRequisicaoApiIn] = Field(min_length=1, max_length=200)


class SolicitacaoPagamentoInboundIn(BaseModel):
    """Solicitação de pagamento vinda de outro sistema: entra no portal e segue a alçada; só vira título aprovada."""
    model_config = ConfigDict(populate_by_name=True)

    externalId: str = Field(min_length=1, max_length=80)
    filialId: str = Field(min_length=1, max_length=40)
    fornecedorId: str = Field(min_length=1, max_length=80, description="CNPJ/CPF, id externo mapeado ou id interno")
    documento: str = Field(min_length=1, max_length=30, description="Número da fatura/nota a pagar")
    descricao: str = Field(min_length=3, max_length=150)
    justificativa: str = Field(min_length=10)
    valor: Money = Field(gt=0)
    vencimento: date
    naturezaId: str = Field(min_length=1, max_length=30)
    centroCustoId: str | None = Field(default=None, max_length=30)
    comprovante: str = Field(min_length=3, max_length=255, description="URL ou referência do documento")
    prioridade: Literal["NORMAL", "URGENTE", "EMERGENCIA"] = "NORMAL"
    motivoUrgencia: str | None = Field(default=None, max_length=255)
    solicitante: str | None = Field(default=None, max_length=120, description="Quem pediu no sistema de origem")
    moeda: str = Field(default="BRL", pattern=r"^BRL$")
