"""Domínio 14, demais telas: universidade corporativa e trilhas (14-06, IJPX-002), planejamento de capacidade
(IJPX-003), carreira (14-08), onboarding (14-03), ciclo de desempenho (14-07), Pessoas 360 (14-01: vínculos e papéis
com vigência) e vagas (14-02: perfil de competências e base legal do candidato)."""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import JSON, Boolean, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped


# ---- universidade corporativa: cursos, trilhas, matrículas e certificados -----------------------

class Curso(Timestamped, Base):
    __tablename__ = "rh_cursos"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo", name="uq_rh_curso_codigo"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    nome: Mapped[str] = mapped_column(String(150))
    descricao: Mapped[str] = mapped_column(Text)
    modalidade: Mapped[str] = mapped_column(String(12))  # PRESENCIAL | EAD | HIBRIDO
    carga_horaria: Mapped[Decimal] = mapped_column(Numeric(7, 2))
    competencia_id: Mapped[int | None] = mapped_column(ForeignKey("rh_competencias.id"))
    nota_minima: Mapped[Decimal] = mapped_column(Numeric(4, 2), default=7)
    frequencia_minima: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=75)
    validade_meses: Mapped[int | None]
    aulas: Mapped[list] = mapped_column(JSON, default=list)  # [{ordem, titulo, duracao_min}]
    status: Mapped[str] = mapped_column(String(13), default="RASCUNHO")  # RASCUNHO | PUBLICADO | DESCONTINUADO
    versao: Mapped[int] = mapped_column(default=1)

    __mapper_args__ = {"version_id_col": versao}


