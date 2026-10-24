"""Apuração e controle fiscal: envio da EFD-Reinf, parâmetros da reforma tributária (CBS/IBS/IS), regras de entrada
por fornecedor e a fila de XML de entrada (recebida → classificada → escriturada)."""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, Timestamped


# ---- EFD-Reinf ---------------------------------------------------------------------------------

class LoteReinf(Timestamped, Base):
    __tablename__ = "fis_reinf_lotes"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    competencia: Mapped[str] = mapped_column(String(7), index=True)
    protocolo: Mapped[str | None] = mapped_column(String(60))
    estado: Mapped[str] = mapped_column(String(12), default="GERADO")  # GERADO | ENVIADO | PROCESSADO | REJEITADO
    xml_lote: Mapped[str] = mapped_column(Text)
    retorno: Mapped[str | None] = mapped_column(Text)
    enviado_em: Mapped[datetime | None] = mapped_column(DateTime)
    retificacao: Mapped[bool] = mapped_column(default=False)
    usuario_id: Mapped[int | None]


class EventoReinf(Base):
    __tablename__ = "fis_reinf_eventos"

    id: Mapped[int] = mapped_column(primary_key=True)
    lote_id: Mapped[int] = mapped_column(ForeignKey("fis_reinf_lotes.id", ondelete="CASCADE"), index=True)
    evento: Mapped[str] = mapped_column(String(8))  # R-1000 | R-2010 | R-4020 | R-2098/2099 | R-4098/4099
    id_evento: Mapped[str] = mapped_column(String(36), unique=True)
    referencia: Mapped[str | None] = mapped_column(String(150))  # beneficiário / prestador
    valor_retido: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    xml_assinado: Mapped[str] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(String(12), default="ENVIADO")  # ENVIADO | ACEITO | REJEITADO
    recibo: Mapped[str | None] = mapped_column(String(60))
    ocorrencias: Mapped[str | None] = mapped_column(Text)
    recibo_retificado: Mapped[str | None] = mapped_column(String(60))


# ---- reforma tributária -----------------------------------------------------------------------

class ParametroReforma(Timestamped, Base):
    """Alíquotas de CBS e IBS do ano (LC 214/2025): 2026 é o ano-teste (0,9% + 0,1%)."""
    __tablename__ = "fis_parametros_reforma"

    ano: Mapped[int] = mapped_column(unique=True)
    aliquota_cbs: Mapped[Decimal] = mapped_column(Numeric(7, 4))
    aliquota_ibs_uf: Mapped[Decimal] = mapped_column(Numeric(7, 4))
    aliquota_ibs_mun: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)
    informar_no_xml: Mapped[bool] = mapped_column(default=True)  # grupo IBSCBS na NF-e (NT 2025.002)
    cst_padrao: Mapped[str] = mapped_column(String(3), default="000")
    cclass_trib_padrao: Mapped[str] = mapped_column(String(6), default="000001")
    imposto_seletivo_ativo: Mapped[bool] = mapped_column(default=False)  # IS a partir de 2027


class ImpostoSeletivo(Base):
    """Imposto Seletivo por NCM (bens prejudiciais à saúde ou ao meio ambiente)."""
    __tablename__ = "fis_imposto_seletivo"

    id: Mapped[int] = mapped_column(primary_key=True)
    ncm_prefixo: Mapped[str] = mapped_column(String(8), index=True)
    descricao: Mapped[str] = mapped_column(String(120))
    aliquota: Mapped[Decimal] = mapped_column(Numeric(7, 4))
    cclass_trib: Mapped[str] = mapped_column(String(6), default="000001")
    vigencia_inicio: Mapped[date] = mapped_column(Date)
    vigencia_fim: Mapped[date | None] = mapped_column(Date)


