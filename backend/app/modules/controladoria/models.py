"""Controladoria: orçamento empresarial, propostas, remanejamento, forecast, CAPEX, rateios e metas
(Atlas ERP-0170 a ERP-0179).

O orçamento é gerencial: natureza financeira × centro de custo × mês. O realizado vem dos títulos do Financeiro
(competência pela emissão) e o comprometido, dos títulos ainda em aberto. O rateio de custos lança na
contabilidade, entre centros de custo, pelo serviço contábil.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped


class VersaoOrcamento(Timestamped, Base):
    """Uma versão do orçamento do ano (original, revisão) ou um forecast com cenário."""
    __tablename__ = "ctl_versoes"
    __table_args__ = (UniqueConstraint("coligada_id", "ano", "codigo", name="uq_versao_orcamento"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    ano: Mapped[int]
    codigo: Mapped[str] = mapped_column(String(20))
    descricao: Mapped[str] = mapped_column(String(120))
    tipo: Mapped[str] = mapped_column(String(10), default="ORCAMENTO")  # ORCAMENTO | FORECAST
    cenario: Mapped[str] = mapped_column(String(10), default="BASE")  # BASE | OTIMISTA | PESSIMISTA
    estado: Mapped[str] = mapped_column(String(12), default="RASCUNHO", index=True)  # RASCUNHO | APROVADO | ENCERRADO
    premissas: Mapped[str | None] = mapped_column(Text)
    data_revisao: Mapped[date | None]
    base_versao_id: Mapped[int | None] = mapped_column(ForeignKey("ctl_versoes.id"))
    aprovado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_em: Mapped[datetime | None] = mapped_column(DateTime)


class LinhaOrcamento(Base):
    __tablename__ = "ctl_linhas"
    __table_args__ = (UniqueConstraint("versao_id", "natureza_id", "centro_custo_id", "mes", name="uq_linha_orcamento"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    versao_id: Mapped[int] = mapped_column(ForeignKey("ctl_versoes.id", ondelete="CASCADE"), index=True)
    natureza_id: Mapped[int] = mapped_column(ForeignKey("naturezas_financeiras.id"), index=True)
    centro_custo_id: Mapped[int | None] = mapped_column(ForeignKey("centros_custo.id"), index=True)
    mes: Mapped[int]
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    tipo: Mapped[str] = mapped_column(String(12), default="DESPESA")  # RECEITA | DESPESA | INVESTIMENTO


class PropostaOrcamentaria(Timestamped, Base):
    """Pedido de verba de um centro de custo para a versão em elaboração; aprovada, vira linha do orçamento."""
    __tablename__ = "ctl_propostas"

    versao_id: Mapped[int] = mapped_column(ForeignKey("ctl_versoes.id"), index=True)
    centro_custo_id: Mapped[int] = mapped_column(ForeignKey("centros_custo.id"), index=True)
    titulo: Mapped[str] = mapped_column(String(120))
    justificativa: Mapped[str] = mapped_column(Text)
    prioridade: Mapped[str] = mapped_column(String(10), default="MEDIA")  # ALTA | MEDIA | BAIXA
    estado: Mapped[str] = mapped_column(String(10), default="RASCUNHO", index=True)  # RASCUNHO|ENVIADA|APROVADA|REPROVADA
    valor_pleiteado: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_aprovado: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    solicitante_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    decisor_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    parecer: Mapped[str | None] = mapped_column(String(500))

    itens: Mapped[list["ItemProposta"]] = relationship(cascade="all, delete-orphan", order_by="ItemProposta.id",
                                                       lazy="selectin")


class ItemProposta(Base):
    __tablename__ = "ctl_proposta_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    proposta_id: Mapped[int] = mapped_column(ForeignKey("ctl_propostas.id", ondelete="CASCADE"), index=True)
    natureza_id: Mapped[int] = mapped_column(ForeignKey("naturezas_financeiras.id"))
    mes: Mapped[int]
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=1)
    valor_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    tipo: Mapped[str] = mapped_column(String(12), default="DESPESA")
    descricao: Mapped[str | None] = mapped_column(String(200))


class Remanejamento(Timestamped, Base):
    """Transferência de verba entre linhas do orçamento aprovado, limitada ao saldo disponível da origem."""
    __tablename__ = "ctl_remanejamentos"

    versao_id: Mapped[int] = mapped_column(ForeignKey("ctl_versoes.id"), index=True)
    natureza_origem_id: Mapped[int] = mapped_column(ForeignKey("naturezas_financeiras.id"))
    centro_origem_id: Mapped[int | None] = mapped_column(ForeignKey("centros_custo.id"))
    mes_origem: Mapped[int]
    natureza_destino_id: Mapped[int] = mapped_column(ForeignKey("naturezas_financeiras.id"))
    centro_destino_id: Mapped[int | None] = mapped_column(ForeignKey("centros_custo.id"))
    mes_destino: Mapped[int]
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    motivo: Mapped[str] = mapped_column(String(500))
    estado: Mapped[str] = mapped_column(String(10), default="PENDENTE")  # PENDENTE | APLICADO | REPROVADO
    solicitante_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    decisor_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class ProjetoCapex(Timestamped, Base):
    """Investimento planejado: desembolsos e retornos por período, com VPL e TIR calculados."""
    __tablename__ = "ctl_capex"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    nome: Mapped[str] = mapped_column(String(120))
    descricao: Mapped[str | None] = mapped_column(Text)
    centro_custo_id: Mapped[int | None] = mapped_column(ForeignKey("centros_custo.id"))
    natureza_id: Mapped[int | None] = mapped_column(ForeignKey("naturezas_financeiras.id"))
    taxa_desconto_anual: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=12)
    fase: Mapped[str] = mapped_column(String(12), default="ESTUDO")  # ESTUDO|APROVADO|EM_EXECUCAO|CONCLUIDO|CANCELADO
    responsavel: Mapped[str | None] = mapped_column(String(120))
    aprovador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_em: Mapped[datetime | None] = mapped_column(DateTime)
    fluxos: Mapped[str] = mapped_column(Text, default="[]")  # JSON: [{"periodo": "AAAA-MM", "desembolso": x, "retorno": y}]


class RegraRateio(Timestamped, Base):
    """Distribui o custo de um centro (serviço compartilhado) para os centros que usam, por percentual."""
    __tablename__ = "ctl_regras_rateio"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    descricao: Mapped[str] = mapped_column(String(120))
    centro_origem_id: Mapped[int] = mapped_column(ForeignKey("centros_custo.id"))
    criterio: Mapped[str] = mapped_column(String(60))  # texto do critério (área, headcount, horas)
    destinos: Mapped[str] = mapped_column(Text)  # JSON: [{"centro_custo_id": n, "percentual": p}]
    ativo: Mapped[bool] = mapped_column(default=True)


class ExecucaoRateio(Base):
    __tablename__ = "ctl_execucoes_rateio"
    __table_args__ = (UniqueConstraint("regra_id", "competencia", name="uq_execucao_rateio"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    regra_id: Mapped[int] = mapped_column(ForeignKey("ctl_regras_rateio.id", ondelete="CASCADE"), index=True)
    competencia: Mapped[str] = mapped_column(String(7))
    valor_rateado: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    lancamento_id: Mapped[int | None] = mapped_column(ForeignKey("lancamentos_contabeis.id"))
    executado_em: Mapped[datetime] = mapped_column(DateTime)


class Indicador(Timestamped, Base):
    """Indicador de desempenho com meta mensal, tolerância e cálculo automático ou valor informado."""
    __tablename__ = "ctl_indicadores"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    nome: Mapped[str] = mapped_column(String(120))
    fonte: Mapped[str] = mapped_column(String(20))  # RECEITA | DESPESA | RESULTADO | MARGEM | INADIMPLENCIA | MANUAL
    sentido: Mapped[str] = mapped_column(String(6), default="MAIOR")  # MAIOR é melhor | MENOR é melhor
    tolerancia_percentual: Mapped[Decimal] = mapped_column(Numeric(7, 2), default=5)
    responsavel: Mapped[str | None] = mapped_column(String(120))
    centro_custo_id: Mapped[int | None] = mapped_column(ForeignKey("centros_custo.id"))
    ativo: Mapped[bool] = mapped_column(default=True)


class MetaIndicador(Base):
    __tablename__ = "ctl_metas"
    __table_args__ = (UniqueConstraint("indicador_id", "competencia", name="uq_meta_indicador"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    indicador_id: Mapped[int] = mapped_column(ForeignKey("ctl_indicadores.id", ondelete="CASCADE"), index=True)
    competencia: Mapped[str] = mapped_column(String(7))
    meta: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    realizado_informado: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    justificativa: Mapped[str | None] = mapped_column(String(500))
