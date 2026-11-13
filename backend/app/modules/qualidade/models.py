"""Qualidade e conformidade (Atlas ERP-0258 a ERP-0268): plano de controle, inspeção em estoque/processo/final,
não conformidade, quarentena, CAPA, auditoria interna, homologação de fornecedor, calibração de instrumentos,
reclamação de cliente e indicadores.

A inspeção de RECEBIMENTO continua no estoque (`est_inspecoes`); aqui só se lê e se abre a não conformidade.
O bloqueio de lote é sempre feito pelo serviço do estoque (`estoque.wms.situacao_lote`).
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped


class EventoQualidade(Base):
    """Trilha dos documentos da qualidade (linha do tempo)."""
    __tablename__ = "qua_eventos"

    id: Mapped[int] = mapped_column(primary_key=True)
    documento_tipo: Mapped[str] = mapped_column(String(20), index=True)
    documento_id: Mapped[int] = mapped_column(index=True)
    acao: Mapped[str] = mapped_column(String(40))
    descricao: Mapped[str] = mapped_column(String(500), default="")
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    data_hora: Mapped[datetime] = mapped_column(index=True)


# ---- ERP-0258 plano de controle --------------------------------------------------------------------------

class PlanoControle(Timestamped, Base):
    __tablename__ = "qua_planos"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo", "versao", name="uq_qua_plano_versao"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    versao: Mapped[int] = mapped_column(default=1)
    descricao: Mapped[str] = mapped_column(String(120))
    tipo: Mapped[str] = mapped_column(String(12))  # RECEBIMENTO | PROCESSO | FINAL | ESTOQUE
    produto_id: Mapped[int | None] = mapped_column(ForeignKey("produtos.id"))
    processo_origem: Mapped[str | None] = mapped_column(String(80))
    norma_aplicavel: Mapped[str | None] = mapped_column(String(80))
    etapa_inspecao: Mapped[str] = mapped_column(String(60))
    caracteristica: Mapped[str] = mapped_column(String(120))
    metodo_ensaio: Mapped[str] = mapped_column(String(14))
    tamanho_amostra: Mapped[int] = mapped_column(default=1)
    criterio_aceite: Mapped[str] = mapped_column(String(200))
    frequencia: Mapped[str] = mapped_column(String(12))
    status: Mapped[str] = mapped_column(String(10), default="RASCUNHO", index=True)  # RASCUNHO | VIGENTE | OBSOLETO
    criado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_em: Mapped[datetime | None]

    parametros: Mapped[list["ParametroPlano"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                              order_by="ParametroPlano.id")


class ParametroPlano(Base):
    __tablename__ = "qua_plano_parametros"

    id: Mapped[int] = mapped_column(primary_key=True)
    plano_id: Mapped[int] = mapped_column(ForeignKey("qua_planos.id", ondelete="CASCADE"), index=True)
    variavel: Mapped[str] = mapped_column(String(80))
    unidade: Mapped[str] = mapped_column(String(10))
    nominal: Mapped[Decimal | None] = mapped_column(Numeric(15, 4))
    limite_inferior: Mapped[Decimal | None] = mapped_column(Numeric(15, 4))
    limite_superior: Mapped[Decimal | None] = mapped_column(Numeric(15, 4))


# ---- ERP-0260 inspeção em estoque (e em processo/final, para a produção) -----------------------------------

class InspecaoQualidade(Timestamped, Base):
    __tablename__ = "qua_inspecoes"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    tipo: Mapped[str] = mapped_column(String(10), default="ESTOQUE")  # ESTOQUE | PROCESSO | FINAL
    plano_id: Mapped[int | None] = mapped_column(ForeignKey("qua_planos.id"))
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    local_id: Mapped[int | None] = mapped_column(ForeignKey("locais_estoque.id"))
    localizacao: Mapped[str | None] = mapped_column(String(60))
    lote_id: Mapped[int | None] = mapped_column(ForeignKey("est_lotes.id"), index=True)
    ordem_ref: Mapped[str | None] = mapped_column(String(60))  # ordem de produção (processo/final)
    etapa: Mapped[str | None] = mapped_column(String(60))
    motivo: Mapped[str] = mapped_column(String(14))
    plano_amostragem: Mapped[str] = mapped_column(String(120))
    tamanho_amostra: Mapped[int] = mapped_column(default=1)
    instrumento_id: Mapped[int | None] = mapped_column(ForeignKey("qua_instrumentos.id"))
    inspetor_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    data_analise: Mapped[date | None]
    status: Mapped[str] = mapped_column(String(12), default="ABERTA", index=True)
    # ABERTA | EM_INSPECAO | APROVADA | REPROVADA | CANCELADA
    bloquear_lote: Mapped[bool] = mapped_column(default=True)
    bloqueou_lote: Mapped[bool] = mapped_column(default=False)
    resultado: Mapped[str | None] = mapped_column(String(500))
    nao_conformidade_id: Mapped[int | None] = mapped_column(ForeignKey("qua_nao_conformidades.id"))

    amostras: Mapped[list["AmostraInspecao"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                             order_by="AmostraInspecao.id")


class AmostraInspecao(Base):
    __tablename__ = "qua_inspecao_amostras"

    id: Mapped[int] = mapped_column(primary_key=True)
    inspecao_id: Mapped[int] = mapped_column(ForeignKey("qua_inspecoes.id", ondelete="CASCADE"), index=True)
    codigo_amostra: Mapped[str] = mapped_column(String(30))
    parametro: Mapped[str | None] = mapped_column(String(80))
    medida: Mapped[Decimal | None] = mapped_column(Numeric(15, 4))
    observacao: Mapped[str | None] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(14))  # CONFORME | NAO_CONFORME


# ---- ERP-0261 não conformidade -----------------------------------------------------------------------------

class NaoConformidade(Timestamped, Base):
    __tablename__ = "qua_nao_conformidades"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    origem: Mapped[str] = mapped_column(String(14), index=True)
    # RECEBIMENTO | ESTOQUE | PROCESSO | PRODUTO_FINAL | CLIENTE | AUDITORIA | FORNECEDOR | INTERNA
    origem_tipo: Mapped[str | None] = mapped_column(String(20))  # documento que originou (INSPECAO_EST, ...)
    origem_id: Mapped[int | None]
    data: Mapped[date]
    descricao: Mapped[str] = mapped_column(String(1000))
    severidade: Mapped[str] = mapped_column(String(8))  # BAIXA | MEDIA | ALTA | CRITICA
    produto_id: Mapped[int | None] = mapped_column(ForeignKey("produtos.id"))
    lote_id: Mapped[int | None] = mapped_column(ForeignKey("est_lotes.id"), index=True)
    servico_afetado: Mapped[str | None] = mapped_column(String(120))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    responsavel_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    fornecedor_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    cliente_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    bloqueio_estoque: Mapped[bool] = mapped_column(default=False)
    quarentena_id: Mapped[int | None]  # qua_quarentenas.id (sem FK: a quarentena já aponta para a NC)
    causa_provavel: Mapped[str | None] = mapped_column(String(500))
    disposicao: Mapped[str | None] = mapped_column(String(16))
    # USO_COMO_ESTA | RETRABALHO | SUCATA | DEVOLUCAO | REJEICAO
    custo: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)  # custo da não qualidade
    status: Mapped[str] = mapped_column(String(14), default="ABERTA", index=True)
    # ABERTA | EM_ANALISE | EM_TRATAMENTO | ENCERRADA | CANCELADA
    encerrada_em: Mapped[date | None]
    motivo_cancelamento: Mapped[str | None] = mapped_column(String(300))

    evidencias: Mapped[list["EvidenciaNaoConformidade"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="EvidenciaNaoConformidade.id")


class EvidenciaNaoConformidade(Base):
    __tablename__ = "qua_nc_evidencias"

    id: Mapped[int] = mapped_column(primary_key=True)
    nao_conformidade_id: Mapped[int] = mapped_column(ForeignKey("qua_nao_conformidades.id", ondelete="CASCADE"),
                                                     index=True)
    arquivo: Mapped[str] = mapped_column(String(300))  # nome/URL/hash do arquivo na gestão documental
    tipo: Mapped[str] = mapped_column(String(10))  # FOTO | LAUDO | DOCUMENTO | VIDEO | OUTRO
    coletado_em: Mapped[date]
    descricao: Mapped[str | None] = mapped_column(String(200))


# ---- ERP-0262 quarentena e liberação -----------------------------------------------------------------------

class Quarentena(Timestamped, Base):
    __tablename__ = "qua_quarentenas"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    origem: Mapped[str] = mapped_column(String(22))  # NAO_CONFORMIDADE | INSPECAO | MANUAL
    nao_conformidade_id: Mapped[int | None] = mapped_column(ForeignKey("qua_nao_conformidades.id"))
    local_quarentena: Mapped[str] = mapped_column(String(60))
    motivo: Mapped[str] = mapped_column(String(300))
    quantidade_bloqueada: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    liberacao_permitida: Mapped[str | None] = mapped_column(String(300))  # condição para liberar
    laudo: Mapped[str | None] = mapped_column(String(300))
    documento_qualidade: Mapped[str] = mapped_column(String(120))
    retido_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    autorizado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    data_decisao: Mapped[date | None]
    observacao_decisao: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(16), default="RETIDA", index=True)
    # RETIDA | LIBERADA | LIBERADA_PARCIAL | REJEITADA | CANCELADA

    itens: Mapped[list["ItemRetido"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                     order_by="ItemRetido.id")


class ItemRetido(Base):
    __tablename__ = "qua_quarentena_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    quarentena_id: Mapped[int] = mapped_column(ForeignKey("qua_quarentenas.id", ondelete="CASCADE"), index=True)
    lote_id: Mapped[int] = mapped_column(ForeignKey("est_lotes.id"), index=True)
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    destino: Mapped[str | None] = mapped_column(String(12))  # LIBERAR | RETRABALHAR | DEVOLVER | SUCATEAR
    bloqueou: Mapped[bool] = mapped_column(default=False)  # o bloqueio do lote foi feito por esta quarentena


# ---- ERP-0263 ação corretiva/preventiva (CAPA) -------------------------------------------------------------

class Capa(Timestamped, Base):
    __tablename__ = "qua_capas"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    tipo: Mapped[str] = mapped_column(String(10))  # CORRETIVA | PREVENTIVA
    nao_conformidade_id: Mapped[int | None] = mapped_column(ForeignKey("qua_nao_conformidades.id"), index=True)
    titulo: Mapped[str] = mapped_column(String(200))
    causa_raiz: Mapped[str] = mapped_column(String(1000))
    metodo_analise: Mapped[str] = mapped_column(String(14))  # CINCO_PORQUES | ISHIKAWA | PDCA | A3 | OITO_D | FMEA
    acao_imediata: Mapped[str] = mapped_column(String(500))
    acao_corretiva: Mapped[str] = mapped_column(String(1000))
    dono_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    data_limite: Mapped[date]
    criterio_eficacia: Mapped[str] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(14), default="ABERTA", index=True)
    # ABERTA | EM_EXECUCAO | EM_VERIFICACAO | ENCERRADA | CANCELADA
    eficaz: Mapped[bool | None]
    verificacao: Mapped[str | None] = mapped_column(String(500))
    verificado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    verificado_em: Mapped[date | None]
    motivo_cancelamento: Mapped[str | None] = mapped_column(String(300))
    # claude-2 — V10 pacote B (AUT-081): quando a eficácia pode ser verificada e a última cobrança enviada
    data_verificacao_prevista: Mapped[date | None]
    ultima_cobranca_eficacia: Mapped[date | None]

    acoes: Mapped[list["AcaoCapa"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                   order_by="AcaoCapa.id")


class AcaoCapa(Base):
    __tablename__ = "qua_capa_acoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    capa_id: Mapped[int] = mapped_column(ForeignKey("qua_capas.id", ondelete="CASCADE"), index=True)
    descricao: Mapped[str] = mapped_column(String(300))
    responsavel_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    prazo: Mapped[date]
    evidencia: Mapped[str | None] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(10), default="PENDENTE")  # PENDENTE | CONCLUIDA
    concluida_em: Mapped[date | None]


# ---- ERP-0264 auditoria interna ----------------------------------------------------------------------------

class AuditoriaQualidade(Timestamped, Base):
    __tablename__ = "qua_auditorias"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    programa_auditoria: Mapped[str] = mapped_column(String(80))
    norma_criterio: Mapped[str] = mapped_column(String(120))
    processo: Mapped[str] = mapped_column(String(80))
    auditor: Mapped[str] = mapped_column(String(120))
    auditado: Mapped[str] = mapped_column(String(120))
    data_prevista: Mapped[date]
    data_realizada: Mapped[date | None]
    escopo: Mapped[str] = mapped_column(String(500))
    achados_resumo: Mapped[str | None] = mapped_column(String(1000))
    plano_tratamento: Mapped[str | None] = mapped_column(String(1000))
    status: Mapped[str] = mapped_column(String(12), default="PLANEJADA", index=True)
    # PLANEJADA | EM_EXECUCAO | CONCLUIDA | ENCERRADA | CANCELADA

    achados: Mapped[list["AchadoAuditoria"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                            order_by="AchadoAuditoria.id")


class AchadoAuditoria(Base):
    __tablename__ = "qua_auditoria_achados"

    id: Mapped[int] = mapped_column(primary_key=True)
    auditoria_id: Mapped[int] = mapped_column(ForeignKey("qua_auditorias.id", ondelete="CASCADE"), index=True)
    requisito: Mapped[str] = mapped_column(String(120))
    descricao: Mapped[str] = mapped_column(String(500))
    evidencia: Mapped[str] = mapped_column(String(300))
    gravidade: Mapped[str] = mapped_column(String(10))  # OBSERVACAO | MELHORIA | NC_MENOR | NC_MAIOR
    nao_conformidade_id: Mapped[int | None] = mapped_column(ForeignKey("qua_nao_conformidades.id"))


# ---- ERP-0265 homologação de fornecedor --------------------------------------------------------------------

class HomologacaoQualidade(Timestamped, Base):
    __tablename__ = "qua_homologacoes"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    fornecedor_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    categoria: Mapped[str] = mapped_column(String(14))
    # MATERIA_PRIMA | MATERIAL | SERVICO | EMBALAGEM | LOGISTICA | EQUIPAMENTO
    avaliacao_capacidade: Mapped[str | None] = mapped_column(String(500))
    questionario: Mapped[str | None] = mapped_column(String(1000))
    certificacao: Mapped[str | None] = mapped_column(String(120))
    certificacao_validade: Mapped[date | None]
    criticidade: Mapped[str] = mapped_column(String(6))  # BAIXA | MEDIA | ALTA
    documentos_legais: Mapped[str | None] = mapped_column(String(500))
    pontuacao: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=0)  # 0 a 100
    status: Mapped[str] = mapped_column(String(22), default="EM_AVALIACAO", index=True)
    # EM_AVALIACAO | HOMOLOGADO | HOMOLOGADO_CONDICIONAL | REPROVADO | SUSPENSO
    validade: Mapped[date | None]
    justificativa: Mapped[str | None] = mapped_column(String(500))
    avaliado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    avaliado_em: Mapped[date | None]

    criterios: Mapped[list["CriterioHomologacao"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                                  order_by="CriterioHomologacao.id")


class CriterioHomologacao(Base):
    __tablename__ = "qua_homologacao_criterios"

    id: Mapped[int] = mapped_column(primary_key=True)
    homologacao_id: Mapped[int] = mapped_column(ForeignKey("qua_homologacoes.id", ondelete="CASCADE"), index=True)
    criterio: Mapped[str] = mapped_column(String(80))
    peso: Mapped[Decimal] = mapped_column(Numeric(6, 2))
    nota: Mapped[Decimal] = mapped_column(Numeric(5, 2))  # 0 a 10
    evidencia: Mapped[str | None] = mapped_column(String(300))


# ---- ERP-0266 certificações e calibrações ------------------------------------------------------------------

class Instrumento(Timestamped, Base):
    __tablename__ = "qua_instrumentos"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo", name="uq_qua_instrumento"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    descricao: Mapped[str] = mapped_column(String(120))
    tipo: Mapped[str | None] = mapped_column(String(40))
    fabricante: Mapped[str | None] = mapped_column(String(60))
    numero_serie: Mapped[str | None] = mapped_column(String(40))
    faixa: Mapped[str | None] = mapped_column(String(60))
    tolerancia: Mapped[Decimal] = mapped_column(Numeric(15, 6))  # erro máximo admissível
    periodicidade_meses: Mapped[int] = mapped_column(default=12)
    localizacao: Mapped[str | None] = mapped_column(String(60))
    status: Mapped[str] = mapped_column(String(10), default="ATIVO")  # ATIVO | BLOQUEADO | INATIVO
    proxima_validade: Mapped[date | None]
    motivo_bloqueio: Mapped[str | None] = mapped_column(String(300))


class Calibracao(Timestamped, Base):
    __tablename__ = "qua_calibracoes"

    instrumento_id: Mapped[int] = mapped_column(ForeignKey("qua_instrumentos.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    tipo_calibracao: Mapped[str] = mapped_column(String(12))  # INTERNA | EXTERNA | VERIFICACAO
    laboratorio: Mapped[str] = mapped_column(String(120))
    acreditacao: Mapped[str | None] = mapped_column(String(40))  # nº de acreditação RBC
    data_execucao: Mapped[date]
    proxima_validade: Mapped[date]
    incerteza: Mapped[Decimal | None] = mapped_column(Numeric(15, 6))
    certificado: Mapped[str | None] = mapped_column(String(300))
    resultado: Mapped[str | None] = mapped_column(String(10))  # APROVADO | REPROVADO
    status: Mapped[str] = mapped_column(String(10), default="RASCUNHO", index=True)
    # RASCUNHO | APROVADA | REPROVADA | CANCELADA
    efetivado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))

    pontos: Mapped[list["PontoCalibracao"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                           order_by="PontoCalibracao.id")


class PontoCalibracao(Base):
    __tablename__ = "qua_calibracao_pontos"

    id: Mapped[int] = mapped_column(primary_key=True)
    calibracao_id: Mapped[int] = mapped_column(ForeignKey("qua_calibracoes.id", ondelete="CASCADE"), index=True)
    grandeza: Mapped[str] = mapped_column(String(60))
    valor_padrao: Mapped[Decimal] = mapped_column(Numeric(15, 6))
    valor_medido: Mapped[Decimal] = mapped_column(Numeric(15, 6))
    desvio: Mapped[Decimal] = mapped_column(Numeric(15, 6), default=0)


# ---- ERP-0267 reclamações e garantia -----------------------------------------------------------------------

class Reclamacao(Timestamped, Base):
    __tablename__ = "qua_reclamacoes"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    cliente_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    nota_venda: Mapped[str] = mapped_column(String(20))
    lote_id: Mapped[int | None] = mapped_column(ForeignKey("est_lotes.id"))
    serie: Mapped[str | None] = mapped_column(String(60))
    data_abertura: Mapped[date]
    descricao_falha: Mapped[str] = mapped_column(String(1000))
    severidade: Mapped[str] = mapped_column(String(8))
    prazo_resposta: Mapped[date]
    procedente: Mapped[bool | None]
    analise: Mapped[str | None] = mapped_column(String(1000))
    em_garantia: Mapped[bool | None]
    tratativa: Mapped[str | None] = mapped_column(String(12))  # REPARO | TROCA | DEVOLUCAO | CREDITO | IMPROCEDENTE
    tratativa_descricao: Mapped[str | None] = mapped_column(String(500))
    custo: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    respondida_em: Mapped[date | None]
    aceite_cliente: Mapped[bool | None]
    aceite_em: Mapped[date | None]
    aceite_observacao: Mapped[str | None] = mapped_column(String(300))
    nao_conformidade_id: Mapped[int | None] = mapped_column(ForeignKey("qua_nao_conformidades.id"))
    status: Mapped[str] = mapped_column(String(12), default="ABERTA", index=True)
    # ABERTA | EM_ANALISE | RESPONDIDA | ENCERRADA | CANCELADA

    evidencias: Mapped[list["EvidenciaReclamacao"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                                   order_by="EvidenciaReclamacao.id")


class EvidenciaReclamacao(Base):
    __tablename__ = "qua_reclamacao_evidencias"

    id: Mapped[int] = mapped_column(primary_key=True)
    reclamacao_id: Mapped[int] = mapped_column(ForeignKey("qua_reclamacoes.id", ondelete="CASCADE"), index=True)
    tipo: Mapped[str] = mapped_column(String(10))  # FOTO | DOCUMENTO | TESTE
    referencia: Mapped[str] = mapped_column(String(300))
    descricao: Mapped[str | None] = mapped_column(String(200))


# ---- ERP-0268 indicadores e melhorias ----------------------------------------------------------------------

class IndicadorQualidade(Timestamped, Base):
    __tablename__ = "qua_indicadores"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo", name="uq_qua_indicador"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    indicador: Mapped[str] = mapped_column(String(120))
    processo: Mapped[str] = mapped_column(String(80))
    metrica: Mapped[str] = mapped_column(String(30))  # fonte automática (ver service.METRICAS) ou MANUAL
    unidade: Mapped[str] = mapped_column(String(10))
    sentido: Mapped[str] = mapped_column(String(14))  # MAIOR_MELHOR | MENOR_MELHOR
    meta: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    ativo: Mapped[bool] = mapped_column(default=True)

    serie: Mapped[list["SerieIndicador"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                         order_by="SerieIndicador.competencia")


class SerieIndicador(Base):
    __tablename__ = "qua_indicador_serie"
    __table_args__ = (UniqueConstraint("indicador_id", "competencia", name="uq_qua_indicador_competencia"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    indicador_id: Mapped[int] = mapped_column(ForeignKey("qua_indicadores.id", ondelete="CASCADE"), index=True)
    competencia: Mapped[date]  # primeiro dia do mês
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    meta: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    variacao: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    resultado: Mapped[str] = mapped_column(String(14))  # ATINGIDO | NAO_ATINGIDO
    origem: Mapped[str] = mapped_column(String(10))  # AUTOMATICA | MANUAL
    custo_nao_qualidade: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    plano_melhoria: Mapped[str | None] = mapped_column(Text)
    capa_id: Mapped[int | None] = mapped_column(ForeignKey("qua_capas.id"))
