"""Contratos e jurídico (Atlas ERP-0302 a ERP-0311) e contencioso (processos judiciais e procurações).

Ciclo do contrato: MINUTA → EM_REVISAO (jurídico) → EM_APROVACAO (áreas) → APROVADO → EM_ASSINATURA → VIGENTE →
ENCERRADO | RESCINDIDO; CANCELADO antes da vigência. Cada aprovação, assinatura, aditivo, reajuste e renovação congela
uma versão (snapshot JSON com SHA-256) em `ctr_versoes`; a versão assinada nunca é reescrita.

Integrações (só pelo serviço do outro domínio): financeiro (`gerar_titulos` do cronograma de faturamento, das medições
e da multa rescisória), tesouraria (`acumulado` do índice no reajuste), contábil (`lancar` da provisão de processos),
corporativo (`nao_uteis` na contagem de prazos processuais), documentos (envelope de assinatura, somente leitura).
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped


# ---- biblioteca de cláusulas ---------------------------------------------------------------------

class ClausulaModelo(Timestamped, Base):
    __tablename__ = "ctr_clausulas_modelo"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo", name="uq_ctr_clausula_codigo"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    titulo: Mapped[str] = mapped_column(String(120))
    categoria: Mapped[str] = mapped_column(String(20), default="GERAL")  # GERAL|PAGAMENTO|RESCISAO|LGPD|FORO|...
    texto: Mapped[str] = mapped_column(Text)
    tipos_contrato: Mapped[str | None] = mapped_column(String(200))  # vazio = todos; CSV dos tipos
    obrigatoria: Mapped[bool] = mapped_column(default=False)  # entra obrigatoriamente nos tipos indicados
    ativo: Mapped[bool] = mapped_column(default=True)
    # claude-2 — V10 AUT-085: cláusula padrão que gera obrigação em rascunho quando o contrato vigora
    gera_obrigacao: Mapped[bool] = mapped_column(default=False, server_default="0")
    obrigacao_prazo_dias: Mapped[int | None]  # prazo = início da vigência + N dias
    obrigacao_recorrencia: Mapped[str] = mapped_column(String(10), default="UNICA", server_default="UNICA")
    obrigacao_texto: Mapped[str | None] = mapped_column(String(500))


# ---- contrato (ERP-0302/0303) --------------------------------------------------------------------

class Contrato(Timestamped, Base):
    __tablename__ = "ctr_contratos"
    __table_args__ = (UniqueConstraint("coligada_id", "numero_interno", name="uq_ctr_numero_interno"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    numero_interno: Mapped[str] = mapped_column(String(40))
    tipo_contrato: Mapped[str] = mapped_column(String(24))
    natureza: Mapped[str] = mapped_column(String(8), default="RECEITA")  # RECEITA | DESPESA | SEM_VALOR
    objeto: Mapped[str] = mapped_column(Text)
    contraparte_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    contratante: Mapped[str] = mapped_column(String(150))
    contratado: Mapped[str] = mapped_column(String(150))
    gestor_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    responsavel_juridico_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    vigencia_inicio: Mapped[date]
    vigencia_fim: Mapped[date | None]
    prazo_indeterminado: Mapped[bool] = mapped_column(default=False)
    valor_contrato: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)  # valor original
    valor_atual: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)  # após aditivos e reajustes
    moeda: Mapped[str] = mapped_column(String(3), default="BRL")
    lei_aplicavel: Mapped[str | None] = mapped_column(String(120))
    foro: Mapped[str | None] = mapped_column(String(120))
    versao: Mapped[int] = mapped_column(default=1)
    versao_minuta: Mapped[str] = mapped_column(String(20), default="1")
    anexo_minuta: Mapped[str | None] = mapped_column(String(500))
    estado: Mapped[str] = mapped_column(String(16), default="MINUTA", index=True)
    # faturamento
    periodicidade_faturamento: Mapped[str] = mapped_column(String(10), default="MENSAL")  # MENSAL|TRIMESTRAL|...|UNICA|MEDICAO
    dia_vencimento: Mapped[int] = mapped_column(default=10)
    natureza_financeira_id: Mapped[int | None] = mapped_column(ForeignKey("naturezas_financeiras.id"))
    centro_custo_id: Mapped[int | None] = mapped_column(ForeignKey("centros_custo.id"))
    # reajuste e renovação
    indice_reajuste: Mapped[str | None] = mapped_column(String(10))  # IPCA | IGPM | INPC | FIXO
    percentual_fixo_reajuste: Mapped[Decimal | None] = mapped_column(Numeric(7, 4))
    periodicidade_reajuste_meses: Mapped[int] = mapped_column(default=12)
    data_base_reajuste: Mapped[date | None]
    renovacao_automatica: Mapped[bool] = mapped_column(default=False)
    prazo_aviso_dias: Mapped[int] = mapped_column(default=30)
    multa_rescisoria_percentual: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)
    # assinatura
    areas_aprovadoras: Mapped[str] = mapped_column(String(120), default="JURIDICO,FINANCEIRO")
    ordem_assinatura: Mapped[str] = mapped_column(String(10), default="SEQUENCIAL")  # SEQUENCIAL | PARALELO
    fornecedor_assinatura: Mapped[str] = mapped_column(String(12), default="MANUAL")  # MANUAL | ENVELOPE_ERP | EXTERNO
    envelope_id: Mapped[int | None] = mapped_column(ForeignKey("doc_envelopes.id"))
    hash_documento: Mapped[str | None] = mapped_column(String(64))
    versao_final: Mapped[int | None]
    data_assinatura: Mapped[date | None]
    # vínculos
    formalizacao_id: Mapped[int | None] = mapped_column(ForeignKey("cml_formalizacoes.id"))
    motivo: Mapped[str | None] = mapped_column(String(255))
    encerrado_em: Mapped[date | None]

    partes: Mapped[list["ParteContrato"]] = relationship(cascade="all, delete-orphan", order_by="ParteContrato.id",
                                                         lazy="selectin")
    clausulas: Mapped[list["ClausulaContrato"]] = relationship(cascade="all, delete-orphan",
                                                               order_by="ClausulaContrato.ordem", lazy="selectin")


class ParteContrato(Base):
    __tablename__ = "ctr_partes"

    id: Mapped[int] = mapped_column(primary_key=True)
    contrato_id: Mapped[int] = mapped_column(ForeignKey("ctr_contratos.id", ondelete="CASCADE"), index=True)
    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    papel: Mapped[str] = mapped_column(String(14))  # CONTRATANTE|CONTRATADO|INTERVENIENTE|FIADOR|TESTEMUNHA
    representante: Mapped[str] = mapped_column(String(120))
    documento: Mapped[str | None] = mapped_column(String(20))  # CPF do representante


class ClausulaContrato(Base):
    __tablename__ = "ctr_clausulas"

    id: Mapped[int] = mapped_column(primary_key=True)
    contrato_id: Mapped[int] = mapped_column(ForeignKey("ctr_contratos.id", ondelete="CASCADE"), index=True)
    ordem: Mapped[int]
    modelo_id: Mapped[int | None] = mapped_column(ForeignKey("ctr_clausulas_modelo.id"))
    titulo: Mapped[str] = mapped_column(String(120))
    texto: Mapped[str] = mapped_column(Text)


class VersaoContrato(Base):
    """Snapshot imutável do contrato (cabeçalho, partes, cláusulas) com hash SHA-256."""
    __tablename__ = "ctr_versoes"
    __table_args__ = (UniqueConstraint("contrato_id", "versao", "origem", name="uq_ctr_versao"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    contrato_id: Mapped[int] = mapped_column(ForeignKey("ctr_contratos.id", ondelete="CASCADE"), index=True)
    versao: Mapped[int]
    origem: Mapped[str] = mapped_column(String(12))  # APROVACAO|ASSINATURA|ADITIVO|REAJUSTE|RENOVACAO|RESCISAO
    snapshot: Mapped[str] = mapped_column(Text)
    sha256: Mapped[str] = mapped_column(String(64))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    data: Mapped[datetime] = mapped_column(DateTime)


class EventoContrato(Base):
    __tablename__ = "ctr_eventos"

    id: Mapped[int] = mapped_column(primary_key=True)
    contrato_id: Mapped[int] = mapped_column(ForeignKey("ctr_contratos.id", ondelete="CASCADE"), index=True)
    data: Mapped[datetime] = mapped_column(DateTime)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    acao: Mapped[str] = mapped_column(String(30))
    estado_anterior: Mapped[str | None] = mapped_column(String(16))
    estado_posterior: Mapped[str | None] = mapped_column(String(16))
    descricao: Mapped[str] = mapped_column(String(500))


# ---- obrigações (ERP-0304) -------------------------------------------------------------------------

class Obrigacao(Timestamped, Base):
    __tablename__ = "ctr_obrigacoes"

    contrato_id: Mapped[int] = mapped_column(ForeignKey("ctr_contratos.id"), index=True)
    clausula: Mapped[str] = mapped_column(String(40))  # referência à cláusula (ex.: 5.2)
    versao: Mapped[int] = mapped_column(default=1)  # versão do contrato em que nasceu
    obrigacao: Mapped[str] = mapped_column(Text)
    parte: Mapped[str] = mapped_column(String(12), default="CONTRATADO")  # CONTRATANTE | CONTRATADO
    responsavel_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    prazo: Mapped[date]
    recorrencia: Mapped[str] = mapped_column(String(10), default="UNICA")  # UNICA|MENSAL|TRIMESTRAL|ANUAL
    evidencia_prevista: Mapped[str | None] = mapped_column(String(200))
    multa_por_descumprimento: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    estado: Mapped[str] = mapped_column(String(12), default="PENDENTE", index=True)  # PENDENTE|CUMPRIDA|DESCUMPRIDA|DISPENSADA
    evidencia: Mapped[str | None] = mapped_column(String(500))
    cumprida_em: Mapped[date | None]
    multa_aplicada: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    observacao: Mapped[str | None] = mapped_column(String(500))

    entregas: Mapped[list["EntregaObrigacaoContrato"]] = relationship(cascade="all, delete-orphan",
                                                              order_by="EntregaObrigacaoContrato.id", lazy="selectin")


class EntregaObrigacaoContrato(Base):
    __tablename__ = "ctr_obrigacao_entregas"

    id: Mapped[int] = mapped_column(primary_key=True)
    obrigacao_id: Mapped[int] = mapped_column(ForeignKey("ctr_obrigacoes.id", ondelete="CASCADE"), index=True)
    entregavel: Mapped[str] = mapped_column(String(160))
    prazo: Mapped[date]
    condicao_aceite: Mapped[str] = mapped_column(String(255))
    aceita: Mapped[bool] = mapped_column(default=False)
    aceita_em: Mapped[date | None]


# ---- aprovação e assinatura (ERP-0305) -------------------------------------------------------------

class AprovacaoContrato(Base):
    __tablename__ = "ctr_aprovacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    contrato_id: Mapped[int] = mapped_column(ForeignKey("ctr_contratos.id", ondelete="CASCADE"), index=True)
    versao: Mapped[int]
    area: Mapped[str] = mapped_column(String(12))  # JURIDICO | FINANCEIRO | COMERCIAL | DIRETORIA | COMPLIANCE
    decisao: Mapped[str] = mapped_column(String(10), default="PENDENTE")  # PENDENTE | APROVADO | REPROVADO
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    data: Mapped[datetime | None] = mapped_column(DateTime)
    parecer: Mapped[str | None] = mapped_column(String(500))


class SignatarioContrato(Base):
    __tablename__ = "ctr_signatarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    contrato_id: Mapped[int] = mapped_column(ForeignKey("ctr_contratos.id", ondelete="CASCADE"), index=True)
    ordem: Mapped[int] = mapped_column(default=1)
    nome: Mapped[str] = mapped_column(String(150))
    email: Mapped[str] = mapped_column(String(160))
    documento: Mapped[str | None] = mapped_column(String(14))
    papel: Mapped[str] = mapped_column(String(14), default="PARTE")  # PARTE | TESTEMUNHA | REPRESENTANTE
    assinou: Mapped[bool] = mapped_column(default=False)
    assinado_em: Mapped[datetime | None] = mapped_column(DateTime)
    evidencia: Mapped[str | None] = mapped_column(String(300))  # IP, protocolo do provedor, hash conferido


# ---- aditivos (ERP-0306) ---------------------------------------------------------------------------

class Aditivo(Timestamped, Base):
    __tablename__ = "ctr_aditivos"
    __table_args__ = (UniqueConstraint("contrato_id", "numero", name="uq_ctr_aditivo_numero"),)

    contrato_id: Mapped[int] = mapped_column(ForeignKey("ctr_contratos.id"), index=True)
    numero: Mapped[int]
    tipo_aditivo: Mapped[str] = mapped_column(String(10))  # PRAZO | VALOR | ESCOPO | CLAUSULA | MISTO
    novo_prazo: Mapped[date | None]
    novo_valor: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    alteracao_clausula: Mapped[str | None] = mapped_column(Text)
    justificativa: Mapped[str] = mapped_column(Text)
    autorizacao_excepcional: Mapped[bool] = mapped_column(default=False)  # acima do limite de 25%
    estado: Mapped[str] = mapped_column(String(10), default="RASCUNHO", index=True)  # RASCUNHO|APROVADO|CANCELADO
    aprovacao: Mapped[str | None] = mapped_column(String(255))  # parecer de quem aprovou
    aprovado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_em: Mapped[datetime | None] = mapped_column(DateTime)
    versao_resultante: Mapped[int | None]
    alteracoes: Mapped[str] = mapped_column(Text, default="[]")  # [{campo, anterior, novo, data_vigencia}]


# ---- reajuste (ERP-0307) ---------------------------------------------------------------------------

class Reajuste(Timestamped, Base):
    __tablename__ = "ctr_reajustes"

    contrato_id: Mapped[int] = mapped_column(ForeignKey("ctr_contratos.id"), index=True)
    indice: Mapped[str] = mapped_column(String(10))
    data_base: Mapped[date]
    periodicidade: Mapped[int] = mapped_column(default=12)  # meses
    competencia_inicio: Mapped[str] = mapped_column(String(7))
    competencia_fim: Mapped[str] = mapped_column(String(7))
    indice_realizado: Mapped[Decimal] = mapped_column(Numeric(10, 6))  # % acumulado no período
    valor_anterior: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    valor_novo: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    itens: Mapped[str] = mapped_column(Text, default="[]")  # [{item, valor_base, indice, novo_valor}]
    estado: Mapped[str] = mapped_column(String(10), default="CALCULADO", index=True)  # CALCULADO|APLICADO|CANCELADO
    autorizacao: Mapped[str | None] = mapped_column(String(255))
    autorizado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aplicado_em: Mapped[datetime | None] = mapped_column(DateTime)


# ---- cronograma de faturamento e medições (ERP-0308) -----------------------------------------------

class ParcelaContrato(Base):
    __tablename__ = "ctr_parcelas"
    __table_args__ = (UniqueConstraint("contrato_id", "numero", name="uq_ctr_parcela"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    contrato_id: Mapped[int] = mapped_column(ForeignKey("ctr_contratos.id"), index=True)
    numero: Mapped[int]
    competencia: Mapped[str] = mapped_column(String(7))
    vencimento: Mapped[date]
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    estado: Mapped[str] = mapped_column(String(10), default="PREVISTA", index=True)  # PREVISTA|FATURADA|CANCELADA
    titulo_id: Mapped[int | None] = mapped_column(ForeignKey("titulos.id"))


class MedicaoContrato(Timestamped, Base):
    __tablename__ = "ctr_medicoes"
    __table_args__ = (UniqueConstraint("contrato_id", "numero", name="uq_ctr_medicao"),)

    contrato_id: Mapped[int] = mapped_column(ForeignKey("ctr_contratos.id"), index=True)
    numero: Mapped[int]
    competencia: Mapped[str] = mapped_column(String(7))
    entregavel: Mapped[str] = mapped_column(String(200))
    valor_medido: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    desconto_penalidade: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    retencao: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)  # ISS/INSS/caução retidos
    valor_liquido: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    nota_fiscal: Mapped[str | None] = mapped_column(String(40))
    vencimento: Mapped[date | None]
    estado: Mapped[str] = mapped_column(String(10), default="RASCUNHO", index=True)  # RASCUNHO|APROVADA|FATURADA|CANCELADA
    aceite_gestor_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aceite_em: Mapped[datetime | None] = mapped_column(DateTime)
    titulo_id: Mapped[int | None] = mapped_column(ForeignKey("titulos.id"))

    itens: Mapped[list["ItemMedicaoContrato"]] = relationship(cascade="all, delete-orphan",
                                                              order_by="ItemMedicaoContrato.id", lazy="selectin")


class ItemMedicaoContrato(Base):
    __tablename__ = "ctr_medicao_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    medicao_id: Mapped[int] = mapped_column(ForeignKey("ctr_medicoes.id", ondelete="CASCADE"), index=True)
    servico: Mapped[str] = mapped_column(String(160))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    preco: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))


# ---- renovações e alertas (ERP-0309) ---------------------------------------------------------------

class Renovacao(Timestamped, Base):
    __tablename__ = "ctr_renovacoes"

    contrato_id: Mapped[int] = mapped_column(ForeignKey("ctr_contratos.id"), index=True)
    fim_atual: Mapped[date]
    prazo_aviso: Mapped[date]  # último dia para manifestar a não renovação
    renovacao_automatica: Mapped[bool] = mapped_column(default=False)
    decisao: Mapped[str] = mapped_column(String(12), default="PENDENTE")  # PENDENTE|RENOVAR|NAO_RENOVAR|RENEGOCIAR
    nova_vigencia: Mapped[date | None]
    negociacao: Mapped[str | None] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(String(10), default="ABERTA", index=True)  # ABERTA|APLICADA|ENCERRADA
    decidido_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    decidido_em: Mapped[datetime | None] = mapped_column(DateTime)


class AlertaContrato(Base):
    __tablename__ = "ctr_alertas"
    __table_args__ = (UniqueConstraint("tipo", "referencia", "prazo", name="uq_ctr_alerta"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    contrato_id: Mapped[int | None] = mapped_column(ForeignKey("ctr_contratos.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(14))  # VENCIMENTO|AVISO|OBRIGACAO|GARANTIA|PROCURACAO|PRAZO_PROCESSUAL
    referencia: Mapped[str] = mapped_column(String(40))  # chave do objeto de origem (ex.: OBR:12)
    prazo: Mapped[date]
    destinatario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    descricao: Mapped[str] = mapped_column(String(300))
    estado: Mapped[str] = mapped_column(String(10), default="ABERTO", index=True)  # ABERTO|CIENTE|RESOLVIDO
    criado_em: Mapped[datetime] = mapped_column(DateTime)


# ---- garantias e seguros (ERP-0310) ----------------------------------------------------------------

class GarantiaContratual(Timestamped, Base):
    __tablename__ = "ctr_garantias"

    contrato_id: Mapped[int] = mapped_column(ForeignKey("ctr_contratos.id"), index=True)
    tipo_garantia: Mapped[str] = mapped_column(String(16))  # CAUCAO|SEGURO_GARANTIA|FIANCA_BANCARIA|TITULO_PUBLICO|SEGURO_RC|SEGURO_RISCO
    sentido: Mapped[str] = mapped_column(String(9), default="RECEBIDA")  # RECEBIDA | PRESTADA
    emissor: Mapped[str] = mapped_column(String(150))  # seguradora, banco ou próprio contratado
    numero_apolice: Mapped[str | None] = mapped_column(String(40))
    data_inicio: Mapped[date]
    vencimento: Mapped[date]
    valor_garantia: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    arquivo_garantia: Mapped[str | None] = mapped_column(String(500))
    estado: Mapped[str] = mapped_column(String(10), default="ATIVA", index=True)  # ATIVA|LIBERADA|EXECUTADA|SUBSTITUIDA
    motivo: Mapped[str | None] = mapped_column(String(255))
    titulo_id: Mapped[int | None] = mapped_column(ForeignKey("titulos.id"))  # execução da garantia

    coberturas: Mapped[list["CoberturaGarantia"]] = relationship(cascade="all, delete-orphan",
                                                                 order_by="CoberturaGarantia.id", lazy="selectin")


class CoberturaGarantia(Base):
    __tablename__ = "ctr_garantia_coberturas"

    id: Mapped[int] = mapped_column(primary_key=True)
    garantia_id: Mapped[int] = mapped_column(ForeignKey("ctr_garantias.id", ondelete="CASCADE"), index=True)
    risco: Mapped[str] = mapped_column(String(120))
    limite: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    vigencia: Mapped[date]


# ---- rescisão (ERP-0311) ---------------------------------------------------------------------------

class RescisaoContrato(Timestamped, Base):
    __tablename__ = "ctr_rescisoes"

    contrato_id: Mapped[int] = mapped_column(ForeignKey("ctr_contratos.id"), index=True)
    data_efetiva: Mapped[date]
    motivo_rescisao: Mapped[str] = mapped_column(String(26))  # AMIGAVEL|INADIMPLEMENTO_CONTRAPARTE|INADIMPLEMENTO_PROPRIO|UNILATERAL|...
    iniciativa: Mapped[str] = mapped_column(String(12), default="EMPRESA")  # EMPRESA | CONTRAPARTE | COMUM
    descricao: Mapped[str | None] = mapped_column(Text)
    base_multa: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)  # valor não executado
    percentual_multa: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)
    multas: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    devedor_multa: Mapped[str | None] = mapped_column(String(12))  # EMPRESA | CONTRAPARTE
    pendencias_financeiras: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    devolucoes: Mapped[str | None] = mapped_column(String(500))  # garantias a liberar, bens a devolver
    pendencias: Mapped[str] = mapped_column(Text, default="[]")  # [{obrigacao, valor, responsavel, prazo}]
    documento_rescisao: Mapped[str | None] = mapped_column(String(500))
    aprovacao_juridica: Mapped[str | None] = mapped_column(String(255))
    aprovado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_em: Mapped[datetime | None] = mapped_column(DateTime)
    estado: Mapped[str] = mapped_column(String(10), default="RASCUNHO", index=True)  # RASCUNHO|APROVADA|EFETIVADA|CANCELADA
    titulo_id: Mapped[int | None] = mapped_column(ForeignKey("titulos.id"))


# ---- contencioso: processos judiciais e procurações ------------------------------------------------

class ProcessoJudicial(Timestamped, Base):
    __tablename__ = "jur_processos"
    __table_args__ = (UniqueConstraint("coligada_id", "numero_cnj", name="uq_jur_processo_cnj"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero_cnj: Mapped[str] = mapped_column(String(25))  # NNNNNNN-DD.AAAA.J.TR.OOOO
    tipo: Mapped[str] = mapped_column(String(14))  # CIVEL|TRABALHISTA|TRIBUTARIO|CONSUMIDOR|ADMINISTRATIVO|AMBIENTAL
    polo: Mapped[str] = mapped_column(String(7))  # ATIVO | PASSIVO (posição da empresa)
    objeto: Mapped[str] = mapped_column(Text)
    tribunal: Mapped[str | None] = mapped_column(String(60))
    vara_comarca: Mapped[str | None] = mapped_column(String(120))
    instancia: Mapped[str] = mapped_column(String(10), default="PRIMEIRA")  # PRIMEIRA|SEGUNDA|SUPERIOR|STF
    fase: Mapped[str] = mapped_column(String(14), default="CONHECIMENTO")  # CONHECIMENTO|RECURSAL|EXECUCAO|ACORDO
    data_distribuicao: Mapped[date]
    valor_causa: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_estimado_perda: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    probabilidade_perda: Mapped[str] = mapped_column(String(8), default="POSSIVEL")  # PROVAVEL|POSSIVEL|REMOTA
    valor_provisionado: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    conta_despesa_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))
    conta_provisao_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))
    contrato_id: Mapped[int | None] = mapped_column(ForeignKey("ctr_contratos.id"))
    advogado: Mapped[str | None] = mapped_column(String(120))
    escritorio: Mapped[str | None] = mapped_column(String(120))
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    estado: Mapped[str] = mapped_column(String(10), default="ATIVO", index=True)  # ATIVO|SUSPENSO|ENCERRADO
    resultado: Mapped[str | None] = mapped_column(String(20))  # PROCEDENTE|IMPROCEDENTE|ACORDO|PARCIAL|EXTINTO
    encerrado_em: Mapped[date | None]

    partes: Mapped[list["ParteProcesso"]] = relationship(cascade="all, delete-orphan", order_by="ParteProcesso.id",
                                                         lazy="selectin")


class ParteProcesso(Base):
    __tablename__ = "jur_partes"

    id: Mapped[int] = mapped_column(primary_key=True)
    processo_id: Mapped[int] = mapped_column(ForeignKey("jur_processos.id", ondelete="CASCADE"), index=True)
    polo: Mapped[str] = mapped_column(String(8))  # AUTOR | REU | TERCEIRO
    nome: Mapped[str] = mapped_column(String(150))
    documento: Mapped[str | None] = mapped_column(String(14))
    parceiro_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    advogado: Mapped[str | None] = mapped_column(String(120))


class AndamentoProcesso(Base):
    __tablename__ = "jur_andamentos"

    id: Mapped[int] = mapped_column(primary_key=True)
    processo_id: Mapped[int] = mapped_column(ForeignKey("jur_processos.id", ondelete="CASCADE"), index=True)
    data: Mapped[date]
    tipo: Mapped[str] = mapped_column(String(16))  # ANDAMENTO|INSTANCIA|SENTENCA|RECURSO|ACORDO|REAVALIACAO|ENCERRAMENTO
    instancia: Mapped[str] = mapped_column(String(10))
    descricao: Mapped[str] = mapped_column(String(1000))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class PrazoProcessual(Base):
    __tablename__ = "jur_prazos"

    id: Mapped[int] = mapped_column(primary_key=True)
    processo_id: Mapped[int] = mapped_column(ForeignKey("jur_processos.id", ondelete="CASCADE"), index=True)
    descricao: Mapped[str] = mapped_column(String(200))
    data_intimacao: Mapped[date]
    dias: Mapped[int]
    contagem: Mapped[str] = mapped_column(String(8), default="UTEIS")  # UTEIS (CPC art. 219) | CORRIDOS
    em_dobro: Mapped[bool] = mapped_column(default=False)  # litisconsortes com procuradores distintos (art. 229)
    inicio_contagem: Mapped[date]
    vencimento: Mapped[date]
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    estado: Mapped[str] = mapped_column(String(8), default="ABERTO", index=True)  # ABERTO|CUMPRIDO|PERDIDO
    cumprido_em: Mapped[date | None]
    protocolo: Mapped[str | None] = mapped_column(String(60))


class Audiencia(Base):
    __tablename__ = "jur_audiencias"

    id: Mapped[int] = mapped_column(primary_key=True)
    processo_id: Mapped[int] = mapped_column(ForeignKey("jur_processos.id", ondelete="CASCADE"), index=True)
    data_hora: Mapped[datetime] = mapped_column(DateTime, index=True)
    tipo: Mapped[str] = mapped_column(String(12))  # CONCILIACAO|INSTRUCAO|JULGAMENTO|UNA|MEDIACAO
    local: Mapped[str | None] = mapped_column(String(200))  # sala ou link da audiência telepresencial
    responsavel: Mapped[str | None] = mapped_column(String(120))
    preposto: Mapped[str | None] = mapped_column(String(120))
    estado: Mapped[str] = mapped_column(String(11), default="AGENDADA")  # AGENDADA|REALIZADA|REDESIGNADA|CANCELADA
    resultado: Mapped[str | None] = mapped_column(String(1000))


class ProvisaoProcesso(Base):
    """Histórico da provisão (CPC 25 / NBC TG 25): provável provisiona; possível só divulga; remota nada."""
    __tablename__ = "jur_provisoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    processo_id: Mapped[int] = mapped_column(ForeignKey("jur_processos.id", ondelete="CASCADE"), index=True)
    data: Mapped[date]
    probabilidade: Mapped[str] = mapped_column(String(8))
    valor_estimado: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    valor_anterior: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    valor_novo: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    lancamento_id: Mapped[int | None] = mapped_column(ForeignKey("lancamentos_contabeis.id"))
    justificativa: Mapped[str] = mapped_column(String(500))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class Procuracao(Timestamped, Base):
    __tablename__ = "jur_procuracoes"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(10))  # AD_JUDICIA | AD_NEGOTIA | ESPECIFICA
    outorgante: Mapped[str] = mapped_column(String(150))
    outorgado_nome: Mapped[str] = mapped_column(String(150))
    outorgado_documento: Mapped[str] = mapped_column(String(14))
    poderes: Mapped[str] = mapped_column(Text)
    data_emissao: Mapped[date]
    validade: Mapped[date | None]  # vazio = prazo indeterminado
    substabelecimento: Mapped[bool] = mapped_column(default=False)
    cartorio: Mapped[str | None] = mapped_column(String(120))
    arquivo: Mapped[str | None] = mapped_column(String(500))
    processo_id: Mapped[int | None] = mapped_column(ForeignKey("jur_processos.id"))
    contrato_id: Mapped[int | None] = mapped_column(ForeignKey("ctr_contratos.id"))
    estado: Mapped[str] = mapped_column(String(9), default="VIGENTE", index=True)  # VIGENTE|REVOGADA
    revogada_em: Mapped[date | None]
    motivo_revogacao: Mapped[str | None] = mapped_column(String(255))
