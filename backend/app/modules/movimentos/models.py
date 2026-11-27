from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped
from app.modules.cadastros.models import CondicaoPagamento, Parceiro, Produto, Vendedor

ABERTO, APROVADO, CONCLUIDO = "ABERTO", "APROVADO", "CONCLUIDO"
ATENDIDO_PARCIAL, ATENDIDO, ENCERRADO, CANCELADO = "ATENDIDO_PARCIAL", "ATENDIDO", "ENCERRADO", "CANCELADO"


class TipoMovimento(Timestamped, Base):
    """Parametrização de um documento (equivalente aos tipos de movimento do RM Nucleus)."""
    __tablename__ = "tipos_movimento"
    # claude-2 — decisão de 27/11 (PT10): vazio = do grupo (só o administrador altera/distribui); preenchido = da empresa
    coligada_id: Mapped[int | None] = mapped_column(ForeignKey("coligadas.id"), index=True)

    codigo: Mapped[str] = mapped_column(String(10), unique=True)  # ex.: 2.2.01
    descricao: Mapped[str] = mapped_column(String(80))
    classe: Mapped[str] = mapped_column(String(8))  # COMPRA | VENDA | ESTOQUE
    tipo_parceiro: Mapped[str] = mapped_column(String(10), default="CLIENTE")  # CLIENTE | FORNECEDOR | NENHUM
    efeito_estoque: Mapped[str] = mapped_column(String(13), default="NENHUM")  # NENHUM|ENTRADA|SAIDA|TRANSFERENCIA
    efeito_financeiro: Mapped[str] = mapped_column(String(7), default="NENHUM")  # NENHUM | RECEBER | PAGAR
    efeito_fiscal: Mapped[str] = mapped_column(String(7), default="NENHUM")  # NENHUM | ENTRADA | SAIDA
    emite_nfe: Mapped[bool] = mapped_column(default=False)
    modelo: Mapped[str] = mapped_column(String(2), default="55")
    serie: Mapped[str] = mapped_column(String(3), default="1")
    documento_terceiro: Mapped[bool] = mapped_column(default=False)  # nº/série/chave informados (NF do fornecedor)
    calcula_impostos: Mapped[bool] = mapped_column(default=False)
    devolucao: Mapped[bool] = mapped_column(default=False)
    tipo_origem_devolucao_id: Mapped[int | None] = mapped_column(ForeignKey("tipos_movimento.id"))
    tipo_destino_id: Mapped[int | None] = mapped_column(ForeignKey("tipos_movimento.id"))  # faturamento
    exige_aprovacao: Mapped[bool] = mapped_column(default=False)
    verifica_credito: Mapped[bool] = mapped_column(default=False)
    permite_estoque_negativo: Mapped[bool] = mapped_column(default=False)
    usa_preco: Mapped[str] = mapped_column(String(5), default="VENDA")  # VENDA | CUSTO
    natureza_operacao: Mapped[str] = mapped_column(String(60), default="")
    cfop_interno: Mapped[str | None] = mapped_column(String(4))  # usado em devoluções / sem regra fiscal
    cfop_interestadual: Mapped[str | None] = mapped_column(String(4))
    natureza_id: Mapped[int | None] = mapped_column(ForeignKey("naturezas_financeiras.id"))
    ativo: Mapped[bool] = mapped_column(default=True)


class TabelaPreco(Timestamped, Base):
    __tablename__ = "tabelas_preco"

    codigo: Mapped[str] = mapped_column(String(10), unique=True)
    descricao: Mapped[str] = mapped_column(String(80))
    vigencia_inicio: Mapped[date | None]
    vigencia_fim: Mapped[date | None]
    ativa: Mapped[bool] = mapped_column(default=True)

    itens: Mapped[list["ItemTabelaPreco"]] = relationship(cascade="all, delete-orphan", lazy="selectin")


