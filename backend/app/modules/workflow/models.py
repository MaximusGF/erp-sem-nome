"""Workflow/BPM: processos documentais, alçadas em sequência, tarefas, delegação e trilha de auditoria.

Serviço compartilhado (Atlas ERP-0343 a ERP-0354): Financeiro, Compras, Portal, Importações e Bancário
abrem instâncias aqui em vez de cada um ter o seu motor de aprovação. A instância guarda o documento de
origem por (tipo, id) — sem FK — para que qualquer módulo possa submeter sem criar ciclo de dependência.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped

# estados da instância
EM_APROVACAO, APROVADA, REJEITADA, DEVOLVIDA, CANCELADA, SEM_ALCADA = (
    "EM_APROVACAO", "APROVADA", "REJEITADA", "DEVOLVIDA", "CANCELADA", "SEM_ALCADA")
# estados da tarefa
AGUARDANDO, PENDENTE, T_APROVADA, T_REJEITADA, T_DEVOLVIDA, ESCALONADA, T_CANCELADA = (
    "AGUARDANDO", "PENDENTE", "APROVADA", "REJEITADA", "DEVOLVIDA", "ESCALONADA", "CANCELADA")
DECISOES = ("APROVAR", "REJEITAR", "DEVOLVER")


class ProcessoWorkflow(Timestamped, Base):
    """Fluxo versionado de um tipo de documento (ERP-0343: construtor de processos)."""
    __tablename__ = "wkf_processos"
    __table_args__ = (UniqueConstraint("codigo", "versao"),)

    codigo: Mapped[str] = mapped_column(String(30), index=True)
    versao: Mapped[int] = mapped_column(default=1)
    descricao: Mapped[str] = mapped_column(String(120))
    entidade: Mapped[str] = mapped_column(String(40))  # documento que o fluxo governa (ex.: SOLICITACAO_PAGAMENTO)
    exige_motivo_rejeicao: Mapped[bool] = mapped_column(default=True)
    segregacao_solicitante: Mapped[bool] = mapped_column(default=True)  # solicitante não aprova o próprio documento
    sla_horas_padrao: Mapped[int] = mapped_column(default=48)
    escalonar_no_vencimento: Mapped[bool] = mapped_column(default=True)
    ativo: Mapped[bool] = mapped_column(default=True)

    niveis: Mapped[list["NivelAlcada"]] = relationship(
        cascade="all, delete-orphan", order_by="NivelAlcada.sequencia", lazy="selectin")


class NivelAlcada(Base):
    """Nível de aprovação do processo (ERP-0345: editor de alçadas).

    Acionado quando o valor do documento cai na faixa e o centro de custo/natureza casam (vazio = qualquer).
    A ordem de `sequencia` é a ordem da liberação, como numa release strategy.
    """
    __tablename__ = "wkf_niveis_alcada"
    __table_args__ = (UniqueConstraint("processo_id", "coligada_id", "sequencia"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    processo_id: Mapped[int] = mapped_column(ForeignKey("wkf_processos.id", ondelete="CASCADE"), index=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    sequencia: Mapped[int]
    descricao: Mapped[str] = mapped_column(String(80))
    perfil_id: Mapped[int | None] = mapped_column(ForeignKey("perfis.id"))  # qualquer usuário com o perfil decide
    aprovador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))  # ou um aprovador nominal
    valor_minimo: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_limite: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))  # vazio = sem teto
    centro_custo_id: Mapped[int | None] = mapped_column(ForeignKey("centros_custo.id"))
    natureza_id: Mapped[int | None] = mapped_column(ForeignKey("naturezas_financeiras.id"))
    sla_horas: Mapped[int | None]
    ativo: Mapped[bool] = mapped_column(default=True)


class InstanciaWorkflow(Timestamped, Base):
    """Documento em tramitação (ERP-0351: instâncias de processo)."""
    __tablename__ = "wkf_instancias"

    processo_id: Mapped[int] = mapped_column(ForeignKey("wkf_processos.id"), index=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int | None] = mapped_column(ForeignKey("filiais.id"))
    documento_tipo: Mapped[str] = mapped_column(String(40), index=True)
    documento_id: Mapped[int] = mapped_column(index=True)
    documento_numero: Mapped[str | None] = mapped_column(String(30))
    descricao: Mapped[str] = mapped_column(String(200))
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    centro_custo_id: Mapped[int | None] = mapped_column(ForeignKey("centros_custo.id"))
    natureza_id: Mapped[int | None] = mapped_column(ForeignKey("naturezas_financeiras.id"))
    estado: Mapped[str] = mapped_column(String(14), default=EM_APROVACAO, index=True)
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    sequencia_atual: Mapped[int] = mapped_column(default=0)
    aberta_em: Mapped[datetime] = mapped_column(DateTime)
    encerrada_em: Mapped[datetime | None] = mapped_column(DateTime)
    motivo: Mapped[str | None] = mapped_column(String(255))

    tarefas: Mapped[list["TarefaWorkflow"]] = relationship(
        cascade="all, delete-orphan", order_by="TarefaWorkflow.sequencia", lazy="selectin")
    eventos: Mapped[list["EventoWorkflow"]] = relationship(
        cascade="all, delete-orphan", order_by="EventoWorkflow.id", lazy="selectin")


class TarefaWorkflow(Base):
    """Uma etapa de aprovação da instância (ERP-0346/0347: central de tarefas e aprovação)."""
    __tablename__ = "wkf_tarefas"

    id: Mapped[int] = mapped_column(primary_key=True)
    instancia_id: Mapped[int] = mapped_column(ForeignKey("wkf_instancias.id", ondelete="CASCADE"), index=True)
    nivel_id: Mapped[int | None] = mapped_column(ForeignKey("wkf_niveis_alcada.id"))
    sequencia: Mapped[int]
    descricao: Mapped[str] = mapped_column(String(80))
    perfil_id: Mapped[int | None] = mapped_column(ForeignKey("perfis.id"))
    aprovador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), index=True)
    estado: Mapped[str] = mapped_column(String(10), default=AGUARDANDO, index=True)
    prazo: Mapped[datetime | None] = mapped_column(DateTime)
    decidido_em: Mapped[datetime | None] = mapped_column(DateTime)
    decidido_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    por_delegacao_de_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    comentario: Mapped[str | None] = mapped_column(String(255))
    escalonada_de_id: Mapped[int | None] = mapped_column(ForeignKey("wkf_tarefas.id"))


class EventoWorkflow(Base):
    """Trilha imutável da instância (ERP-0353): estado anterior, ação, estado posterior, autor e motivo."""
    __tablename__ = "wkf_eventos"

    id: Mapped[int] = mapped_column(primary_key=True)
    instancia_id: Mapped[int] = mapped_column(ForeignKey("wkf_instancias.id", ondelete="CASCADE"), index=True)
    tarefa_id: Mapped[int | None]
    data: Mapped[datetime] = mapped_column(DateTime)
    estado_anterior: Mapped[str | None] = mapped_column(String(14))
    acao: Mapped[str] = mapped_column(String(20))
    estado_posterior: Mapped[str] = mapped_column(String(14))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    motivo: Mapped[str | None] = mapped_column(Text)


class DelegacaoAprovacao(Timestamped, Base):
    """Substituto de um aprovador por período, com limite de valor e escopo (ERP-0348)."""
    __tablename__ = "wkf_delegacoes"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    usuario_origem_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    substituto_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    processo_id: Mapped[int | None] = mapped_column(ForeignKey("wkf_processos.id"))  # vazio = todos os processos
    inicio: Mapped[date]
    fim: Mapped[date]
    limite_valor: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    justificativa: Mapped[str] = mapped_column(String(255))
    ativa: Mapped[bool] = mapped_column(default=True)


class ExcecaoWorkflow(Timestamped, Base):
    """Override autorizado de uma regra bloqueadora, com prazo, evidência e uso registrado (ERP-0350)."""
    __tablename__ = "wkf_excecoes"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    regra: Mapped[str] = mapped_column(String(60), index=True)  # ex.: SEGREGACAO_SOLICITANTE
    documento_tipo: Mapped[str | None] = mapped_column(String(40))
    documento_id: Mapped[int | None]
    justificativa: Mapped[str] = mapped_column(Text)
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    aprovador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    validade: Mapped[date]
    limite_valor: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    evidencia: Mapped[str | None] = mapped_column(String(255))
    usada_em: Mapped[datetime | None] = mapped_column(DateTime)
    revogada: Mapped[bool] = mapped_column(default=False)
