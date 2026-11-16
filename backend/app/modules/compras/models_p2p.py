"""Tabelas do ciclo procure-to-pay (Atlas ERP-0037 a ERP-0054).

Categoria → triagem → RFQ (convidados, propostas, rodadas) → adjudicação → OC com itens e saldo →
follow-up → custos adicionais → recebimento físico com conferência → nota do fornecedor (três vias) →
divergências → devolução; contratos de fornecimento com liberações; compra emergencial; homologação e
avaliação de fornecedores; savings; metas do painel; eventos (trilha) de todos os documentos.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped

__all__ = [
    "CategoriaCompra", "TriagemChecklist", "AprovacaoVoto", "Rfq", "RfqConvidado", "Negociacao", "OrdemCompraItem",
    "FollowUp", "CustoAdicional", "Recebimento", "RecebimentoItem", "NotaFornecedor", "NotaItem", "Divergencia",
    "Devolucao", "DevolucaoItem", "ContratoFornecimento", "ContratoItem", "ContratoLiberacao", "ContratoReajuste",
    "CompraEmergencial", "EvidenciaEmergencial", "HomologacaoCategoria", "HomologacaoDocumento",
    "AvaliacaoCompras", "AvaliacaoMetrica", "Saving", "SavingItem", "MetaCompras", "EventoCompras",
]


class CategoriaCompra(Timestamped, Base):
    """Gestão de categorias: comprador, estratégia e regras de sourcing por família de compra."""
    __tablename__ = "cmp_categorias"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo", name="uq_cmp_categoria"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    nome: Mapped[str] = mapped_column(String(80))
    comprador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    estrategia: Mapped[str | None] = mapped_column(Text)
    minimo_fornecedores: Mapped[int] = mapped_column(default=1)  # convidados exigidos na RFQ
    exige_homologacao: Mapped[bool] = mapped_column(default=False)  # só fornecedor homologado na categoria
    documentos_exigidos: Mapped[str | None] = mapped_column(String(300))  # tipos separados por vírgula
    tolerancia_preco: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)  # % aceito na nota × OC
    tolerancia_recebimento: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)  # % de excesso aceito
    ativo: Mapped[bool] = mapped_column(default=True)
    # V10 CPR-01: plano da categoria
    risco: Mapped[str | None] = mapped_column(String(6))  # BAIXO | MEDIO | ALTO
    tipo_estrategia: Mapped[str | None] = mapped_column(String(14))  # ROTINA | ALAVANCAGEM | GARGALO | ESTRATEGICO
    revisao_dias: Mapped[int | None] = mapped_column()
    ultima_revisao: Mapped[date | None] = mapped_column()


class TriagemChecklist(Base):
    __tablename__ = "cmp_triagem_checklist"

    id: Mapped[int] = mapped_column(primary_key=True)
    requisicao_id: Mapped[int] = mapped_column(ForeignKey("requisicoes.id", ondelete="CASCADE"), index=True)
    criterio: Mapped[str] = mapped_column(String(120))
    resultado: Mapped[str] = mapped_column(String(10))  # OK | NOK | NA
    observacao: Mapped[str | None] = mapped_column(String(255))


class AprovacaoVoto(Base):
    """Decisão individual num nível de alçada (aprovação paralela com quórum e substituto)."""
    __tablename__ = "cmp_aprovacao_votos"

    id: Mapped[int] = mapped_column(primary_key=True)
    requisicao_id: Mapped[int] = mapped_column(ForeignKey("requisicoes.id", ondelete="CASCADE"), index=True)
    ordem: Mapped[int]
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    substituindo_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    decisao: Mapped[str] = mapped_column(String(10))  # APROVADO | REPROVADO
    parecer: Mapped[str | None] = mapped_column(String(255))
    data_hora: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, index=True)


class Rfq(Timestamped, Base):
    """Solicitação de cotação (RFQ) com convidados, critérios ponderados e rodadas."""
    __tablename__ = "cmp_rfqs"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    requisicao_id: Mapped[int] = mapped_column(ForeignKey("requisicoes.id"), index=True)
    categoria_id: Mapped[int | None] = mapped_column(ForeignKey("cmp_categorias.id"))
    comprador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    prazo_resposta: Mapped[date]
    especificacao_tecnica: Mapped[str] = mapped_column(Text)
    condicoes_comerciais: Mapped[str | None] = mapped_column(Text)
    modelo_proposta: Mapped[str | None] = mapped_column(String(60))
    moeda: Mapped[str] = mapped_column(String(3), default="BRL")
    anexos: Mapped[str | None] = mapped_column(String(500))
    peso_preco: Mapped[int] = mapped_column(default=70)
    peso_prazo: Mapped[int] = mapped_column(default=20)
    peso_qualidade: Mapped[int] = mapped_column(default=10)
    taxa_financeira_mensal: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=1)  # % a.m. para trazer a VP
    recupera_icms: Mapped[bool] = mapped_column(default=True)
    max_rodadas: Mapped[int] = mapped_column(default=3)
    rodada_atual: Mapped[int] = mapped_column(default=1)
    status: Mapped[str] = mapped_column(String(14), default="RASCUNHO", index=True)
    # RASCUNHO | ENVIADA | EM_NEGOCIACAO | ADJUDICADA | CANCELADA
    justificativa_escolha: Mapped[str | None] = mapped_column(Text)
    adjudicada_em: Mapped[datetime | None]
    adjudicada_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    economia: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    motivo_cancelamento: Mapped[str | None] = mapped_column(String(255))
    criteria_version: Mapped[int] = mapped_column(default=1)  # V10 CPR-01: versão dos critérios/especificação

    convidados: Mapped[list["RfqConvidado"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                             order_by="RfqConvidado.id")


class RfqConvidado(Base):
    __tablename__ = "cmp_rfq_convidados"
    __table_args__ = (UniqueConstraint("rfq_id", "fornecedor_id", name="uq_cmp_rfq_convidado"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    rfq_id: Mapped[int] = mapped_column(ForeignKey("cmp_rfqs.id", ondelete="CASCADE"), index=True)
    fornecedor_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    data_convite: Mapped[date | None]
    email: Mapped[str | None] = mapped_column(String(160))
    status_resposta: Mapped[str] = mapped_column(String(12), default="CONVIDADO")
    # CONVIDADO | RESPONDIDA | DECLINOU | FORA_RODADA
    rodada: Mapped[int] = mapped_column(default=1)  # última rodada para a qual está convidado


class Negociacao(Base):
    """Histórico de contrapropostas por fornecedor e rodada."""
    __tablename__ = "cmp_negociacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    rfq_id: Mapped[int] = mapped_column(ForeignKey("cmp_rfqs.id", ondelete="CASCADE"), index=True)
    fornecedor_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    rodada: Mapped[int]
    cotacao_anterior_id: Mapped[int | None] = mapped_column(ForeignKey("cotacoes.id"))
    cotacao_id: Mapped[int] = mapped_column(ForeignKey("cotacoes.id"))
    preco_inicial: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    preco_anterior: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    preco_atual: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    reducao: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    novo_prazo_dias: Mapped[int]
    concessoes: Mapped[str | None] = mapped_column(String(255))
    acordo_comercial: Mapped[str | None] = mapped_column(String(255))
    observacao: Mapped[str] = mapped_column(String(500))
    data_negociacao: Mapped[date]
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class OrdemCompraItem(Base):
    """Item da OC com as dimensões independentes: pedido, recebido, aceito, faturado, devolvido e encerrado."""
    __tablename__ = "cmp_oc_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    ordem_id: Mapped[int] = mapped_column(ForeignKey("ordens_compra.id", ondelete="CASCADE"), index=True)
    item: Mapped[int]
    requisicao_item_id: Mapped[int | None] = mapped_column(ForeignKey("requisicao_itens.id"))
    cotacao_item_id: Mapped[int | None] = mapped_column(ForeignKey("cotacao_itens.id"))
    produto_id: Mapped[int | None] = mapped_column(ForeignKey("produtos.id"))
    descricao: Mapped[str] = mapped_column(String(200))
    unidade: Mapped[str] = mapped_column(String(6), default="UN")
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    preco_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    aliquota_ipi: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)
    aliquota_icms: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)
    data_prevista: Mapped[date | None]
    quantidade_recebida: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)  # entregue fisicamente
    quantidade_aceita: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    quantidade_rejeitada: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    quantidade_faturada: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    quantidade_devolvida: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    quantidade_encerrada: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)

    @property
    def saldo_pendente(self) -> Decimal:
        return max(Decimal(0), self.quantidade - (self.quantidade_aceita or 0) - (self.quantidade_encerrada or 0))


class FollowUp(Base):
    __tablename__ = "cmp_oc_followups"

    id: Mapped[int] = mapped_column(primary_key=True)
    ordem_id: Mapped[int] = mapped_column(ForeignKey("ordens_compra.id", ondelete="CASCADE"), index=True)
    data_hora: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, index=True)
    tipo: Mapped[str] = mapped_column(String(14))  # CONTATO | REPROGRAMACAO | ATRASO | ESCALONAMENTO | CONFIRMACAO
    ocorrencia: Mapped[str] = mapped_column(String(500))
    nova_previsao: Mapped[date | None]
    escalonado_para: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class CustoAdicional(Base):
    """Frete, seguro e despesas de importação rateados no custo de entrada dos itens da OC."""
    __tablename__ = "cmp_custos_adicionais"

    id: Mapped[int] = mapped_column(primary_key=True)
    ordem_id: Mapped[int] = mapped_column(ForeignKey("ordens_compra.id", ondelete="CASCADE"), index=True)
    tipo: Mapped[str] = mapped_column(String(20))
    # FRETE | SEGURO | IMPOSTO_IMPORTACAO | DESPESA_ADUANEIRA | ARMAZENAGEM | OUTROS
    descricao: Mapped[str] = mapped_column(String(120))
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))  # em reais
    criterio: Mapped[str] = mapped_column(String(10), default="VALOR")  # VALOR | QUANTIDADE
    fornecedor_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))  # prestador (gera título)
    vencimento: Mapped[date | None]
    gerou_titulo: Mapped[bool] = mapped_column(default=False)


class Recebimento(Timestamped, Base):
    """Recebimento físico: pré-recebimento (EM_CONFERENCIA) e aceite que lança o estoque uma única vez."""
    __tablename__ = "cmp_recebimentos"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    ordem_id: Mapped[int] = mapped_column(ForeignKey("ordens_compra.id"), index=True)
    local_id: Mapped[int | None] = mapped_column(ForeignKey("locais_estoque.id"))
    nota_fiscal: Mapped[str | None] = mapped_column(String(20))
    chave_idempotencia: Mapped[str | None] = mapped_column(String(60), unique=True)
    data_conferencia: Mapped[date]
    status: Mapped[str] = mapped_column(String(14), default="EM_CONFERENCIA", index=True)
    # EM_CONFERENCIA | ACEITO | ESTORNADO
    conferente_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    motivo_avaria: Mapped[str | None] = mapped_column(String(255))
    observacao: Mapped[str | None] = mapped_column(String(500))
    aceito_em: Mapped[datetime | None]

    itens: Mapped[list["RecebimentoItem"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                           order_by="RecebimentoItem.id")


class RecebimentoItem(Base):
    __tablename__ = "cmp_recebimento_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    recebimento_id: Mapped[int] = mapped_column(ForeignKey("cmp_recebimentos.id", ondelete="CASCADE"), index=True)
    oc_item_id: Mapped[int] = mapped_column(ForeignKey("cmp_oc_itens.id"))
    quantidade_enviada: Mapped[Decimal] = mapped_column(Numeric(15, 4))  # o que a nota/romaneio diz
    quantidade_entregue: Mapped[Decimal] = mapped_column(Numeric(15, 4))  # o que chegou (contado)
    quantidade_aceita: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    quantidade_rejeitada: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    lote: Mapped[str | None] = mapped_column(String(40))
    motivo_avaria: Mapped[str | None] = mapped_column(String(255))
    custo_unitario: Mapped[Decimal | None] = mapped_column(Numeric(15, 4))  # custo de entrada no estoque
    estoque_lancado: Mapped[bool] = mapped_column(default=False)


class NotaFornecedor(Timestamped, Base):
    """Nota do fornecedor conferida em três vias (pedido × recebimento × nota) antes de virar título."""
    __tablename__ = "cmp_notas"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    ordem_id: Mapped[int] = mapped_column(ForeignKey("ordens_compra.id"), index=True)
    fornecedor_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    numero: Mapped[int]
    serie: Mapped[str] = mapped_column(String(3), default="1")
    chave: Mapped[str | None] = mapped_column(String(44), index=True)
    emissao: Mapped[date]
    entrada_xml_id: Mapped[int | None] = mapped_column(ForeignKey("fis_entradas_xml.id"))
    condicao_pagamento_id: Mapped[int | None] = mapped_column(ForeignKey("condicoes_pagamento.id"))
    natureza_id: Mapped[int | None] = mapped_column(ForeignKey("naturezas_financeiras.id"))
    valor_produtos: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_ipi: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_icms: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_frete: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_total: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    status: Mapped[str] = mapped_column(String(14), default="EM_CONFERENCIA", index=True)
    # EM_CONFERENCIA | DIVERGENTE | CONFERIDA | LIBERADA | CANCELADA
    liberada_em: Mapped[datetime | None]
    liberada_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    motivo_cancelamento: Mapped[str | None] = mapped_column(String(255))

    itens: Mapped[list["NotaItem"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                    order_by="NotaItem.id")


class NotaItem(Base):
    __tablename__ = "cmp_nota_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    nota_id: Mapped[int] = mapped_column(ForeignKey("cmp_notas.id", ondelete="CASCADE"), index=True)
    oc_item_id: Mapped[int] = mapped_column(ForeignKey("cmp_oc_itens.id"))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    preco_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    aliquota_ipi: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)
    aliquota_icms: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)
    valor_total: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    valor_ipi: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_icms: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)


class Divergencia(Timestamped, Base):
    """Ocorrência de divergência no recebimento ou na nota, com tratamento e decisão rastreados."""
    __tablename__ = "cmp_divergencias"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    ordem_id: Mapped[int] = mapped_column(ForeignKey("ordens_compra.id"), index=True)
    recebimento_id: Mapped[int | None] = mapped_column(ForeignKey("cmp_recebimentos.id"))
    nota_id: Mapped[int | None] = mapped_column(ForeignKey("cmp_notas.id"))
    oc_item_id: Mapped[int | None] = mapped_column(ForeignKey("cmp_oc_itens.id"))
    tipo: Mapped[str] = mapped_column(String(14))  # QUANTIDADE | PRECO | TRIBUTO | AVARIA | FALTA
    campo: Mapped[str] = mapped_column(String(40))
    valor_oc: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    valor_nf: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)  # nota ou contado, conforme a origem
    diferenca: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    tratamento_proposto: Mapped[str | None] = mapped_column(String(255))
    decisao: Mapped[str] = mapped_column(String(18), default="PENDENTE")
    # PENDENTE | ACEITAR | RECUSAR | DEVOLVER | COBRAR_FORNECEDOR
    status: Mapped[str] = mapped_column(String(10), default="ABERTA", index=True)  # ABERTA | RESOLVIDA
    observacao: Mapped[str | None] = mapped_column(String(500))
    resolvida_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    resolvida_em: Mapped[datetime | None]


class Devolucao(Timestamped, Base):
    """Devolução ao fornecedor: solicitada → inspecionada → autorizada (RMA) → expedida."""
    __tablename__ = "cmp_devolucoes"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    fornecedor_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    ordem_id: Mapped[int] = mapped_column(ForeignKey("ordens_compra.id"))
    recebimento_id: Mapped[int] = mapped_column(ForeignKey("cmp_recebimentos.id"))
    local_id: Mapped[int | None] = mapped_column(ForeignKey("locais_estoque.id"))
    motivo: Mapped[str] = mapped_column(String(255))
    tratamento: Mapped[str] = mapped_column(String(10), default="CREDITO")  # CREDITO | REPOSICAO
    status: Mapped[str] = mapped_column(String(12), default="SOLICITADA", index=True)
    # SOLICITADA | INSPECIONADA | AUTORIZADA | EXPEDIDA | CANCELADA
    solicitante_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    inspecao_resultado: Mapped[str | None] = mapped_column(String(500))
    inspecionado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    inspecionado_em: Mapped[datetime | None]
    autorizacao_fornecedor: Mapped[str | None] = mapped_column(String(40))
    documento_fiscal_retorno: Mapped[str | None] = mapped_column(String(44))
    data_expedicao: Mapped[date | None]
    credito_esperado: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    motivo_cancelamento: Mapped[str | None] = mapped_column(String(255))

    itens: Mapped[list["DevolucaoItem"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                         order_by="DevolucaoItem.id")


class DevolucaoItem(Base):
    __tablename__ = "cmp_devolucao_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    devolucao_id: Mapped[int] = mapped_column(ForeignKey("cmp_devolucoes.id", ondelete="CASCADE"), index=True)
    recebimento_item_id: Mapped[int] = mapped_column(ForeignKey("cmp_recebimento_itens.id"))
    produto_id: Mapped[int | None] = mapped_column(ForeignKey("produtos.id"))
    lote: Mapped[str | None] = mapped_column(String(40))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    valor_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    motivo: Mapped[str | None] = mapped_column(String(255))


class ContratoFornecimento(Timestamped, Base):
    """Contrato de fornecimento (source-to-contract): itens com preço negociado, saldo e liberações."""
    __tablename__ = "cmp_contratos"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    fornecedor_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    categoria_id: Mapped[int | None] = mapped_column(ForeignKey("cmp_categorias.id"))
    objeto: Mapped[str] = mapped_column(String(200))
    vigencia_inicio: Mapped[date]
    vigencia_fim: Mapped[date]
    indice_reajuste: Mapped[str | None] = mapped_column(String(20))  # IPCA | IGPM | INPC | FIXO
    data_reajuste: Mapped[date | None]
    tolerancia_consumo: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)  # % acima do contratado
    condicao_pagamento_id: Mapped[int | None] = mapped_column(ForeignKey("condicoes_pagamento.id"))
    prazo_entrega_dias: Mapped[int] = mapped_column(default=0)
    rfq_id: Mapped[int | None] = mapped_column(ForeignKey("cmp_rfqs.id"))
    status: Mapped[str] = mapped_column(String(10), default="RASCUNHO", index=True)
    # RASCUNHO | VIGENTE | SUSPENSO | ENCERRADO
    ativado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    motivo: Mapped[str | None] = mapped_column(String(255))

    itens: Mapped[list["ContratoItem"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                        order_by="ContratoItem.id")


class ContratoItem(Base):
    __tablename__ = "cmp_contrato_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    contrato_id: Mapped[int] = mapped_column(ForeignKey("cmp_contratos.id", ondelete="CASCADE"), index=True)
    produto_id: Mapped[int | None] = mapped_column(ForeignKey("produtos.id"))
    descricao: Mapped[str] = mapped_column(String(200))
    unidade: Mapped[str] = mapped_column(String(6), default="UN")
    quantidade_contratada: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    preco_negociado: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    aliquota_ipi: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)
    quantidade_consumida: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)


class ContratoLiberacao(Base):
    __tablename__ = "cmp_contrato_liberacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    contrato_id: Mapped[int] = mapped_column(ForeignKey("cmp_contratos.id", ondelete="CASCADE"), index=True)
    numero: Mapped[int]
    requisicao_id: Mapped[int] = mapped_column(ForeignKey("requisicoes.id"))
    ordem_id: Mapped[int | None] = mapped_column(ForeignKey("ordens_compra.id"))
    data: Mapped[date]
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class ContratoReajuste(Base):
    __tablename__ = "cmp_contrato_reajustes"

    id: Mapped[int] = mapped_column(primary_key=True)
    contrato_id: Mapped[int] = mapped_column(ForeignKey("cmp_contratos.id", ondelete="CASCADE"), index=True)
    data: Mapped[date]
    percentual: Mapped[Decimal] = mapped_column(Numeric(7, 4))
    motivo: Mapped[str] = mapped_column(String(255))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class CompraEmergencial(Timestamped, Base):
    """Compra emergencial: justificativa, evidências e aprovação extraordinária segregada."""
    __tablename__ = "cmp_emergenciais"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    requisicao_id: Mapped[int] = mapped_column(ForeignKey("requisicoes.id"), index=True)
    justificativa: Mapped[str] = mapped_column(Text)
    urgencia_maxima: Mapped[bool] = mapped_column(default=False)
    risco_interrupcao: Mapped[str] = mapped_column(String(255))
    fornecedor_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    fornecedor_excepcional: Mapped[bool] = mapped_column(default=False)  # fora do cadastro habitual da categoria
    cotacao_dispensada: Mapped[bool] = mapped_column(default=True)
    motivo_dispensa: Mapped[str | None] = mapped_column(String(255))
    prazo_resposta_horas: Mapped[int] = mapped_column(default=4)
    condicao_pagamento_id: Mapped[int | None] = mapped_column(ForeignKey("condicoes_pagamento.id"))
    status: Mapped[str] = mapped_column(String(12), default="SOLICITADA", index=True)
    # SOLICITADA | APROVADA | REPROVADA | OC_EMITIDA
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    aprovador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_em: Mapped[datetime | None]
    parecer: Mapped[str | None] = mapped_column(String(500))

    evidencias: Mapped[list["EvidenciaEmergencial"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                                     order_by="EvidenciaEmergencial.id")


class EvidenciaEmergencial(Base):
    __tablename__ = "cmp_emergencial_evidencias"

    id: Mapped[int] = mapped_column(primary_key=True)
    emergencial_id: Mapped[int] = mapped_column(ForeignKey("cmp_emergenciais.id", ondelete="CASCADE"), index=True)
    documento: Mapped[str] = mapped_column(String(150))
    motivo: Mapped[str] = mapped_column(String(255))
    responsavel: Mapped[str] = mapped_column(String(120))


class HomologacaoCategoria(Timestamped, Base):
    """Homologação do fornecedor numa categoria de compra, com documentos de conformidade."""
    __tablename__ = "cmp_homologacoes"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    fornecedor_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    categoria_id: Mapped[int] = mapped_column(ForeignKey("cmp_categorias.id"), index=True)
    risco_compliance: Mapped[str] = mapped_column(String(6), default="MEDIO")  # BAIXO | MEDIO | ALTO
    avaliacao_qualidade: Mapped[int | None]  # 0 a 100
    dados_bancarios_confirmados: Mapped[bool] = mapped_column(default=False)
    status: Mapped[str] = mapped_column(String(12), default="EM_ANALISE", index=True)
    # EM_ANALISE | APROVADA | REPROVADA | SUSPENSA
    validade: Mapped[date | None]
    parecer: Mapped[str | None] = mapped_column(String(500))
    solicitante_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_em: Mapped[datetime | None]

    documentos: Mapped[list["HomologacaoDocumento"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                                     order_by="HomologacaoDocumento.id")


class HomologacaoDocumento(Base):
    __tablename__ = "cmp_homologacao_documentos"

    id: Mapped[int] = mapped_column(primary_key=True)
    homologacao_id: Mapped[int] = mapped_column(ForeignKey("cmp_homologacoes.id", ondelete="CASCADE"), index=True)
    tipo: Mapped[str] = mapped_column(String(40))
    validade: Mapped[date | None]
    arquivo_nome: Mapped[str | None] = mapped_column(String(150))
    status: Mapped[str] = mapped_column(String(10), default="PENDENTE")  # PENDENTE | VALIDO | VENCIDO | REJEITADO


class AvaliacaoCompras(Timestamped, Base):
    """Avaliação periódica do fornecedor com métricas apuradas das compras, recebimentos e divergências."""
    __tablename__ = "cmp_avaliacoes"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    fornecedor_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    inicio: Mapped[date]
    fim: Mapped[date]
    entrega_no_prazo: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    qualidade: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    reincidencias: Mapped[int] = mapped_column(default=0)
    preco_competitivo: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    nota_final: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    plano_de_acao: Mapped[str | None] = mapped_column(Text)
    situacao_homologacao: Mapped[str] = mapped_column(String(12), default="MANTER")  # MANTER | ACOMPANHAR | SUSPENDER
    status: Mapped[str] = mapped_column(String(10), default="RASCUNHO", index=True)  # RASCUNHO | CONCLUIDA
    avaliador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    avaliacao_cadastro_id: Mapped[int | None]  # avaliação gravada no cadastro do fornecedor (mestres)

    metricas: Mapped[list["AvaliacaoMetrica"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                              order_by="AvaliacaoMetrica.id")


class AvaliacaoMetrica(Base):
    __tablename__ = "cmp_avaliacao_metricas"

    id: Mapped[int] = mapped_column(primary_key=True)
    avaliacao_id: Mapped[int] = mapped_column(ForeignKey("cmp_avaliacoes.id", ondelete="CASCADE"), index=True)
    metrica: Mapped[str] = mapped_column(String(20))  # PRAZO | QUALIDADE | PRECO | REINCIDENCIA
    peso: Mapped[int]
    nota: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))  # 0 a 100; vazio = sem dado no período
    evidencia: Mapped[str | None] = mapped_column(String(255))


class Saving(Timestamped, Base):
    """Saving apurado por OC: negociado (referência × acordado) e realizado (referência × faturado)."""
    __tablename__ = "cmp_savings"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    ordem_id: Mapped[int] = mapped_column(ForeignKey("ordens_compra.id"), unique=True)
    rfq_id: Mapped[int | None] = mapped_column(ForeignKey("cmp_rfqs.id"))
    comprador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    valor_historico: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_referencia: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_acordado: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    saving_negociado: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    saving_realizado: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    status: Mapped[str] = mapped_column(String(10), default="APURADO", index=True)  # APURADO | VALIDADO | CONTESTADO
    validado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    validado_em: Mapped[datetime | None]
    motivo: Mapped[str | None] = mapped_column(String(255))

    itens: Mapped[list["SavingItem"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                      order_by="SavingItem.id")


class SavingItem(Base):
    __tablename__ = "cmp_saving_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    saving_id: Mapped[int] = mapped_column(ForeignKey("cmp_savings.id", ondelete="CASCADE"), index=True)
    oc_item_id: Mapped[int] = mapped_column(ForeignKey("cmp_oc_itens.id"))
    descricao: Mapped[str] = mapped_column(String(200))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    preco_historico: Mapped[Decimal | None] = mapped_column(Numeric(15, 4))
    preco_referencia: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    preco_compra: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    economia: Mapped[Decimal] = mapped_column(Numeric(15, 2))


class MetaCompras(Base):
    __tablename__ = "cmp_metas"
    __table_args__ = (UniqueConstraint("coligada_id", "indicador", "periodo", name="uq_cmp_meta"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    indicador: Mapped[str] = mapped_column(String(30))
    periodo: Mapped[str] = mapped_column(String(7))  # AAAA-MM
    meta: Mapped[Decimal] = mapped_column(Numeric(15, 2))


class EventoCompras(Base):
    """Trilha de auditoria dos documentos de compras (linha do tempo da visão P2P)."""
    __tablename__ = "cmp_eventos"

    id: Mapped[int] = mapped_column(primary_key=True)
    filial_id: Mapped[int | None] = mapped_column(ForeignKey("filiais.id"), index=True)
    documento_tipo: Mapped[str] = mapped_column(String(14), index=True)
    # REQUISICAO | RFQ | OC | RECEBIMENTO | NOTA | DEVOLUCAO | CONTRATO | EMERGENCIAL | HOMOLOGACAO | SAVING
    documento_id: Mapped[int] = mapped_column(index=True)
    requisicao_id: Mapped[int | None] = mapped_column(index=True)
    acao: Mapped[str] = mapped_column(String(40))
    descricao: Mapped[str] = mapped_column(String(500))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    data_hora: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, index=True)
