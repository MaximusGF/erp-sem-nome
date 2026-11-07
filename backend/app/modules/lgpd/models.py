from datetime import date, datetime

from sqlalchemy import ForeignKey, JSON, LargeBinary, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, Timestamped


class Tratamento(Timestamped, Base):
    __tablename__ = "lgpd_tratamentos"
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    processo_tratamento: Mapped[str] = mapped_column(String(180))
    area_responsavel: Mapped[str] = mapped_column(String(120))
    classificacao_risco: Mapped[str] = mapped_column(String(15), default="NAO_AVALIADO")
    data_revisao: Mapped[date | None]
    sistema: Mapped[str] = mapped_column(String(100))
    categoria_titulares: Mapped[str] = mapped_column(String(255))
    categoria_dados: Mapped[str] = mapped_column(Text)
    finalidade: Mapped[str] = mapped_column(Text)
    base_legal: Mapped[str] = mapped_column(String(255))
    compartilhamentos: Mapped[str] = mapped_column(Text, default="")
    medidas_protecao: Mapped[str] = mapped_column(Text)
    retencao: Mapped[str] = mapped_column(Text)
    campos_pessoais: Mapped[list] = mapped_column(JSON, default=list)
    estado: Mapped[str] = mapped_column(String(20), default="RASCUNHO")
    versao: Mapped[int] = mapped_column(default=1)
    __mapper_args__ = {"version_id_col": versao}


class Consentimento(Timestamped, Base):
    __tablename__ = "lgpd_consentimentos"
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    tratamento_id: Mapped[int] = mapped_column(ForeignKey("lgpd_tratamentos.id"), index=True)
    titular_identificado: Mapped[str] = mapped_column(String(180), index=True)
    finalidade: Mapped[str] = mapped_column(Text)
    versao_aviso: Mapped[str] = mapped_column(String(80))
    meio_captura: Mapped[str] = mapped_column(String(100))
    evidencia: Mapped[str] = mapped_column(String(500), default="")
    data_consentimento: Mapped[datetime | None]
    data_revogacao: Mapped[datetime | None]
    chave_vigente: Mapped[str | None] = mapped_column(String(64), unique=True)
    estado: Mapped[str] = mapped_column(String(20), default="PENDENTE")
    versao: Mapped[int] = mapped_column(default=1)
    __mapper_args__ = {"version_id_col": versao}


class SolicitacaoTitular(Timestamped, Base):
    __tablename__ = "lgpd_solicitacoes"
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    tratamento_id: Mapped[int] = mapped_column(ForeignKey("lgpd_tratamentos.id"), index=True)
    protocolo: Mapped[str] = mapped_column(String(40), unique=True)
    titular_identificado: Mapped[str] = mapped_column(String(180))
    tipo_solicitacao: Mapped[str] = mapped_column(String(30))
    canal: Mapped[str] = mapped_column(String(100))
    descricao: Mapped[str] = mapped_column(Text)
    data_recebimento: Mapped[date]
    prazo_resposta: Mapped[date | None]
    sistema_envolvido: Mapped[str] = mapped_column(String(100))
    identidade_validada: Mapped[bool] = mapped_column(default=False)
    evidencia_identidade: Mapped[str | None] = mapped_column(String(500))
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    providencias: Mapped[list] = mapped_column(JSON, default=list)
    resultado: Mapped[str | None] = mapped_column(Text)
    evidencia_resposta: Mapped[str | None] = mapped_column(String(500))
    encerrada_em: Mapped[datetime | None]
    estado: Mapped[str] = mapped_column(String(20), default="RECEBIDA")
    versao: Mapped[int] = mapped_column(default=1)
    __mapper_args__ = {"version_id_col": versao}


class Incidente(Timestamped, Base):
    __tablename__ = "lgpd_incidentes"
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    tratamento_id: Mapped[int] = mapped_column(ForeignKey("lgpd_tratamentos.id"), index=True)
    incidente: Mapped[str] = mapped_column(String(200))
    data_ciencia: Mapped[date]
    tipo_exposicao: Mapped[str] = mapped_column(String(160))
    titulares_potencialmente_afetados: Mapped[int | None]
    risco_relevante: Mapped[str] = mapped_column(Text, default="A avaliar")
    medidas_contencao: Mapped[str] = mapped_column(Text, default="")
    avaliacao_comunicacao: Mapped[str] = mapped_column(Text, default="")
    evidencia: Mapped[str] = mapped_column(String(500), default="")
    estado: Mapped[str] = mapped_column(String(20), default="ABERTO")
    versao: Mapped[int] = mapped_column(default=1)
    __mapper_args__ = {"version_id_col": versao}


class EventoPrivacidade(Base):
    __tablename__ = "lgpd_eventos"
    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    entidade: Mapped[str] = mapped_column(String(30), index=True)
    entidade_id: Mapped[int] = mapped_column(index=True)
    acao: Mapped[str] = mapped_column(String(30))
    estado_anterior: Mapped[str | None] = mapped_column(String(20))
    estado_posterior: Mapped[str] = mapped_column(String(30))
    versao: Mapped[int]
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    ocorrido_em: Mapped[datetime]
    motivo: Mapped[str] = mapped_column(Text)
    evidencia: Mapped[str | None] = mapped_column(String(500))


