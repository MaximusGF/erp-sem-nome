"""Central bancária: convênios, favorecidos, fábrica de pagamentos, remessas, retornos e ordens.

Atlas ERP-0116 a ERP-0131. A regra que organiza o módulo é a do briefing: **enviar remessa não é pagar**.
A ordem bancária tem estados próprios (preparada → autorizada → enviada → aceita/agendada → liquidada →
conciliada) e só a confirmação de liquidação gera a baixa do título no Financeiro.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped

# estados do lote
L_PREPARADO, L_AGUARDANDO, L_AUTORIZADO, L_REMESSA_GERADA, L_ENVIADO, L_PROCESSADO, L_CANCELADO = (
    "PREPARADO", "AGUARDANDO_AUTORIZACAO", "AUTORIZADO", "REMESSA_GERADA", "ENVIADO", "PROCESSADO", "CANCELADO")
# estados da ordem bancária (os sete do briefing + as exceções)
PREPARADA, AGUARDANDO_AUTORIZACAO, AUTORIZADA, ENVIADA, RECEBIDA_BANCO, ACEITA, LIQUIDADA, CONCILIADA = (
    "PREPARADA", "AGUARDANDO_AUTORIZACAO", "AUTORIZADA", "ENVIADA", "RECEBIDA_BANCO", "ACEITA", "LIQUIDADA",
    "CONCILIADA")
REJEITADA, CANCELAMENTO_SOLICITADO, CANCELADA, DEVOLVIDA, RESULTADO_DESCONHECIDO, LIQUIDADA_PARCIAL = (
    "REJEITADA", "CANCELAMENTO_SOLICITADO", "CANCELADA", "DEVOLVIDA", "RESULTADO_DESCONHECIDO",
    "LIQUIDADA_PARCIAL")
ORDEM_ABERTA = (PREPARADA, AGUARDANDO_AUTORIZACAO, AUTORIZADA, ENVIADA, RECEBIDA_BANCO, ACEITA,
                CANCELAMENTO_SOLICITADO, RESULTADO_DESCONHECIDO)

MEIOS = ("TED", "PIX", "BOLETO", "DOC", "CREDITO_CONTA")
MODALIDADES = ("PAGAMENTO_FORNECEDOR", "SALARIO", "TRIBUTO", "PIX")
LAYOUTS = ("CNAB240", "CNAB400", "API")
CANAIS = ("ARQUIVO", "SFTP", "API")


class ConvenioBancario(Timestamped, Base):
    """Contrato com o banco para um produto de pagamento (ERP-0116)."""
    __tablename__ = "ban_convenios"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"))  # CNPJ pagador
    conta_bancaria_id: Mapped[int] = mapped_column(ForeignKey("contas_bancarias.id"))
    codigo: Mapped[str] = mapped_column(String(20))  # código interno do convênio
    descricao: Mapped[str] = mapped_column(String(80))
    codigo_banco: Mapped[str] = mapped_column(String(3))
    banco_ispb: Mapped[str | None] = mapped_column(String(8))
    nome_banco: Mapped[str] = mapped_column(String(30), default="")
    agencia: Mapped[str] = mapped_column(String(5))
    agencia_dv: Mapped[str] = mapped_column(String(1), default="")
    conta: Mapped[str] = mapped_column(String(12))
    conta_dv: Mapped[str] = mapped_column(String(1), default="")
    convenio_banco: Mapped[str] = mapped_column(String(20), default="")  # código do convênio no banco
    modalidade: Mapped[str] = mapped_column(String(22), default="PAGAMENTO_FORNECEDOR")
    layout: Mapped[str] = mapped_column(String(8), default="CNAB240")
    versao_layout: Mapped[str] = mapped_column(String(3), default="103")
    versao_lote: Mapped[str] = mapped_column(String(3), default="046")
    tipo_servico: Mapped[str] = mapped_column(String(2), default="20")  # 20 fornecedor, 30 salário, 22 tributo
    ambiente: Mapped[str] = mapped_column(String(12), default="HOMOLOGACAO")
    canal: Mapped[str] = mapped_column(String(8), default="ARQUIVO")
    endpoint: Mapped[str | None] = mapped_column(String(300))
    sequencial_remessa: Mapped[int] = mapped_column(default=0)
    limite_lote: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))  # teto de valor por lote
    exige_aprovacao: Mapped[bool] = mapped_column(default=True)
    ativo: Mapped[bool] = mapped_column(default=True)


class Favorecido(Timestamped, Base):
    """Quem recebe: dados bancários ou chave Pix, com titularidade conferida (ERP-0117)."""
    __tablename__ = "ban_favorecidos"
    __table_args__ = (UniqueConstraint("coligada_id", "cpf_cnpj", "codigo_banco", "agencia", "conta",
                                       name="uq_favorecido_conta"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    parceiro_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"), index=True)
    funcionario_id: Mapped[int | None] = mapped_column(ForeignKey("funcionarios.id"))
    tipo: Mapped[str] = mapped_column(String(12), default="FORNECEDOR")  # FORNECEDOR | FUNCIONARIO | OUTRO
    nome: Mapped[str] = mapped_column(String(120))
    cpf_cnpj: Mapped[str] = mapped_column(String(14), index=True)
    codigo_banco: Mapped[str | None] = mapped_column(String(3))
    agencia: Mapped[str | None] = mapped_column(String(5))
    agencia_dv: Mapped[str | None] = mapped_column(String(1))
    conta: Mapped[str | None] = mapped_column(String(12))
    conta_dv: Mapped[str | None] = mapped_column(String(1))
    tipo_conta: Mapped[str] = mapped_column(String(10), default="CORRENTE")  # CORRENTE|POUPANCA|PAGAMENTO
    tipo_chave_pix: Mapped[str | None] = mapped_column(String(10))  # CPF|CNPJ|EMAIL|TELEFONE|ALEATORIA
    chave_pix: Mapped[str | None] = mapped_column(String(80))
    titularidade_conferida: Mapped[bool] = mapped_column(default=False)
    status_aprovacao: Mapped[str] = mapped_column(String(10), default="PENDENTE")  # PENDENTE|APROVADO|BLOQUEADO
    aprovado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_em: Mapped[datetime | None] = mapped_column(DateTime)
    observacao: Mapped[str | None] = mapped_column(String(255))
    ativo: Mapped[bool] = mapped_column(default=True)


class LotePagamento(Timestamped, Base):
    """Conjunto de ordens montado pela fábrica de pagamentos (ERP-0118)."""
    __tablename__ = "ban_lotes"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    convenio_id: Mapped[int] = mapped_column(ForeignKey("ban_convenios.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    data_alvo: Mapped[date]
    estado: Mapped[str] = mapped_column(String(22), default=L_PREPARADO, index=True)
    quantidade: Mapped[int] = mapped_column(default=0)
    valor_total: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    criado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_em: Mapped[datetime | None] = mapped_column(DateTime)
    observacao: Mapped[str | None] = mapped_column(String(255))
    motivo_cancelamento: Mapped[str | None] = mapped_column(String(255))

    ordens: Mapped[list["OrdemBancaria"]] = relationship(
        back_populates="lote", order_by="OrdemBancaria.id", lazy="selectin")


class OrdemBancaria(Timestamped, Base):
    """Uma instrução de pagamento ao banco (ERP-0124). O estado é o do banco, não o do nosso desejo."""
    __tablename__ = "ban_ordens"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    convenio_id: Mapped[int] = mapped_column(ForeignKey("ban_convenios.id"), index=True)
    lote_id: Mapped[int | None] = mapped_column(ForeignKey("ban_lotes.id"), index=True)
    titulo_id: Mapped[int | None] = mapped_column(ForeignKey("titulos.id"), index=True)
    favorecido_id: Mapped[int] = mapped_column(ForeignKey("ban_favorecidos.id"))
    meio: Mapped[str] = mapped_column(String(14), default="TED")
    data_agendada: Mapped[date] = mapped_column(index=True)
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    valor_efetivado: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    estado: Mapped[str] = mapped_column(String(24), default=PREPARADA, index=True)
    sequencial_cnab: Mapped[int | None]
    seu_numero: Mapped[str] = mapped_column(String(20), index=True)  # nosso identificador no arquivo
    protocolo_banco: Mapped[str | None] = mapped_column(String(40))
    e2e_id: Mapped[str | None] = mapped_column(String(40))  # EndToEnd do Pix
    codigo_barras: Mapped[str | None] = mapped_column(String(48))
    linha_digitavel: Mapped[str | None] = mapped_column(String(54))
    ocorrencia_codigo: Mapped[str | None] = mapped_column(String(10))
    ocorrencia_mensagem: Mapped[str | None] = mapped_column(String(255))
    data_liquidacao: Mapped[date | None]
    baixa_id: Mapped[int | None] = mapped_column(ForeignKey("baixas.id"))  # invariante: uma baixa por ordem
    movimento_id: Mapped[int | None] = mapped_column(ForeignKey("movimentos_bancarios.id"))
    motivo_cancelamento: Mapped[str | None] = mapped_column(String(255))
    historico: Mapped[str | None] = mapped_column(String(200))

    lote: Mapped[LotePagamento | None] = relationship(back_populates="ordens")
    eventos: Mapped[list["EventoOrdem"]] = relationship(
        cascade="all, delete-orphan", order_by="EventoOrdem.id", lazy="selectin")


class EventoOrdem(Base):
    """Histórico de estados da ordem, com a origem (nós ou o banco) e a mensagem (ERP-0129)."""
    __tablename__ = "ban_eventos_ordem"

    id: Mapped[int] = mapped_column(primary_key=True)
    ordem_id: Mapped[int] = mapped_column(ForeignKey("ban_ordens.id", ondelete="CASCADE"), index=True)
    data: Mapped[datetime] = mapped_column(DateTime)
    origem: Mapped[str] = mapped_column(String(6), default="ERP")  # ERP | BANCO
    estado: Mapped[str] = mapped_column(String(24))
    mensagem: Mapped[str | None] = mapped_column(String(255))
    protocolo: Mapped[str | None] = mapped_column(String(40))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class RemessaBancaria(Timestamped, Base):
    """Arquivo enviado ao banco, com hash e protocolo da transmissão (ERP-0119/0120/0121)."""
    __tablename__ = "ban_remessas"
    __table_args__ = (UniqueConstraint("convenio_id", "sequencial"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    convenio_id: Mapped[int] = mapped_column(ForeignKey("ban_convenios.id"), index=True)
    lote_id: Mapped[int] = mapped_column(ForeignKey("ban_lotes.id"), index=True)
    sequencial: Mapped[int]
    nome_arquivo: Mapped[str] = mapped_column(String(60))
    layout: Mapped[str] = mapped_column(String(8), default="CNAB240")
    conteudo: Mapped[str] = mapped_column(Text)
    hash_arquivo: Mapped[str] = mapped_column(String(64))
    quantidade_registros: Mapped[int] = mapped_column(default=0)
    quantidade_lotes: Mapped[int] = mapped_column(default=1)
    valor_total: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    estado: Mapped[str] = mapped_column(String(14), default="GERADA")  # GERADA|ENVIADA|REJEITADA|PROCESSADA
    canal: Mapped[str] = mapped_column(String(8), default="ARQUIVO")
    gerada_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    transmitida_em: Mapped[datetime | None] = mapped_column(DateTime)
    protocolo: Mapped[str | None] = mapped_column(String(40))
    tentativas: Mapped[int] = mapped_column(default=0)
    idempotency_key: Mapped[str | None] = mapped_column(String(80))
    ultima_resposta: Mapped[str | None] = mapped_column(Text)


class RetornoBancario(Timestamped, Base):
    """Arquivo de retorno processado, com os totais do que o banco confirmou (ERP-0123)."""
    __tablename__ = "ban_retornos"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    convenio_id: Mapped[int] = mapped_column(ForeignKey("ban_convenios.id"), index=True)
    remessa_id: Mapped[int | None] = mapped_column(ForeignKey("ban_remessas.id"))
    nome_arquivo: Mapped[str] = mapped_column(String(60))
    hash_arquivo: Mapped[str] = mapped_column(String(64), index=True)
    conteudo: Mapped[str] = mapped_column(Text)
    processado_em: Mapped[datetime] = mapped_column(DateTime)
    quantidade_itens: Mapped[int] = mapped_column(default=0)
    aceitas: Mapped[int] = mapped_column(default=0)
    liquidadas: Mapped[int] = mapped_column(default=0)
    rejeitadas: Mapped[int] = mapped_column(default=0)
    nao_identificadas: Mapped[int] = mapped_column(default=0)
    valor_liquidado: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_rejeitado: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


# ---- extrato importado e conciliação lado a lado (ERP-0110, ERP-0128) ---------------------------

L_PENDENTE, L_CONCILIADA, L_IGNORADA = "PENDENTE", "CONCILIADA", "IGNORADA"


class ExtratoImportado(Timestamped, Base):
    """Arquivo de extrato (OFX) recebido do banco para uma conta do ERP."""
    __tablename__ = "ban_extratos"

    conta_bancaria_id: Mapped[int] = mapped_column(ForeignKey("contas_bancarias.id"), index=True)
    nome_arquivo: Mapped[str] = mapped_column(String(120))
    hash_arquivo: Mapped[str] = mapped_column(String(64), unique=True)
    formato: Mapped[str] = mapped_column(String(8), default="OFX")
    inicio: Mapped[date | None]
    fim: Mapped[date | None]
    saldo_banco: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    data_saldo: Mapped[date | None]
    transacoes: Mapped[int] = mapped_column(default=0)
    duplicadas: Mapped[int] = mapped_column(default=0)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class LinhaExtrato(Timestamped, Base):
    """Uma transação do banco. Fica pendente até casar com movimentos do ERP (um ou vários)."""
    __tablename__ = "ban_extrato_linhas"
    __table_args__ = (UniqueConstraint("conta_bancaria_id", "fitid", name="uq_linha_extrato_fitid"),)

    extrato_id: Mapped[int] = mapped_column(ForeignKey("ban_extratos.id"), index=True)
    conta_bancaria_id: Mapped[int] = mapped_column(ForeignKey("contas_bancarias.id"), index=True)
    fitid: Mapped[str] = mapped_column(String(80))
    data: Mapped[date]
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))  # com sinal: + crédito, - débito
    tipo: Mapped[str] = mapped_column(String(20), default="")
    documento: Mapped[str | None] = mapped_column(String(40))
    descricao: Mapped[str] = mapped_column(String(200))
    estado: Mapped[str] = mapped_column(String(10), default=L_PENDENTE, index=True)
    movimentos: Mapped[str | None] = mapped_column(String(255))  # ids dos movimentos conciliados
    conciliado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    conciliado_em: Mapped[datetime | None] = mapped_column(DateTime)
    observacao: Mapped[str | None] = mapped_column(String(255))
