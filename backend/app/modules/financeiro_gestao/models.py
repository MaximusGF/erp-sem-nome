"""Gestão financeira complementar (Atlas ERP-0096, 0105, 0112, 0113, 0114, 0115).

Módulo próprio para não mexer nas tabelas e serviços do Financeiro já estáveis. Cada registro daqui
gera ou se liga a títulos do módulo Financeiro — quem movimenta dinheiro continua sendo o Financeiro.
"""
from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped

PROGRAMADA, PAGA, CANCELADA, SUBSTITUIDA = "PROGRAMADA", "PAGA", "CANCELADA", "SUBSTITUIDA"
ATIVO, LIQUIDADO, CANCELADO = "ATIVO", "LIQUIDADO", "CANCELADO"
ABERTA, ENVIADA, APROVADA, REPROVADA, ENCERRADA = "ABERTA", "ENVIADA", "APROVADA", "REPROVADA", "ENCERRADA"
PERIODICIDADES = {"MENSAL": 1, "BIMESTRAL": 2, "TRIMESTRAL": 3, "SEMESTRAL": 6, "ANUAL": 12}
TIPOS_OCORRENCIA = ("CONTATO", "AVISO", "NEGOCIACAO", "PROMESSA", "PROTESTO", "NEGATIVACAO", "OUTRA")


