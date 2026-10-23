"""Integrações: sistemas externos, chaves de API, idempotência, identificadores externos, outbox e webhooks.

Atlas ERP-0328 a ERP-0342. O ERP funciona como plataforma: sistemas autorizados criam documentos por API,
cada requisição é idempotente e rastreável, e os eventos de saída vão por outbox transacional — gravados na
mesma transação do documento, entregues depois, tolerando repetição e reordenação.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped

# estados da operação inbound
RECEBIDA, CONCLUIDA, PENDENTE, REJEITADA, ERRO, CONFLITO = (
    "RECEBIDA", "CONCLUIDA", "PENDENTE", "REJEITADA", "ERRO", "CONFLITO")
# estados do evento de saída (outbox)
E_PENDENTE, E_ENTREGUE, E_FALHA, E_DESCARTADO = "PENDENTE", "ENTREGUE", "FALHA", "DESCARTADO"

TIPOS_OPERACAO = ("TITULO_PAGAR", "TITULO_RECEBER", "REQUISICAO_COMPRA", "SOLICITACAO_PAGAMENTO",
                  "LANCAMENTO_CONTABIL", "EVENTO_BANCARIO")


class SistemaExterno(Timestamped, Base):
    """Aplicação que troca dados com o ERP (ERP-0329: cadastro de aplicativos clientes)."""
    __tablename__ = "int_sistemas"

    codigo: Mapped[str] = mapped_column(String(30), unique=True, index=True)
    nome: Mapped[str] = mapped_column(String(120))
    tipo: Mapped[str] = mapped_column(String(20), default="OUTRO")  # ERP | CRM | FISCAL | RH | BANCO | OUTRO
    responsavel: Mapped[str | None] = mapped_column(String(120))
    observacao: Mapped[str | None] = mapped_column(Text)
    segredo_webhook: Mapped[str | None] = mapped_column(String(120))  # HMAC dos webhooks que o sistema nos envia
    ativo: Mapped[bool] = mapped_column(default=True)


class ChaveApi(Timestamped, Base):
    """Credencial de um sistema externo, com escopo de coligada e de operações.

    O segredo não é guardado: fica só o hash. A chave é mostrada uma única vez, na criação.
    """
    __tablename__ = "int_chaves_api"

    sistema_id: Mapped[int] = mapped_column(ForeignKey("int_sistemas.id"), index=True)
    nome: Mapped[str] = mapped_column(String(80))
    prefixo: Mapped[str] = mapped_column(String(12), unique=True, index=True)
    segredo_hash: Mapped[str] = mapped_column(String(200))
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)  # isolamento por empresa
    filial_id: Mapped[int | None] = mapped_column(ForeignKey("filiais.id"))
    escopos: Mapped[str] = mapped_column(String(300), default="")  # operações autorizadas, separadas por vírgula
    ip_allowlist: Mapped[str | None] = mapped_column(String(300))
    vigencia_inicio: Mapped[date | None]
    vigencia_fim: Mapped[date | None]
    limite_por_minuto: Mapped[int] = mapped_column(default=120)
    ultimo_uso: Mapped[datetime | None] = mapped_column(DateTime)
    ativa: Mapped[bool] = mapped_column(default=True)
    revogada_em: Mapped[datetime | None] = mapped_column(DateTime)


class ReferenciaExterna(Base):
    """Ponte entre o identificador do sistema de origem e o registro interno (ERP-0315/Odoo external id).

    É o que permite reimportar e sincronizar sem duplicar: o ID externo é a chave natural da origem.
    """
    __tablename__ = "int_referencias_externas"
    __table_args__ = (UniqueConstraint("sistema_id", "entidade", "id_externo"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    sistema_id: Mapped[int] = mapped_column(ForeignKey("int_sistemas.id"), index=True)
    entidade: Mapped[str] = mapped_column(String(30), index=True)  # PARCEIRO, PRODUTO, FILIAL, CENTRO_CUSTO...
    id_externo: Mapped[str] = mapped_column(String(80), index=True)
    registro_id: Mapped[int]
    criado_em: Mapped[datetime] = mapped_column(DateTime)


class OperacaoIntegracao(Timestamped, Base):
    """Uma requisição inbound: idempotência, payload, resultado e o documento que ela criou.

    (ERP-0330/0331 contratos inbound, ERP-0334 fila, ERP-0335 monitor, ERP-0340 logs.)
    """
    __tablename__ = "int_operacoes"
    __table_args__ = (UniqueConstraint("sistema_id", "idempotency_key", name="uq_int_idempotencia"),)

    sistema_id: Mapped[int] = mapped_column(ForeignKey("int_sistemas.id"), index=True)
    chave_id: Mapped[int | None] = mapped_column(ForeignKey("int_chaves_api.id"))
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(25), index=True)
    idempotency_key: Mapped[str] = mapped_column(String(80), index=True)
    external_id: Mapped[str | None] = mapped_column(String(80), index=True)
    correlation_id: Mapped[str] = mapped_column(String(40), index=True)
    payload_hash: Mapped[str] = mapped_column(String(64))
    payload: Mapped[str] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(String(10), default=RECEBIDA, index=True)
    documento_tipo: Mapped[str | None] = mapped_column(String(40))
    documento_id: Mapped[int | None]
    documento_ids: Mapped[str | None] = mapped_column(String(300))  # quando a operação cria várias parcelas
    resultado: Mapped[str | None] = mapped_column(Text)
    erro: Mapped[str | None] = mapped_column(Text)
    tentativas: Mapped[int] = mapped_column(default=1)
    duracao_ms: Mapped[int | None]
    recebida_em: Mapped[datetime] = mapped_column(DateTime)
    concluida_em: Mapped[datetime | None] = mapped_column(DateTime)


class EventoSaida(Base):
    """Outbox: evento publicado pelo ERP, entregue aos assinantes depois (ERP-0332/0334/0336)."""
    __tablename__ = "int_eventos_saida"

    id: Mapped[int] = mapped_column(primary_key=True)
    tipo: Mapped[str] = mapped_column(String(50), index=True)  # ex.: titulo.criado, pagamento.liquidado
    chave_agregado: Mapped[str] = mapped_column(String(80), index=True)  # documento_tipo:id
    payload: Mapped[str] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(String(12), default=E_PENDENTE, index=True)
    tentativas: Mapped[int] = mapped_column(default=0)
    proxima_tentativa: Mapped[datetime | None] = mapped_column(DateTime)
    ultima_resposta: Mapped[str | None] = mapped_column(Text)
    criado_em: Mapped[datetime] = mapped_column(DateTime)
    entregue_em: Mapped[datetime | None] = mapped_column(DateTime)

    entregas: Mapped[list["EntregaWebhook"]] = relationship(cascade="all, delete-orphan", lazy="selectin")


class AssinaturaWebhook(Timestamped, Base):
    """Assinatura de eventos por um sistema externo, com HMAC e política de retentativa (ERP-0332)."""
    __tablename__ = "int_webhooks"

    sistema_id: Mapped[int] = mapped_column(ForeignKey("int_sistemas.id"), index=True)
    url: Mapped[str] = mapped_column(String(300))
    eventos: Mapped[str] = mapped_column(String(300))  # tipos assinados, separados por vírgula ("*" = todos)
    segredo: Mapped[str] = mapped_column(String(120))  # usado no HMAC da entrega
    timeout_segundos: Mapped[int] = mapped_column(default=10)
    max_tentativas: Mapped[int] = mapped_column(default=5)
    ativa: Mapped[bool] = mapped_column(default=True)


class EntregaWebhook(Base):
    """Tentativa de entrega de um evento a um assinante (ERP-0336: dead-letter e reprocessamento)."""
    __tablename__ = "int_entregas_webhook"

    id: Mapped[int] = mapped_column(primary_key=True)
    evento_id: Mapped[int] = mapped_column(ForeignKey("int_eventos_saida.id", ondelete="CASCADE"), index=True)
    assinatura_id: Mapped[int] = mapped_column(ForeignKey("int_webhooks.id"), index=True)
    tentativa: Mapped[int]
    data: Mapped[datetime] = mapped_column(DateTime)
    sucesso: Mapped[bool] = mapped_column(default=False)
    http_status: Mapped[int | None]
    resposta: Mapped[str | None] = mapped_column(Text)
    assinatura_hmac: Mapped[str | None] = mapped_column(String(80))


class WebhookRecebido(Base):
    """Evento que chegou de fora (banco/PSP/provedor), com idempotência própria (ERP-0337/0342)."""
    __tablename__ = "int_webhooks_recebidos"
    __table_args__ = (UniqueConstraint("sistema_id", "evento_externo_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    sistema_id: Mapped[int] = mapped_column(ForeignKey("int_sistemas.id"), index=True)
    evento_externo_id: Mapped[str] = mapped_column(String(80), index=True)
    tipo: Mapped[str] = mapped_column(String(50))
    assinatura_valida: Mapped[bool] = mapped_column(default=False)
    payload: Mapped[str] = mapped_column(Text)
    recebido_em: Mapped[datetime] = mapped_column(DateTime)
    processado_em: Mapped[datetime | None] = mapped_column(DateTime)
    estado: Mapped[str] = mapped_column(String(12), default=RECEBIDA)
    efeito: Mapped[str | None] = mapped_column(Text)
    valor: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))


class VersaoApi(Timestamped, Base):
    """Ciclo de vida de uma rota da API pública: ativa → depreciada (com data de desligamento) → desativada."""
    __tablename__ = "int_versoes_api"
    __table_args__ = (UniqueConstraint("metodo", "rota", name="uq_versao_api_rota"),)

    metodo: Mapped[str] = mapped_column(String(7))
    rota: Mapped[str] = mapped_column(String(200))
    versao: Mapped[str] = mapped_column(String(10), default="v1")
    estado: Mapped[str] = mapped_column(String(12), default="ATIVA")  # ATIVA | DEPRECIADA | DESATIVADA
    desligar_em: Mapped[date | None]
    substituta: Mapped[str | None] = mapped_column(String(200))
    observacao: Mapped[str | None] = mapped_column(String(255))


class MapeamentoCampo(Timestamped, Base):
    """De-para de campos de um sistema externo para o contrato do ERP, com transformação."""
    __tablename__ = "int_mapeamentos"
    __table_args__ = (UniqueConstraint("sistema_id", "entidade", "campo_destino", name="uq_mapeamento_destino"),)

    sistema_id: Mapped[int] = mapped_column(ForeignKey("int_sistemas.id"), index=True)
    entidade: Mapped[str] = mapped_column(String(30), index=True)  # TITULO_PAGAR, TITULO_RECEBER, SOLICITACAO...
    campo_origem: Mapped[str | None] = mapped_column(String(120))  # caminho no JSON de origem: a.b.c
    campo_destino: Mapped[str] = mapped_column(String(80))
    transformacao: Mapped[str] = mapped_column(String(12), default="NENHUMA")
    parametro: Mapped[str | None] = mapped_column(String(500))  # valor fixo, tabela de-para "A=1;B=2", formato
    obrigatorio: Mapped[bool] = mapped_column(default=False)
    ordem: Mapped[int] = mapped_column(default=0)
