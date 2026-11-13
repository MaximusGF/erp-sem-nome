"""Administração corporativa: grupo econômico, unidades de negócio, centros de resultado, moedas e câmbio,
calendário corporativo, reservas de numeração e políticas corporativas (Atlas ERP-0001, 0004, 0007 a 0011).

Cadastros globais (acima da coligada): o grupo reúne coligadas, a unidade de negócio atravessa empresas e o
centro de resultado agrupa centros de custo de qualquer coligada do grupo.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, LargeBinary, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped


# ---- grupo econômico (ERP-0001) -------------------------------------------------------------

class GrupoEconomico(Timestamped, Base):
    __tablename__ = "corp_grupos"

    codigo: Mapped[str] = mapped_column(String(30), unique=True)  # também é o "grupo" da consolidação contábil
    razao_social: Mapped[str] = mapped_column(String(150))
    controladora_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"))
    responsavel_legal: Mapped[str | None] = mapped_column(String(120))
    moeda_funcional: Mapped[str] = mapped_column(String(3), default="BRL")
    fuso_horario: Mapped[str] = mapped_column(String(40), default="America/Sao_Paulo")
    segmento: Mapped[str | None] = mapped_column(String(80))
    data_constituicao: Mapped[date | None]
    consolidacao_ativa: Mapped[bool] = mapped_column(default=True)
    regra_intercompany: Mapped[str | None] = mapped_column(Text)
    conselho: Mapped[str | None] = mapped_column(Text)
    situacao: Mapped[str] = mapped_column(String(10), default="ATIVO")  # ATIVO | INATIVO

    integrantes: Mapped[list["ParticipacaoGrupo"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                                  order_by="ParticipacaoGrupo.id")


class ParticipacaoGrupo(Base):
    __tablename__ = "corp_grupo_integrantes"

    id: Mapped[int] = mapped_column(primary_key=True)
    grupo_id: Mapped[int] = mapped_column(ForeignKey("corp_grupos.id", ondelete="CASCADE"), index=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    percentual: Mapped[Decimal] = mapped_column(Numeric(7, 4))  # participação da controladora
    entrada: Mapped[date]
    saida: Mapped[date | None]


# ---- unidades de negócio (ERP-0004) e centros de resultado (ERP-0007) ------------------------

class UnidadeNegocio(Timestamped, Base):
    __tablename__ = "corp_unidades"

    codigo: Mapped[str] = mapped_column(String(20), unique=True)
    nome: Mapped[str] = mapped_column(String(120))
    responsavel: Mapped[str | None] = mapped_column(String(120))
    area_funcional: Mapped[str | None] = mapped_column(String(60))
    orcamento_anual: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    meta_operacional: Mapped[str | None] = mapped_column(String(300))
    situacao: Mapped[str] = mapped_column(String(10), default="ATIVA")  # ATIVA | INATIVA

    empresas: Mapped[list["UnidadeEmpresa"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                            order_by="UnidadeEmpresa.id")


class UnidadeEmpresa(Base):
    __tablename__ = "corp_unidade_empresas"

    id: Mapped[int] = mapped_column(primary_key=True)
    unidade_id: Mapped[int] = mapped_column(ForeignKey("corp_unidades.id", ondelete="CASCADE"), index=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"))
    percentual_rateio: Mapped[Decimal] = mapped_column(Numeric(7, 4))
    vigencia_inicio: Mapped[date]
    vigencia_fim: Mapped[date | None]


class CentroResultado(Timestamped, Base):
    __tablename__ = "corp_centros_resultado"

    codigo: Mapped[str] = mapped_column(String(20), unique=True)
    nome: Mapped[str] = mapped_column(String(120))
    unidade_id: Mapped[int | None] = mapped_column(ForeignKey("corp_unidades.id"))
    pai_id: Mapped[int | None] = mapped_column(ForeignKey("corp_centros_resultado.id"))
    conta_gerencial: Mapped[str | None] = mapped_column(String(60))
    meta_receita: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))  # meta anual
    meta_margem: Mapped[Decimal | None] = mapped_column(Numeric(7, 2))  # % sobre a receita
    periodo_inicial: Mapped[date | None]
    periodo_final: Mapped[date | None]
    ativo: Mapped[bool] = mapped_column(default=True)


class CentroResultadoCusto(Base):
    """Um centro de custo pertence a um único centro de resultado."""
    __tablename__ = "corp_cr_centros_custo"

    id: Mapped[int] = mapped_column(primary_key=True)
    centro_resultado_id: Mapped[int] = mapped_column(ForeignKey("corp_centros_resultado.id", ondelete="CASCADE"),
                                                     index=True)
    centro_custo_id: Mapped[int] = mapped_column(ForeignKey("centros_custo.id"), unique=True)


class CentroResultadoIndicador(Base):
    __tablename__ = "corp_cr_indicadores"
    __table_args__ = (UniqueConstraint("centro_resultado_id", "indicador_id", name="uq_cr_indicador"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    centro_resultado_id: Mapped[int] = mapped_column(ForeignKey("corp_centros_resultado.id", ondelete="CASCADE"),
                                                     index=True)
    indicador_id: Mapped[int] = mapped_column(ForeignKey("ctl_indicadores.id"))
    meta: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    responsavel: Mapped[str | None] = mapped_column(String(120))


# ---- moedas e câmbio (ERP-0008) ---------------------------------------------------------------

class Moeda(Timestamped, Base):
    __tablename__ = "corp_moedas"

    codigo: Mapped[str] = mapped_column(String(3), unique=True)  # ISO 4217
    nome: Mapped[str] = mapped_column(String(60))
    simbolo: Mapped[str] = mapped_column(String(6))
    casas_decimais: Mapped[int] = mapped_column(default=2)
    arredondamento: Mapped[str] = mapped_column(String(10), default="NORMAL")  # NORMAL | TRUNCAR
    dias_validade_cotacao: Mapped[int] = mapped_column(default=5)  # cotação mais antiga aceita na conversão
    ativa: Mapped[bool] = mapped_column(default=True)


class Cotacao(Base):
    __tablename__ = "corp_cotacoes"
    __table_args__ = (UniqueConstraint("moeda_origem", "moeda_destino", "data", "tipo", name="uq_cotacao"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    moeda_origem: Mapped[str] = mapped_column(String(3), index=True)
    moeda_destino: Mapped[str] = mapped_column(String(3), default="BRL")
    data: Mapped[date] = mapped_column(index=True)
    tipo: Mapped[str] = mapped_column(String(8), default="PTAX")  # PTAX | COMPRA | VENDA | MEDIA | FISCAL
    valor: Mapped[Decimal] = mapped_column(Numeric(18, 8))  # 1 unidade da origem = valor na destino
    fonte: Mapped[str] = mapped_column(String(30), default="MANUAL")  # MANUAL | BCB_PTAX | ARQUIVO
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


# ---- calendário corporativo (ERP-0009) --------------------------------------------------------

class DataEspecial(Timestamped, Base):
    """Feriado, ponto facultativo ou expediente extra, com abrangência nacional, estadual, municipal ou da filial.

    Os feriados nacionais fixos e móveis são calculados (`app.common.feriados_nacionais`); os cadastrados pelo RH
    em Folha → Feriados também entram no calendário."""
    __tablename__ = "corp_datas_especiais"

    data: Mapped[date] = mapped_column(index=True)
    descricao: Mapped[str] = mapped_column(String(100))
    natureza: Mapped[str] = mapped_column(String(18), default="FERIADO")  # FERIADO | PONTO_FACULTATIVO | EXPEDIENTE_EXTRA
    abrangencia: Mapped[str] = mapped_column(String(10), default="NACIONAL")  # NACIONAL | ESTADUAL | MUNICIPAL | FILIAL
    uf: Mapped[str | None] = mapped_column(String(2))
    codigo_ibge: Mapped[str | None] = mapped_column(String(7))
    filial_id: Mapped[int | None] = mapped_column(ForeignKey("filiais.id"))
    recorrente: Mapped[bool] = mapped_column(default=False)  # repete todo ano no mesmo dia e mês
    bancario: Mapped[bool] = mapped_column(default=False)  # só os bancos fecham (não afeta o expediente)
    compensacao: Mapped[str | None] = mapped_column(String(200))


class ExpedienteFilial(Base):
    __tablename__ = "corp_expedientes"

    id: Mapped[int] = mapped_column(primary_key=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), unique=True)
    sabado_util: Mapped[bool] = mapped_column(default=False)
    domingo_util: Mapped[bool] = mapped_column(default=False)
    ponto_facultativo_util: Mapped[bool] = mapped_column(default=False)


# ---- políticas corporativas (ERP-0011) ----------------------------------------------------------

class Politica(Timestamped, Base):
    __tablename__ = "corp_politicas"

    codigo: Mapped[str] = mapped_column(String(30), unique=True)
    tipo: Mapped[str] = mapped_column(String(30))  # COMPRAS | ALCADAS | VIAGENS | TI | COMPLIANCE | LGPD | ...
    titulo: Mapped[str] = mapped_column(String(150))
    vigencia_inicial: Mapped[date | None]
    vigencia_final: Mapped[date | None]
    unidades: Mapped[str] = mapped_column(Text, default="[]")  # JSON: ids de corp_unidades (vazio = todas)
    perfis: Mapped[str] = mapped_column(Text, default="[]")  # V10 F25: JSON ids de perfis do público (vazio = todos)
    excecoes_permitidas: Mapped[str | None] = mapped_column(Text)
    aprovador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    exige_ciencia: Mapped[bool] = mapped_column(default=True)
    estado: Mapped[str] = mapped_column(String(10), default="RASCUNHO")  # RASCUNHO | VIGENTE | REVOGADA

    versoes: Mapped[list["VersaoPolitica"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                           order_by="VersaoPolitica.revisao")


class VersaoPolitica(Base):
    __tablename__ = "corp_politica_versoes"
    __table_args__ = (UniqueConstraint("politica_id", "revisao", name="uq_versao_politica"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    politica_id: Mapped[int] = mapped_column(ForeignKey("corp_politicas.id", ondelete="CASCADE"), index=True)
    revisao: Mapped[int]
    alteracao: Mapped[str] = mapped_column(String(500))
    texto: Mapped[str] = mapped_column(Text)
    anexo_nome: Mapped[str | None] = mapped_column(String(150))
    anexo_tipo: Mapped[str | None] = mapped_column(String(80))
    anexo: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    autor_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    estado: Mapped[str] = mapped_column(String(12), default="RASCUNHO")
    # RASCUNHO | EM_APROVACAO | APROVADA | REPROVADA | SUBSTITUIDA
    parecer: Mapped[str | None] = mapped_column(String(500))
    criada_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    aprovada_em: Mapped[datetime | None] = mapped_column(DateTime)


class CienciaPolitica(Base):
    __tablename__ = "corp_politica_ciencias"
    __table_args__ = (UniqueConstraint("versao_id", "usuario_id", name="uq_ciencia_politica"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    versao_id: Mapped[int] = mapped_column(ForeignKey("corp_politica_versoes.id", ondelete="CASCADE"), index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    em: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    documento_id: Mapped[int | None] = mapped_column(ForeignKey("doc_documentos.id"))  # V10 F25: registro no DMS


class VisualizacaoPolitica(Base):
    """V10 F25: o usuário abriu a versão antes de dar ciência."""
    __tablename__ = "corp_politica_visualizacoes"
    __table_args__ = (UniqueConstraint("versao_id", "usuario_id", name="uq_visualizacao_politica"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    versao_id: Mapped[int] = mapped_column(ForeignKey("corp_politica_versoes.id", ondelete="CASCADE"), index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    em: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


# ---- organograma e hierarquia de chefias (ERP-0005) -----------------------------------------------

TIPOS_NO = ("PRESIDENCIA", "DIRETORIA", "GERENCIA", "COORDENACAO", "SETOR", "EQUIPE")


class NoOrganograma(Timestamped, Base):
    """Caixa do organograma: área com chefe e substituto; o departamento da folha dá o quadro de pessoas."""
    __tablename__ = "corp_organograma"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo", name="uq_no_organograma"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    nome: Mapped[str] = mapped_column(String(120))
    tipo: Mapped[str] = mapped_column(String(12))
    pai_id: Mapped[int | None] = mapped_column(ForeignKey("corp_organograma.id"), index=True)
    chefe_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    substituto_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    departamento_id: Mapped[int | None] = mapped_column(ForeignKey("departamentos.id"))
    centro_custo_id: Mapped[int | None] = mapped_column(ForeignKey("centros_custo.id"))
    filial_id: Mapped[int | None] = mapped_column(ForeignKey("filiais.id"))
    ordem: Mapped[int] = mapped_column(default=0)
    ativo: Mapped[bool] = mapped_column(default=True)


class HistoricoCrCusto(Base):
    """Vigência da atribuição de um centro de custo a um centro de resultado (v5 IJPN-12-03)."""
    __tablename__ = "corp_cr_historico"

    id: Mapped[int] = mapped_column(primary_key=True)
    centro_custo_id: Mapped[int] = mapped_column(ForeignKey("centros_custo.id"), index=True)
    centro_resultado_id: Mapped[int] = mapped_column(ForeignKey("corp_centros_resultado.id"), index=True)
    vigente_desde: Mapped[date]
    vigente_ate: Mapped[date | None]
