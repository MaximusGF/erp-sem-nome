"""Consignação nos dois sentidos (caderno de estoque): recebida (estoque de terceiro em nosso poder) e enviada
(nosso estoque em poder de terceiro). Cada operação gera o documento fiscal pelo tipo de movimento configurado."""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped

# operações e o tipo de movimento (CFOP) de cada uma
OPERACOES = {
    "ENVIADA": ("REMESSA", "RETORNO", "VENDA"),
    "RECEBIDA": ("ENTRADA", "DEVOLUCAO", "COMPRA"),
}


class ConfigConsignacao(Timestamped, Base):
    """Tipos de movimento de cada operação, por coligada. Vazio = o tipo padrão pelo código (CSG-...)."""
    __tablename__ = "est_consignacao_config"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), unique=True)
    tipo_remessa_id: Mapped[int | None] = mapped_column(ForeignKey("tipos_movimento.id"))  # 5917/6917
    tipo_retorno_id: Mapped[int | None] = mapped_column(ForeignKey("tipos_movimento.id"))  # 1918/2918
    tipo_venda_id: Mapped[int | None] = mapped_column(ForeignKey("tipos_movimento.id"))  # 5114/6114
    tipo_entrada_id: Mapped[int | None] = mapped_column(ForeignKey("tipos_movimento.id"))  # 1917/2917
    tipo_devolucao_id: Mapped[int | None] = mapped_column(ForeignKey("tipos_movimento.id"))  # 5918/6918
    tipo_compra_id: Mapped[int | None] = mapped_column(ForeignKey("tipos_movimento.id"))  # 1113/2113


class Consignacao(Timestamped, Base):
    __tablename__ = "est_consignacoes"
    __table_args__ = (UniqueConstraint("filial_id", "numero"),)

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int]
    tipo: Mapped[str] = mapped_column(String(8))  # ENVIADA | RECEBIDA
    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    # ENVIADA: local de onde sai o nosso estoque; RECEBIDA: onde o material do terceiro fica guardado
    local_id: Mapped[int] = mapped_column(ForeignKey("locais_estoque.id"))
    status: Mapped[str] = mapped_column(String(10), default="ABERTA", index=True)  # ABERTA | ENCERRADA
    data: Mapped[date]
    prazo: Mapped[date | None]  # prazo combinado para acerto/retorno
    condicao_pagamento_id: Mapped[int | None] = mapped_column(ForeignKey("condicoes_pagamento.id"))
    observacao: Mapped[str | None] = mapped_column(String(500))

    itens: Mapped[list["ConsignacaoItem"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                          order_by="ConsignacaoItem.id")


class ConsignacaoItem(Base):
    __tablename__ = "est_consignacao_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    consignacao_id: Mapped[int] = mapped_column(ForeignKey("est_consignacoes.id", ondelete="CASCADE"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))  # remetida (enviada) ou recebida
    preco_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4))  # valor da consignação
    custo_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)  # enviada: custo na remessa
    quantidade_devolvida: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)  # retorno/devolução
    quantidade_faturada: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)  # vendida/usada/comprada

    @property
    def saldo(self) -> Decimal:
        return self.quantidade - self.quantidade_devolvida - self.quantidade_faturada


class ConsignacaoEvento(Base):
    """Cada operação com a quantidade e o documento fiscal (movimento) que a acompanhou."""
    __tablename__ = "est_consignacao_eventos"

    id: Mapped[int] = mapped_column(primary_key=True)
    consignacao_id: Mapped[int] = mapped_column(ForeignKey("est_consignacoes.id", ondelete="CASCADE"), index=True)
    item_id: Mapped[int | None] = mapped_column(ForeignKey("est_consignacao_itens.id"))
    operacao: Mapped[str] = mapped_column(String(10))  # REMESSA | RETORNO | VENDA | ENTRADA | DEVOLUCAO | COMPRA | CONSUMO
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    movimento_id: Mapped[int | None] = mapped_column(ForeignKey("movimentos.id"))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    em: Mapped[datetime] = mapped_column(DateTime)
    observacao: Mapped[str | None] = mapped_column(String(255))
