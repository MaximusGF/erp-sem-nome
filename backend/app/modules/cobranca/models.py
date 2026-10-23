"""Cobrança bancária e recebíveis: boleto registrado, Pix cobrança e cartões (Atlas ERP-0106, 0107, 0108).

Quem baixa título continua sendo o Financeiro. Aqui ficam o instrumento de cobrança, o arquivo trocado com o
banco e a prova do recebimento — a regra é a mesma da central de pagamentos: registrar não é receber.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, Timestamped

# boleto
EMITIDO, EM_REMESSA, REGISTRADO, LIQUIDADO, BAIXADO, REJEITADO, CANCELADO = (
    "EMITIDO", "EM_REMESSA", "REGISTRADO", "LIQUIDADO", "BAIXADO", "REJEITADO", "CANCELADO")
BAIXA_SOLICITADA = "BAIXA_SOLIC"
BOLETO_ATIVO = (EMITIDO, EM_REMESSA, REGISTRADO, BAIXA_SOLICITADA)
# pix
ATIVA, CONCLUIDA, REMOVIDA = "ATIVA", "CONCLUIDA", "REMOVIDA"


class ConvenioCobranca(Timestamped, Base):
    """Carteira de cobrança contratada no banco: quem emite, onde o dinheiro cai e como os arquivos são trocados."""
    __tablename__ = "cob_convenios"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"))
    conta_bancaria_id: Mapped[int] = mapped_column(ForeignKey("contas_bancarias.id"))
    codigo: Mapped[str] = mapped_column(String(20), unique=True)
    descricao: Mapped[str] = mapped_column(String(80))
    codigo_banco: Mapped[str] = mapped_column(String(3))
    nome_banco: Mapped[str] = mapped_column(String(30), default="")
    agencia: Mapped[str] = mapped_column(String(5))
    conta: Mapped[str] = mapped_column(String(12))
    conta_dv: Mapped[str] = mapped_column(String(1), default="")
    carteira: Mapped[str] = mapped_column(String(3))
    convenio_banco: Mapped[str] = mapped_column(String(20), default="")  # código do beneficiário
    layout: Mapped[str] = mapped_column(String(8), default="CNAB400")
    ambiente: Mapped[str] = mapped_column(String(12), default="HOMOLOGACAO")
    nosso_numero_atual: Mapped[int] = mapped_column(default=0)
    sequencial_remessa: Mapped[int] = mapped_column(default=0)
    juros_mes: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)
    multa_percentual: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)
    dias_protesto: Mapped[int] = mapped_column(default=0)
    chave_pix: Mapped[str | None] = mapped_column(String(77))
    nome_recebedor: Mapped[str | None] = mapped_column(String(25))
    cidade_recebedor: Mapped[str | None] = mapped_column(String(15))
    instrucoes: Mapped[str | None] = mapped_column(String(255))
    ativo: Mapped[bool] = mapped_column(default=True)


class Boleto(Timestamped, Base):
    __tablename__ = "cob_boletos"
    __table_args__ = (UniqueConstraint("convenio_id", "nosso_numero", name="uq_boleto_nosso_numero"),)

    convenio_id: Mapped[int] = mapped_column(ForeignKey("cob_convenios.id"), index=True)
    titulo_id: Mapped[int] = mapped_column(ForeignKey("titulos.id"), index=True)
    nosso_numero: Mapped[str] = mapped_column(String(20))
    codigo_barras: Mapped[str] = mapped_column(String(44))
    linha_digitavel: Mapped[str] = mapped_column(String(60))
    pix_copia_cola: Mapped[str | None] = mapped_column(Text)  # boleto híbrido
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    vencimento: Mapped[date] = mapped_column(Date)
    estado: Mapped[str] = mapped_column(String(12), default=EMITIDO, index=True)
    remessa_id: Mapped[int | None] = mapped_column(ForeignKey("cob_remessas.id"))
    remessa_baixa_id: Mapped[int | None] = mapped_column(ForeignKey("cob_remessas.id"))
    data_registro: Mapped[date | None] = mapped_column(Date)
    data_liquidacao: Mapped[date | None] = mapped_column(Date)
    valor_pago: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    juros_pagos: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    tarifa: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    baixa_id: Mapped[int | None] = mapped_column(ForeignKey("baixas.id"))
    ocorrencia: Mapped[str | None] = mapped_column(String(120))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class RemessaCobranca(Timestamped, Base):
    __tablename__ = "cob_remessas"

    convenio_id: Mapped[int] = mapped_column(ForeignKey("cob_convenios.id"), index=True)
    sequencial: Mapped[int]
    nome_arquivo: Mapped[str] = mapped_column(String(60))
    conteudo: Mapped[str] = mapped_column(Text)
    quantidade: Mapped[int]
    valor_total: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    estado: Mapped[str] = mapped_column(String(12), default="GERADA")  # GERADA | TRANSMITIDA
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class RetornoCobranca(Timestamped, Base):
    __tablename__ = "cob_retornos"

    convenio_id: Mapped[int] = mapped_column(ForeignKey("cob_convenios.id"), index=True)
    nome_arquivo: Mapped[str] = mapped_column(String(120))
    hash_conteudo: Mapped[str] = mapped_column(String(64), unique=True)
    conteudo: Mapped[str] = mapped_column(Text)
    registros: Mapped[int] = mapped_column(default=0)
    liquidados: Mapped[int] = mapped_column(default=0)
    valor_liquidado: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    rejeitados: Mapped[int] = mapped_column(default=0)
    nao_localizados: Mapped[int] = mapped_column(default=0)
    detalhes: Mapped[str] = mapped_column(Text, default="[]")
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class CobrancaPix(Timestamped, Base):
    """Cobrança Pix de um título (BR Code com txid). O pagamento chega pelo webhook do PSP ou com evidência."""
    __tablename__ = "cob_pix"

    convenio_id: Mapped[int] = mapped_column(ForeignKey("cob_convenios.id"), index=True)
    titulo_id: Mapped[int] = mapped_column(ForeignKey("titulos.id"), index=True)
    txid: Mapped[str] = mapped_column(String(35), unique=True)
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    copia_cola: Mapped[str] = mapped_column(Text)
    expira_em: Mapped[datetime] = mapped_column(DateTime)
    estado: Mapped[str] = mapped_column(String(10), default=ATIVA, index=True)
    e2e_id: Mapped[str | None] = mapped_column(String(40), unique=True)
    valor_recebido: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    pago_em: Mapped[datetime | None] = mapped_column(DateTime)
    baixa_id: Mapped[int | None] = mapped_column(ForeignKey("baixas.id"))
    observacao: Mapped[str | None] = mapped_column(String(255))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class Adquirente(Timestamped, Base):
    """Credenciadora de cartões: taxas (MDR) e prazos de repasse."""
    __tablename__ = "cob_adquirentes"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))  # contra quem ficam os recebíveis
    conta_bancaria_id: Mapped[int] = mapped_column(ForeignKey("contas_bancarias.id"))
    nome: Mapped[str] = mapped_column(String(60))
    taxa_debito: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)
    taxa_credito: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)
    taxa_parcelado: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)
    prazo_debito: Mapped[int] = mapped_column(default=1)
    prazo_credito: Mapped[int] = mapped_column(default=30)
    ativo: Mapped[bool] = mapped_column(default=True)


class VendaCartao(Timestamped, Base):
    """Venda no cartão: o título do cliente é substituído por recebíveis contra a adquirente (um por parcela)."""
    __tablename__ = "cob_vendas_cartao"
    __table_args__ = (UniqueConstraint("adquirente_id", "nsu", name="uq_venda_cartao_nsu"),)

    adquirente_id: Mapped[int] = mapped_column(ForeignKey("cob_adquirentes.id"), index=True)
    titulo_id: Mapped[int] = mapped_column(ForeignKey("titulos.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    baixa_id: Mapped[int | None] = mapped_column(ForeignKey("baixas.id"))
    data_venda: Mapped[date] = mapped_column(Date)
    bandeira: Mapped[str] = mapped_column(String(20))
    modalidade: Mapped[str] = mapped_column(String(10))  # DEBITO | CREDITO
    parcelas: Mapped[int] = mapped_column(default=1)
    nsu: Mapped[str] = mapped_column(String(20))
    autorizacao: Mapped[str] = mapped_column(String(20))
    valor_bruto: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    taxa_percentual: Mapped[Decimal] = mapped_column(Numeric(7, 4))
    valor_taxa: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    valor_liquido: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    estado: Mapped[str] = mapped_column(String(10), default="ATIVA")  # ATIVA | LIQUIDADA | CANCELADA
    motivo_cancelamento: Mapped[str | None] = mapped_column(String(255))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