class ItemTabelaPreco(Base):
    __tablename__ = "itens_tabela_preco"
    __table_args__ = (UniqueConstraint("tabela_id", "produto_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    tabela_id: Mapped[int] = mapped_column(ForeignKey("tabelas_preco.id", ondelete="CASCADE"))
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    preco: Mapped[Decimal] = mapped_column(Numeric(15, 4))

    produto: Mapped[Produto] = relationship(lazy="joined")

    @property
    def produto_descricao(self) -> str:
        return self.produto.descricao


class Movimento(Timestamped, Base):
    __tablename__ = "movimentos"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    tipo_id: Mapped[int] = mapped_column(ForeignKey("tipos_movimento.id"), index=True)
    numero: Mapped[int | None] = mapped_column(index=True)
    serie: Mapped[str | None] = mapped_column(String(3))
    chave_acesso: Mapped[str | None] = mapped_column(String(44), index=True)
    data_emissao: Mapped[date] = mapped_column(index=True)
    data_entrada_saida: Mapped[date]
    parceiro_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"), index=True)
    vendedor_id: Mapped[int | None] = mapped_column(ForeignKey("vendedores.id"))
    condicao_pagamento_id: Mapped[int | None] = mapped_column(ForeignKey("condicoes_pagamento.id"))
    tabela_preco_id: Mapped[int | None] = mapped_column(ForeignKey("tabelas_preco.id"))
    natureza_id: Mapped[int | None] = mapped_column(ForeignKey("naturezas_financeiras.id"))
    local_id: Mapped[int | None] = mapped_column(ForeignKey("locais_estoque.id"))
    local_destino_id: Mapped[int | None] = mapped_column(ForeignKey("locais_estoque.id"))
    movimento_origem_id: Mapped[int | None] = mapped_column(ForeignKey("movimentos.id"), index=True)
    modalidade_frete: Mapped[int] = mapped_column(default=9)  # 0 emitente, 1 destinatário, 2 terceiros, 9 sem frete
    status: Mapped[str] = mapped_column(String(16), default=ABERTO, index=True)
    observacao: Mapped[str | None] = mapped_column(Text)
    valor_produtos: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_desconto: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_frete: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_seguro: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_outras: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    bc_icms: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_icms: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    bc_icms_st: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_icms_st: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_ipi: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_pis: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_cofins: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_difal: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_fcp_destino: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_cbs: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_ibs: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_total: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_custo: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)  # CMV das saídas
    xml_nfe: Mapped[str | None] = mapped_column(Text)
    # NF-e na SEFAZ: NAO_SE_APLICA | GERADA | AUTORIZADA | REJEITADA | DENEGADA | CANCELADA | INUTILIZADA
    status_nfe: Mapped[str] = mapped_column(String(15), default="NAO_SE_APLICA")
    protocolo_nfe: Mapped[str | None] = mapped_column(String(20))
    cstat_nfe: Mapped[str | None] = mapped_column(String(4))
    motivo_nfe: Mapped[str | None] = mapped_column(String(255))
    data_autorizacao: Mapped[datetime | None] = mapped_column(DateTime)
    xml_autorizado: Mapped[str | None] = mapped_column(Text)
    protocolo_cancelamento: Mapped[str | None] = mapped_column(String(20))
    data_conclusao: Mapped[datetime | None] = mapped_column(DateTime)
    data_cancelamento: Mapped[datetime | None] = mapped_column(DateTime)
    motivo_cancelamento: Mapped[str | None] = mapped_column(String(255))

    tipo: Mapped[TipoMovimento] = relationship(lazy="joined")
    parceiro: Mapped[Parceiro | None] = relationship(lazy="joined")
    vendedor: Mapped[Vendedor | None] = relationship()
    condicao_pagamento: Mapped[CondicaoPagamento | None] = relationship()
    itens: Mapped[list["MovimentoItem"]] = relationship(
        cascade="all, delete-orphan", order_by="MovimentoItem.item", lazy="selectin")

    @property
    def parceiro_nome(self) -> str | None:
        return self.parceiro.nome if self.parceiro else None

    @property
    def tipo_codigo(self) -> str:
        return self.tipo.codigo

    @property
    def tipo_descricao(self) -> str:
        return self.tipo.descricao


class MovimentoItem(Base):
    __tablename__ = "movimento_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    movimento_id: Mapped[int] = mapped_column(ForeignKey("movimentos.id", ondelete="CASCADE"), index=True)
    item: Mapped[int]
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), index=True)
    item_origem_id: Mapped[int | None] = mapped_column(ForeignKey("movimento_itens.id"))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    quantidade_atendida: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    quantidade_devolvida: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    preco_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    valor_bruto: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    desconto_percentual: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    valor_desconto: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_frete: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_seguro: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_outras: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    cfop: Mapped[str | None] = mapped_column(String(4))
    cst_icms: Mapped[str | None] = mapped_column(String(3))
    origem: Mapped[int] = mapped_column(default=0)
    bc_icms: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    aliq_icms: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    red_bc_icms: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    valor_icms: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    credito_icms: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_icms_desonerado: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    motivo_desoneracao: Mapped[str | None] = mapped_column(String(2))
    mva_st: Mapped[Decimal] = mapped_column(Numeric(7, 2), default=0)
    bc_icms_st: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    aliq_icms_st: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    valor_icms_st: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    cst_ipi: Mapped[str | None] = mapped_column(String(2))
    bc_ipi: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    aliq_ipi: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    valor_ipi: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    cst_pis: Mapped[str | None] = mapped_column(String(2))
    bc_pis: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    aliq_pis: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    valor_pis: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    cst_cofins: Mapped[str | None] = mapped_column(String(2))
    bc_cofins: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    aliq_cofins: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    valor_cofins: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    credito_pis_cofins: Mapped[bool] = mapped_column(default=False)
    bc_difal: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    aliq_interna_destino: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    valor_difal: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_fcp_destino: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_cred_sn: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    bc_ibs_cbs: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_cbs: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_ibs: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_total: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    custo_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)

    produto: Mapped[Produto] = relationship(lazy="joined")

    @property
    def produto_codigo(self) -> str:
        return self.produto.codigo

    @property
    def produto_descricao(self) -> str:
        return self.produto.descricao

    @property
    def quantidade_pendente(self) -> Decimal:
        return self.quantidade - self.quantidade_atendida


# colunas de tributos copiadas proporcionalmente em devoluções
CAMPOS_VALOR_ITEM = (
    "valor_bruto", "valor_desconto", "valor_frete", "valor_seguro", "valor_outras", "bc_icms", "valor_icms",
    "credito_icms", "valor_icms_desonerado", "bc_icms_st", "valor_icms_st", "bc_ipi", "valor_ipi", "bc_pis", "valor_pis", "bc_cofins",
    "valor_cofins", "bc_difal", "valor_difal", "valor_fcp_destino", "valor_cred_sn", "bc_ibs_cbs", "valor_cbs",
    "valor_ibs", "valor_total",
)
CAMPOS_ALIQ_ITEM = ("cst_icms", "origem", "motivo_desoneracao", "aliq_icms", "red_bc_icms", "mva_st", "aliq_icms_st", "cst_ipi", "aliq_ipi",
                    "cst_pis", "aliq_pis", "cst_cofins", "aliq_cofins", "credito_pis_cofins",
                    "aliq_interna_destino")
