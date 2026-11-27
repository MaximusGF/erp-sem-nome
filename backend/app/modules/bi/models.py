"""BI analytics e inteligência (Atlas ERP-0384 a ERP-0396) — claude-1.

As tabelas do BI só guardam definições (indicadores, relatórios, painéis, regras, agendas) e resultados
(execuções, previsões, alertas e inconsistências). Os números sempre vêm das tabelas dos outros módulos, por
leitura, no momento do cálculo.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, LargeBinary, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped


class IndicadorBI(Timestamped, Base):
    """KPI com fórmula sobre as métricas do catálogo, meta do período e tolerância do desvio."""
    __tablename__ = "bi_indicadores"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo", name="uq_bi_indicador_codigo"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(30))
    nome: Mapped[str] = mapped_column(String(120))
    modulo: Mapped[str] = mapped_column(String(20), default="GERAL")
    formula: Mapped[str] = mapped_column(String(500))
    unidade: Mapped[str] = mapped_column(String(10), default="MOEDA")  # MOEDA | PERCENTUAL | NUMERO | DIAS
    meta: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    sentido: Mapped[str] = mapped_column(String(5), default="MAIOR")  # MAIOR é melhor | MENOR é melhor
    tolerancia_percentual: Mapped[Decimal] = mapped_column(Numeric(7, 2), default=10)
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    exibir_painel: Mapped[bool] = mapped_column(default=True)
    ativo: Mapped[bool] = mapped_column(default=True)


class RelatorioBI(Timestamped, Base):
    """Modelo de relatório gerencial: consulta do construtor visual (sobre um cubo) ou relatório pronto
    (aging, margem, fluxo, indicadores, painel executivo) com os parâmetros guardados."""
    __tablename__ = "bi_relatorios"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    nome: Mapped[str] = mapped_column(String(120))
    tipo: Mapped[str] = mapped_column(String(12), default="CONSULTA")  # CONSULTA|AGING|MARGEM|FLUXO|INDICADORES|EXECUTIVO
    dataset: Mapped[str | None] = mapped_column(String(40))  # chave do cubo (CONSULTA)
    campos: Mapped[str] = mapped_column(Text, default="[]")  # dimensões (agrupamentos), JSON
    metricas: Mapped[str] = mapped_column(Text, default="[]")  # medidas, JSON
    filtros: Mapped[str] = mapped_column(Text, default="[]")  # [{campo, operador, valor, tipo}]
    ordenacao: Mapped[str | None] = mapped_column(String(60))  # "campo" ou "-campo"
    limite_linhas: Mapped[int] = mapped_column(default=1000)
    periodo: Mapped[str] = mapped_column(String(14), default="MES_ATUAL")
    data_de: Mapped[date | None]
    data_ate: Mapped[date | None]
    parametros: Mapped[str] = mapped_column(Text, default="{}")  # relatórios prontos
    exportacao_autorizada: Mapped[bool] = mapped_column(default=True)
    compartilhado: Mapped[bool] = mapped_column(default=False)
    proprietario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))


class DashboardBI(Timestamped, Base):
    __tablename__ = "bi_dashboards"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    nome: Mapped[str] = mapped_column(String(120))
    proprietario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    fonte_dados: Mapped[str] = mapped_column(String(12), default="METRICAS")  # METRICAS | INDICADORES | MISTA
    layout: Mapped[int] = mapped_column(default=3)  # colunas da grade
    periodicidade_atualizacao: Mapped[str] = mapped_column(String(8), default="MANUAL")  # MANUAL|5MIN|15MIN|HORA
    periodo: Mapped[str] = mapped_column(String(14), default="MES_ATUAL")
    compartilhamento: Mapped[str] = mapped_column(String(8), default="PRIVADO")  # PRIVADO | COLIGADA | PERFIS
    perfis: Mapped[str | None] = mapped_column(String(300))  # ids, quando PERFIS

    cards: Mapped[list["CardDashboard"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                        order_by="CardDashboard.posicao")


class CardDashboard(Base):
    __tablename__ = "bi_dashboard_cards"

    id: Mapped[int] = mapped_column(primary_key=True)
    dashboard_id: Mapped[int] = mapped_column(ForeignKey("bi_dashboards.id", ondelete="CASCADE"), index=True)
    titulo: Mapped[str] = mapped_column(String(80))
    tipo_grafico: Mapped[str] = mapped_column(String(8))  # NUMERO | BARRAS | LINHA | MEDIDOR | TABELA
    metrica: Mapped[str] = mapped_column(String(40))  # código da métrica, "KPI:<código>" ou "REL:<id>"
    filtros: Mapped[str] = mapped_column(Text, default="{}")  # {"periodo": ..., "meses": ...}
    posicao: Mapped[int] = mapped_column(default=1)
    largura: Mapped[int] = mapped_column(default=1)


class AgendamentoBI(Timestamped, Base):
    """Relatório agendado: gera o arquivo pelo cron, guarda a execução e avisa os destinatários."""
    __tablename__ = "bi_agendamentos"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    relatorio_id: Mapped[int] = mapped_column(ForeignKey("bi_relatorios.id"), index=True)
    nome: Mapped[str] = mapped_column(String(120))
    destinatarios: Mapped[str] = mapped_column(String(500))  # ids de usuários, JSON
    formato: Mapped[str] = mapped_column(String(4), default="xlsx")  # xlsx | pdf | csv
    periodicidade: Mapped[str] = mapped_column(String(8), default="DIARIA")  # DIARIA|SEMANAL|MENSAL|CRON
    cron: Mapped[str] = mapped_column(String(80))
    fuso: Mapped[str] = mapped_column(String(40), default="America/Sao_Paulo")
    validade_link_dias: Mapped[int] = mapped_column(default=7)
    ativo: Mapped[bool] = mapped_column(default=True)
    proxima_execucao: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    ultima_execucao: Mapped[datetime | None] = mapped_column(DateTime)
    criado_por: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))


class ExecucaoRelatorioBI(Base):
    __tablename__ = "bi_execucoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    agendamento_id: Mapped[int | None] = mapped_column(ForeignKey("bi_agendamentos.id"), index=True)
    relatorio_id: Mapped[int] = mapped_column(ForeignKey("bi_relatorios.id"), index=True)
    data: Mapped[datetime] = mapped_column(DateTime)
    origem: Mapped[str] = mapped_column(String(6), default="AGENDA")  # AGENDA | MANUAL
    status: Mapped[str] = mapped_column(String(7))  # SUCESSO | ERRO
    linhas: Mapped[int] = mapped_column(default=0)
    formato: Mapped[str] = mapped_column(String(4))
    nome_arquivo: Mapped[str | None] = mapped_column(String(120))
    conteudo: Mapped[bytes | None] = mapped_column(LargeBinary)
    tipo_conteudo: Mapped[str | None] = mapped_column(String(100))
    token: Mapped[str | None] = mapped_column(String(64), index=True)
    expira_em: Mapped[datetime | None] = mapped_column(DateTime)
    mensagem: Mapped[str | None] = mapped_column(String(500))
    notificados: Mapped[int] = mapped_column(default=0)
    executado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class AlertaBI(Timestamped, Base):
    """Alerta gerencial: compara um indicador/métrica com um limite e notifica (com escalonamento)."""
    __tablename__ = "bi_alertas"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    evento: Mapped[str] = mapped_column(String(120))
    indicador: Mapped[str] = mapped_column(String(40))  # código da métrica ou "KPI:<código>"
    operador: Mapped[str] = mapped_column(String(2))  # > >= < <= = !=
    valor_limite: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    janela_avaliacao: Mapped[str] = mapped_column(String(14), default="MES_ATUAL")
    destinatarios: Mapped[str] = mapped_column(String(500))  # ids de usuários, JSON
    canal: Mapped[str] = mapped_column(String(7), default="SISTEMA")  # SISTEMA | EMAIL (e-mail com SMTP)
    escalonar_para_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    escalonar_apos_horas: Mapped[int] = mapped_column(default=0)  # aviso sem reconhecimento; 0 = não escalona
    ativo: Mapped[bool] = mapped_column(default=True)
    disparos: Mapped[int] = mapped_column(default=0)
    ultimo_valor: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    ultima_avaliacao: Mapped[datetime | None] = mapped_column(DateTime)
    criado_por: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))


class NotificacaoAlertaBI(Base):
    __tablename__ = "bi_alerta_notificacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    alerta_id: Mapped[int] = mapped_column(ForeignKey("bi_alertas.id", ondelete="CASCADE"), index=True)
    data: Mapped[datetime] = mapped_column(DateTime)
    indicador: Mapped[str] = mapped_column(String(40))
    valor_observado: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    valor_limite: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    status: Mapped[str] = mapped_column(String(11), default="DISPARADO")  # DISPARADO | RECONHECIDO | RESOLVIDO
    escalonado: Mapped[bool] = mapped_column(default=False)
    destinatarios: Mapped[int] = mapped_column(default=0)
    reconhecido_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    reconhecido_em: Mapped[datetime | None] = mapped_column(DateTime)
    # claude-2 — V10 pacote E (V10-BI-03): falso positivo com motivo, para revisar o limiar
    falso_positivo: Mapped[bool] = mapped_column(default=False)
    motivo_falso_positivo: Mapped[str | None] = mapped_column(String(255))


class RegraAnomaliaBI(Timestamped, Base):
    __tablename__ = "bi_regras_anomalia"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    nome: Mapped[str] = mapped_column(String(120))
    processo: Mapped[str] = mapped_column(String(12))  # PAGAMENTOS | RECEBIMENTOS | VENDAS | COMPRAS
    metodo: Mapped[str] = mapped_column(String(11))  # ZSCORE | DUPLICIDADE
    limite_sensibilidade: Mapped[Decimal] = mapped_column(Numeric(7, 2), default=3)
    janela_dias: Mapped[int] = mapped_column(default=90)
    responsavel_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    ativa: Mapped[bool] = mapped_column(default=True)
    ultima_execucao: Mapped[datetime | None] = mapped_column(DateTime)


class AnomaliaBI(Base):
    __tablename__ = "bi_anomalias"
    __table_args__ = (UniqueConstraint("regra_id", "documento_tipo", "documento_id", name="uq_bi_anomalia_doc"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    regra_id: Mapped[int] = mapped_column(ForeignKey("bi_regras_anomalia.id", ondelete="CASCADE"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"))
    documento_tipo: Mapped[str] = mapped_column(String(10))  # TITULO | MOVIMENTO
    documento_id: Mapped[int]
    documento: Mapped[str] = mapped_column(String(120))
    parceiro: Mapped[str | None] = mapped_column(String(150))
    data_documento: Mapped[date]
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    score: Mapped[Decimal] = mapped_column(Numeric(9, 2))
    motivo: Mapped[str] = mapped_column(String(14))  # VALOR_ATIPICO | DUPLICIDADE
    explicacao: Mapped[str] = mapped_column(String(300))
    estado: Mapped[str] = mapped_column(String(10), default="ABERTO", index=True)  # ABERTO|EM_REVISAO|ENCERRADO
    decisao: Mapped[str | None] = mapped_column(String(12))  # PROCEDENTE | IMPROCEDENTE
    justificativa: Mapped[str | None] = mapped_column(String(500))
    detectado_em: Mapped[datetime] = mapped_column(DateTime)
    revisado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    revisado_em: Mapped[datetime | None] = mapped_column(DateTime)


class PrevisaoBI(Timestamped, Base):
    """Previsão estatística de uma métrica mensal (média móvel, tendência linear ou tendência com sazonalidade)."""
    __tablename__ = "bi_previsoes"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    nome: Mapped[str] = mapped_column(String(120))
    variavel_alvo: Mapped[str] = mapped_column(String(40))
    metodo: Mapped[str] = mapped_column(String(17))  # MEDIA_MOVEL | TENDENCIA_LINEAR | SAZONAL
    janela_treinamento: Mapped[int] = mapped_column(default=12)  # meses de histórico
    horizonte: Mapped[int] = mapped_column(default=3)  # meses previstos
    confianca: Mapped[int] = mapped_column(default=95)  # 80 | 90 | 95
    premissas: Mapped[str | None] = mapped_column(Text)
    filiais: Mapped[str] = mapped_column(String(300))  # escopo usado no cálculo, JSON
    dataset_versao: Mapped[datetime | None] = mapped_column(DateTime)
    periodos_usados: Mapped[int] = mapped_column(default=0)
    mape: Mapped[Decimal | None] = mapped_column(Numeric(9, 2))  # erro percentual absoluto médio (validação)
    validacao: Mapped[str | None] = mapped_column(String(200))
    parametros_modelo: Mapped[str] = mapped_column(Text, default="{}")
    criado_por: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))

    pontos: Mapped[list["PontoPrevisaoBI"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                           order_by="PontoPrevisaoBI.competencia")


class PontoPrevisaoBI(Base):
    __tablename__ = "bi_previsao_pontos"

    id: Mapped[int] = mapped_column(primary_key=True)
    previsao_id: Mapped[int] = mapped_column(ForeignKey("bi_previsoes.id", ondelete="CASCADE"), index=True)
    competencia: Mapped[str] = mapped_column(String(7))
    tipo: Mapped[str] = mapped_column(String(9))  # HISTORICO | PREVISTO
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    ajustado: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))  # valor do modelo no histórico
    inferior: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    superior: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))


class AuditoriaDadosBI(Base):
    __tablename__ = "bi_auditorias"

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    entidade: Mapped[str] = mapped_column(String(12))
    regra: Mapped[str] = mapped_column(String(30))
    data_de: Mapped[date | None]
    data_ate: Mapped[date | None]
    severidade: Mapped[str] = mapped_column(String(8), default="MEDIA")  # BAIXA | MEDIA | ALTA | CRITICA
    origem_dataset: Mapped[datetime] = mapped_column(DateTime)  # momento da leitura dos dados
    registros_analisados: Mapped[int] = mapped_column(default=0)
    registros_invalidos: Mapped[int] = mapped_column(default=0)
    divergencia_monetaria: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    estado: Mapped[str] = mapped_column(String(12), default="ABERTA")  # ABERTA | TRATADA | SEM_ACHADO
    executado_por: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))

    inconsistencias: Mapped[list["InconsistenciaBI"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                                    order_by="InconsistenciaBI.id")


class InconsistenciaBI(Base):
    __tablename__ = "bi_inconsistencias"

    id: Mapped[int] = mapped_column(primary_key=True)
    auditoria_id: Mapped[int] = mapped_column(ForeignKey("bi_auditorias.id", ondelete="CASCADE"), index=True)
    documento_tipo: Mapped[str] = mapped_column(String(12))
    documento_id: Mapped[int | None]
    documento: Mapped[str] = mapped_column(String(150))
    campo: Mapped[str] = mapped_column(String(60))
    encontrado: Mapped[str] = mapped_column(String(150))
    esperado: Mapped[str] = mapped_column(String(150))
    diferenca: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    link: Mapped[str | None] = mapped_column(String(120))
    tratada: Mapped[bool] = mapped_column(default=False)
    observacao: Mapped[str | None] = mapped_column(String(300))
    tratada_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
