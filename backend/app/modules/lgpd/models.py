from datetime import date, datetime

from sqlalchemy import ForeignKey, JSON, String, Text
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
    estado_posterior: Mapped[str] = mapped_column(String(20))
    versao: Mapped[int]
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    ocorrido_em: Mapped[datetime]
    motivo: Mapped[str] = mapped_column(Text)
    evidencia: Mapped[str | None] = mapped_column(String(500))
