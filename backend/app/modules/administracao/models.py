"""Administração técnica (Atlas ERP-0369 a ERP-0383): monitoramento, configurações e parâmetros, feature flags,
filas e tarefas, backup, versões, integração, storage, logs, homologação, ITSM (incidente → problema → mudança),
itens de configuração, extensões/licenças e modo de manutenção.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.config import settings
from app.database import Base, Timestamped

AMBIENTE = "PRODUCAO"


class Manutencao(Base):
    """Modo de manutenção (linha única id=1): bloqueia não administradores com 503 e a mensagem."""
    __tablename__ = "adm_manutencao"

    id: Mapped[int] = mapped_column(primary_key=True)
    ativo: Mapped[bool] = mapped_column(default=False)
    mensagem: Mapped[str] = mapped_column(String(300), default="Sistema em manutenção. Tente novamente em instantes.")
    motivo: Mapped[str | None] = mapped_column(String(300))
    inicio: Mapped[datetime | None] = mapped_column(DateTime)
    fim_previsto: Mapped[datetime | None] = mapped_column(DateTime)
    alterado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    alterado_em: Mapped[datetime | None] = mapped_column(DateTime)


# ---- saúde e banco (ERP-0369/0375) ---------------------------------------------------------------

class LimiteAlerta(Timestamped, Base):
    __tablename__ = "adm_limites_alerta"
    __table_args__ = (UniqueConstraint("servico", "metrica", name="uq_adm_limite"),)

    servico: Mapped[str] = mapped_column(String(40))
    metrica: Mapped[str] = mapped_column(String(30))
    limite: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    severidade: Mapped[str] = mapped_column(String(8), default="ALTA")  # MEDIA | ALTA | CRITICA
    ativo: Mapped[bool] = mapped_column(default=True)
    responsavel_tecnico: Mapped[str | None] = mapped_column(String(120))


class VerificacaoSaude(Base):
    __tablename__ = "adm_verificacoes_saude"

    id: Mapped[int] = mapped_column(primary_key=True)
    data_execucao: Mapped[datetime] = mapped_column(DateTime, index=True)
    status_operacional: Mapped[str] = mapped_column(String(10))  # OK | ALERTA | CRITICO
    alertas: Mapped[int] = mapped_column(default=0)
    detalhe: Mapped[str] = mapped_column(Text)  # JSON do painel no momento
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class MetricaBanco(Base):
    __tablename__ = "adm_metricas_banco"

    id: Mapped[int] = mapped_column(primary_key=True)
    data: Mapped[datetime] = mapped_column(DateTime, index=True)
    metrica: Mapped[str] = mapped_column(String(40), index=True)
    valor: Mapped[Decimal] = mapped_column(Numeric(18, 4))
    unidade: Mapped[str] = mapped_column(String(10), default="")


# ---- configurações globais e por empresa/filial (ERP-0370/0371) --------------------------------------

class Configuracao(Timestamped, Base):
    __tablename__ = "adm_configuracoes"

    chave: Mapped[str] = mapped_column(String(80), unique=True)
    descricao: Mapped[str] = mapped_column(String(255))
    modulo: Mapped[str] = mapped_column(String(30), default="GERAL")
    tipo: Mapped[str] = mapped_column(String(10))  # TEXTO | INTEIRO | DECIMAL | BOOLEANO | LISTA | JSON
    opcoes: Mapped[str | None] = mapped_column(String(500))  # LISTA: valores separados por vírgula
    escopo: Mapped[str] = mapped_column(String(8), default="GLOBAL")  # GLOBAL | COLIGADA | FILIAL
    valor_atual: Mapped[str | None] = mapped_column(Text)
    valor_padrao: Mapped[str | None] = mapped_column(Text)
    vigencia_inicio: Mapped[date | None]
    alcada_alteracao: Mapped[str] = mapped_column(String(12), default="ADMIN")  # ADMIN | RESPONSAVEL
    permite_sobrescrever: Mapped[bool] = mapped_column(default=True)  # empresa/filial podem divergir do grupo
    ambiente: Mapped[str] = mapped_column(String(12), default=AMBIENTE)
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    versao: Mapped[int] = mapped_column(default=1)

    versoes: Mapped[list["VersaoConfiguracao"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                               order_by="VersaoConfiguracao.id.desc()")


class VersaoConfiguracao(Base):
    __tablename__ = "adm_configuracao_versoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    configuracao_id: Mapped[int] = mapped_column(ForeignKey("adm_configuracoes.id", ondelete="CASCADE"), index=True)
    numero: Mapped[int]
    escopo_ref: Mapped[str] = mapped_column(String(20), default="GLOBAL")  # GLOBAL | C<id> | F<id>
    valor_anterior: Mapped[str | None] = mapped_column(Text)
    valor_novo: Mapped[str | None] = mapped_column(Text)
    autor_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    data: Mapped[datetime] = mapped_column(DateTime)
    motivo: Mapped[str] = mapped_column(String(300))


class ValorConfiguracao(Timestamped, Base):
    """Valor próprio de uma empresa (coligada) ou filial; sem ele vale o do grupo (herdado)."""
    __tablename__ = "adm_configuracao_valores"
    __table_args__ = (UniqueConstraint("configuracao_id", "coligada_id", "filial_id", "vigencia_inicio",
                                       name="uq_adm_config_valor"),)

    configuracao_id: Mapped[int] = mapped_column(ForeignKey("adm_configuracoes.id"), index=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int | None] = mapped_column(ForeignKey("filiais.id"))
    valor: Mapped[str] = mapped_column(Text)
    vigencia_inicio: Mapped[date]
    vigencia_fim: Mapped[date | None]
    motivo: Mapped[str] = mapped_column(String(300))
    ativo: Mapped[bool] = mapped_column(default=True)


# ---- feature flags (ERP-0378) ----------------------------------------------------------------------

class FeatureFlag(Timestamped, Base):
    __tablename__ = "adm_feature_flags"

    chave_feature: Mapped[str] = mapped_column(String(60), unique=True)
    descricao: Mapped[str] = mapped_column(String(255))
    modulos_afetados: Mapped[str] = mapped_column(String(200), default="")
    valor_habilitada: Mapped[bool] = mapped_column(default=False)
    percentual_rollout: Mapped[int] = mapped_column(default=0)
    data_vigencia_inicio: Mapped[date | None]
    data_vigencia_fim: Mapped[date | None]
    ambiente: Mapped[str] = mapped_column(String(12), default=AMBIENTE)
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    status: Mapped[str] = mapped_column(String(10), default="RASCUNHO", index=True)  # RASCUNHO | ATIVA | ENCERRADA

    alvos: Mapped[list["AlvoFeature"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                      order_by="AlvoFeature.id")


class AlvoFeature(Base):
    __tablename__ = "adm_feature_alvos"

    id: Mapped[int] = mapped_column(primary_key=True)
    flag_id: Mapped[int] = mapped_column(ForeignKey("adm_feature_flags.id", ondelete="CASCADE"), index=True)
    grupo: Mapped[str] = mapped_column(String(20), default="*")  # código do perfil, ADMIN ou * (todos)
    coligada_id: Mapped[int | None] = mapped_column(ForeignKey("coligadas.id"))
    habilitado: Mapped[bool] = mapped_column(default=True)


# ---- filas, tarefas e execuções (ERP-0372/0373/0374) -------------------------------------------------

class Fila(Timestamped, Base):
    __tablename__ = "adm_filas"

    nome_fila: Mapped[str] = mapped_column(String(40), unique=True)
    origem: Mapped[str] = mapped_column(String(20))  # OUTBOX | WEBHOOK_RECEBIDO | OPERACAO_API | NOTIFICACAO
    prioridade: Mapped[int] = mapped_column(default=5)
    consumidor: Mapped[str | None] = mapped_column(String(40))  # rotina do agendador que consome
    dlq_configurada: Mapped[bool] = mapped_column(default=True)
    max_tentativas: Mapped[int] = mapped_column(default=5)
    retencao: Mapped[int] = mapped_column(default=90)  # dias
    alerta_limite: Mapped[int] = mapped_column(default=100)
    ambiente: Mapped[str] = mapped_column(String(12), default=AMBIENTE)
    ativo: Mapped[bool] = mapped_column(default=True)


class TarefaAgendada(Timestamped, Base):
    """Configuração de uma rotina do agendador (ROTINAS): cron, tempo máximo, tentativas e habilitação."""
    __tablename__ = "adm_tarefas"

    nome_job: Mapped[str] = mapped_column(String(40), unique=True)
    cron: Mapped[str] = mapped_column(String(60), default="*/5 * * * *")
    timezone: Mapped[str] = mapped_column(String(40), default=lambda: settings.tz)  # fuso de operação (TZ)
    servico_executor: Mapped[str] = mapped_column(String(40), default="backend")
    parametros: Mapped[str | None] = mapped_column(Text)  # JSON
    tempo_maximo: Mapped[int] = mapped_column(default=300)  # segundos
    retry_policy: Mapped[str] = mapped_column(String(12), default="NENHUMA")  # NENHUMA | 1X | 3X
    habilitado: Mapped[bool] = mapped_column(default=True)
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    # claude-2 — V10 AUT-075: tempo padrão manual por item e linha de base mensal informada pelo gestor
    minutos_padrao_item: Mapped[float | None]
    linha_base_minutos_mes: Mapped[int | None]


class TratativaExecucao(Timestamped, Base):
    __tablename__ = "adm_execucao_tratativas"

    execucao_id: Mapped[int] = mapped_column(ForeignKey("wkf_execucoes_rotina.id"), index=True)
    status: Mapped[str] = mapped_column(String(12), default="EM_ANALISE")  # EM_ANALISE | RESOLVIDO | IGNORADO
    observacao: Mapped[str] = mapped_column(Text)
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    resolvido_em: Mapped[datetime | None] = mapped_column(DateTime)


# ---- backup (ERP-0376) -----------------------------------------------------------------------------

class PlanoBackup(Timestamped, Base):
    __tablename__ = "adm_planos_backup"

    nome: Mapped[str] = mapped_column(String(80), unique=True)
    ambiente: Mapped[str] = mapped_column(String(12), default=AMBIENTE)
    fonte_dados: Mapped[str] = mapped_column(String(200))  # banco (URL sem senha)
    frequencia: Mapped[str] = mapped_column(String(8), default="DIARIO")  # HORARIO | DIARIO | SEMANAL
    criptografia: Mapped[bool] = mapped_column(default=True)
    local_backup: Mapped[str] = mapped_column(String(300))
    retencao: Mapped[int] = mapped_column(default=30)  # dias
    rpo_horas: Mapped[int] = mapped_column(default=24)
    rto_horas: Mapped[int] = mapped_column(default=4)
    responsavel_tecnico: Mapped[str | None] = mapped_column(String(120))
    teste_restore_ultimo: Mapped[datetime | None] = mapped_column(DateTime)
    # claude-1 — produção: hora local (0–23) a partir da qual o plano DIARIO/SEMANAL roda; vazio = pelo intervalo
    hora_inicio: Mapped[int | None]
    ativo: Mapped[bool] = mapped_column(default=True)

    restauracoes: Mapped[list["Restauracao"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                             order_by="Restauracao.id.desc()")


class ExecucaoBackup(Base):
    __tablename__ = "adm_execucoes_backup"

    id: Mapped[int] = mapped_column(primary_key=True)
    plano_id: Mapped[int] = mapped_column(ForeignKey("adm_planos_backup.id"), index=True)
    inicio: Mapped[datetime] = mapped_column(DateTime, index=True)
    fim: Mapped[datetime | None] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(18))  # SUCESSO | FALHA | COMANDO_GERADO | EXPURGADO
    arquivo: Mapped[str | None] = mapped_column(String(400))
    tamanho: Mapped[int | None]
    sha256: Mapped[str | None] = mapped_column(String(64))
    comando: Mapped[str | None] = mapped_column(Text)  # comando com a senha mascarada
    mensagem: Mapped[str | None] = mapped_column(Text)
    origem: Mapped[str] = mapped_column(String(8), default="MANUAL")  # MANUAL | AGENDA


class Restauracao(Base):
    __tablename__ = "adm_restauracoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    plano_id: Mapped[int] = mapped_column(ForeignKey("adm_planos_backup.id", ondelete="CASCADE"), index=True)
    execucao_id: Mapped[int] = mapped_column(ForeignKey("adm_execucoes_backup.id"))
    data: Mapped[datetime] = mapped_column(DateTime)
    ambiente_isolado: Mapped[bool] = mapped_column(default=True)
    resultado: Mapped[str] = mapped_column(String(10))  # OK | FALHA
    detalhe: Mapped[str | None] = mapped_column(Text)
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    duracao_segundos: Mapped[int | None]


# ---- versões (ERP-0377) ------------------------------------------------------------------------------

class Release(Timestamped, Base):
    __tablename__ = "adm_releases"
    __table_args__ = (UniqueConstraint("release", "ambiente_destino", name="uq_adm_release"),)

    release: Mapped[str] = mapped_column(String(20))
    commit_hash: Mapped[str] = mapped_column(String(40))
    ambiente_destino: Mapped[str] = mapped_column(String(12))
    data_implantacao: Mapped[datetime | None] = mapped_column(DateTime)  # planejada; real ao implantar
    checklist_migracao: Mapped[str | None] = mapped_column(Text)
    plano_rollback: Mapped[str | None] = mapped_column(Text)
    solicitante_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    responsavel_aprovacao_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_em: Mapped[datetime | None] = mapped_column(DateTime)
    implantado_em: Mapped[datetime | None] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(10), default="PLANEJADA", index=True)
    # PLANEJADA | APROVADA | IMPLANTADA | REVERTIDA | CANCELADA
    observacao: Mapped[str | None] = mapped_column(Text)

    mudancas: Mapped[list["ItemRelease"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                         order_by="ItemRelease.id")


class ItemRelease(Base):
    __tablename__ = "adm_release_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    release_id: Mapped[int] = mapped_column(ForeignKey("adm_releases.id", ondelete="CASCADE"), index=True)
    item: Mapped[str] = mapped_column(String(200))
    ticket: Mapped[str | None] = mapped_column(String(40))
    tipo: Mapped[str] = mapped_column(String(10))  # FUNCAO | CORRECAO | MIGRACAO | SEGURANCA | CONFIG
    status: Mapped[str] = mapped_column(String(10), default="PRONTO")  # PRONTO | PENDENTE | REMOVIDO


# ---- parâmetros de integração (ERP-0380) ----------------------------------------------------------

class ParametroIntegracao(Timestamped, Base):
    __tablename__ = "adm_parametros_integracao"
    __table_args__ = (UniqueConstraint("sistema", "ambiente", name="uq_adm_param_integracao"),)

    sistema: Mapped[str] = mapped_column(String(60))
    sistema_externo_id: Mapped[int | None] = mapped_column(ForeignKey("int_sistemas.id"))
    endpoint: Mapped[str] = mapped_column(String(300))
    timeout: Mapped[int] = mapped_column(default=30)
    retry_max: Mapped[int] = mapped_column(default=3)
    retry_backoff_segundos: Mapped[int] = mapped_column(default=30)
    limite_rate: Mapped[int] = mapped_column(default=60)  # requisições por minuto
    cofre_credencial: Mapped[str | None] = mapped_column(String(200))
    ambiente: Mapped[str] = mapped_column(String(12), default=AMBIENTE)
    monitor_alerta: Mapped[str | None] = mapped_column(String(200))  # e-mail ou canal
    status: Mapped[str] = mapped_column(String(10), default="RASCUNHO")  # RASCUNHO | ATIVO | INATIVO
    ultimo_teste: Mapped[datetime | None] = mapped_column(DateTime)
    ultimo_teste_resultado: Mapped[str | None] = mapped_column(String(300))

    roteamentos: Mapped[list["RoteamentoIntegracao"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                                     order_by="RoteamentoIntegracao.id")


class RoteamentoIntegracao(Base):
    __tablename__ = "adm_integracao_roteamentos"

    id: Mapped[int] = mapped_column(primary_key=True)
    parametro_id: Mapped[int] = mapped_column(ForeignKey("adm_parametros_integracao.id", ondelete="CASCADE"),
                                              index=True)
    evento: Mapped[str] = mapped_column(String(60))
    destino: Mapped[str] = mapped_column(String(200))
    versao: Mapped[str] = mapped_column(String(10), default="v1")


# ---- storage e logs (ERP-0381/0382) ------------------------------------------------------------------

class RepositorioStorage(Timestamped, Base):
    __tablename__ = "adm_repositorios_storage"

    repositorio: Mapped[str] = mapped_column(String(60), unique=True)
    tipo: Mapped[str] = mapped_column(String(10), default="BANCO")  # BANCO | DISCO | OBJETO
    origem: Mapped[str] = mapped_column(String(30), default="DOCUMENTOS")  # DOCUMENTOS | BACKUPS
    criptografia: Mapped[str] = mapped_column(String(30), default="EM_REPOUSO_BANCO")
    retencao_politica: Mapped[str | None] = mapped_column(String(200))
    limite_gb: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=10)
    responsavel_tecnico: Mapped[str | None] = mapped_column(String(120))
    ambiente: Mapped[str] = mapped_column(String(12), default=AMBIENTE)
    ultima_verificacao: Mapped[datetime | None] = mapped_column(DateTime)
    ultima_verificacao_resultado: Mapped[str | None] = mapped_column(String(300))


class ConfiguracaoLog(Timestamped, Base):
    __tablename__ = "adm_config_logs"

    servico: Mapped[str] = mapped_column(String(60), unique=True)  # nome do logger Python (app, app.agendador...)
    nivel_log: Mapped[str] = mapped_column(String(8), default="INFO")
    mascaramento_pii: Mapped[bool] = mapped_column(default=True)
    destino: Mapped[str] = mapped_column(String(10), default="STDOUT")  # STDOUT | ARQUIVO | BANCO | SYSLOG
    retencao: Mapped[int] = mapped_column(default=180)  # dias
    responsavel: Mapped[str | None] = mapped_column(String(120))
    ambiente: Mapped[str] = mapped_column(String(12), default=AMBIENTE)
    aplicado_em: Mapped[datetime | None] = mapped_column(DateTime)

    indices: Mapped[list["IndiceLog"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                      order_by="IndiceLog.id")


class IndiceLog(Base):
    __tablename__ = "adm_log_indices"

    id: Mapped[int] = mapped_column(primary_key=True)
    config_id: Mapped[int] = mapped_column(ForeignKey("adm_config_logs.id", ondelete="CASCADE"), index=True)
    campo: Mapped[str] = mapped_column(String(40))
    frequencia: Mapped[str] = mapped_column(String(10), default="DIARIO")
    status: Mapped[str] = mapped_column(String(10), default="ATIVO")


# ---- homologação (ERP-0383) ----------------------------------------------------------------------------

class SuiteTeste(Timestamped, Base):
    __tablename__ = "adm_suites_teste"

    suite_testes: Mapped[str] = mapped_column(String(120))
    ambiente: Mapped[str] = mapped_column(String(12), default="HOMOLOGACAO")
    ambiente_isolado: Mapped[bool] = mapped_column(default=True)
    conjunto_dados_sinteticos: Mapped[str | None] = mapped_column(Text)  # JSON {entidade: quantidade}
    mascara_sensiveis: Mapped[bool] = mapped_column(default=True)
    criterios_aceite: Mapped[str] = mapped_column(Text)
    versao_aplicacao: Mapped[str | None] = mapped_column(String(20))
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    status: Mapped[str] = mapped_column(String(12), default="RASCUNHO", index=True)
    # RASCUNHO | EM_EXECUCAO | APROVADA | REPROVADA
    resultados: Mapped[str | None] = mapped_column(Text)
    concluida_em: Mapped[datetime | None] = mapped_column(DateTime)

    casos: Mapped[list["CasoTeste"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                    order_by="CasoTeste.id")


class CasoTeste(Base):
    __tablename__ = "adm_casos_teste"

    id: Mapped[int] = mapped_column(primary_key=True)
    suite_id: Mapped[int] = mapped_column(ForeignKey("adm_suites_teste.id", ondelete="CASCADE"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    passos: Mapped[str] = mapped_column(Text)
    esperado: Mapped[str] = mapped_column(Text)
    realizado: Mapped[str | None] = mapped_column(Text)
    resultado: Mapped[str] = mapped_column(String(8), default="PENDENTE")  # PENDENTE | OK | FALHA


# ---- ITSM leve: itens de configuração, incidentes, problemas e mudanças ---------------------------------

class ItemConfiguracao(Timestamped, Base):
    """CMDB: item de configuração (servidor, banco, aplicação, integração, certificado) e dependências."""
    __tablename__ = "adm_itens_configuracao"

    codigo: Mapped[str] = mapped_column(String(30), unique=True)
    nome: Mapped[str] = mapped_column(String(120))
    tipo: Mapped[str] = mapped_column(String(12))  # SERVIDOR | BANCO | APLICACAO | INTEGRACAO | CERTIFICADO | REDE
    ambiente: Mapped[str] = mapped_column(String(12), default=AMBIENTE)
    versao: Mapped[str | None] = mapped_column(String(40))
    criticidade: Mapped[str] = mapped_column(String(8), default="MEDIA")  # BAIXA | MEDIA | ALTA
    responsavel: Mapped[str | None] = mapped_column(String(120))
    dependencias: Mapped[str | None] = mapped_column(String(300))  # códigos separados por vírgula
    status: Mapped[str] = mapped_column(String(10), default="ATIVO")  # ATIVO | MANUTENCAO | DESATIVADO


class IncidenteTI(Timestamped, Base):
    __tablename__ = "adm_incidentes_ti"

    numero: Mapped[str] = mapped_column(String(20), unique=True)  # INC-AAAA-NNNN
    titulo: Mapped[str] = mapped_column(String(150))
    descricao: Mapped[str] = mapped_column(Text)
    item_configuracao_id: Mapped[int | None] = mapped_column(ForeignKey("adm_itens_configuracao.id"))
    impacto: Mapped[int] = mapped_column(default=3)  # 1 alto … 3 baixo
    urgencia: Mapped[int] = mapped_column(default=3)
    prioridade: Mapped[str] = mapped_column(String(2))  # P1..P4 (matriz impacto × urgência)
    prazo: Mapped[datetime] = mapped_column(DateTime)  # SLA de solução pela prioridade
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    problema_id: Mapped[int | None] = mapped_column(ForeignKey("adm_problemas.id"))
    status: Mapped[str] = mapped_column(String(14), default="ABERTO", index=True)
    # ABERTO | EM_ATENDIMENTO | RESOLVIDO | FECHADO | CANCELADO
    solucao: Mapped[str | None] = mapped_column(Text)
    resolvido_em: Mapped[datetime | None] = mapped_column(DateTime)


class Problema(Timestamped, Base):
    __tablename__ = "adm_problemas"

    numero: Mapped[str] = mapped_column(String(20), unique=True)  # PRB-AAAA-NNNN
    titulo: Mapped[str] = mapped_column(String(150))
    causa_raiz: Mapped[str | None] = mapped_column(Text)
    solucao_contorno: Mapped[str | None] = mapped_column(Text)
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    status: Mapped[str] = mapped_column(String(14), default="ABERTO", index=True)
    # ABERTO | EM_ANALISE | ERRO_CONHECIDO | RESOLVIDO | CANCELADO
    resolvido_em: Mapped[datetime | None] = mapped_column(DateTime)


class Mudanca(Timestamped, Base):
    __tablename__ = "adm_mudancas"

    numero: Mapped[str] = mapped_column(String(20), unique=True)  # MUD-AAAA-NNNN
    titulo: Mapped[str] = mapped_column(String(150))
    tipo: Mapped[str] = mapped_column(String(12), default="NORMAL")  # PADRAO | NORMAL | EMERGENCIAL
    risco: Mapped[str] = mapped_column(String(8), default="MEDIO")  # BAIXO | MEDIO | ALTO
    problema_id: Mapped[int | None] = mapped_column(ForeignKey("adm_problemas.id"))
    item_configuracao_id: Mapped[int | None] = mapped_column(ForeignKey("adm_itens_configuracao.id"))
    release_id: Mapped[int | None] = mapped_column(ForeignKey("adm_releases.id"))
    plano_implantacao: Mapped[str] = mapped_column(Text)
    plano_rollback: Mapped[str | None] = mapped_column(Text)
    janela_inicio: Mapped[datetime | None] = mapped_column(DateTime)
    janela_fim: Mapped[datetime | None] = mapped_column(DateTime)
    solicitante_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    parecer: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(12), default="RASCUNHO", index=True)
    # RASCUNHO | EM_APROVACAO | APROVADA | REPROVADA | IMPLANTADA | ENCERRADA | CANCELADA
    implantada_em: Mapped[datetime | None] = mapped_column(DateTime)
    resultado: Mapped[str | None] = mapped_column(Text)


# ---- extensões e licenças -----------------------------------------------------------------------------------

class Extensao(Timestamped, Base):
    __tablename__ = "adm_extensoes"

    codigo: Mapped[str] = mapped_column(String(40), unique=True)
    nome: Mapped[str] = mapped_column(String(120))
    tipo: Mapped[str] = mapped_column(String(12))  # MODULO | INTEGRACAO | RELATORIO | SCRIPT
    versao: Mapped[str] = mapped_column(String(20))
    versao_minima_erp: Mapped[str] = mapped_column(String(20), default="0.0.0")
    fornecedor: Mapped[str] = mapped_column(String(120))
    hash_pacote: Mapped[str | None] = mapped_column(String(64))
    licenca_tipo: Mapped[str] = mapped_column(String(12), default="SUBSCRICAO")  # PERPETUA | SUBSCRICAO | GRATUITA
    licenca_chave_hash: Mapped[str | None] = mapped_column(String(64))
    licenca_validade: Mapped[date | None]
    usuarios_max: Mapped[int | None]
    status: Mapped[str] = mapped_column(String(10), default="INSTALADA", index=True)
    # INSTALADA | ATIVA | INATIVA | EXPIRADA
    ativada_em: Mapped[datetime | None] = mapped_column(DateTime)
    observacao: Mapped[str | None] = mapped_column(Text)