class TrilhaAprendizagem(Timestamped, Base):
    """Trilha de aprendizagem (hr_learning_paths). Versão publicada é imutável; mudança = nova versão."""
    __tablename__ = "rh_trilhas"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo", "versao_trilha", name="uq_rh_trilha_versao"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    nome: Mapped[str] = mapped_column(String(150))
    publico_cargo_id: Mapped[int | None] = mapped_column(ForeignKey("cargos.id"))
    competencia_id: Mapped[int] = mapped_column(ForeignKey("rh_competencias.id"))
    versao_trilha: Mapped[int] = mapped_column(default=1)
    vigencia_inicio: Mapped[date]
    status: Mapped[str] = mapped_column(String(12), default="RASCUNHO")  # RASCUNHO | PUBLICADA | ENCERRADA
    versao: Mapped[int] = mapped_column(default=1)

    etapas: Mapped[list["EtapaTrilha"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                       order_by="EtapaTrilha.ordem")

    __mapper_args__ = {"version_id_col": versao}


class EtapaTrilha(Base):
    __tablename__ = "rh_trilha_etapas"
    __table_args__ = (UniqueConstraint("trilha_id", "ordem"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    trilha_id: Mapped[int] = mapped_column(ForeignKey("rh_trilhas.id", ondelete="CASCADE"), index=True)
    ordem: Mapped[int]
    curso_id: Mapped[int] = mapped_column(ForeignKey("rh_cursos.id"))
    dependencia_ordem: Mapped[int | None]  # só libera depois da etapa com esta ordem
    obrigatoria: Mapped[bool] = mapped_column(Boolean, default=True)
    prazo_dias: Mapped[int] = mapped_column(default=30)


class Matricula(Timestamped, Base):
    __tablename__ = "rh_matriculas"

    trilha_id: Mapped[int] = mapped_column(ForeignKey("rh_trilhas.id"), index=True)  # versão em que entrou
    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    data: Mapped[date]
    estado: Mapped[str] = mapped_column(String(12), default="MATRICULADO")  # MATRICULADO | EM_ANDAMENTO | CONCLUIDA | CANCELADA
    conclusao: Mapped[date | None]
    motivo: Mapped[str | None] = mapped_column(Text)
    versao: Mapped[int] = mapped_column(default=1)

    etapas: Mapped[list["ProgressoEtapa"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                          order_by="ProgressoEtapa.ordem")

    __mapper_args__ = {"version_id_col": versao}


class ProgressoEtapa(Base):
    __tablename__ = "rh_matricula_etapas"

    id: Mapped[int] = mapped_column(primary_key=True)
    matricula_id: Mapped[int] = mapped_column(ForeignKey("rh_matriculas.id", ondelete="CASCADE"), index=True)
    etapa_id: Mapped[int] = mapped_column(ForeignKey("rh_trilha_etapas.id"))
    ordem: Mapped[int]
    prazo: Mapped[date]
    frequencia: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    nota: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    status: Mapped[str] = mapped_column(String(10), default="PENDENTE")  # PENDENTE | APROVADO | REPROVADO | DISPENSADO
    registrado_em: Mapped[datetime | None]
    registrado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    evidencia: Mapped[str | None] = mapped_column(Text)


class Certificado(Base):
    __tablename__ = "rh_certificados"

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str] = mapped_column(String(24), unique=True)  # código de verificação
    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    curso_id: Mapped[int] = mapped_column(ForeignKey("rh_cursos.id"))
    progresso_id: Mapped[int] = mapped_column(ForeignKey("rh_matricula_etapas.id"), unique=True)
    emitido_em: Mapped[datetime]
    validade: Mapped[date | None]
    carga_horaria: Mapped[Decimal] = mapped_column(Numeric(7, 2))
    frequencia: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    nota: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    sha256: Mapped[str] = mapped_column(String(64))


# ---- planejamento de capacidade --------------------------------------------------------------

class PlanoCapacidade(Timestamped, Base):
    """hr_workforce_plans: simular → validar → publicar → replanejar. Oferta só em contagem (sem avaliações)."""
    __tablename__ = "rh_planos_capacidade"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)  # unidade
    periodo: Mapped[str] = mapped_column(String(7))  # AAAA-MM ou AAAA-Tn
    responsavel_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    cenario: Mapped[str] = mapped_column(String(10))  # BASE | OTIMISTA | PESSIMISTA
    status: Mapped[str] = mapped_column(String(11), default="SIMULADO")  # SIMULADO | VALIDADO | PUBLICADO | REPLANEJADO
    observacao: Mapped[str | None] = mapped_column(Text)
    substituido_por_id: Mapped[int | None] = mapped_column(ForeignKey("rh_planos_capacidade.id"))
    validado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    publicado_em: Mapped[datetime | None]
    versao: Mapped[int] = mapped_column(default=1)

    demandas: Mapped[list["DemandaCapacidade"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                               order_by="DemandaCapacidade.id")

    __mapper_args__ = {"version_id_col": versao}


class DemandaCapacidade(Base):
    __tablename__ = "rh_plano_demandas"

    id: Mapped[int] = mapped_column(primary_key=True)
    plano_id: Mapped[int] = mapped_column(ForeignKey("rh_planos_capacidade.id", ondelete="CASCADE"), index=True)
    cargo_id: Mapped[int | None] = mapped_column(ForeignKey("cargos.id"))
    competencia_id: Mapped[int] = mapped_column(ForeignKey("rh_competencias.id"))
    nivel_minimo: Mapped[int]
    quantidade: Mapped[int]
    acao: Mapped[str | None] = mapped_column(String(12))  # DESENVOLVER | CONTRATAR | REALOCAR | TERCEIRIZAR


# ---- carreira ----------------------------------------------------------------------------------

class TrilhaCarreira(Timestamped, Base):
    __tablename__ = "rh_trilhas_carreira"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    nome: Mapped[str] = mapped_column(String(150))
    cargo_origem_id: Mapped[int] = mapped_column(ForeignKey("cargos.id"))
    cargo_destino_id: Mapped[int] = mapped_column(ForeignKey("cargos.id"))
    tempo_minimo_meses: Mapped[int] = mapped_column(default=12)
    requisitos: Mapped[list] = mapped_column(JSON, default=list)  # [{competencia_id, nivel}]
    ativa: Mapped[bool] = mapped_column(Boolean, default=True)


class InteresseCarreira(Timestamped, Base):
    """Interesse e prontidão nunca promovem: o parecer é registro; a mudança de cargo é movimentação do DP."""
    __tablename__ = "rh_interesses_carreira"

    trilha_id: Mapped[int] = mapped_column(ForeignKey("rh_trilhas_carreira.id"), index=True)
    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    registrado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    motivacao: Mapped[str] = mapped_column(Text)
    prontidao: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))  # % dos requisitos comprovados
    status: Mapped[str] = mapped_column(String(12), default="REGISTRADO")  # REGISTRADO | EM_AVALIACAO | APTO | NAO_APTO | ENCERRADO
    parecer: Mapped[str | None] = mapped_column(Text)
    avaliado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    avaliado_em: Mapped[datetime | None]
    versao: Mapped[int] = mapped_column(default=1)

    __mapper_args__ = {"version_id_col": versao}


# ---- onboarding --------------------------------------------------------------------------------

class ModeloOnboarding(Timestamped, Base):
    __tablename__ = "rh_onboarding_modelos"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    nome: Mapped[str] = mapped_column(String(120))
    cargo_id: Mapped[int | None] = mapped_column(ForeignKey("cargos.id"))
    itens: Mapped[list] = mapped_column(JSON, default=list)  # [{descricao, area, prazo_dias, critico, exige_evidencia}]
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)


