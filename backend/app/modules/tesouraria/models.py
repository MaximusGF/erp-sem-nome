"""Tesouraria: índices econômicos, aplicações financeiras, câmbio e variação cambial, pagamentos entre coligadas,
cash pooling, cessão e antecipação de recebíveis, garantias, fechamento financeiro (diário e do período) e régua de
cobrança. Usa o Financeiro (títulos, baixas, movimentos) e a Contabilidade (`contabil.service.lancar`).
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, Timestamped


# ---- índices econômicos --------------------------------------------------------------------------

class IndiceEconomico(Base):
    """Variação mensal de um índice (CDI, SELIC, IPCA, IGP-M, INPC, TR ou um índice próprio), em % no mês."""
    __tablename__ = "tes_indices"
    __table_args__ = (UniqueConstraint("codigo", "competencia", name="uq_indice_competencia"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str] = mapped_column(String(10), index=True)
    competencia: Mapped[str] = mapped_column(String(7))  # AAAA-MM
    percentual: Mapped[Decimal] = mapped_column(Numeric(10, 6))  # 0,85 = 0,85% no mês
    fonte: Mapped[str] = mapped_column(String(20), default="MANUAL")


class CorrecaoEmprestimo(Base):
    """Correção mensal do empréstimo pós-fixado: saldo corrigido e parcelas futuras recalculadas."""
    __tablename__ = "tes_correcoes_emprestimo"
    __table_args__ = (UniqueConstraint("emprestimo_id", "competencia", name="uq_correcao_emprestimo"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    emprestimo_id: Mapped[int] = mapped_column(ForeignKey("fg_emprestimos.id"), index=True)
    competencia: Mapped[str] = mapped_column(String(7))
    indice: Mapped[str] = mapped_column(String(10))
    percentual_aplicado: Mapped[Decimal] = mapped_column(Numeric(10, 6))
    saldo_antes: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    saldo_depois: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    parcelas_recalculadas: Mapped[int]
    criada_em: Mapped[datetime] = mapped_column(DateTime)


class ReajusteRecorrente(Base):
    __tablename__ = "tes_reajustes_recorrente"
    __table_args__ = (UniqueConstraint("recorrente_id", "competencia", name="uq_reajuste_recorrente"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    recorrente_id: Mapped[int] = mapped_column(ForeignKey("fg_recorrentes.id"), index=True)
    competencia: Mapped[str] = mapped_column(String(7))
    indice: Mapped[str] = mapped_column(String(10))
    percentual_acumulado: Mapped[Decimal] = mapped_column(Numeric(10, 6))
    valor_antes: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    valor_depois: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    criada_em: Mapped[datetime] = mapped_column(DateTime)


class ConfigReajuste(Base):
    """Data-base e índice de reajuste de um pagamento recorrente (o modelo do Financeiro não muda)."""
    __tablename__ = "tes_config_reajuste"

    id: Mapped[int] = mapped_column(primary_key=True)
    recorrente_id: Mapped[int] = mapped_column(ForeignKey("fg_recorrentes.id"), unique=True)
    indice: Mapped[str] = mapped_column(String(10))
    mes_reajuste: Mapped[int]  # mês do aniversário do contrato
    percentual_adicional: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)  # spread sobre o índice
    piso_zero: Mapped[bool] = mapped_column(default=True)  # índice negativo não reduz o valor


class ConfigPosFixado(Base):
    __tablename__ = "tes_config_pos_fixado"

    id: Mapped[int] = mapped_column(primary_key=True)
    emprestimo_id: Mapped[int] = mapped_column(ForeignKey("fg_emprestimos.id"), unique=True)
    indice: Mapped[str] = mapped_column(String(10))
    percentual_indice: Mapped[Decimal] = mapped_column(Numeric(7, 3), default=100)  # 120 = 120% do CDI


# ---- aplicações financeiras -------------------------------------------------------------------------

class Aplicacao(Timestamped, Base):
    __tablename__ = "tes_aplicacoes"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    conta_origem_id: Mapped[int] = mapped_column(ForeignKey("contas_bancarias.id"))  # conta corrente
    conta_aplicacao_id: Mapped[int] = mapped_column(ForeignKey("contas_bancarias.id"))  # conta do tipo APLICACAO
    instituicao_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    produto: Mapped[str] = mapped_column(String(12))  # CDB | LCI | LCA | FUNDO | TESOURO | POUPANCA | COMPROMISSADA
    descricao: Mapped[str] = mapped_column(String(120))
    indexador: Mapped[str] = mapped_column(String(10), default="CDI")  # CDI | SELIC | IPCA | PRE
    percentual_indexador: Mapped[Decimal] = mapped_column(Numeric(7, 3), default=100)
    taxa_pre_anual: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)  # pré ou spread do IPCA (% a.a.)
    isento_ir: Mapped[bool] = mapped_column(default=False)
    data_aplicacao: Mapped[date] = mapped_column(Date)
    vencimento: Mapped[date | None] = mapped_column(Date)
    liquidez_diaria: Mapped[bool] = mapped_column(default=True)
    valor_aplicado: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    saldo_bruto: Mapped[Decimal] = mapped_column(Numeric(15, 2))  # principal remanescente + rendimento apropriado
    principal_remanescente: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    estado: Mapped[str] = mapped_column(String(10), default="ATIVA")  # ATIVA | RESGATADA


class MovimentoAplicacao(Base):
    __tablename__ = "tes_aplicacao_movimentos"

    id: Mapped[int] = mapped_column(primary_key=True)
    aplicacao_id: Mapped[int] = mapped_column(ForeignKey("tes_aplicacoes.id", ondelete="CASCADE"), index=True)
    tipo: Mapped[str] = mapped_column(String(12))  # APLICACAO | RENDIMENTO | RESGATE | IR | IOF
    data: Mapped[date] = mapped_column(Date)
    competencia: Mapped[str | None] = mapped_column(String(7))
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    movimento_bancario_id: Mapped[int | None] = mapped_column(ForeignKey("movimentos_bancarios.id"))
    detalhe: Mapped[str | None] = mapped_column(String(200))


# ---- câmbio -------------------------------------------------------------------------------------------

class ContratoCambio(Timestamped, Base):
    __tablename__ = "tes_contratos_cambio"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    numero: Mapped[str] = mapped_column(String(30))
    tipo: Mapped[str] = mapped_column(String(12))  # IMPORTACAO | EXPORTACAO | FINANCEIRO
    banco_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    titulo_id: Mapped[int | None] = mapped_column(ForeignKey("titulos.id"), index=True)
    conta_bancaria_id: Mapped[int] = mapped_column(ForeignKey("contas_bancarias.id"))
    moeda: Mapped[str] = mapped_column(String(3))
    valor_moeda: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    taxa: Mapped[Decimal] = mapped_column(Numeric(18, 8))
    data_contratacao: Mapped[date] = mapped_column(Date)
    data_liquidacao_prevista: Mapped[date] = mapped_column(Date)
    iof: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    tarifa: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    estado: Mapped[str] = mapped_column(String(10), default="ABERTO")  # ABERTO | LIQUIDADO | CANCELADO
    data_liquidacao: Mapped[date | None] = mapped_column(Date)
    baixa_id: Mapped[int | None] = mapped_column(ForeignKey("baixas.id"))


class TituloMoeda(Base):
    """Título em moeda estrangeira: valor na moeda e taxa de emissão; o valor do título fica em reais."""
    __tablename__ = "tes_titulos_moeda"

    id: Mapped[int] = mapped_column(primary_key=True)
    titulo_id: Mapped[int] = mapped_column(ForeignKey("titulos.id", ondelete="CASCADE"), unique=True)
    moeda: Mapped[str] = mapped_column(String(3))
    valor_moeda: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    taxa_emissao: Mapped[Decimal] = mapped_column(Numeric(18, 8))
    taxa_atual: Mapped[Decimal] = mapped_column(Numeric(18, 8))


class AjusteCambial(Base):
    __tablename__ = "tes_ajustes_cambiais"

    id: Mapped[int] = mapped_column(primary_key=True)
    titulo_id: Mapped[int] = mapped_column(ForeignKey("titulos.id"), index=True)
    data: Mapped[date] = mapped_column(Date)
    motivo: Mapped[str] = mapped_column(String(14))  # FECHAMENTO_MES | LIQUIDACAO
    taxa_anterior: Mapped[Decimal] = mapped_column(Numeric(18, 8))
    taxa_nova: Mapped[Decimal] = mapped_column(Numeric(18, 8))
    saldo_moeda: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    variacao: Mapped[Decimal] = mapped_column(Numeric(15, 2))  # + aumenta o saldo em reais
    lancamento_id: Mapped[int | None] = mapped_column(ForeignKey("lancamentos_contabeis.id"))


# ---- intercompany e cash pooling -------------------------------------------------------------------

class PagamentoIntercompany(Timestamped, Base):
    """Uma coligada paga a conta de outra: a dívida com o fornecedor vira dívida com a coligada pagadora."""
    __tablename__ = "tes_intercompany"

    coligada_pagadora_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    conta_bancaria_id: Mapped[int] = mapped_column(ForeignKey("contas_bancarias.id"))
    titulo_id: Mapped[int] = mapped_column(ForeignKey("titulos.id"), index=True)  # título a pagar da devedora
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    data: Mapped[date] = mapped_column(Date)
    titulo_receber_id: Mapped[int | None] = mapped_column(ForeignKey("titulos.id"))  # na pagadora
    titulo_pagar_id: Mapped[int | None] = mapped_column(ForeignKey("titulos.id"))  # na devedora
    movimento_id: Mapped[int | None] = mapped_column(ForeignKey("movimentos_bancarios.id"))
    estado: Mapped[str] = mapped_column(String(10), default="ATIVO")  # ATIVO | ESTORNADO


class RegraPooling(Timestamped, Base):
    __tablename__ = "tes_pooling"

    descricao: Mapped[str] = mapped_column(String(120))
    conta_master_id: Mapped[int] = mapped_column(ForeignKey("contas_bancarias.id"))
    participantes: Mapped[str] = mapped_column(Text)  # JSON: [{"conta_id": n, "saldo_alvo": x}]
    ativa: Mapped[bool] = mapped_column(default=True)


class ExecucaoPooling(Base):
    __tablename__ = "tes_pooling_execucoes"
    __table_args__ = (UniqueConstraint("regra_id", "data", name="uq_pooling_data"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    regra_id: Mapped[int] = mapped_column(ForeignKey("tes_pooling.id"), index=True)
    data: Mapped[date] = mapped_column(Date)
    transferencias: Mapped[str] = mapped_column(Text)  # JSON
    total_concentrado: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    total_coberto: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    executada_em: Mapped[datetime] = mapped_column(DateTime)


# ---- cessão e antecipação de recebíveis ---------------------------------------------------------

class OperacaoRecebiveis(Timestamped, Base):
    __tablename__ = "tes_operacoes_recebiveis"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"))
    tipo: Mapped[str] = mapped_column(String(12))  # CESSAO | ANTECIPACAO
    contraparte_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))  # banco, FIDC, factoring
    conta_bancaria_id: Mapped[int] = mapped_column(ForeignKey("contas_bancarias.id"))
    data: Mapped[date] = mapped_column(Date)
    taxa_mensal: Mapped[Decimal] = mapped_column(Numeric(9, 6))
    valor_face: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    desagio: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    tarifas: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_liquido: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    coobrigacao: Mapped[bool] = mapped_column(default=False)
    estado: Mapped[str] = mapped_column(String(10), default="ATIVA")  # ATIVA | LIQUIDADA | ESTORNADA
    titulo_passivo_id: Mapped[int | None] = mapped_column(ForeignKey("titulos.id"))  # antecipação: dívida com o banco
    movimento_id: Mapped[int | None] = mapped_column(ForeignKey("movimentos_bancarios.id"))
    lancamento_id: Mapped[int | None] = mapped_column(ForeignKey("lancamentos_contabeis.id"))


class ItemOperacaoRecebiveis(Base):
    __tablename__ = "tes_operacao_titulos"

    id: Mapped[int] = mapped_column(primary_key=True)
    operacao_id: Mapped[int] = mapped_column(ForeignKey("tes_operacoes_recebiveis.id", ondelete="CASCADE"), index=True)
    titulo_id: Mapped[int] = mapped_column(ForeignKey("titulos.id"), index=True)
    valor_face: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    desagio: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    dias: Mapped[int]
    estado: Mapped[str] = mapped_column(String(10), default="CEDIDO")  # CEDIDO | LIQUIDADO | RECOMPRADO


# ---- garantias ---------------------------------------------------------------------------------------

class Garantia(Timestamped, Base):
    __tablename__ = "tes_garantias"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    sentido: Mapped[str] = mapped_column(String(9), default="PRESTADA")  # PRESTADA (damos) | RECEBIDA
    tipo: Mapped[str] = mapped_column(String(16))
    # FIANCA | AVAL | ALIENACAO | HIPOTECA | CAUCAO | SEGURO_GARANTIA | CDB_VINCULADO | CARTA_FIANCA | PENHOR
    descricao: Mapped[str] = mapped_column(String(200))
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    parceiro_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))  # beneficiário ou garantidor
    emprestimo_id: Mapped[int | None] = mapped_column(ForeignKey("fg_emprestimos.id"))
    aplicacao_id: Mapped[int | None] = mapped_column(ForeignKey("tes_aplicacoes.id"))
    contrato: Mapped[str | None] = mapped_column(String(60))
    inicio: Mapped[date] = mapped_column(Date)
    vencimento: Mapped[date | None] = mapped_column(Date)
    custo_anual: Mapped[Decimal | None] = mapped_column(Numeric(7, 4))  # comissão de fiança/seguro
    estado: Mapped[str] = mapped_column(String(10), default="ATIVA")  # ATIVA | LIBERADA | EXECUTADA
    observacao: Mapped[str | None] = mapped_column(Text)


# ---- fechamentos -------------------------------------------------------------------------------------

class FechamentoFinanceiro(Base):
    """Período financeiro fechado: nada de baixa, movimento ou título com data até `data_ate`."""
    __tablename__ = "tes_fechamentos"

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    data_ate: Mapped[date] = mapped_column(Date)
    estado: Mapped[str] = mapped_column(String(10), default="FECHADO")  # FECHADO | REABERTO
    pendencias: Mapped[str] = mapped_column(Text)  # JSON do checklist no fechamento
    justificativa: Mapped[str | None] = mapped_column(String(500))
    usuario_id: Mapped[int | None]
    fechado_em: Mapped[datetime] = mapped_column(DateTime)
    reaberto_por: Mapped[int | None]
    reaberto_em: Mapped[datetime | None] = mapped_column(DateTime)
    motivo_reabertura: Mapped[str | None] = mapped_column(String(500))


class FechamentoDiario(Base):
    __tablename__ = "tes_fechamentos_diarios"
    __table_args__ = (UniqueConstraint("conta_bancaria_id", "data", name="uq_fechamento_diario"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    conta_bancaria_id: Mapped[int] = mapped_column(ForeignKey("contas_bancarias.id"), index=True)
    data: Mapped[date] = mapped_column(Date)
    saldo_sistema: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    saldo_informado: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))  # contagem do caixa ou extrato
    diferenca: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    pendencias: Mapped[str] = mapped_column(Text)
    justificativa: Mapped[str | None] = mapped_column(String(500))
    usuario_id: Mapped[int | None]
    fechado_em: Mapped[datetime] = mapped_column(DateTime)


# ---- régua de cobrança ----------------------------------------------------------------------------

class ReguaCobranca(Timestamped, Base):
    __tablename__ = "tes_reguas"

    descricao: Mapped[str] = mapped_column(String(120))
    ativa: Mapped[bool] = mapped_column(default=True)
    valor_minimo: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    grupo_parceiro_id: Mapped[int | None] = mapped_column(ForeignKey("grupos_parceiro.id"))  # vazio = todos


class EtapaRegua(Base):
    __tablename__ = "tes_regua_etapas"

    id: Mapped[int] = mapped_column(primary_key=True)
    regua_id: Mapped[int] = mapped_column(ForeignKey("tes_reguas.id", ondelete="CASCADE"), index=True)
    dias: Mapped[int]  # relativo ao vencimento: -3 = três dias antes; 5 = cinco dias depois
    acao: Mapped[str] = mapped_column(String(16))
    # LEMBRETE | EMAIL | SMS | WHATSAPP | LIGACAO | CARTA | BLOQUEIO_CREDITO | NEGATIVACAO | PROTESTO
    mensagem: Mapped[str] = mapped_column(Text)  # {cliente} {documento} {valor} {vencimento} {dias}


class ExecucaoRegua(Base):
    __tablename__ = "tes_regua_execucoes"
    __table_args__ = (UniqueConstraint("etapa_id", "titulo_id", name="uq_regua_etapa_titulo"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    etapa_id: Mapped[int] = mapped_column(ForeignKey("tes_regua_etapas.id", ondelete="CASCADE"), index=True)
    titulo_id: Mapped[int] = mapped_column(ForeignKey("titulos.id"), index=True)
    data: Mapped[date] = mapped_column(Date)
    resultado: Mapped[str] = mapped_column(String(200))
    ocorrencia_id: Mapped[int | None]


class CronogramaEmprestimo(Base):
    """Cronograma vivo do empréstimo pós-fixado: amortização e juros de cada parcela após as correções."""
    __tablename__ = "tes_cronograma_emprestimo"
    __table_args__ = (UniqueConstraint("emprestimo_id", "parcela", name="uq_cronograma_parcela"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    emprestimo_id: Mapped[int] = mapped_column(ForeignKey("fg_emprestimos.id"), index=True)
    parcela: Mapped[int]
    vencimento: Mapped[date] = mapped_column(Date)
    amortizacao: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    juros: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    titulo_id: Mapped[int | None] = mapped_column(ForeignKey("titulos.id"))


# claude-2 — V10 pacote E2 (AUT-048): a ação manual da régua vira tarefa com responsável e prazo
class AtribuicaoCobranca(Base):
    __tablename__ = "tes_regua_atribuicoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    execucao_id: Mapped[int] = mapped_column(ForeignKey("tes_regua_execucoes.id", ondelete="CASCADE"), unique=True)
    responsavel_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    prazo: Mapped[date] = mapped_column(Date)
    atribuida_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    concluida_em: Mapped[date | None] = mapped_column(Date)
    resultado: Mapped[str | None] = mapped_column(String(120))
