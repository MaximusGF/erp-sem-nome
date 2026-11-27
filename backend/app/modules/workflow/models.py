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
    chefe_area: Mapped[bool] = mapped_column(default=False)  # ou o chefe da área de quem pede (organograma)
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
    doc_versao: Mapped[str | None] = mapped_column(String(64))  # V10-MEU-01: versão/hash do documento ao abrir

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
    # claude-2 — V10 pacote D (MEU-T02): tarefa de perfil reivindicada por uma pessoa
    reivindicada_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    reivindicada_em: Mapped[datetime | None] = mapped_column(DateTime)
    perfil_origem_id: Mapped[int | None] = mapped_column(ForeignKey("perfis.id"))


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
    # v5 IJPN-01-04: proposta -> ativa -> revogada (histórico preservado; nada é excluído depois de ativa)
    estado: Mapped[str] = mapped_column(String(9), default="ATIVA")  # PROPOSTA | ATIVA | REVOGADA
    criada_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovada_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    revogada_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    revogada_em: Mapped[datetime | None] = mapped_column(DateTime)
    motivo_revogacao: Mapped[str | None] = mapped_column(String(255))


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


# ---- máquina de estados configurável (ERP-0343, editor visual de fluxos) --------------------------

INICIAL, INTERMEDIARIO, FINAL = "INICIAL", "INTERMEDIARIO", "FINAL"


