"""Documentos fiscais além da NF-e de mercadoria (Atlas ERP-0135 a 0138, 0141 e cadernos fiscais):
NFC-e (configuração e pagamentos do PDV), NFS-e padrão nacional, CT-e, MDF-e, NF-e complementar e o controle de
remessas e retornos (conserto, demonstração, industrialização, consignação, armazém, comodato)."""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, LargeBinary, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, Timestamped


# ---- NFC-e (modelo 65) -----------------------------------------------------------------------------

class ConfigNFCe(Timestamped, Base):
    """Por filial: CSC (código de segurança do contribuinte), URLs do QR Code e os padrões do PDV."""
    __tablename__ = "fis_config_nfce"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), unique=True)
    tipo_movimento_id: Mapped[int] = mapped_column(ForeignKey("tipos_movimento.id"))  # tipo com modelo 65
    condicao_id: Mapped[int] = mapped_column(ForeignKey("condicoes_pagamento.id"))  # à vista
    conta_caixa_id: Mapped[int] = mapped_column(ForeignKey("contas_bancarias.id"))
    parceiro_consumidor_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))  # consumidor não identificado
    csc_id: Mapped[str] = mapped_column(String(6))  # identificador do token (ex.: 000001)
    csc: Mapped[bytes] = mapped_column(LargeBinary)  # token cifrado
    versao_qrcode: Mapped[str] = mapped_column(String(1), default="2")  # 2 (com CSC) | 3 (NT 2025.001, online sem CSC)
    url_qrcode: Mapped[str] = mapped_column(String(200))
    url_consulta: Mapped[str] = mapped_column(String(200))


class VendaNFCe(Base):
    """Dados da venda do PDV que não cabem no movimento: PDV, consumidor identificado e contingência."""
    __tablename__ = "fis_nfce_vendas"

    id: Mapped[int] = mapped_column(primary_key=True)
    movimento_id: Mapped[int] = mapped_column(ForeignKey("movimentos.id"), unique=True)
    pdv: Mapped[str] = mapped_column(String(20))
    cpf_cnpj: Mapped[str | None] = mapped_column(String(14))  # consumidor identificado (só documento e nome)
    nome: Mapped[str | None] = mapped_column(String(150))
    contingencia: Mapped[bool] = mapped_column(default=False)
    justificativa_contingencia: Mapped[str | None] = mapped_column(String(256))
    contingencia_em: Mapped[datetime | None] = mapped_column(DateTime)


class PagamentoNFCe(Base):
    __tablename__ = "fis_nfce_pagamentos"

    id: Mapped[int] = mapped_column(primary_key=True)
    movimento_id: Mapped[int] = mapped_column(ForeignKey("movimentos.id"), index=True)
    forma: Mapped[str] = mapped_column(String(2))  # tPag: 01 dinheiro, 03 crédito, 04 débito, 17 Pix...
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    troco: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    bandeira: Mapped[str | None] = mapped_column(String(2))
    autorizacao: Mapped[str | None] = mapped_column(String(20))


# ---- documentos com ciclo próprio (NFS-e, CT-e, MDF-e, complementar) ------------------------------

class DocumentoFiscalBase:
    """Campos comuns: situação, chave, XMLs e protocolo."""
    estado: Mapped[str] = mapped_column(String(12), default="RASCUNHO", index=True)
    # RASCUNHO | AUTORIZADO | REJEITADO | CANCELADO | ENCERRADO (MDF-e)
    chave: Mapped[str | None] = mapped_column(String(50), unique=True)
    protocolo: Mapped[str | None] = mapped_column(String(30))
    cstat: Mapped[str | None] = mapped_column(String(5))
    motivo: Mapped[str | None] = mapped_column(String(255))
    xml: Mapped[str | None] = mapped_column(Text)
    xml_autorizado: Mapped[str | None] = mapped_column(Text)
    autorizado_em: Mapped[datetime | None] = mapped_column(DateTime)
    usuario_id: Mapped[int | None]


