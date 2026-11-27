"""Tabelas de Produção e MRP (Atlas ERP-0244 a ERP-0257).

Engenharia (centros de trabalho, ficha técnica multinível com versões e roteiro) → planejamento (parâmetros por
produto, plano mestre MPS e execução do MRP com recomendações) → execução (ordem de produção com componentes e
operações, requisição de materiais, apontamentos, paradas, inspeção em processo, entrada do produto acabado) →
custo (custo padrão por roll-up, custeio real da OP, custos adicionais rateados, retrabalho) → encerramento com
variação contabilizada.

Saldo, reserva, lote e custo médio ficam no estoque (`estoque.service`); aqui só se guardam as referências.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, JSON, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped

# Situações da ordem de produção
OP_PLANEJADA, OP_FIRME, OP_LIBERADA, OP_EM_PROCESSO, OP_CONCLUIDA, OP_ENCERRADA, OP_CANCELADA = (
    "PLANEJADA", "FIRME", "LIBERADA", "EM_PROCESSO", "CONCLUIDA", "ENCERRADA", "CANCELADA")
OP_ABERTAS = (OP_PLANEJADA, OP_FIRME, OP_LIBERADA, OP_EM_PROCESSO)
OP_EXECUCAO = (OP_LIBERADA, OP_EM_PROCESSO)


class ParametroProducao(Timestamped, Base):
    """Contas da contabilização da produção e tolerâncias, por coligada (sem conta, não contabiliza)."""
    __tablename__ = "prd_parametros"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), unique=True)
    conta_materiais_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))  # estoque de insumos
    conta_processo_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))  # produção em elaboração
    conta_acabados_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))  # estoque de acabados
    conta_mao_obra_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))  # MO aplicada (crédito)
    conta_indiretos_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))  # CIF aplicado (crédito)
    conta_variacao_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))  # variação de produção
    tolerancia_consumo: Mapped[Decimal] = mapped_column(Numeric(7, 2), default=10)  # % acima do previsto
    tolerancia_producao: Mapped[Decimal] = mapped_column(Numeric(7, 2), default=10)  # % acima da quantidade da OP


class CentroTrabalho(Timestamped, Base):
    """Posto/centro de trabalho com capacidade: horas/dia × recursos × eficiência, nos dias da semana."""
    __tablename__ = "prd_centros_trabalho"
    __table_args__ = (UniqueConstraint("filial_id", "codigo", name="uq_prd_centro"),)

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    descricao: Mapped[str] = mapped_column(String(80))
    planta: Mapped[str | None] = mapped_column(String(40))
    horas_dia: Mapped[Decimal] = mapped_column(Numeric(7, 2), default=8)
    recursos: Mapped[int] = mapped_column(default=1)  # máquinas/postos em paralelo
    eficiencia: Mapped[Decimal] = mapped_column(Numeric(7, 2), default=100)  # %
    dias_semana: Mapped[str] = mapped_column(String(7), default="12345")  # 1=segunda ... 7=domingo
    custo_hora: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)  # mão de obra
    custo_indireto_hora: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)  # CIF por hora
    centro_custo_id: Mapped[int | None] = mapped_column(ForeignKey("centros_custo.id"))
    ativo: Mapped[bool] = mapped_column(default=True)


class FichaTecnica(Timestamped, Base):
    """Ficha técnica (BOM) por produto e versão, com vigência, quantidade base e rendimento."""
    __tablename__ = "prd_fichas"
    __table_args__ = (UniqueConstraint("coligada_id", "produto_id", "versao", name="uq_prd_ficha_versao"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), index=True)
    versao: Mapped[int] = mapped_column(default=1)
    validade_inicio: Mapped[date]
    validade_fim: Mapped[date | None]
    quantidade_base: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=1)
    unidade: Mapped[str] = mapped_column(String(6), default="UN")
    rendimento_esperado: Mapped[Decimal] = mapped_column(Numeric(7, 2), default=100)  # %
    metodo_producao: Mapped[str] = mapped_column(String(10), default="DISCRETA")  # DISCRETA | LOTE | CONTINUA
    planta: Mapped[str | None] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(10), default="RASCUNHO", index=True)  # RASCUNHO | ATIVA | OBSOLETA
    observacao: Mapped[str | None] = mapped_column(Text)

    itens: Mapped[list["FichaItem"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                    order_by="FichaItem.sequencia")


class FichaItem(Base):
    __tablename__ = "prd_ficha_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    ficha_id: Mapped[int] = mapped_column(ForeignKey("prd_fichas.id", ondelete="CASCADE"), index=True)
    sequencia: Mapped[int]
    componente_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 6))  # por quantidade base do pai (coeficiente)
    unidade: Mapped[str] = mapped_column(String(6), default="UN")
    perda_percentual: Mapped[Decimal] = mapped_column(Numeric(7, 2), default=0)  # sucata/perda esperada
    substituto_id: Mapped[int | None] = mapped_column(ForeignKey("produtos.id"))


class Roteiro(Timestamped, Base):
    """Roteiro de fabricação por produto e versão: operações em sequência por centro de trabalho."""
    __tablename__ = "prd_roteiros"
    __table_args__ = (UniqueConstraint("coligada_id", "produto_id", "versao", name="uq_prd_roteiro_versao"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), index=True)
    versao: Mapped[int] = mapped_column(default=1)
    quantidade_referencia: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=1)
    validade_inicio: Mapped[date]
    status: Mapped[str] = mapped_column(String(10), default="RASCUNHO", index=True)  # RASCUNHO | ATIVO | OBSOLETO
    observacao: Mapped[str | None] = mapped_column(Text)

    operacoes: Mapped[list["RoteiroOperacao"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                              order_by="RoteiroOperacao.sequencia")


class RoteiroOperacao(Base):
    __tablename__ = "prd_roteiro_operacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    roteiro_id: Mapped[int] = mapped_column(ForeignKey("prd_roteiros.id", ondelete="CASCADE"), index=True)
    sequencia: Mapped[int]
    descricao: Mapped[str] = mapped_column(String(80))
    centro_trabalho_id: Mapped[int] = mapped_column(ForeignKey("prd_centros_trabalho.id"))
    tempo_setup: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)  # horas por lote
    tempo_ciclo: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)  # horas por quantidade de referência
    inspecao: Mapped[bool] = mapped_column(default=False)  # ponto de controle: exige inspeção aprovada


class ParametroPlanejamento(Timestamped, Base):
    """Política de planejamento do produto no MRP: origem, lote econômico, prazo e estoque de segurança."""
    __tablename__ = "prd_param_planejamento"
    __table_args__ = (UniqueConstraint("coligada_id", "produto_id", name="uq_prd_param_plan"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    origem: Mapped[str] = mapped_column(String(8), default="AUTO")  # AUTO | FABRICAR | COMPRAR
    politica_lote: Mapped[str] = mapped_column(String(6), default="L4L")  # L4L | FIXO | MINIMO
    lote: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)  # lote fixo ou mínimo
    lote_multiplo: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    lead_time_dias: Mapped[int] = mapped_column(default=0)  # prazo de fabricação ou do fornecedor
    estoque_seguranca: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    familia: Mapped[str | None] = mapped_column(String(40))


class PlanoMestre(Timestamped, Base):
    """Plano mestre de produção (MPS) semanal por produto acabado."""
    __tablename__ = "prd_mps"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    local_id: Mapped[int] = mapped_column(ForeignKey("locais_estoque.id"))  # estoque do acabado
    familia: Mapped[str | None] = mapped_column(String(40))
    planta: Mapped[str | None] = mapped_column(String(40))
    estoque_inicial: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    status: Mapped[str] = mapped_column(String(10), default="RASCUNHO", index=True)
    # RASCUNHO | FIRME | ENCERRADO | CANCELADO
    centro_gargalo_id: Mapped[int | None] = mapped_column(ForeignKey("prd_centros_trabalho.id"))
    observacao: Mapped[str | None] = mapped_column(Text)

    semanas: Mapped[list["PlanoMestreSemana"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                              order_by="PlanoMestreSemana.semana")


class PlanoMestreSemana(Base):
    __tablename__ = "prd_mps_semanas"

    id: Mapped[int] = mapped_column(primary_key=True)
    mps_id: Mapped[int] = mapped_column(ForeignKey("prd_mps.id", ondelete="CASCADE"), index=True)
    semana: Mapped[date]  # segunda-feira
    demanda_prevista: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    demanda_confirmada: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)  # pedidos de venda abertos
    quantidade_fabricar: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    estoque_projetado: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    carga_horas: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    capacidade_disponivel: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)


class ExecucaoMrp(Timestamped, Base):
    """Uma rodada do MRP: explosão bruta → líquida com lotes e lead time."""
    __tablename__ = "prd_mrp"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    local_id: Mapped[int] = mapped_column(ForeignKey("locais_estoque.id"))  # estoque considerado
    data_base: Mapped[date]
    horizonte_dias: Mapped[int] = mapped_column(default=30)
    considerar_pedidos: Mapped[bool] = mapped_column(default=True)
    considerar_mps: Mapped[bool] = mapped_column(default=True)
    considerar_ordens: Mapped[bool] = mapped_column(default=True)
    considerar_compras: Mapped[bool] = mapped_column(default=True)
    status: Mapped[str] = mapped_column(String(10), default="CALCULADO", index=True)
    # CALCULADO | CONVERTIDO | CANCELADO
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    requisicao_id: Mapped[int | None] = mapped_column(ForeignKey("requisicoes.id"))
    observacao: Mapped[str | None] = mapped_column(Text)

    demandas: Mapped[list["MrpDemanda"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                        order_by="MrpDemanda.id")
    recomendacoes: Mapped[list["MrpRecomendacao"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="(MrpRecomendacao.nivel, MrpRecomendacao.id)")


class MrpDemanda(Base):
    """Demanda independente da rodada: pedidos de venda abertos e previsão informada."""
    __tablename__ = "prd_mrp_demandas"

    id: Mapped[int] = mapped_column(primary_key=True)
    mrp_id: Mapped[int] = mapped_column(ForeignKey("prd_mrp.id", ondelete="CASCADE"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    origem: Mapped[str] = mapped_column(String(10))  # PEDIDO | PREVISAO
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    data: Mapped[date]
    referencia: Mapped[str | None] = mapped_column(String(60))


class MrpRecomendacao(Base):
    __tablename__ = "prd_mrp_recomendacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    mrp_id: Mapped[int] = mapped_column(ForeignKey("prd_mrp.id", ondelete="CASCADE"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    nivel: Mapped[int] = mapped_column(default=0)  # código de nível mais baixo
    origem: Mapped[str] = mapped_column(String(8))  # FABRICAR | COMPRAR
    fonte: Mapped[str] = mapped_column(String(10), default="MRP")  # MRP | MPS
    politica_lote: Mapped[str] = mapped_column(String(6), default="L4L")
    necessidade_bruta: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    estoque_disponivel: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    recebimento_planejado: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    estoque_seguranca: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    necessidade_liquida: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    quantidade_sugerida: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    data_necessaria: Mapped[date]
    data_liberacao: Mapped[date]
    lead_time_dias: Mapped[int] = mapped_column(default=0)
    atrasada: Mapped[bool] = mapped_column(default=False)  # liberação antes da data base
    # claude-2 — V10 pacote B (AUT-026): versão da ficha usada e aviso de sobrecarga do centro de trabalho
    ficha_id: Mapped[int | None] = mapped_column(ForeignKey("prd_fichas.id"))
    ficha_versao: Mapped[int | None]
    aviso_capacidade: Mapped[str | None] = mapped_column(String(250))
    status: Mapped[str] = mapped_column(String(10), default="SUGERIDA")
    # SUGERIDA | SEM_ACAO | CONVERTIDA | DESCARTADA
    ordem_id: Mapped[int | None] = mapped_column(ForeignKey("prd_ordens.id"))
    requisicao_id: Mapped[int | None] = mapped_column(ForeignKey("requisicoes.id"))


class OrdemProducao(Timestamped, Base):
    __tablename__ = "prd_ordens"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), index=True)
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    unidade: Mapped[str] = mapped_column(String(6), default="UN")
    ficha_id: Mapped[int | None] = mapped_column(ForeignKey("prd_fichas.id"))
    roteiro_id: Mapped[int | None] = mapped_column(ForeignKey("prd_roteiros.id"))
    planta: Mapped[str | None] = mapped_column(String(40))
    data_inicio_prevista: Mapped[date]
    data_fim_prevista: Mapped[date]
    local_origem_id: Mapped[int] = mapped_column(ForeignKey("locais_estoque.id"))  # almoxarifado de insumos
    local_destino_id: Mapped[int] = mapped_column(ForeignKey("locais_estoque.id"))  # depósito do acabado
    centro_custo_id: Mapped[int | None] = mapped_column(ForeignKey("centros_custo.id"))
    prioridade: Mapped[str] = mapped_column(String(8), default="NORMAL")  # BAIXA | NORMAL | ALTA | URGENTE
    tipo: Mapped[str] = mapped_column(String(10), default="NORMAL")  # NORMAL | RETRABALHO
    origem: Mapped[str] = mapped_column(String(10), default="MANUAL")  # MANUAL | MRP
    mrp_id: Mapped[int | None] = mapped_column(ForeignKey("prd_mrp.id"))
    reserva_id: Mapped[int | None] = mapped_column(ForeignKey("est_reservas.id"))  # reserva dos componentes
    status: Mapped[str] = mapped_column(String(12), default=OP_PLANEJADA, index=True)
    # claude-2 — V10 pacote B: suspensão por inspeção reprovada (AUT-029) e vínculo opcional com projeto (F22)
    status_antes_suspensao: Mapped[str | None] = mapped_column(String(12))
    projeto_id: Mapped[int | None] = mapped_column(ForeignKey("prj_projetos.id"), index=True)
    quantidade_apontada: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)  # boa na última operação
    quantidade_produzida: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)  # entrada no estoque
    quantidade_refugo: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    # custo padrão (roll-up na firmação)
    custo_padrao_material: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    custo_padrao_mao_obra: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    custo_padrao_indireto: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    custo_padrao_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    liberada_em: Mapped[datetime | None]
    iniciada_em: Mapped[datetime | None]
    concluida_em: Mapped[datetime | None]
    motivo_cancelamento: Mapped[str | None] = mapped_column(String(255))
    observacao: Mapped[str | None] = mapped_column(Text)

    componentes: Mapped[list["OrdemComponente"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                                order_by="OrdemComponente.id")
    operacoes: Mapped[list["OrdemOperacao"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                            order_by="OrdemOperacao.sequencia")


class OrdemComponente(Base):
    """Componente previsto da OP: reservado no estoque na liberação e consumido por requisição/apontamento."""
    __tablename__ = "prd_ordem_componentes"

    id: Mapped[int] = mapped_column(primary_key=True)
    ordem_id: Mapped[int] = mapped_column(ForeignKey("prd_ordens.id", ondelete="CASCADE"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), index=True)
    quantidade_prevista: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    quantidade_reservada: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    quantidade_consumida: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    custo_padrao_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    custo_real: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)  # valor baixado do estoque (líquido)
    perda_percentual: Mapped[Decimal] = mapped_column(Numeric(7, 2), default=0)
    lote_id: Mapped[int | None] = mapped_column(ForeignKey("est_lotes.id"))  # lote preferido na reserva


class OrdemOperacao(Base):
    __tablename__ = "prd_ordem_operacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    ordem_id: Mapped[int] = mapped_column(ForeignKey("prd_ordens.id", ondelete="CASCADE"), index=True)
    sequencia: Mapped[int]
    descricao: Mapped[str] = mapped_column(String(80))
    centro_trabalho_id: Mapped[int] = mapped_column(ForeignKey("prd_centros_trabalho.id"))
    horas_previstas: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    horas_realizadas: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    quantidade_boa: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    quantidade_refugo: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    inspecao: Mapped[bool] = mapped_column(default=False)
    status: Mapped[str] = mapped_column(String(12), default="PENDENTE")  # PENDENTE | EM_ANDAMENTO | CONCLUIDA


class RequisicaoMaterial(Timestamped, Base):
    """Requisição (ou devolução) de materiais ao almoxarifado para uma OP."""
    __tablename__ = "prd_requisicoes"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    ordem_id: Mapped[int] = mapped_column(ForeignKey("prd_ordens.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(10), default="REQUISICAO")  # REQUISICAO | DEVOLUCAO
    local_id: Mapped[int] = mapped_column(ForeignKey("locais_estoque.id"))  # almoxarifado
    local_aplicacao: Mapped[str | None] = mapped_column(String(80))  # posto/linha onde o material é aplicado
    data_retirada: Mapped[date]
    operador: Mapped[str | None] = mapped_column(String(80))
    justificativa_excesso: Mapped[str | None] = mapped_column(String(255))
    valor_total: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    status: Mapped[str] = mapped_column(String(10), default="ABERTA", index=True)
    # ABERTA | ATENDIDA | ESTORNADA | CANCELADA
    atendida_em: Mapped[datetime | None]
    atendida_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    motivo: Mapped[str | None] = mapped_column(String(255))

    itens: Mapped[list["RequisicaoMaterialItem"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                                 order_by="RequisicaoMaterialItem.id")


class RequisicaoMaterialItem(Base):
    __tablename__ = "prd_requisicao_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    requisicao_id: Mapped[int] = mapped_column(ForeignKey("prd_requisicoes.id", ondelete="CASCADE"), index=True)
    componente_id: Mapped[int] = mapped_column(ForeignKey("prd_ordem_componentes.id"))
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    quantidade_requerida: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    quantidade_liberada: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    lote_id: Mapped[int | None] = mapped_column(ForeignKey("est_lotes.id"))
    custo_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)


class Apontamento(Timestamped, Base):
    """Apontamento de produção: tempo, quantidade boa, refugo, horas máquina e consumo real."""
    __tablename__ = "prd_apontamentos"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    ordem_id: Mapped[int] = mapped_column(ForeignKey("prd_ordens.id"), index=True)
    operacao_id: Mapped[int | None] = mapped_column(ForeignKey("prd_ordem_operacoes.id"))
    centro_trabalho_id: Mapped[int] = mapped_column(ForeignKey("prd_centros_trabalho.id"), index=True)
    operador: Mapped[str] = mapped_column(String(80))
    funcionario_id: Mapped[int | None] = mapped_column(ForeignKey("funcionarios.id"))  # V10 D2
    data_inicio: Mapped[datetime] = mapped_column(DateTime)
    data_fim: Mapped[datetime] = mapped_column(DateTime)
    horas: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)  # duração líquida (mão de obra)
    horas_maquina: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    quantidade_boa: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    quantidade_refugo: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    parada_minutos: Mapped[int] = mapped_column(default=0)
    justificativa_perda: Mapped[str | None] = mapped_column(String(255))
    custo_mao_obra: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    custo_indireto: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    finaliza_operacao: Mapped[bool] = mapped_column(default=False)
    status: Mapped[str] = mapped_column(String(10), default="ATIVO", index=True)  # ATIVO | ESTORNADO
    motivo_estorno: Mapped[str | None] = mapped_column(String(255))
    observacao: Mapped[str | None] = mapped_column(String(500))
    # claude-2 — V10 pacote B (V10-PROD-03): série da unidade apontada; única por produto entre apontamentos ativos
    numero_serie: Mapped[str | None] = mapped_column(String(60), index=True)

    consumos: Mapped[list["ApontamentoConsumo"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                                order_by="ApontamentoConsumo.id")


class ApontamentoConsumo(Base):
    __tablename__ = "prd_apontamento_consumos"

    id: Mapped[int] = mapped_column(primary_key=True)
    apontamento_id: Mapped[int] = mapped_column(ForeignKey("prd_apontamentos.id", ondelete="CASCADE"), index=True)
    componente_id: Mapped[int] = mapped_column(ForeignKey("prd_ordem_componentes.id"))
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    lote_id: Mapped[int | None] = mapped_column(ForeignKey("est_lotes.id"))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    custo_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)


class Parada(Timestamped, Base):
    """Parada de centro de trabalho (perda de disponibilidade) com motivo, custo e tratativa."""
    __tablename__ = "prd_paradas"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    centro_trabalho_id: Mapped[int] = mapped_column(ForeignKey("prd_centros_trabalho.id"), index=True)
    ordem_id: Mapped[int | None] = mapped_column(ForeignKey("prd_ordens.id"))
    equipamento: Mapped[str | None] = mapped_column(String(80))
    # claude-2 — V10 pacote B (V10-PROD-05): equipamento cadastrado na Manutenção e a solicitação aberta por falha
    equipamento_id: Mapped[int | None] = mapped_column(ForeignKey("man_equipamentos.id"), index=True)
    solicitacao_manutencao_id: Mapped[int | None] = mapped_column(index=True)
    inicio: Mapped[datetime] = mapped_column(DateTime)
    fim: Mapped[datetime | None] = mapped_column(DateTime)
    duracao_minutos: Mapped[int] = mapped_column(default=0)
    planejada: Mapped[bool] = mapped_column(default=False)  # setup programado / manutenção preventiva
    categoria_perda: Mapped[str] = mapped_column(String(15), default="DISPONIBILIDADE")
    # DISPONIBILIDADE | PERFORMANCE | QUALIDADE
    motivo_parada: Mapped[str] = mapped_column(String(20))
    responsavel_tratamento: Mapped[str | None] = mapped_column(String(80))
    tratativa: Mapped[str | None] = mapped_column(Text)
    custo: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    status: Mapped[str] = mapped_column(String(10), default="ABERTA", index=True)
    # ABERTA | ENCERRADA | TRATADA | CANCELADA
    motivo_cancelamento: Mapped[str | None] = mapped_column(String(255))

    ocorrencias: Mapped[list["ParadaOcorrencia"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                                 order_by="ParadaOcorrencia.id")


class ParadaOcorrencia(Base):
    __tablename__ = "prd_parada_ocorrencias"

    id: Mapped[int] = mapped_column(primary_key=True)
    parada_id: Mapped[int] = mapped_column(ForeignKey("prd_paradas.id", ondelete="CASCADE"), index=True)
    motivo: Mapped[str] = mapped_column(String(120))
    duracao_minutos: Mapped[int] = mapped_column(default=0)
    custo: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)


class InspecaoProcesso(Timestamped, Base):
    """Inspeção em processo num ponto de controle da OP; operação com inspeção só conclui com resultado aprovado."""
    __tablename__ = "prd_inspecoes"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    ordem_id: Mapped[int] = mapped_column(ForeignKey("prd_ordens.id"), index=True)
    operacao_id: Mapped[int] = mapped_column(ForeignKey("prd_ordem_operacoes.id"))
    ponto_controle: Mapped[str] = mapped_column(String(80))
    amostra: Mapped[int] = mapped_column(default=1)
    parametro_medido: Mapped[str | None] = mapped_column(String(80))
    limite_especificacao: Mapped[str | None] = mapped_column(String(80))
    inspetor: Mapped[str | None] = mapped_column(String(80))
    evidencia: Mapped[str | None] = mapped_column(String(255))
    resultado: Mapped[str] = mapped_column(String(12), default="PENDENTE", index=True)
    # PENDENTE | APROVADO | REPROVADO | CANCELADO
    registrada_em: Mapped[datetime | None]
    registrada_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    observacao: Mapped[str | None] = mapped_column(String(500))

    medicoes: Mapped[list["InspecaoMedicao"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                             order_by="InspecaoMedicao.id")


class InspecaoMedicao(Base):
    __tablename__ = "prd_inspecao_medicoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    inspecao_id: Mapped[int] = mapped_column(ForeignKey("prd_inspecoes.id", ondelete="CASCADE"), index=True)
    caracteristica: Mapped[str] = mapped_column(String(80))
    valor: Mapped[Decimal | None] = mapped_column(Numeric(15, 6))
    limite_inferior: Mapped[Decimal | None] = mapped_column(Numeric(15, 6))
    limite_superior: Mapped[Decimal | None] = mapped_column(Numeric(15, 6))
    conforme: Mapped[bool | None]


class EntradaProducao(Timestamped, Base):
    """Entrada do produto acabado no estoque pelo custo padrão da OP."""
    __tablename__ = "prd_entradas"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    ordem_id: Mapped[int] = mapped_column(ForeignKey("prd_ordens.id"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    lote: Mapped[str | None] = mapped_column(String(40))
    lote_id: Mapped[int | None] = mapped_column(ForeignKey("est_lotes.id"))  # lote criado no estoque
    data_producao: Mapped[date]
    data_validade: Mapped[date | None]
    local_id: Mapped[int] = mapped_column(ForeignKey("locais_estoque.id"))
    custo_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    status: Mapped[str] = mapped_column(String(10), default="ATIVA", index=True)  # ATIVA | ESTORNADA
    motivo_estorno: Mapped[str | None] = mapped_column(String(255))
    observacao: Mapped[str | None] = mapped_column(String(500))


class CustoPadrao(Timestamped, Base):
    """Custo padrão por roll-up multinível: materiais + mão de obra + indiretos (CIF por hora)."""
    __tablename__ = "prd_custos_padrao"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), index=True)
    ficha_id: Mapped[int | None] = mapped_column(ForeignKey("prd_fichas.id"))
    roteiro_id: Mapped[int | None] = mapped_column(ForeignKey("prd_roteiros.id"))
    data_calculo: Mapped[date]
    custo_material: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)  # por unidade
    custo_mao_obra: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    custo_indireto: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    custo_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    horas_unitarias: Mapped[Decimal] = mapped_column(Numeric(15, 6), default=0)
    detalhes: Mapped[str | None] = mapped_column(Text)  # JSON com a composição
    status: Mapped[str] = mapped_column(String(12), default="RASCUNHO", index=True)
    # RASCUNHO | VIGENTE | SUBSTITUIDO
    aprovado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    observacao: Mapped[str | None] = mapped_column(String(500))


class CustoAdicional(Timestamped, Base):
    """Custo apropriado à OP fora do consumo e do apontamento (energia, terceiros...), direto ou por rateio."""
    __tablename__ = "prd_custos_adicionais"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    ordem_id: Mapped[int] = mapped_column(ForeignKey("prd_ordens.id"), index=True)
    natureza: Mapped[str] = mapped_column(String(20))  # ENERGIA | TERCEIROS | DEPRECIACAO | MANUTENCAO | OUTROS
    base_rateio: Mapped[str] = mapped_column(String(10), default="DIRETO")  # DIRETO | HORAS | QUANTIDADE
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    data: Mapped[date]
    conta_credito_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))
    historico: Mapped[str | None] = mapped_column(String(255))
    lote_rateio: Mapped[str | None] = mapped_column(String(20))  # identifica as linhas de um mesmo rateio
    status: Mapped[str] = mapped_column(String(10), default="ATIVO", index=True)  # ATIVO | ESTORNADO
    motivo_estorno: Mapped[str | None] = mapped_column(String(255))


class Retrabalho(Timestamped, Base):
    """Reprocessamento/retrabalho de lote com aprovação segregada, etapas e inspeção final."""
    __tablename__ = "prd_retrabalhos"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    ordem_origem_id: Mapped[int] = mapped_column(ForeignKey("prd_ordens.id"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    local_id: Mapped[int] = mapped_column(ForeignKey("locais_estoque.id"))  # onde está o lote afetado
    lote_afetado: Mapped[str | None] = mapped_column(String(40))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    motivo_retrabalho: Mapped[str] = mapped_column(String(255))
    plano_correcao: Mapped[str] = mapped_column(Text)
    custo_extra_estimado: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    custo_real: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    exige_inspecao_final: Mapped[bool] = mapped_column(default=True)
    resultado_inspecao: Mapped[str | None] = mapped_column(String(10))  # APROVADO | REPROVADO
    quantidade_recuperada: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    quantidade_sucata: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    valor_sucata: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    solicitante_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovador_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_em: Mapped[datetime | None]
    status: Mapped[str] = mapped_column(String(12), default="SOLICITADO", index=True)
    # SOLICITADO | APROVADO | EM_EXECUCAO | CONCLUIDO | REPROVADO | CANCELADO
    motivo_decisao: Mapped[str | None] = mapped_column(String(255))

    etapas: Mapped[list["RetrabalhoEtapa"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                           order_by="RetrabalhoEtapa.sequencia")


class RetrabalhoEtapa(Base):
    __tablename__ = "prd_retrabalho_etapas"

    id: Mapped[int] = mapped_column(primary_key=True)
    retrabalho_id: Mapped[int] = mapped_column(ForeignKey("prd_retrabalhos.id", ondelete="CASCADE"), index=True)
    sequencia: Mapped[int]
    etapa: Mapped[str] = mapped_column(String(80))
    data_prevista: Mapped[date | None]
    equipe: Mapped[str] = mapped_column(String(80))
    centro_trabalho_id: Mapped[int | None] = mapped_column(ForeignKey("prd_centros_trabalho.id"))
    horas_previstas: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    horas_realizadas: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    resultado: Mapped[str | None] = mapped_column(String(120))


class EncerramentoOrdem(Timestamped, Base):
    """Fechamento da OP: quantidades, custo real × padrão absorvido e o lançamento da variação."""
    __tablename__ = "prd_encerramentos"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    ordem_id: Mapped[int] = mapped_column(ForeignKey("prd_ordens.id"), index=True)
    data_fechamento: Mapped[date]
    aprovacao_producao: Mapped[str] = mapped_column(String(80))  # responsável da produção que aprova o fechamento
    quantidade_planejada: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    quantidade_produzida: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    quantidade_refugo: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    saldo_aberto: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    diferencas: Mapped[str | None] = mapped_column(String(255))
    lotes_gerados: Mapped[str | None] = mapped_column(String(255))
    custo_material: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    custo_mao_obra: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    custo_indireto: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    custo_final: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)  # real
    custo_padrao_absorvido: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)  # entrada no estoque
    variacao: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)  # real − padrão (+ desfavorável)
    lancamento_id: Mapped[int | None] = mapped_column(ForeignKey("lancamentos_contabeis.id"))
    aprovado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    status: Mapped[str] = mapped_column(String(10), default="ENCERRADO", index=True)  # ENCERRADO | ESTORNADO
    observacao: Mapped[str | None] = mapped_column(String(500))
    motivo_reabertura: Mapped[str | None] = mapped_column(String(255))

    pendencias: Mapped[list["EncerramentoPendencia"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="EncerramentoPendencia.id")


class EncerramentoPendencia(Base):
    """Pendência registrada no fechamento (as automáticas bloqueantes impedem o encerramento)."""
    __tablename__ = "prd_encerramento_pendencias"

    id: Mapped[int] = mapped_column(primary_key=True)
    encerramento_id: Mapped[int] = mapped_column(ForeignKey("prd_encerramentos.id", ondelete="CASCADE"), index=True)
    tipo: Mapped[str] = mapped_column(String(20))  # SALDO_ABERTO | RESERVA | APONTADO_SEM_ENTRADA | DOCUMENTO | OUTRA
    descricao: Mapped[str] = mapped_column(String(500))
    responsavel: Mapped[str] = mapped_column(String(80))
    automatica: Mapped[bool] = mapped_column(default=False)


class EventoProducao(Base):
    """Trilha dos documentos da produção (linha do tempo)."""
    __tablename__ = "prd_eventos"

    id: Mapped[int] = mapped_column(primary_key=True)
    filial_id: Mapped[int | None] = mapped_column(ForeignKey("filiais.id"), index=True)
    documento_tipo: Mapped[str] = mapped_column(String(20), index=True)
    documento_id: Mapped[int] = mapped_column(index=True)
    acao: Mapped[str] = mapped_column(String(40))
    descricao: Mapped[str] = mapped_column(String(500))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    data_hora: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, index=True)


# claude-2 — V10 pacote B (AUT-028 / V10-PROD-02): terminal do posto — iniciar/pausar/concluir com hora do servidor
class SessaoPosto(Timestamped, Base):
    __tablename__ = "prd_posto_sessoes"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    ordem_id: Mapped[int] = mapped_column(ForeignKey("prd_ordens.id"), index=True)
    operacao_id: Mapped[int] = mapped_column(ForeignKey("prd_ordem_operacoes.id"), index=True)
    centro_trabalho_id: Mapped[int] = mapped_column(ForeignKey("prd_centros_trabalho.id"), index=True)
    operador: Mapped[str] = mapped_column(String(80))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    inicio: Mapped[datetime] = mapped_column(DateTime)  # carimbo do servidor
    fim: Mapped[datetime | None] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(12), default="EM_ANDAMENTO", index=True)
    # EM_ANDAMENTO | PAUSADA | CONCLUIDA | CANCELADA
    parada_id: Mapped[int | None] = mapped_column(ForeignKey("prd_paradas.id"))  # pausa em curso
    minutos_pausa: Mapped[int] = mapped_column(default=0)
    apontamento_id: Mapped[int | None] = mapped_column(ForeignKey("prd_apontamentos.id"))
    chave_conclusao: Mapped[str | None] = mapped_column(String(60), unique=True)  # idempotência do duplo clique


# claude-2 — V10 pacote B (AUT-027): impedimento registrado pelo operador na operação
class ImpedimentoOperacao(Timestamped, Base):
    __tablename__ = "prd_impedimentos"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    operacao_id: Mapped[int] = mapped_column(ForeignKey("prd_ordem_operacoes.id"), index=True)
    ordem_id: Mapped[int] = mapped_column(ForeignKey("prd_ordens.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(16))  # MATERIAL | FERRAMENTA | PROJETO | EQUIPAMENTO | OUTRO
    descricao: Mapped[str] = mapped_column(String(255))
    aberto_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    resolvido_em: Mapped[datetime | None] = mapped_column(DateTime)
    resolvido_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


# claude-2 — V10 pacote B (AUT-027): sequência de produção aceita pelo planejador para um centro
class SequenciaCentro(Timestamped, Base):
    __tablename__ = "prd_sequencias"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    centro_trabalho_id: Mapped[int] = mapped_column(ForeignKey("prd_centros_trabalho.id"), index=True)
    status: Mapped[str] = mapped_column(String(10), default="ACEITA", index=True)  # ACEITA | SUBSTITUIDA
    itens: Mapped[list] = mapped_column(JSON, default=list)  # [{ordem, operacao, posicao, inicio, fim, motivo}]
    aceita_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


# claude-2 — V10 pacote B (AUT-029): plano de amostragem da inspeção em processo por produto e criticidade
class PlanoAmostragem(Timestamped, Base):
    __tablename__ = "prd_planos_amostragem"
    __table_args__ = (UniqueConstraint("coligada_id", "produto_id", name="uq_prd_plano_amostragem"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), index=True)
    criticidade: Mapped[str] = mapped_column(String(8), default="MEDIA")  # BAIXA | MEDIA | ALTA | CRITICA
    percentual: Mapped[Decimal] = mapped_column(Numeric(7, 2), default=10)  # % da quantidade da OP a inspecionar
    minimo_amostra: Mapped[int] = mapped_column(default=1)
    ativo: Mapped[bool] = mapped_column(default=True)
