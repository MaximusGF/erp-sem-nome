"""Desenvolvimento de pessoas (IJP One v5/v6, domínio 14 — telas 14-04 Competências e 14-05 PDI; fluxo F01).

Separado da folha: nada aqui gera valor, evento trabalhista ou título. A proficiência só muda por avaliação válida
(método, avaliador habilitado e evidência); curso concluído vira evidência, nunca nível.
"""
from datetime import date, datetime

from sqlalchemy import JSON, Boolean, ForeignKey, LargeBinary, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped


# ---- taxonomia: escalas versionadas e competências --------------------------------------------

class EscalaProficiencia(Timestamped, Base):
    """Escala de níveis. Publicar nova versão substitui a vigente, mas as avaliações antigas guardam a versão usada."""
    __tablename__ = "rh_escalas_proficiencia"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo", "versao", name="uq_rh_escala_versao"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    nome: Mapped[str] = mapped_column(String(120))
    versao: Mapped[int] = mapped_column(default=1)
    vigencia_inicio: Mapped[date | None]
    status: Mapped[str] = mapped_column(String(12), default="RASCUNHO")  # RASCUNHO | VIGENTE | SUBSTITUIDA

    niveis: Mapped[list["NivelEscala"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                        order_by="NivelEscala.nivel")


class NivelEscala(Base):
    __tablename__ = "rh_escala_niveis"
    __table_args__ = (UniqueConstraint("escala_id", "nivel"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    escala_id: Mapped[int] = mapped_column(ForeignKey("rh_escalas_proficiencia.id", ondelete="CASCADE"), index=True)
    nivel: Mapped[int]
    nome: Mapped[str] = mapped_column(String(60))
    descricao: Mapped[str] = mapped_column(Text)


class Competencia(Timestamped, Base):
    __tablename__ = "rh_competencias"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo", name="uq_rh_competencia_codigo"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    nome: Mapped[str] = mapped_column(String(120))
    categoria: Mapped[str] = mapped_column(String(14))  # TECNICA | COMPORTAMENTAL | GESTAO | NORMATIVA
    descricao: Mapped[str] = mapped_column(Text)
    escala_codigo: Mapped[str] = mapped_column(String(20))  # usa sempre a versão vigente da escala
    publicavel: Mapped[bool] = mapped_column(Boolean, default=True)  # elegibilidade pode ir a Projetos
    validade_meses: Mapped[int | None]  # proficiência expira (ex.: NR-35); None = não expira
    status: Mapped[str] = mapped_column(String(8), default="ATIVA")  # ATIVA | INATIVA
    versao: Mapped[int] = mapped_column(default=1)

    indicadores: Mapped[list["IndicadorCompetencia"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="IndicadorCompetencia.nivel")

    __mapper_args__ = {"version_id_col": versao}


class IndicadorCompetencia(Base):
    """Comportamento observável esperado em cada nível."""
    __tablename__ = "rh_competencia_indicadores"
    __table_args__ = (UniqueConstraint("competencia_id", "nivel"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    competencia_id: Mapped[int] = mapped_column(ForeignKey("rh_competencias.id", ondelete="CASCADE"), index=True)
    nivel: Mapped[int]
    comportamento: Mapped[str] = mapped_column(Text)


class CompetenciaCargo(Base):
    """Perfil do cargo: competências e nível esperado."""
    __tablename__ = "rh_cargo_competencias"
    __table_args__ = (UniqueConstraint("cargo_id", "competencia_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    cargo_id: Mapped[int] = mapped_column(ForeignKey("cargos.id"), index=True)
    competencia_id: Mapped[int] = mapped_column(ForeignKey("rh_competencias.id"), index=True)
    nivel_esperado: Mapped[int]


class Proficiencia(Base):
    """Nível comprovado. Nunca é editado: nova validação substitui a anterior, que fica no histórico."""
    __tablename__ = "rh_proficiencias"

    id: Mapped[int] = mapped_column(primary_key=True)
    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    competencia_id: Mapped[int] = mapped_column(ForeignKey("rh_competencias.id"), index=True)
    escala_id: Mapped[int] = mapped_column(ForeignKey("rh_escalas_proficiencia.id"))  # versão usada na avaliação
    nivel: Mapped[int]
    origem: Mapped[str] = mapped_column(String(14))  # PDI | DESEMPENHO | CERTIFICACAO | INICIAL
    origem_id: Mapped[int | None]
    metodo: Mapped[str] = mapped_column(String(22))
    avaliador_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    evidencias: Mapped[str] = mapped_column(Text)
    validada_em: Mapped[datetime]
    validade: Mapped[date | None]
    status: Mapped[str] = mapped_column(String(11), default="VALIDA")  # VALIDA | SUBSTITUIDA | REVOGADA
    motivo_revogacao: Mapped[str | None] = mapped_column(Text)


class CicloDesenvolvimento(Timestamped, Base):
    __tablename__ = "rh_ciclos_desenvolvimento"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo", name="uq_rh_ciclo_codigo"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    nome: Mapped[str] = mapped_column(String(120))
    inicio: Mapped[date]
    fim: Mapped[date]
    status: Mapped[str] = mapped_column(String(9), default="ABERTO")  # ABERTO | ENCERRADO


# ---- PDI ---------------------------------------------------------------------------------------

class PlanoDesenvolvimento(Timestamped, Base):
    """PDI (hr_development_plans): rascunho → proposto → pactuado → em andamento → em revisão → concluído | replanejado."""
    __tablename__ = "rh_pdis"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[str] = mapped_column(String(20), index=True)
    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    gestor_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    ciclo_id: Mapped[int] = mapped_column(ForeignKey("rh_ciclos_desenvolvimento.id"), index=True)
    competencia_id: Mapped[int] = mapped_column(ForeignKey("rh_competencias.id"), index=True)
    avaliacao_origem_id: Mapped[int | None] = mapped_column(ForeignKey("rh_avaliacoes.id"))
    requisito_id: Mapped[int | None] = mapped_column(ForeignKey("rh_requisitos_competencia.id"))
    nivel_atual: Mapped[int | None]  # fotografia do nível comprovado quando o PDI foi criado
    nivel_alvo: Mapped[int]
    objetivo: Mapped[str] = mapped_column(Text)
    indicador: Mapped[str] = mapped_column(Text)
    inicio: Mapped[date]
    fim: Mapped[date]
    status: Mapped[str] = mapped_column(String(12), default="RASCUNHO")
    revisao: Mapped[int] = mapped_column(default=0)  # sobe a cada reabertura do pacto
    pactuado_em: Mapped[datetime | None]
    pacto_gestor_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    pacto_colaborador_em: Mapped[datetime | None]
    suspenso_status: Mapped[str | None] = mapped_column(String(12))  # estado de retorno da suspensão
    motivo: Mapped[str | None] = mapped_column(Text)  # último motivo (suspensão, cancelamento, devolução)
    replanejado_de_id: Mapped[int | None] = mapped_column(ForeignKey("rh_pdis.id"))
    proficiencia_id: Mapped[int | None] = mapped_column(ForeignKey("rh_proficiencias.id"))
    concluido_em: Mapped[datetime | None]
    # quem iniciou: RH, GESTOR, COLABORADOR (proposta do próprio colaborador) ou LOTE (gerado pelo RH para várias pessoas)
    origem: Mapped[str] = mapped_column(String(12), default="RH")
    versao: Mapped[int] = mapped_column(default=1)

    acoes: Mapped[list["AcaoPDI"]] = relationship(cascade="all, delete-orphan", lazy="selectin", order_by="AcaoPDI.id")
    checkins: Mapped[list["CheckinPDI"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                        order_by="CheckinPDI.data")
    avaliacoes: Mapped[list["AvaliacaoCompetencia"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="AvaliacaoCompetencia.id")

    __mapper_args__ = {"version_id_col": versao}


class AcaoPDI(Base):
    __tablename__ = "rh_pdi_acoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    pdi_id: Mapped[int] = mapped_column(ForeignKey("rh_pdis.id", ondelete="CASCADE"), index=True)
    tipo: Mapped[str] = mapped_column(String(12))  # CURSO | MENTORIA | PROJETO | ON_THE_JOB | LEITURA | OUTRO
    descricao: Mapped[str] = mapped_column(Text)
    responsavel_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    prazo: Mapped[date]
    treinamento_id: Mapped[int | None] = mapped_column(ForeignKey("rh_treinamentos.id"))
    obrigatoria: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[str] = mapped_column(String(10), default="PENDENTE")  # PENDENTE | CONCLUIDA | CANCELADA
    conclusao: Mapped[date | None]
    evidencia: Mapped[str | None] = mapped_column(Text)
    historico: Mapped[list] = mapped_column(JSON, default=list)  # correções de evidência com trilha


class CheckinPDI(Base):
    __tablename__ = "rh_pdi_checkins"

    id: Mapped[int] = mapped_column(primary_key=True)
    pdi_id: Mapped[int] = mapped_column(ForeignKey("rh_pdis.id", ondelete="CASCADE"), index=True)
    data: Mapped[date]
    participantes: Mapped[str] = mapped_column(String(300))
    feedback: Mapped[str] = mapped_column(Text)
    proximos_passos: Mapped[str] = mapped_column(Text)
    autor_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    registrado_em: Mapped[datetime]


class AvaliacaoCompetencia(Base):
    """Avaliação independente do PDI: só ela (válida) muda a proficiência."""
    __tablename__ = "rh_pdi_avaliacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    pdi_id: Mapped[int] = mapped_column(ForeignKey("rh_pdis.id", ondelete="CASCADE"), index=True)
    metodo: Mapped[str] = mapped_column(String(22))
    avaliador_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    nivel_observado: Mapped[int]
    resultado: Mapped[str] = mapped_column(String(12))  # ATINGIU | NAO_ATINGIU
    evidencias: Mapped[str] = mapped_column(Text)
    data: Mapped[date]
    registrada_em: Mapped[datetime]


class DocumentoPDI(Base):
    __tablename__ = "rh_pdi_documentos"

    id: Mapped[int] = mapped_column(primary_key=True)
    pdi_id: Mapped[int] = mapped_column(ForeignKey("rh_pdis.id", ondelete="CASCADE"), index=True)
    acao_id: Mapped[int | None] = mapped_column(ForeignKey("rh_pdi_acoes.id"))
    nome: Mapped[str] = mapped_column(String(200))
    tipo_mime: Mapped[str] = mapped_column(String(100))
    tamanho: Mapped[int]
    sha256: Mapped[str] = mapped_column(String(64))
    conteudo: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    enviado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    enviado_em: Mapped[datetime]


class EventoPDI(Base):
    __tablename__ = "rh_pdi_eventos"

    id: Mapped[int] = mapped_column(primary_key=True)
    pdi_id: Mapped[int] = mapped_column(ForeignKey("rh_pdis.id", ondelete="CASCADE"), index=True)
    data: Mapped[datetime]
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    acao: Mapped[str] = mapped_column(String(30))
    de_status: Mapped[str | None] = mapped_column(String(12))
    para_status: Mapped[str | None] = mapped_column(String(12))
    detalhe: Mapped[str | None] = mapped_column(Text)


# ---- F01: requisito de competência dos projetos ------------------------------------------------

class RequisitoCompetencia(Timestamped, Base):
    """Projeto pede competência mínima; recebe só elegibilidade (sim/não), nunca notas ou avaliações."""
    __tablename__ = "rh_requisitos_competencia"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    projeto_id: Mapped[int] = mapped_column(ForeignKey("prj_projetos.id"), index=True)
    competencia_id: Mapped[int] = mapped_column(ForeignKey("rh_competencias.id"), index=True)
    nivel_minimo: Mapped[int]
    quantidade: Mapped[int] = mapped_column(default=1)
    periodo_inicio: Mapped[date]
    periodo_fim: Mapped[date]
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    justificativa: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10), default="ABERTO")  # ABERTO | ATENDIDO | CANCELADO
    correlation_id: Mapped[str] = mapped_column(String(36), index=True)