class Onboarding(Timestamped, Base):
    __tablename__ = "rh_onboardings"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    modelo_id: Mapped[int] = mapped_column(ForeignKey("rh_onboarding_modelos.id"))
    padrinho_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    inicio: Mapped[date]
    status: Mapped[str] = mapped_column(String(12), default="EM_ANDAMENTO")  # EM_ANDAMENTO | CONCLUIDO | CANCELADO
    avaliacao_nota: Mapped[int | None]  # 1 a 5, do colaborador
    avaliacao_comentario: Mapped[str | None] = mapped_column(Text)
    concluido_em: Mapped[datetime | None]
    motivo: Mapped[str | None] = mapped_column(Text)
    versao: Mapped[int] = mapped_column(default=1)

    itens: Mapped[list["ItemOnboarding"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                         order_by="ItemOnboarding.id")

    __mapper_args__ = {"version_id_col": versao}


class ItemOnboarding(Base):
    __tablename__ = "rh_onboarding_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    onboarding_id: Mapped[int] = mapped_column(ForeignKey("rh_onboardings.id", ondelete="CASCADE"), index=True)
    descricao: Mapped[str] = mapped_column(String(200))
    area: Mapped[str] = mapped_column(String(20))  # RH | TI | GESTOR | SST | FACILITIES
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    prazo: Mapped[date]
    critico: Mapped[bool] = mapped_column(Boolean, default=False)
    exige_evidencia: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(10), default="PENDENTE")  # PENDENTE | CONCLUIDO | DISPENSADO
    evidencia: Mapped[str | None] = mapped_column(Text)
    concluido_em: Mapped[datetime | None]
    concluido_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


# ---- ciclo de desempenho -----------------------------------------------------------------------

class CicloDesempenho(Timestamped, Base):
    """Ciclo com critérios versionados e peso; ao abrir a avaliação os critérios congelam."""
    __tablename__ = "rh_ciclos_desempenho"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo", name="uq_rh_ciclo_desempenho"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    nome: Mapped[str] = mapped_column(String(120))
    inicio: Mapped[date]
    fim: Mapped[date]
    criterios: Mapped[list] = mapped_column(JSON, default=list)  # [{codigo, nome, peso, competencia_id}]
    versao_criterios: Mapped[int] = mapped_column(default=1)
    calibracao: Mapped[bool] = mapped_column(default=False)  # claude-2 — V10 D2 (V10-PES-04): comitê calibra antes da devolutiva
    status: Mapped[str] = mapped_column(String(12), default="PLANEJADO")  # PLANEJADO | ABERTO | ENCERRADO
    versao: Mapped[int] = mapped_column(default=1)

    __mapper_args__ = {"version_id_col": versao}