class ProgramacaoPagamento(Timestamped, Base):
    """Agendamento de pagamento de um título a pagar, executado pelo Financeiro na data programada.

    Reprogramar não sobrescreve: a programação antiga fica SUBSTITUIDA e aponta para a nova versão.
    """
    __tablename__ = "fg_programacoes"

    titulo_id: Mapped[int] = mapped_column(ForeignKey("titulos.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    conta_bancaria_id: Mapped[int] = mapped_column(ForeignKey("contas_bancarias.id"))
    data_programada: Mapped[date] = mapped_column(Date, index=True)
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    forma_pagamento: Mapped[str] = mapped_column(String(20), default="TED")
    prioridade: Mapped[int] = mapped_column(default=3)  # 1 = paga primeiro quando falta caixa
    estado: Mapped[str] = mapped_column(String(12), default=PROGRAMADA, index=True)
    versao: Mapped[int] = mapped_column(default=1)
    substituida_por_id: Mapped[int | None] = mapped_column(ForeignKey("fg_programacoes.id"))
    baixa_id: Mapped[int | None] = mapped_column(ForeignKey("baixas.id"))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    motivo: Mapped[str | None] = mapped_column(String(255))


class OcorrenciaCobranca(Timestamped, Base):
    """Registro de cobrança de um título a receber: contato, aviso, negociação, promessa, protesto."""
    __tablename__ = "fg_cobranca"

    titulo_id: Mapped[int] = mapped_column(ForeignKey("titulos.id"), index=True)
    data: Mapped[date] = mapped_column(Date)
    tipo: Mapped[str] = mapped_column(String(12))
    descricao: Mapped[str] = mapped_column(String(255))
    contato: Mapped[str | None] = mapped_column(String(120))
    valor_prometido: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    data_promessa: Mapped[date | None] = mapped_column(Date)
    proxima_acao: Mapped[date | None] = mapped_column(Date, index=True)
    acordo_id: Mapped[int | None] = mapped_column(ForeignKey("acordos.id"))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class PagamentoRecorrente(Timestamped, Base):
    """Modelo de lançamento que se repete todo mês (aluguel, contrato, mensalidade)."""
    __tablename__ = "fg_recorrentes"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(7), default="PAGAR")
    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    natureza_id: Mapped[int | None] = mapped_column(ForeignKey("naturezas_financeiras.id"))
    centro_custo_id: Mapped[int | None] = mapped_column(ForeignKey("centros_custo.id"))
    descricao: Mapped[str] = mapped_column(String(120))
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    dia_vencimento: Mapped[int]
    periodicidade: Mapped[str] = mapped_column(String(10), default="MENSAL")
    regra_feriado: Mapped[str] = mapped_column(String(10), default="POSTERGAR")  # POSTERGAR | ANTECIPAR | MANTER
    indexador: Mapped[str | None] = mapped_column(String(20))  # informativo: IPCA, IGP-M...
    inicio: Mapped[date] = mapped_column(Date)
    fim: Mapped[date | None] = mapped_column(Date)
    ativa: Mapped[bool] = mapped_column(default=True)
    ultima_competencia: Mapped[str | None] = mapped_column(String(7))  # AAAA-MM já gerada


class Emprestimo(Timestamped, Base):
    """Empréstimo ou financiamento tomado; cada parcela vira um título a pagar."""
    __tablename__ = "fg_emprestimos"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    credor_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    natureza_id: Mapped[int | None] = mapped_column(ForeignKey("naturezas_financeiras.id"))
    conta_bancaria_id: Mapped[int | None] = mapped_column(ForeignKey("contas_bancarias.id"))
    contrato: Mapped[str] = mapped_column(String(30))
    descricao: Mapped[str] = mapped_column(String(120))
    sistema: Mapped[str] = mapped_column(String(5), default="PRICE")  # PRICE | SAC
    indice_correcao: Mapped[str | None] = mapped_column(String(20))  # pré-fixado quando vazio
    garantias: Mapped[str | None] = mapped_column(String(255))
    valor_principal: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    taxa_mensal: Mapped[Decimal] = mapped_column(Numeric(9, 6))  # percentual ao mês: 1,5 = 1,5%
    parcelas: Mapped[int]
    data_contratacao: Mapped[date] = mapped_column(Date)
    primeiro_vencimento: Mapped[date] = mapped_column(Date)
    estado: Mapped[str] = mapped_column(String(10), default=ATIVO, index=True)
    movimento_entrada_id: Mapped[int | None] = mapped_column(ForeignKey("movimentos_bancarios.id"))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    motivo_cancelamento: Mapped[str | None] = mapped_column(String(255))


class PrestacaoContas(Timestamped, Base):
    """Prestação de contas de um adiantamento: despesas com comprovante, aprovação e saldo a devolver."""
    __tablename__ = "fg_prestacoes"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    adiantamento_id: Mapped[int] = mapped_column(ForeignKey("titulos.id"), index=True)
    responsavel_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    estado: Mapped[str] = mapped_column(String(10), default=ABERTA, index=True)
    valor_adiantado: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    valor_gasto: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_compensado: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    saldo_devolver: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    saldo_reembolsar: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    titulo_despesa_id: Mapped[int | None] = mapped_column(ForeignKey("titulos.id"))
    aprovador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    motivo_reprovacao: Mapped[str | None] = mapped_column(String(255))
    observacao: Mapped[str | None] = mapped_column(Text)

    itens: Mapped[list["ItemPrestacao"]] = relationship(
        cascade="all, delete-orphan", order_by="ItemPrestacao.id", lazy="selectin")


class ItemPrestacao(Base):
    __tablename__ = "fg_prestacao_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    prestacao_id: Mapped[int] = mapped_column(ForeignKey("fg_prestacoes.id", ondelete="CASCADE"), index=True)
    data: Mapped[date] = mapped_column(Date)
    descricao: Mapped[str] = mapped_column(String(200))
    categoria: Mapped[str] = mapped_column(String(30), default="OUTROS")
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    comprovante: Mapped[str] = mapped_column(String(255))


class EncontroContas(Timestamped, Base):
    """Compensação entre um título a receber e um a pagar do mesmo parceiro (ERP-0103)."""
    __tablename__ = "fg_encontros"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    receber_id: Mapped[int] = mapped_column(ForeignKey("titulos.id"))
    pagar_id: Mapped[int] = mapped_column(ForeignKey("titulos.id"))
    baixa_receber_id: Mapped[int | None] = mapped_column(ForeignKey("baixas.id"))
    baixa_pagar_id: Mapped[int | None] = mapped_column(ForeignKey("baixas.id"))
    data: Mapped[date] = mapped_column(Date)
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    estado: Mapped[str] = mapped_column(String(10), default=ATIVO)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    motivo_estorno: Mapped[str | None] = mapped_column(String(255))


class SolicitacaoAprovacao(Timestamped, Base):
    """Operação financeira sensível aguardando aprovação: estorno de baixa, acordo ou baixa em lote.

    O pedido guarda os dados da operação (`dados`, JSON). Quando aprovado — pelo workflow, se houver processo
    configurado, ou por outro usuário (segregação) — quem tem permissão executa e a operação roda exatamente
    como pedida.
    """
    __tablename__ = "fg_solicitacoes_aprovacao"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(12), index=True)  # ESTORNO | ACORDO | BAIXA_LOTE
    descricao: Mapped[str] = mapped_column(String(200))
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    dados: Mapped[str] = mapped_column(Text)
    justificativa: Mapped[str] = mapped_column(String(255))
    estado: Mapped[str] = mapped_column(String(10), default="PENDENTE", index=True)
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    decisor_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    motivo_decisao: Mapped[str | None] = mapped_column(String(255))
    resultado: Mapped[str | None] = mapped_column(String(255))