# ---- governança e compliance (ERP-0409 a 0415) ------------------------------------------------------

class BaseLegal(Timestamped, Base):
    """Base legal e finalidade por tratamento (LGPD art. 7º; art. 11 para dados sensíveis; art. 33 transferência)."""
    __tablename__ = "lgpd_bases"
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    tratamento_id: Mapped[int] = mapped_column(ForeignKey("lgpd_tratamentos.id"), index=True)
    processo: Mapped[str] = mapped_column(String(180))
    finalidade_especifica: Mapped[str] = mapped_column(Text)
    base_legal: Mapped[str] = mapped_column(String(30))
    dados_sensiveis: Mapped[bool] = mapped_column(default=False)
    necessidade_dados: Mapped[str] = mapped_column(Text)
    avaliacao_legitimo_interesse: Mapped[str] = mapped_column(Text, default="")
    transferencia_internacional: Mapped[bool] = mapped_column(default=False)
    paises: Mapped[str] = mapped_column(String(255), default="")
    mecanismo_transferencia: Mapped[str] = mapped_column(String(30), default="")
    responsavel_validacao_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    prazo_retencao: Mapped[str] = mapped_column(String(255))
    campos: Mapped[list] = mapped_column(JSON, default=list)
    criado_por: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    validado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    validado_em: Mapped[datetime | None]
    parecer_validacao: Mapped[str | None] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(String(20), default="RASCUNHO")
    versao: Mapped[int] = mapped_column(default=1)
    __mapper_args__ = {"version_id_col": versao}


class Operador(Timestamped, Base):
    """Operador (art. 39) contratado, com DPA, local de armazenamento e cadeia de suboperadores."""
    __tablename__ = "lgpd_operadores"
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    prestador: Mapped[str] = mapped_column(String(180))
    cnpj: Mapped[str] = mapped_column(String(14))
    parceiro_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    tratamento_contratado: Mapped[str] = mapped_column(Text)
    categoria_dados: Mapped[str] = mapped_column(Text)
    contrato_dpa: Mapped[str] = mapped_column(String(255), default="")
    documento_id: Mapped[int | None]  # documento da biblioteca (conferido no serviço, sem acoplar as tabelas)
    dpa_vigencia_fim: Mapped[date | None]
    local_armazenamento: Mapped[str] = mapped_column(String(255))
    pais: Mapped[str] = mapped_column(String(60), default="Brasil")
    transferencia_internacional: Mapped[bool] = mapped_column(default=False)
    mecanismo_transferencia: Mapped[str] = mapped_column(String(30), default="")
    suboperadores: Mapped[list] = mapped_column(JSON, default=list)
    medidas_seguranca: Mapped[str] = mapped_column(Text, default="")
    tratamentos: Mapped[list] = mapped_column(JSON, default=list)
    data_revisao: Mapped[date | None]
    criado_por: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    estado: Mapped[str] = mapped_column(String(20), default="RASCUNHO")
    versao: Mapped[int] = mapped_column(default=1)
    __mapper_args__ = {"version_id_col": versao}


class Evidencia(Base):
    """Arquivo de evidência anexado a incidente, RIPD, auditoria, terceiro ou operador (hash conferido)."""
    __tablename__ = "lgpd_evidencias"
    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    entidade: Mapped[str] = mapped_column(String(30), index=True)
    entidade_id: Mapped[int] = mapped_column(index=True)
    evento: Mapped[str] = mapped_column(String(160))
    nome: Mapped[str] = mapped_column(String(180))
    mime: Mapped[str] = mapped_column(String(100))
    tamanho: Mapped[int]
    sha256: Mapped[str] = mapped_column(String(64))
    conteudo: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    responsavel_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    data: Mapped[datetime]


class RegraRetencao(Timestamped, Base):
    """Regra de guarda de dados pessoais e ação ao expirar (anonimização irreversível)."""
    __tablename__ = "lgpd_regras_retencao"
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    tratamento_id: Mapped[int | None] = mapped_column(ForeignKey("lgpd_tratamentos.id"))
    nome: Mapped[str] = mapped_column(String(120))
    entidade: Mapped[str] = mapped_column(String(15))
    classificacao_dado: Mapped[str] = mapped_column(String(120))
    base_guarda: Mapped[str] = mapped_column(String(255))
    prazo_meses: Mapped[int]
    evento_inicio: Mapped[str] = mapped_column(String(30))
    acao_expirado: Mapped[str] = mapped_column(String(12), default="ANONIMIZAR")
    anonimizacao_tecnica: Mapped[str] = mapped_column(String(40), default="PSEUDONIMIZACAO_IRREVERSIVEL")
    campos: Mapped[list] = mapped_column(JSON, default=list)
    exclusao_permitida: Mapped[bool] = mapped_column(default=False)
    criado_por: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    estado: Mapped[str] = mapped_column(String(20), default="RASCUNHO")
    versao: Mapped[int] = mapped_column(default=1)
    __mapper_args__ = {"version_id_col": versao}


