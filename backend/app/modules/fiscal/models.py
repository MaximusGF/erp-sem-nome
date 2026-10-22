from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, LargeBinary, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, Timestamped


class AliquotaUF(Base):
    """Alíquota interna modal de ICMS e FCP por UF (cadastro obrigatório para cálculo interno, ST e DIFAL)."""
    __tablename__ = "aliquotas_uf"

    uf: Mapped[str] = mapped_column(String(2), primary_key=True)
    aliquota_interna: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    fcp: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    difal_base_dupla: Mapped[bool] = mapped_column(default=True)


class RegraFiscal(Timestamped, Base):
    """Regra de tributação. Filtros vazios valem para todos; vence a regra de maior prioridade e mais específica."""
    __tablename__ = "regras_fiscais"

    descricao: Mapped[str] = mapped_column(String(120))
    operacao: Mapped[str] = mapped_column(String(7))  # ENTRADA | SAIDA
    prioridade: Mapped[int] = mapped_column(default=0)
    # filtros
    tipo_movimento_id: Mapped[int | None] = mapped_column(ForeignKey("tipos_movimento.id"))
    uf_destino: Mapped[str | None] = mapped_column(String(2))
    ncm_prefixo: Mapped[str | None] = mapped_column(String(8))
    grupo_estoque_id: Mapped[int | None] = mapped_column(ForeignKey("grupos_estoque.id"))
    contribuinte: Mapped[int | None]  # 1, 2 ou 9 (indIEDest do parceiro)
    # resultado
    cfop_interno: Mapped[str] = mapped_column(String(4))
    cfop_interestadual: Mapped[str] = mapped_column(String(4))
    cst_icms: Mapped[str] = mapped_column(String(3))
    aliq_icms: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    red_bc_icms: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    mva_st: Mapped[Decimal] = mapped_column(Numeric(7, 2), default=0)
    aliq_icms_st: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    red_bc_st: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    ajusta_mva: Mapped[bool] = mapped_column(default=True)
    cst_ipi: Mapped[str | None] = mapped_column(String(2))
    aliq_ipi: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    cst_pis: Mapped[str | None] = mapped_column(String(2))
    aliq_pis: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    cst_cofins: Mapped[str | None] = mapped_column(String(2))
    aliq_cofins: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    credita_icms: Mapped[bool] = mapped_column(default=True)
    credita_pis_cofins: Mapped[bool] = mapped_column(default=True)
    p_cred_sn: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    # ZFM/SUFRAMA e demais isenções com motivo (vICMSDeson + motDesICMS da NF-e)
    desonera_icms: Mapped[bool] = mapped_column(default=False)
    motivo_desoneracao: Mapped[str | None] = mapped_column(String(2))
    exige_suframa: Mapped[bool] = mapped_column(default=False)  # só vale p/ destinatário com SUFRAMA
    ativo: Mapped[bool] = mapped_column(default=True)


class AjusteApuracao(Timestamped, Base):
    """Outros débitos/créditos, estornos e deduções informados na apuração (ex.: crédito de CIAP)."""
    __tablename__ = "ajustes_apuracao"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"))
    imposto: Mapped[str] = mapped_column(String(10))  # ICMS | ICMS_ST | IPI | PIS | COFINS
    ano: Mapped[int]
    mes: Mapped[int]
    tipo: Mapped[str] = mapped_column(String(20))  # OUTROS_DEBITOS | OUTROS_CREDITOS | ESTORNO_DEBITO | ESTORNO_CREDITO | DEDUCAO
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    descricao: Mapped[str] = mapped_column(String(200))


class ApuracaoFiscal(Timestamped, Base):
    """Apuração fechada de um imposto no mês; bloqueia alterações em documentos do período."""
    __tablename__ = "apuracoes_fiscais"
    __table_args__ = (UniqueConstraint("filial_id", "imposto", "ano", "mes"),)

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"))
    imposto: Mapped[str] = mapped_column(String(10))
    ano: Mapped[int]
    mes: Mapped[int]
    debitos: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    creditos: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    saldo_credor_anterior: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    ajustes_debito: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    ajustes_credito: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    a_recolher: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    saldo_credor_transportar: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    data_fechamento: Mapped[date]


class CertificadoDigital(Timestamped, Base):
    """Certificado A1 (.pfx) da filial, usado para assinar a NF-e.

    O arquivo e a senha ficam criptografados (ENCRYPTION_KEY) e nunca saem pela API,
    nem entram em log ou auditoria. Só uma versão fica ativa por filial.
    """
    __tablename__ = "certificados_digitais"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    nome_arquivo: Mapped[str] = mapped_column(String(120))
    titular: Mapped[str] = mapped_column(String(150))
    cnpj: Mapped[str | None] = mapped_column(String(14))
    emissor: Mapped[str] = mapped_column(String(150))
    numero_serie: Mapped[str] = mapped_column(String(60))
    valido_de: Mapped[date]
    valido_ate: Mapped[date]
    pfx_criptografado: Mapped[bytes] = mapped_column(LargeBinary)
    senha_criptografada: Mapped[bytes] = mapped_column(LargeBinary)
    ativo: Mapped[bool] = mapped_column(default=True)
    enviado_por: Mapped[int | None]


class EventoNFe(Timestamped, Base):
    """Evento registrado na SEFAZ para uma NF-e (cancelamento 110111, carta de correção 110110)."""
    __tablename__ = "eventos_nfe"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    movimento_id: Mapped[int | None] = mapped_column(ForeignKey("movimentos.id"), index=True)
    chave: Mapped[str] = mapped_column(String(44), index=True)
    tipo_evento: Mapped[str] = mapped_column(String(6))  # 110111 | 110110
    descricao: Mapped[str] = mapped_column(String(60))
    sequencia: Mapped[int] = mapped_column(default=1)
    justificativa: Mapped[str | None] = mapped_column(String(1000))
    cstat: Mapped[str | None] = mapped_column(String(4))
    motivo: Mapped[str | None] = mapped_column(String(255))
    protocolo: Mapped[str | None] = mapped_column(String(20))
    ambiente: Mapped[int] = mapped_column(default=2)
    data_registro: Mapped[datetime | None] = mapped_column(DateTime)
    xml: Mapped[str | None] = mapped_column(Text)
    enviado_por: Mapped[int | None]


class InutilizacaoNFe(Timestamped, Base):
    """Faixa de numeração de NF-e inutilizada na SEFAZ (quebra de sequência)."""
    __tablename__ = "inutilizacoes_nfe"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    ano: Mapped[int]
    modelo: Mapped[str] = mapped_column(String(2), default="55")
    serie: Mapped[int]
    numero_inicial: Mapped[int]
    numero_final: Mapped[int]
    justificativa: Mapped[str] = mapped_column(String(255))
    cstat: Mapped[str | None] = mapped_column(String(4))
    motivo: Mapped[str | None] = mapped_column(String(255))
    protocolo: Mapped[str | None] = mapped_column(String(20))
    ambiente: Mapped[int] = mapped_column(default=2)
    xml: Mapped[str | None] = mapped_column(Text)
    enviado_por: Mapped[int | None]
