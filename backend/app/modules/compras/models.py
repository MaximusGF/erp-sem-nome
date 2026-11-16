"""Compras e suprimentos: requisição -> alçadas -> triagem -> RFQ/cotação -> OC -> recebimento -> nota -> título.

Modelo de aprovação no padrão "release strategy" (SAP MM): níveis em sequência por faixa de valor, com quórum
(aprovação paralela) e substituto. Integra com o ERP: fornecedor é Parceiro, aprovador é Usuario, o recebimento
físico gera a entrada no estoque e a nota conferida em três vias gera o título a pagar.
As tabelas do ciclo P2P (RFQ, contratos, recebimento, nota, divergências, devolução, homologação, avaliação,
savings) ficam em `models_p2p.py`.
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
CONSOLIDADA, ATENDIDA = "CONSOLIDADA", "ATENDIDA"  # juntada em outra requisição; atendida pelo estoque

# Ordem de compra
OC_EMITIDA, OC_CONFIRMADA, OC_RECUSADA, OC_PARCIAL, OC_RECEBIDA, OC_ENCERRADA, OC_CANCELADA = (
    "EMITIDA", "CONFIRMADA", "RECUSADA", "PARCIAL", "RECEBIDA", "ENCERRADA", "CANCELADA")
OC_ABERTAS = (OC_EMITIDA, OC_CONFIRMADA, OC_PARCIAL)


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
    # aprovação paralela: quantos aprovadores distintos o nível exige (1 = um só)
    quorum: Mapped[int] = mapped_column(default=1)
    # substituto do aprovador (férias, ausência) até a data; a delegação do workflow também vale
    substituto_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    substituto_ate: Mapped[date | None]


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
    origem: Mapped[str | None] = mapped_column(String(120))  # V10 AUT-016: "SUGESTAO:12,13" | "MRP:7" (rastreio inverso)
    # classificação e responsáveis
    prioridade: Mapped[str] = mapped_column(String(10), default="MEDIA")  # BAIXA | MEDIA | ALTA | URGENTE
    tipo_necessidade: Mapped[str] = mapped_column(String(12), default="MATERIAL")  # MATERIAL | SERVICO | ATIVO
    modalidade: Mapped[str] = mapped_column(String(12), default="SPOT")  # SPOT | CONTRATO | EMERGENCIAL
    categoria_id: Mapped[int | None] = mapped_column(ForeignKey("cmp_categorias.id"))
    centro_custo_id: Mapped[int | None] = mapped_column(ForeignKey("centros_custo.id"))
    natureza_id: Mapped[int | None] = mapped_column(ForeignKey("naturezas_financeiras.id"))
    comprador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    # triagem do comprador (ERP-0039)
    triagem: Mapped[str] = mapped_column(String(10), default="PENDENTE")  # PENDENTE | TRIADA | DEVOLVIDA
    decisao_triagem: Mapped[str | None] = mapped_column(String(16))
    triado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    triado_em: Mapped[datetime | None]
    motivo_devolucao: Mapped[str | None] = mapped_column(String(255))
    alternativa_atendimento: Mapped[str | None] = mapped_column(String(255))
    consolidada_em_id: Mapped[int | None]  # requisição que absorveu esta (consolidação)
    contrato_id: Mapped[int | None]  # contrato de fornecimento que atende (compra por contrato)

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
    quantidade_atendida_estoque: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    origem_requisicao_id: Mapped[int | None]  # consolidação: requisição de onde o item veio

    @property
    def quantidade_comprar(self) -> Decimal:
        return self.quantidade - (self.quantidade_atendida_estoque or 0)


class RequisicaoAprovacao(Base):
    """Trilha de aprovação: uma linha por nível de alçada percorrido."""
    __tablename__ = "requisicao_aprovacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    requisicao_id: Mapped[int] = mapped_column(ForeignKey("requisicoes.id", ondelete="CASCADE"), index=True)
    ordem: Mapped[int]
    descricao: Mapped[str] = mapped_column(String(80))
    decisao: Mapped[str] = mapped_column(String(10), default="PENDENTE")  # PENDENTE | APROVADO | REPROVADO
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    data_hora: Mapped[datetime | None] = mapped_column(index=True)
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
    # proposta de RFQ (ERP-0041) e rodadas de negociação (ERP-0043)
    rfq_id: Mapped[int | None] = mapped_column(ForeignKey("cmp_rfqs.id"), index=True)
    rodada: Mapped[int] = mapped_column(default=1)
    tipo: Mapped[str] = mapped_column(String(12), default="COTACAO")  # COTACAO | PROPOSTA | CONTRATO | EMERGENCIAL
    situacao: Mapped[str] = mapped_column(String(14), default="VALIDA")  # VALIDA | SUBSTITUIDA | DESCLASSIFICADA
    validade: Mapped[date | None]
    moeda: Mapped[str] = mapped_column(String(3), default="BRL")
    forma_pagamento: Mapped[str | None] = mapped_column(String(40))
    condicoes_garantia: Mapped[str | None] = mapped_column(String(255))
    arquivo_nome: Mapped[str | None] = mapped_column(String(150))
    valor_ipi: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_icms: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)

    itens: Mapped[list["CotacaoItem"]] = relationship(cascade="all, delete-orphan", lazy="selectin")


class CotacaoItem(Base):
    __tablename__ = "cotacao_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    cotacao_id: Mapped[int] = mapped_column(ForeignKey("cotacoes.id", ondelete="CASCADE"), index=True)
    requisicao_item_id: Mapped[int] = mapped_column(ForeignKey("requisicao_itens.id"))
    preco_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    valor_total: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    aliquota_ipi: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)
    aliquota_icms: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)
    frete_alocado: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    adjudicado: Mapped[bool] = mapped_column(default=False)  # item ganho por esta proposta (divisão por item)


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
    # EMITIDA | CONFIRMADA | RECUSADA | PARCIAL | RECEBIDA | ENCERRADA | CANCELADA
    status: Mapped[str] = mapped_column(String(12), default="EMITIDA")
    emitida_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    # acompanhamento (ERP-0046)
    confirmacao: Mapped[str] = mapped_column(String(10), default="PENDENTE")  # PENDENTE | CONFIRMADA | RECUSADA
    confirmada_em: Mapped[datetime | None]
    data_prometida: Mapped[date | None]
    local_id: Mapped[int | None] = mapped_column(ForeignKey("locais_estoque.id"))  # almoxarifado de entrega
    modalidade: Mapped[str] = mapped_column(String(12), default="SPOT")  # SPOT | CONTRATO | EMERGENCIAL
    contrato_id: Mapped[int | None]
    # compra internacional: valores do pedido na moeda do fornecedor; título e custo de estoque saem em reais
    moeda: Mapped[str] = mapped_column(String(3), default="BRL")
    taxa_cambio: Mapped[Decimal] = mapped_column(Numeric(15, 6), default=1)
    valor_frete: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_ipi: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    motivo_encerramento: Mapped[str | None] = mapped_column(String(255))
    titulo_na_emissao: Mapped[bool] = mapped_column(default=False)  # título gerado na emissão (sem três vias)
    # V10-LOG-01: fonte da data prometida vinda do transporte (AVISO_FORNECEDOR | ARMADOR | ... | ESTIMADA)
    eta_fonte: Mapped[str | None] = mapped_column(String(20))
    eta_atualizada_em: Mapped[datetime | None]

    itens: Mapped[list["OrdemCompraItem"]] = relationship(
        cascade="all, delete-orphan", order_by="OrdemCompraItem.item", lazy="selectin")


from app.modules.compras.models_p2p import *  # noqa: E402,F401,F403  (tabelas do ciclo P2P)
from app.modules.compras.models_p2p import OrdemCompraItem  # noqa: E402,F401