class EstadoFluxo(Base):
    """Estado de um fluxo desenhado no editor. A posição (x, y) é só do desenho."""
    __tablename__ = "wkf_estados"
    __table_args__ = (UniqueConstraint("processo_id", "codigo", name="uq_estado_fluxo"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    processo_id: Mapped[int] = mapped_column(ForeignKey("wkf_processos.id", ondelete="CASCADE"), index=True)
    codigo: Mapped[str] = mapped_column(String(30))
    nome: Mapped[str] = mapped_column(String(80))
    tipo: Mapped[str] = mapped_column(String(14), default=INTERMEDIARIO)
    responsavel_perfil_id: Mapped[int | None] = mapped_column(ForeignKey("perfis.id"))
    sla_horas: Mapped[int | None]
    x: Mapped[int] = mapped_column(default=40)
    y: Mapped[int] = mapped_column(default=40)


class TransicaoFluxo(Base):
    """Ação que leva de um estado a outro, com condição sobre os dados do documento e quem pode executá-la."""
    __tablename__ = "wkf_transicoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    processo_id: Mapped[int] = mapped_column(ForeignKey("wkf_processos.id", ondelete="CASCADE"), index=True)
    origem: Mapped[str] = mapped_column(String(30))
    destino: Mapped[str] = mapped_column(String(30))
    acao: Mapped[str] = mapped_column(String(40))
    condicao: Mapped[str | None] = mapped_column(String(255))  # ex.: "valor > 10000 e urgente == sim"
    perfil_id: Mapped[int | None] = mapped_column(ForeignKey("perfis.id"))
    exige_motivo: Mapped[bool] = mapped_column(default=False)
    formulario_id: Mapped[int | None] = mapped_column(ForeignKey("wkf_formularios.id"))


class DocumentoFluxo(Timestamped, Base):
    """Um documento governado por um fluxo desenhado: onde ele está e de onde veio."""
    __tablename__ = "wkf_documentos_fluxo"
    __table_args__ = (UniqueConstraint("documento_tipo", "documento_id", "processo_id", name="uq_documento_fluxo"),)

    processo_id: Mapped[int] = mapped_column(ForeignKey("wkf_processos.id"), index=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    documento_tipo: Mapped[str] = mapped_column(String(40), index=True)
    documento_id: Mapped[int] = mapped_column(index=True)
    estado: Mapped[str] = mapped_column(String(30))
    contexto: Mapped[str] = mapped_column(Text, default="{}")  # dados usados nas condições
    prazo: Mapped[datetime | None] = mapped_column(DateTime)
    encerrado: Mapped[bool] = mapped_column(default=False)


class PassoFluxo(Base):
    __tablename__ = "wkf_passos_fluxo"

    id: Mapped[int] = mapped_column(primary_key=True)
    documento_fluxo_id: Mapped[int] = mapped_column(ForeignKey("wkf_documentos_fluxo.id", ondelete="CASCADE"),
                                                    index=True)
    data: Mapped[datetime] = mapped_column(DateTime)
    origem: Mapped[str | None] = mapped_column(String(30))
    destino: Mapped[str] = mapped_column(String(30))
    acao: Mapped[str] = mapped_column(String(40))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    motivo: Mapped[str | None] = mapped_column(Text)
    resposta_formulario_id: Mapped[int | None] = mapped_column(ForeignKey("wkf_respostas_formulario.id"))


# ---- designer de formulários (ERP-0344) -------------------------------------------------------

class FormularioDinamico(Timestamped, Base):
    """Formulário montado no designer: campos, tipos, obrigatoriedade e listas. Versão nova a cada publicação."""
    __tablename__ = "wkf_formularios"
    __table_args__ = (UniqueConstraint("codigo", "versao", name="uq_formulario_versao"),)

    codigo: Mapped[str] = mapped_column(String(30), index=True)
    versao: Mapped[int] = mapped_column(default=1)
    nome: Mapped[str] = mapped_column(String(120))
    descricao: Mapped[str | None] = mapped_column(String(255))
    campos: Mapped[str] = mapped_column(Text)  # JSON: [{nome, rotulo, tipo, obrigatorio, opcoes, minimo, maximo}]
    ativo: Mapped[bool] = mapped_column(default=True)


class RespostaFormulario(Timestamped, Base):
    __tablename__ = "wkf_respostas_formulario"

    formulario_id: Mapped[int] = mapped_column(ForeignKey("wkf_formularios.id"), index=True)
    documento_tipo: Mapped[str | None] = mapped_column(String(40))
    documento_id: Mapped[int | None]
    dados: Mapped[str] = mapped_column(Text)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


# ---- notificações e agendador (ERP-0349, ERP-0352) ------------------------------------------------

class Notificacao(Base):
    """Aviso ao usuário (tarefa pendente, prazo vencido, documento decidido). E-mail é opcional."""
    __tablename__ = "wkf_notificacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(30))
    titulo: Mapped[str] = mapped_column(String(150))
    mensagem: Mapped[str] = mapped_column(String(500))
    link: Mapped[str | None] = mapped_column(String(200))
    criada_em: Mapped[datetime] = mapped_column(DateTime, index=True)
    lida_em: Mapped[datetime | None] = mapped_column(DateTime)
    email_enviado: Mapped[bool] = mapped_column(default=False)
    chave: Mapped[str | None] = mapped_column(String(80), index=True)  # evita repetir o mesmo aviso
    # V10 MEU-T11
    severidade: Mapped[str] = mapped_column(String(8), default="INFO")  # INFO | AVISO | CRITICA
    origem_tipo: Mapped[str | None] = mapped_column(String(30), index=True)
    origem_id: Mapped[int | None] = mapped_column(index=True)
    resolvida_em: Mapped[datetime | None] = mapped_column(DateTime)  # a origem foi resolvida: aviso encerrado


class PreferenciaNotificacao(Base):
    """V10-MEU-08: o usuário silencia um tipo de aviso ou pede resumo; aviso CRITICO nunca é silenciado."""
    __tablename__ = "wkf_preferencias_notificacao"
    __table_args__ = (UniqueConstraint("usuario_id", "tipo", "canal", name="uq_pref_notificacao"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(30))
    canal: Mapped[str] = mapped_column(String(7), default="TODOS", server_default="TODOS")
    silenciado: Mapped[bool] = mapped_column(default=False)
    resumo: Mapped[bool] = mapped_column(default=False)  # sem e-mail imediato (o aviso fica só no sino)


class ExecucaoRotina(Base):
    """Cada rodada de uma rotina agendada (escalonamento, outbox, expiração), com o resultado."""
    __tablename__ = "wkf_execucoes_rotina"

    id: Mapped[int] = mapped_column(primary_key=True)
    rotina: Mapped[str] = mapped_column(String(40), index=True)
    inicio: Mapped[datetime] = mapped_column(DateTime, index=True)
    fim: Mapped[datetime | None] = mapped_column(DateTime)
    sucesso: Mapped[bool] = mapped_column(default=False)
    origem: Mapped[str] = mapped_column(String(10), default="AGENDA")  # AGENDA | MANUAL
    resultado: Mapped[str | None] = mapped_column(Text)
    # claude-2 — V10 AUT-075: medida de eficácia estruturada
    itens_processados: Mapped[int | None]
    excecoes: Mapped[int | None]
    minutos_poupados: Mapped[float | None]