class ParticipacaoDesempenho(Timestamped, Base):
    """Autoavaliação → avaliação do gestor → devolutiva → ciência. Privada: RH, gestor e colaborador."""
    __tablename__ = "rh_desempenho_participacoes"
    __table_args__ = (UniqueConstraint("ciclo_id", "funcionario_id"),)

    ciclo_id: Mapped[int] = mapped_column(ForeignKey("rh_ciclos_desempenho.id"), index=True)
    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    gestor_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    status: Mapped[str] = mapped_column(String(16), default="AUTOAVALIACAO")
    # AUTOAVALIACAO | AVALIACAO_GESTOR | DEVOLUTIVA | CONCLUIDA | CANCELADA
    autoavaliacao: Mapped[list] = mapped_column(JSON, default=list)  # [{codigo, nota, comentario}]
    autoavaliacao_em: Mapped[datetime | None]
    avaliacao_gestor: Mapped[list] = mapped_column(JSON, default=list)
    avaliacao_em: Mapped[datetime | None]
    nota_final: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    # claude-2 — V10 D2 (V10-PES-04): nota do gestor preservada e trilha da calibração (confidencial: só o comitê vê)
    nota_original: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    calibracoes: Mapped[list] = mapped_column(JSON, default=list)
    potencial: Mapped[int | None]  # V10 D2: 1 baixo, 2 médio, 3 alto; informado pelo comitê
    impedimentos: Mapped[list] = mapped_column(JSON, default=list)  # declarações de conflito por avaliador
    devolutiva: Mapped[str | None] = mapped_column(Text)
    devolutiva_em: Mapped[datetime | None]
    ciencia_em: Mapped[datetime | None]
    comentario_colaborador: Mapped[str | None] = mapped_column(Text)
    versao: Mapped[int] = mapped_column(default=1)

    __mapper_args__ = {"version_id_col": versao}


# ---- Pessoas 360: vínculos e papéis com vigência ------------------------------------------------

class VinculoFuncionario(Timestamped, Base):
    __tablename__ = "rh_vinculos"

    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"))
    tipo: Mapped[str] = mapped_column(String(12))  # PRINCIPAL | SECUNDARIO | CESSAO | EXPATRIACAO
    inicio: Mapped[date]
    fim: Mapped[date | None]
    observacao: Mapped[str | None] = mapped_column(Text)


class PapelFuncionario(Timestamped, Base):
    __tablename__ = "rh_papeis"

    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    papel: Mapped[str] = mapped_column(String(60))  # ex.: brigadista, membro da CIPA, instrutor interno
    inicio: Mapped[date]
    fim: Mapped[date | None]
    publicavel: Mapped[bool] = mapped_column(Boolean, default=True)


# ---- vagas: perfil de competências e base legal do candidato ------------------------------------

class CompetenciaVaga(Base):
    __tablename__ = "rh_vaga_competencias"
    __table_args__ = (UniqueConstraint("requisicao_id", "competencia_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    requisicao_id: Mapped[int] = mapped_column(ForeignKey("rh_requisicoes_vaga.id"), index=True)
    competencia_id: Mapped[int] = mapped_column(ForeignKey("rh_competencias.id"))
    nivel_minimo: Mapped[int]
    eliminatoria: Mapped[bool] = mapped_column(Boolean, default=False)


class BaseLegalCandidato(Base):
    """LGPD: finalidade, base legal e retenção dos dados de cada candidato."""
    __tablename__ = "rh_candidato_bases_legais"

    id: Mapped[int] = mapped_column(primary_key=True)
    candidatura_id: Mapped[int] = mapped_column(ForeignKey("rh_candidaturas.id"), unique=True)
    base_legal: Mapped[str] = mapped_column(String(30))  # CONSENTIMENTO | PROCEDIMENTO_PRECONTRATUAL | LEGITIMO_INTERESSE
    finalidade: Mapped[str] = mapped_column(Text)
    banco_talentos: Mapped[bool] = mapped_column(Boolean, default=False)
    registrado_em: Mapped[datetime]
    retencao_ate: Mapped[date]
    registrado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