class NotaServico(DocumentoFiscalBase, Timestamped, Base):
    """NFS-e no padrão nacional (DPS → NFS-e no Ambiente de Dados Nacional)."""
    __tablename__ = "fis_nfse"
    __table_args__ = (UniqueConstraint("filial_id", "serie", "numero_dps", name="uq_nfse_dps"),)

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    serie: Mapped[str] = mapped_column(String(5), default="1")
    numero_dps: Mapped[int]
    competencia: Mapped[date] = mapped_column(Date)
    tomador_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    municipio_prestacao: Mapped[str] = mapped_column(String(7))  # código IBGE
    codigo_tributacao_nacional: Mapped[str] = mapped_column(String(6))  # cTribNac (item LC 116 + subitem + desdobro)
    codigo_tributacao_municipal: Mapped[str | None] = mapped_column(String(3))
    codigo_nbs: Mapped[str | None] = mapped_column(String(9))
    discriminacao: Mapped[str] = mapped_column(Text)
    regime_especial: Mapped[int] = mapped_column(default=0)  # regEspTrib: 0 nenhum, 1 ato cooperado, ... 6 ME/EPP
    valor_servico: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    deducoes: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    desconto_incondicionado: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    desconto_condicionado: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    base_iss: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    aliquota_iss: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    valor_iss: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    iss_retido: Mapped[bool] = mapped_column(default=False)
    retencao_pis: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    retencao_cofins: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    retencao_csll: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    retencao_irrf: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    retencao_inss: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_liquido: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    natureza_id: Mapped[int | None] = mapped_column(ForeignKey("naturezas_financeiras.id"))
    vencimento: Mapped[date | None] = mapped_column(Date)
    titulo_id: Mapped[int | None] = mapped_column(ForeignKey("titulos.id"))
    numero_nfse: Mapped[str | None] = mapped_column(String(15))


class ConhecimentoTransporte(DocumentoFiscalBase, Timestamped, Base):
    """CT-e 4.00, modal rodoviário."""
    __tablename__ = "fis_cte"
    __table_args__ = (UniqueConstraint("filial_id", "serie", "numero", name="uq_cte_numero"),)

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    serie: Mapped[str] = mapped_column(String(3), default="1")
    numero: Mapped[int]
    cfop: Mapped[str] = mapped_column(String(4))
    natureza_operacao: Mapped[str] = mapped_column(String(60), default="PRESTACAO DE SERVICO DE TRANSPORTE")
    tipo_servico: Mapped[int] = mapped_column(default=0)  # 0 normal, 1 subcontratação, 2 redespacho
    remetente_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    destinatario_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    tomador: Mapped[int] = mapped_column(default=0)  # toma3: 0 remetente, 1 expedidor, 2 recebedor, 3 destinatário
    municipio_inicio: Mapped[str] = mapped_column(String(7))
    uf_inicio: Mapped[str] = mapped_column(String(2))
    municipio_fim: Mapped[str] = mapped_column(String(7))
    uf_fim: Mapped[str] = mapped_column(String(2))
    valor_prestacao: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    valor_receber: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    componentes: Mapped[str] = mapped_column(Text, default="[]")  # [{"nome": "FRETE PESO", "valor": x}]
    cst_icms: Mapped[str] = mapped_column(String(2), default="00")
    aliquota_icms: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    valor_icms: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_carga: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    produto_predominante: Mapped[str] = mapped_column(String(60))
    peso_kg: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    documentos: Mapped[str] = mapped_column(Text, default="[]")  # [{"chave": nf-e, "valor": x, "peso": y}]
    rntrc: Mapped[str] = mapped_column(String(8))
    placa: Mapped[str | None] = mapped_column(String(7))
    titulo_id: Mapped[int | None] = mapped_column(ForeignKey("titulos.id"))