class ClassificacaoReforma(Base):
    """CST e cClassTrib do IBS/CBS por NCM (redução de alíquota, isenção, diferimento...)."""
    __tablename__ = "fis_classificacao_reforma"
    __table_args__ = (UniqueConstraint("ncm_prefixo", "vigencia_inicio", name="uq_class_reforma"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    ncm_prefixo: Mapped[str] = mapped_column(String(8), index=True)
    cst: Mapped[str] = mapped_column(String(3))  # 000 tributada integral, 200 redução, 400 isenção, 510 diferimento...
    cclass_trib: Mapped[str] = mapped_column(String(6))
    reducao_percentual: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)  # 60 = alíquota reduzida em 60%
    descricao: Mapped[str] = mapped_column(String(160))
    vigencia_inicio: Mapped[date] = mapped_column(Date)
    vigencia_fim: Mapped[date | None] = mapped_column(Date)


# ---- entrada de XML -----------------------------------------------------------------------------

class RegraEntrada(Timestamped, Base):
    """Como escriturar a nota de um fornecedor (ou de qualquer um) conforme o CFOP do emitente: tipo de movimento
    (que traz o CFOP de entrada e os créditos pelas regras fiscais), natureza financeira, condição e a natureza da
    base de crédito de PIS/COFINS."""
    __tablename__ = "fis_regras_entrada"

    descricao: Mapped[str] = mapped_column(String(120))
    parceiro_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"), index=True)  # vazio = todos
    cfop_origem: Mapped[str | None] = mapped_column(String(4))  # CFOP do emitente; vazio = qualquer
    tipo_movimento_id: Mapped[int] = mapped_column(ForeignKey("tipos_movimento.id"))
    natureza_id: Mapped[int | None] = mapped_column(ForeignKey("naturezas_financeiras.id"))
    condicao_id: Mapped[int | None] = mapped_column(ForeignKey("condicoes_pagamento.id"))
    natureza_base_credito: Mapped[str | None] = mapped_column(String(2))  # NAT_BC_CRED da EFD-Contribuições
    escriturar_automatico: Mapped[bool] = mapped_column(default=False)  # sem pendências, escritura ao classificar
    prioridade: Mapped[int] = mapped_column(default=0)
    ativo: Mapped[bool] = mapped_column(default=True)


class EntradaXml(Timestamped, Base):
    """XML de entrada na fila: RECEBIDA (falta classificar) → CLASSIFICADA → ESCRITURADA; REJEITADA com motivo."""
    __tablename__ = "fis_entradas_xml"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    chave: Mapped[str] = mapped_column(String(44), unique=True)
    emitente_cnpj: Mapped[str] = mapped_column(String(14))
    emitente_nome: Mapped[str] = mapped_column(String(150))
    parceiro_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    numero: Mapped[int]
    serie: Mapped[str] = mapped_column(String(3))
    emissao: Mapped[date] = mapped_column(Date)
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    origem: Mapped[str] = mapped_column(String(10), default="UPLOAD")  # UPLOAD | ZIP | DFE
    xml: Mapped[str] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(String(12), default="RECEBIDA", index=True)
    # RECEBIDA | CLASSIFICADA | ESCRITURADA | REJEITADA
    classificacao: Mapped[str] = mapped_column(Text, default="{}")  # JSON: tipo, natureza, condição, itens
    pendencias: Mapped[str] = mapped_column(Text, default="[]")
    regra_id: Mapped[int | None] = mapped_column(ForeignKey("fis_regras_entrada.id"))
    movimento_id: Mapped[int | None] = mapped_column(ForeignKey("movimentos.id"))
    motivo: Mapped[str | None] = mapped_column(String(300))


# ---- calendário de obrigações acessórias ---------------------------------------------------------

class ObrigacaoAcessoria(Timestamped, Base):
    """Declaração a entregar (EFD, Reinf, DCTFWeb, GIA, DeSTDA, ECD, ECF...) com a regra do prazo."""
    __tablename__ = "fis_obrigacoes"
    __table_args__ = (UniqueConstraint("filial_id", "codigo", name="uq_obrigacao_filial"),)

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    descricao: Mapped[str] = mapped_column(String(120))
    esfera: Mapped[str] = mapped_column(String(9))  # FEDERAL | ESTADUAL | MUNICIPAL
    periodicidade: Mapped[str] = mapped_column(String(10))  # MENSAL | TRIMESTRAL | ANUAL
    dia_vencimento: Mapped[int]
    meses_apos: Mapped[int] = mapped_column(default=1)  # prazo no mês seguinte (1) ou mais adiante
    mes_vencimento: Mapped[int | None]  # anual: mês do prazo (ex.: ECD em maio = 5)
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    ativo: Mapped[bool] = mapped_column(default=True)


class EntregaObrigacao(Base):
    __tablename__ = "fis_obrigacoes_entregas"
    __table_args__ = (UniqueConstraint("obrigacao_id", "competencia", name="uq_entrega_competencia"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    obrigacao_id: Mapped[int] = mapped_column(ForeignKey("fis_obrigacoes.id", ondelete="CASCADE"), index=True)
    competencia: Mapped[str] = mapped_column(String(7))  # AAAA-MM (anual: AAAA-12; trimestral: último mês)
    prazo: Mapped[date] = mapped_column(Date)
    entregue_em: Mapped[date | None] = mapped_column(Date)
    recibo: Mapped[str | None] = mapped_column(String(80))
    observacao: Mapped[str | None] = mapped_column(String(300))
    usuario_id: Mapped[int | None]