class ExecucaoRetencao(Base):
    """Log de simulação (dry-run) ou execução de uma regra, com referência mascarada e hash do log."""
    __tablename__ = "lgpd_execucoes_retencao"
    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    regra_id: Mapped[int] = mapped_column(ForeignKey("lgpd_regras_retencao.id"), index=True)
    modo: Mapped[str] = mapped_column(String(10))
    simulacao_id: Mapped[int | None] = mapped_column(ForeignKey("lgpd_execucoes_retencao.id"))
    candidatos: Mapped[int] = mapped_column(default=0)
    elegiveis: Mapped[int] = mapped_column(default=0)
    anonimizados: Mapped[int] = mapped_column(default=0)
    bloqueados: Mapped[int] = mapped_column(default=0)
    itens: Mapped[list] = mapped_column(JSON, default=list)
    hash_log: Mapped[str] = mapped_column(String(64))
    motivo: Mapped[str] = mapped_column(Text, default="")
    executado_por: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    data: Mapped[datetime]


class Ripd(Timestamped, Base):
    """Relatório de impacto à proteção de dados (art. 38): riscos, medidas, parecer do encarregado e aprovação."""
    __tablename__ = "lgpd_ripds"
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    tratamento_id: Mapped[int] = mapped_column(ForeignKey("lgpd_tratamentos.id"), index=True)
    processo: Mapped[str] = mapped_column(String(180))
    dados_tratados: Mapped[str] = mapped_column(Text)
    necessidade: Mapped[str] = mapped_column(Text)
    riscos: Mapped[list] = mapped_column(JSON, default=list)
    mitigacao: Mapped[str] = mapped_column(Text, default="")
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    encarregado_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    parecer_encarregado: Mapped[str | None] = mapped_column(Text)
    parecer_em: Mapped[datetime | None]
    nivel_residual: Mapped[str | None] = mapped_column(String(15))
    decisao: Mapped[str | None] = mapped_column(Text)
    aprovado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_em: Mapped[datetime | None]
    criado_por: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    estado: Mapped[str] = mapped_column(String(25), default="RASCUNHO")
    versao: Mapped[int] = mapped_column(default=1)
    __mapper_args__ = {"version_id_col": versao}


class AuditoriaCompliance(Timestamped, Base):
    """Plano de auditoria de compliance com testes de controle, achados, evidências e remediação."""
    __tablename__ = "lgpd_auditorias"
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(30))
    titulo: Mapped[str] = mapped_column(String(180))
    normativo: Mapped[str] = mapped_column(String(20))
    escopo: Mapped[str] = mapped_column(Text)
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    data_inicio: Mapped[date]
    data_fim: Mapped[date | None]
    testes: Mapped[list] = mapped_column(JSON, default=list)
    resultado: Mapped[str | None] = mapped_column(String(30))
    parecer_final: Mapped[str | None] = mapped_column(Text)
    concluida_em: Mapped[datetime | None]
    criado_por: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    estado: Mapped[str] = mapped_column(String(20), default="PLANEJADA")
    versao: Mapped[int] = mapped_column(default=1)
    __mapper_args__ = {"version_id_col": versao}


class DueDiligence(Timestamped, Base):
    """Due diligence anticorrupção de terceiro (Lei 12.846/2013): questionário, listas, score e aprovação."""
    __tablename__ = "lgpd_due_diligences"
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    terceiro: Mapped[str] = mapped_column(String(180))
    cnpj_cpf: Mapped[str] = mapped_column(String(14), index=True)
    parceiro_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    tipo_relacao: Mapped[str] = mapped_column(String(25))
    beneficiario_final: Mapped[str] = mapped_column(Text)
    declaracoes: Mapped[dict] = mapped_column(JSON, default=dict)
    listas_restricao: Mapped[list] = mapped_column(JSON, default=list)
    avaliacoes: Mapped[list] = mapped_column(JSON, default=list)
    score: Mapped[int] = mapped_column(default=0)
    risco_terceiro: Mapped[str] = mapped_column(String(10), default="BAIXO")
    ressalvas: Mapped[str | None] = mapped_column(Text)
    ciencia_nome: Mapped[str | None] = mapped_column(String(180))
    ciencia_em: Mapped[datetime | None]
    ciencia_evidencia: Mapped[str | None] = mapped_column(String(500))
    parecer: Mapped[str | None] = mapped_column(Text)
    decidido_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    decidido_em: Mapped[datetime | None]
    validade: Mapped[date | None]
    criado_por: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    estado: Mapped[str] = mapped_column(String(25), default="RASCUNHO")
    versao: Mapped[int] = mapped_column(default=1)
    __mapper_args__ = {"version_id_col": versao}