class Manifesto(DocumentoFiscalBase, Timestamped, Base):
    """MDF-e 3.00, modal rodoviário."""
    __tablename__ = "fis_mdfe"
    __table_args__ = (UniqueConstraint("filial_id", "serie", "numero", name="uq_mdfe_numero"),)

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    serie: Mapped[str] = mapped_column(String(3), default="1")
    numero: Mapped[int]
    tipo_emitente: Mapped[int] = mapped_column(default=2)  # 1 prestador de serviço de transporte, 2 carga própria
    uf_inicio: Mapped[str] = mapped_column(String(2))
    uf_fim: Mapped[str] = mapped_column(String(2))
    percurso: Mapped[str] = mapped_column(Text, default="[]")  # UFs entre início e fim
    carregamento: Mapped[str] = mapped_column(Text)  # [{"codigo_ibge", "nome"}]
    descarregamento: Mapped[str] = mapped_column(Text)  # [{"codigo_ibge", "nome", "nfe": [...], "cte": [...]}]
    placa: Mapped[str] = mapped_column(String(7))
    renavam: Mapped[str | None] = mapped_column(String(11))
    tara_kg: Mapped[int] = mapped_column(default=0)
    uf_veiculo: Mapped[str] = mapped_column(String(2))
    tipo_rodado: Mapped[str] = mapped_column(String(2), default="03")  # 01 truck ... 03 cavalo mecânico
    tipo_carroceria: Mapped[str] = mapped_column(String(2), default="02")  # 02 fechada/baú
    condutores: Mapped[str] = mapped_column(Text)  # [{"nome", "cpf"}]
    rntrc: Mapped[str | None] = mapped_column(String(8))
    valor_carga: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    peso_kg: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    encerrado_em: Mapped[date | None] = mapped_column(Date)
    municipio_encerramento: Mapped[str | None] = mapped_column(String(7))


class NotaComplementar(DocumentoFiscalBase, Timestamped, Base):
    """NF-e complementar (finNFe = 2) de preço/quantidade ou de imposto, referenciando a NF-e original."""
    __tablename__ = "fis_nfe_complementar"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    movimento_origem_id: Mapped[int] = mapped_column(ForeignKey("movimentos.id"), index=True)
    chave_referenciada: Mapped[str] = mapped_column(String(44))
    tipo: Mapped[str] = mapped_column(String(8))  # PRECO | ICMS | IPI | ICMS_ST
    serie: Mapped[str] = mapped_column(String(3))
    numero: Mapped[int]
    cfop: Mapped[str] = mapped_column(String(4))
    descricao: Mapped[str] = mapped_column(String(120))
    valor_produtos: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    bc_icms: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_icms: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_ipi: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_icms_st: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_total: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    justificativa: Mapped[str] = mapped_column(String(500))
    titulo_id: Mapped[int | None] = mapped_column(ForeignKey("titulos.id"))


class EventoDocumento(Base):
    """Eventos de CT-e, MDF-e, NFS-e e complementar: cancelamento, encerramento."""
    __tablename__ = "fis_eventos_documento"

    id: Mapped[int] = mapped_column(primary_key=True)
    documento: Mapped[str] = mapped_column(String(10))  # NFSE | CTE | MDFE | COMPLEMENTAR
    documento_id: Mapped[int] = mapped_column(index=True)
    tipo_evento: Mapped[str] = mapped_column(String(8))
    descricao: Mapped[str] = mapped_column(String(60))
    justificativa: Mapped[str | None] = mapped_column(String(255))
    cstat: Mapped[str | None] = mapped_column(String(5))
    protocolo: Mapped[str | None] = mapped_column(String(30))
    xml: Mapped[str | None] = mapped_column(Text)
    em: Mapped[datetime] = mapped_column(DateTime)
    usuario_id: Mapped[int | None]


# ---- remessas e retornos ---------------------------------------------------------------------------

class ControleRemessa(Timestamped, Base):
    """Mercadoria nossa em poder de terceiro (ou de terceiro conosco), com saldo por item e prazo de retorno."""
    __tablename__ = "fis_remessas"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    movimento_id: Mapped[int] = mapped_column(ForeignKey("movimentos.id"), unique=True)
    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(16))
    # CONSERTO | DEMONSTRACAO | INDUSTRIALIZACAO | CONSIGNACAO | ARMAZEM | COMODATO | LOCACAO | OUTRA
    sentido: Mapped[str] = mapped_column(String(8), default="ENVIADA")  # ENVIADA (nossa em terceiro) | RECEBIDA
    chave: Mapped[str | None] = mapped_column(String(44))
    data: Mapped[date] = mapped_column(Date)
    prazo: Mapped[date | None] = mapped_column(Date)
    itens: Mapped[str] = mapped_column(Text)  # [{"item_id", "produto_id", "quantidade", "retornada", "valor_unitario"}]
    retornos: Mapped[str] = mapped_column(Text, default="[]")  # [{"movimento_id", "chave", "data", "itens": [...]}]
    estado: Mapped[str] = mapped_column(String(10), default="ABERTA")  # ABERTA | PARCIAL | ENCERRADA
