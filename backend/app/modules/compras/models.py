"""Compras improdutivas (requisições): requisição -> alçadas de aprovação -> cotação -> ordem de compra.

Modelo de aprovação no padrão "release strategy" (SAP MM): níveis em sequência por faixa de valor.
Integra com o ERP: fornecedor é Parceiro, aprovador é Usuario, a OC aprovada gera título a pagar.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped

# Requisição
RASCUNHO, EM_APROVACAO, APROVADA, REPROVADA, EM_COTACAO = (
    "RASCUNHO", "EM_APROVACAO", "APROVADA", "REPROVADA", "EM_COTACAO")
COTACAO_APROVADA, ORDEM_EMITIDA, CONCLUIDA, CANCELADA = (
    "COTACAO_APROVADA", "ORDEM_EMITIDA", "CONCLUIDA", "CANCELADA")


class AlcadaAprovacao(Timestamped, Base):
    """Nível de aprovação por faixa de valor (release strategy). Ordem = sequência da liberação."""
    __tablename__ = "alcadas_aprovacao"
    __table_args__ = (UniqueConstraint("coligada_id", "ordem"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    ordem: Mapped[int]  # 1, 2, 3... sobe nessa sequência
    descricao: Mapped[str] = mapped_column(String(80))  # ex.: "Diretor", "CEO"
    valor_minimo: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)  # exige este nível se total >= valor
    perfil_id: Mapped[int | None] = mapped_column(ForeignKey("perfis.id"))  # quem pode aprovar neste nível
    aprovador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))  # ou um aprovador específico
    ativo: Mapped[bool] = mapped_column(default=True)


class Requisicao(Timestamped, Base):
    __tablename__ = "requisicoes"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    titulo: Mapped[str] = mapped_column(String(150))
    setor: Mapped[str | None] = mapped_column(String(80))
    categoria: Mapped[str | None] = mapped_column(String(80))
    justificativa: Mapped[str | None] = mapped_column(Text)
    urgente: Mapped[bool] = mapped_column(default=False)
    data_necessidade: Mapped[date | None]
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    status: Mapped[str] = mapped_column(String(16), default=RASCUNHO, index=True)
    nivel_atual: Mapped[int] = mapped_column(default=0)  # próximo nível de alçada a aprovar
    valor_estimado: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    # Ponteiros (sem FK de banco) para evitar ciclo de dependência com cotacoes/ordens_compra;
    # a integridade reversa está em Cotacao.requisicao_id e OrdemCompra.requisicao_id.
    cotacao_vencedora_id: Mapped[int | None]
    ordem_compra_id: Mapped[int | None]
    observacao: Mapped[str | None] = mapped_column(Text)
    motivo_reprovacao: Mapped[str | None] = mapped_column(String(255))

    itens: Mapped[list["RequisicaoItem"]] = relationship(
        cascade="all, delete-orphan", order_by="RequisicaoItem.item", lazy="selectin")
    aprovacoes: Mapped[list["RequisicaoAprovacao"]] = relationship(
        cascade="all, delete-orphan", order_by="RequisicaoAprovacao.ordem", lazy="selectin")


class RequisicaoItem(Base):
    __tablename__ = "requisicao_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    requisicao_id: Mapped[int] = mapped_column(ForeignKey("requisicoes.id", ondelete="CASCADE"), index=True)
    item: Mapped[int]
    produto_id: Mapped[int | None] = mapped_column(ForeignKey("produtos.id"))  # opcional (improdutivo pode ser livre)
    descricao: Mapped[str] = mapped_column(String(200))
    unidade: Mapped[str] = mapped_column(String(6), default="UN")
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    valor_estimado: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)


class RequisicaoAprovacao(Base):
    """Trilha de aprovação: uma linha por nível de alçada percorrido."""
    __tablename__ = "requisicao_aprovacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    requisicao_id: Mapped[int] = mapped_column(ForeignKey("requisicoes.id", ondelete="CASCADE"), index=True)
    ordem: Mapped[int]
    descricao: Mapped[str] = mapped_column(String(80))
    decisao: Mapped[str] = mapped_column(String(10), default="PENDENTE")  # PENDENTE | APROVADO | REPROVADO
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    data_hora: Mapped[datetime | None]
    observacao: Mapped[str | None] = mapped_column(String(255))


class Cotacao(Timestamped, Base):
    __tablename__ = "cotacoes"

    requisicao_id: Mapped[int] = mapped_column(ForeignKey("requisicoes.id"), index=True)
    fornecedor_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    condicao_pagamento_id: Mapped[int | None] = mapped_column(ForeignKey("condicoes_pagamento.id"))
    prazo_entrega_dias: Mapped[int] = mapped_column(default=0)
    valor_frete: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_total: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    observacao: Mapped[str | None] = mapped_column(String(255))
    vencedora: Mapped[bool] = mapped_column(default=False)

    itens: Mapped[list["CotacaoItem"]] = relationship(cascade="all, delete-orphan", lazy="selectin")


class CotacaoItem(Base):
    __tablename__ = "cotacao_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    cotacao_id: Mapped[int] = mapped_column(ForeignKey("cotacoes.id", ondelete="CASCADE"), index=True)
    requisicao_item_id: Mapped[int] = mapped_column(ForeignKey("requisicao_itens.id"))
    preco_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    valor_total: Mapped[Decimal] = mapped_column(Numeric(15, 2))


class OrdemCompra(Timestamped, Base):
    __tablename__ = "ordens_compra"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    requisicao_id: Mapped[int] = mapped_column(ForeignKey("requisicoes.id"))
    cotacao_id: Mapped[int] = mapped_column(ForeignKey("cotacoes.id"))
    fornecedor_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    condicao_pagamento_id: Mapped[int | None] = mapped_column(ForeignKey("condicoes_pagamento.id"))
    natureza_id: Mapped[int | None] = mapped_column(ForeignKey("naturezas_financeiras.id"))
    data_emissao: Mapped[date]
    valor_total: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    status: Mapped[str] = mapped_column(String(12), default="EMITIDA")  # EMITIDA | CANCELADA
    emitida_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
