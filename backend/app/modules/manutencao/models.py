"""Manutenção e facilities (Atlas ERP-0269 a ERP-0278): equipamento (ligado ao bem patrimonial), plano preventivo com
calendário, solicitação, ordem de manutenção, execução com consumo de peças, paradas, peças e ferramentas, contratos
de manutenção, inspeção de facilities e indicadores.

Tabelas com prefixo `man_`. Estoque, compras, financeiro, contábil e patrimônio são sempre chamados pelo serviço de
cada módulo; aqui só se guarda a referência (id) do documento gerado lá.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped


class ParametroManutencao(Base):
    """Parâmetros por coligada: custo da hora técnica, contas da apropriação e natureza dos títulos."""
    __tablename__ = "man_parametros"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), primary_key=True)
    custo_hora_padrao: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    conta_despesa_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))  # despesa de manutenção
    conta_estoque_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))  # sem ela, a do estoque
    natureza_pagar_id: Mapped[int | None] = mapped_column(ForeignKey("naturezas_financeiras.id"))
    dias_antecedencia_preventiva: Mapped[int] = mapped_column(default=7)
    dias_alerta_garantia: Mapped[int] = mapped_column(default=30)


class EventoManutencao(Base):
    """Trilha dos documentos da manutenção (linha do tempo)."""
    __tablename__ = "man_eventos"

    id: Mapped[int] = mapped_column(primary_key=True)
    filial_id: Mapped[int | None] = mapped_column(ForeignKey("filiais.id"), index=True)
    documento_tipo: Mapped[str] = mapped_column(String(20), index=True)
    documento_id: Mapped[int] = mapped_column(index=True)
    acao: Mapped[str] = mapped_column(String(40))
    descricao: Mapped[str] = mapped_column(String(500), default="")
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    data_hora: Mapped[datetime] = mapped_column(index=True)


# ---- ERP-0269 equipamento --------------------------------------------------------------------------------------

class Equipamento(Timestamped, Base):
    __tablename__ = "man_equipamentos"
    __table_args__ = (UniqueConstraint("filial_id", "codigo", name="uq_man_equipamento_codigo"),)

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    descricao: Mapped[str] = mapped_column(String(200))
    tipo: Mapped[str] = mapped_column(String(12), default="EQUIPAMENTO")  # EQUIPAMENTO | INSTALACAO
    bem_id: Mapped[int | None] = mapped_column(ForeignKey("bens.id"), unique=True)  # bem patrimonial
    unidade_fisica: Mapped[str | None] = mapped_column(String(80))
    localizacao: Mapped[str] = mapped_column(String(80))
    fabricante: Mapped[str | None] = mapped_column(String(80))
    modelo: Mapped[str | None] = mapped_column(String(80))
    numero_serie: Mapped[str | None] = mapped_column(String(60))
    garantia_fim: Mapped[date | None]
    manual_tecnico: Mapped[str | None] = mapped_column(String(255))
    criticidade: Mapped[str] = mapped_column(String(1), default="B")  # A (crítico) | B | C
    centro_custo_id: Mapped[int | None] = mapped_column(ForeignKey("centros_custo.id"))
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    status: Mapped[str] = mapped_column(String(14), default="ATIVO", index=True)
    # ATIVO | EM_MANUTENCAO | PARADO | INATIVO
    motivo_inativacao: Mapped[str | None] = mapped_column(String(255))

    pecas: Mapped[list["PecaCompativel"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                         order_by="PecaCompativel.id")


class PecaCompativel(Base):
    __tablename__ = "man_equipamento_pecas"

    id: Mapped[int] = mapped_column(primary_key=True)
    equipamento_id: Mapped[int] = mapped_column(ForeignKey("man_equipamentos.id", ondelete="CASCADE"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    quantidade_ideal: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    lead_time_dias: Mapped[int | None]


# ---- ERP-0270 plano preventivo ---------------------------------------------------------------------------------

class PlanoPreventivo(Timestamped, Base):
    __tablename__ = "man_planos"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    equipamento_id: Mapped[int] = mapped_column(ForeignKey("man_equipamentos.id"), index=True)
    descricao: Mapped[str] = mapped_column(String(120))
    periodicidade: Mapped[str] = mapped_column(String(12))
    proxima_execucao: Mapped[date]
    ultima_execucao: Mapped[date | None]
    tempo_padrao_horas: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    tecnico_equipe: Mapped[str] = mapped_column(String(80))
    prioridade: Mapped[str] = mapped_column(String(10), default="MEDIA")
    checklist: Mapped[str] = mapped_column(Text)
    materiais_estimados: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10), default="RASCUNHO", index=True)
    # RASCUNHO | ATIVO | SUSPENSO | ENCERRADO
    motivo: Mapped[str | None] = mapped_column(String(255))
    criado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    # claude-2 — V10 pacote B (AUT-030 / V10-SUP-01): gatilho por uso (horímetro, ciclos, km) além do calendário
    gatilho_uso_intervalo: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    gatilho_uso_unidade: Mapped[str | None] = mapped_column(String(12))
    leitura_ultima_os: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))  # contador quando a última OS por uso nasceu

    tarefas: Mapped[list["TarefaPlano"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                        order_by="TarefaPlano.etapa")


class TarefaPlano(Base):
    __tablename__ = "man_plano_tarefas"

    id: Mapped[int] = mapped_column(primary_key=True)
    plano_id: Mapped[int] = mapped_column(ForeignKey("man_planos.id", ondelete="CASCADE"), index=True)
    etapa: Mapped[int]
    descricao: Mapped[str] = mapped_column(String(200))
    tempo_horas: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    criterio_aceite: Mapped[str] = mapped_column(String(200))


# ---- ERP-0271 solicitação ---------------------------------------------------------------------------------------

class SolicitacaoManutencao(Timestamped, Base):
    __tablename__ = "man_solicitacoes"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    solicitante: Mapped[str] = mapped_column(String(80))
    solicitante_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    local: Mapped[str] = mapped_column(String(80))
    equipamento_id: Mapped[int] = mapped_column(ForeignKey("man_equipamentos.id"), index=True)
    descricao_defeito: Mapped[str] = mapped_column(Text)
    impacto_operacao: Mapped[str] = mapped_column(String(12))  # SEM_IMPACTO | PARCIAL | PARADO
    prioridade: Mapped[str] = mapped_column(String(10))  # BAIXA | MEDIA | ALTA | EMERGENCIA
    prazo_desejado: Mapped[date]
    data_abertura: Mapped[datetime]
    status: Mapped[str] = mapped_column(String(10), default="ABERTA", index=True)
    # ABERTA | APROVADA | REJEITADA | ATENDIDA | CANCELADA
    motivo: Mapped[str | None] = mapped_column(String(255))
    triado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    ordem_id: Mapped[int | None] = mapped_column(index=True)
    parada_id: Mapped[int | None]
    inspecao_id: Mapped[int | None]

    evidencias: Mapped[list["EvidenciaSolicitacao"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                                    order_by="EvidenciaSolicitacao.id")


class EvidenciaSolicitacao(Base):
    __tablename__ = "man_solicitacao_evidencias"

    id: Mapped[int] = mapped_column(primary_key=True)
    solicitacao_id: Mapped[int] = mapped_column(ForeignKey("man_solicitacoes.id", ondelete="CASCADE"), index=True)
    arquivo: Mapped[str] = mapped_column(String(255))
    categoria: Mapped[str] = mapped_column(String(10))  # FOTO | VIDEO | DOCUMENTO
    data: Mapped[date]


# ---- ERP-0272 ordem de manutenção ----------------------------------------------------------------------------

class OrdemManutencao(Timestamped, Base):
    __tablename__ = "man_ordens"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    tipo: Mapped[str] = mapped_column(String(10))  # PREVENTIVA | CORRETIVA | PREDITIVA
    origem: Mapped[str] = mapped_column(String(11), default="AVULSA")  # AVULSA | SOLICITACAO | PLANO
    solicitacao_id: Mapped[int | None] = mapped_column(ForeignKey("man_solicitacoes.id"))
    plano_id: Mapped[int | None] = mapped_column(ForeignKey("man_planos.id"), index=True)
    equipamento_id: Mapped[int] = mapped_column(ForeignKey("man_equipamentos.id"), index=True)
    descricao_servico: Mapped[str] = mapped_column(Text)
    equipe_designada: Mapped[str] = mapped_column(String(80))
    prioridade: Mapped[str] = mapped_column(String(10), default="MEDIA")
    inicio_previsto: Mapped[datetime]
    fim_previsto: Mapped[datetime]
    custo_estimado: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    contrato_id: Mapped[int | None] = mapped_column(ForeignKey("man_contratos.id"))
    fornecedor_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))  # serviço de terceiro avulso
    status: Mapped[str] = mapped_column(String(12), default="ABERTA", index=True)
    # ABERTA | PLANEJADA | EM_EXECUCAO | CONCLUIDA | CANCELADA
    situacao_anterior: Mapped[str | None] = mapped_column(String(14))  # do equipamento, devolvida na conclusão
    situacao_bem_anterior: Mapped[str | None] = mapped_column(String(14))
    iniciada_em: Mapped[datetime | None]
    concluida_em: Mapped[datetime | None]
    resultado: Mapped[str | None] = mapped_column(Text)
    valor_terceiros: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    vencimento_terceiros: Mapped[date | None]
    documento_terceiros: Mapped[str | None] = mapped_column(String(40))
    custo_pecas: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    custo_mao_obra: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    custo_total: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    titulo_id: Mapped[int | None]
    motivo: Mapped[str | None] = mapped_column(String(255))
    criado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))

    operacoes: Mapped[list["OperacaoOrdem"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                            order_by="OperacaoOrdem.id")
    pecas: Mapped[list["PecaOrdem"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                    order_by="PecaOrdem.id")


class OperacaoOrdem(Base):
    __tablename__ = "man_ordem_operacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    ordem_id: Mapped[int] = mapped_column(ForeignKey("man_ordens.id", ondelete="CASCADE"), index=True)
    atividade: Mapped[str] = mapped_column(String(200))
    tecnico: Mapped[str] = mapped_column(String(80))
    horas: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    status: Mapped[str] = mapped_column(String(10), default="PENDENTE")  # PENDENTE | CONCLUIDA | CANCELADA
    observacao: Mapped[str | None] = mapped_column(String(255))


class PecaOrdem(Base):
    """Peça prevista na OS: reservada no estoque na liberação (pelo serviço do estoque)."""
    __tablename__ = "man_ordem_pecas"

    id: Mapped[int] = mapped_column(primary_key=True)
    ordem_id: Mapped[int] = mapped_column(ForeignKey("man_ordens.id", ondelete="CASCADE"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    local_id: Mapped[int] = mapped_column(ForeignKey("locais_estoque.id"))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    reserva_id: Mapped[int | None]  # est_reservas (do estoque)


# ---- ERP-0273 execução da OS ----------------------------------------------------------------------------------

class ApontamentoOrdem(Base):
    __tablename__ = "man_apontamentos"

    id: Mapped[int] = mapped_column(primary_key=True)
    ordem_id: Mapped[int] = mapped_column(ForeignKey("man_ordens.id"), index=True)
    tecnico: Mapped[str] = mapped_column(String(80))
    check_in: Mapped[datetime]
    check_out: Mapped[datetime]
    horas_trabalhadas: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    diagnostico: Mapped[str] = mapped_column(Text)
    servico_executado: Mapped[str] = mapped_column(String(255))
    pecas_utilizadas: Mapped[str | None] = mapped_column(String(500))
    evidencia_foto: Mapped[str | None] = mapped_column(String(255))
    valor_pecas: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    contabilizado: Mapped[bool] = mapped_column(default=False)
    status: Mapped[str] = mapped_column(String(10), default="REGISTRADO")  # REGISTRADO | ESTORNADO
    motivo: Mapped[str | None] = mapped_column(String(255))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    registrado_em: Mapped[datetime]

    consumos: Mapped[list["ConsumoOrdem"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                          order_by="ConsumoOrdem.id")


class ConsumoOrdem(Base):
    __tablename__ = "man_consumos"

    id: Mapped[int] = mapped_column(primary_key=True)
    apontamento_id: Mapped[int] = mapped_column(ForeignKey("man_apontamentos.id", ondelete="CASCADE"), index=True)
    ordem_id: Mapped[int] = mapped_column(ForeignKey("man_ordens.id"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), index=True)
    lote_id: Mapped[int | None] = mapped_column(ForeignKey("est_lotes.id"))
    local_id: Mapped[int] = mapped_column(ForeignKey("locais_estoque.id"))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    custo_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    data: Mapped[date]


# ---- ERP-0274 paradas ------------------------------------------------------------------------------------------

class ParadaEquipamento(Timestamped, Base):
    __tablename__ = "man_paradas"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    equipamento_id: Mapped[int] = mapped_column(ForeignKey("man_equipamentos.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(14), default="NAO_PLANEJADA")  # NAO_PLANEJADA (falha) | PLANEJADA
    inicio: Mapped[datetime]
    fim: Mapped[datetime | None]
    causa_provavel: Mapped[str] = mapped_column(Text)
    impacto_servico: Mapped[str] = mapped_column(String(200))
    producao_perdida: Mapped[Decimal | None] = mapped_column(Numeric(15, 4))
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    ordem_id: Mapped[int | None] = mapped_column(ForeignKey("man_ordens.id"))
    status: Mapped[str] = mapped_column(String(10), default="ABERTA", index=True)  # ABERTA | ENCERRADA | CANCELADA
    situacao_anterior: Mapped[str | None] = mapped_column(String(14))
    motivo: Mapped[str | None] = mapped_column(String(255))

    eventos: Mapped[list["EventoParada"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                         order_by="EventoParada.data")


class EventoParada(Base):
    __tablename__ = "man_parada_eventos"

    id: Mapped[int] = mapped_column(primary_key=True)
    parada_id: Mapped[int] = mapped_column(ForeignKey("man_paradas.id", ondelete="CASCADE"), index=True)
    data: Mapped[datetime]
    descricao: Mapped[str] = mapped_column(String(500))
    tempo_minutos: Mapped[int]


# ---- ERP-0275 peças e ferramentas --------------------------------------------------------------------------------

class PecaManutencao(Timestamped, Base):
    """Item do almoxarifado da manutenção: mínimo por local e reposição pelo serviço de compras."""
    __tablename__ = "man_pecas"
    __table_args__ = (UniqueConstraint("local_id", "produto_id", name="uq_man_peca_local"),)

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(10), default="PECA")  # PECA | FERRAMENTA
    equipamento_id: Mapped[int | None] = mapped_column(ForeignKey("man_equipamentos.id"))
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), index=True)
    local_id: Mapped[int] = mapped_column(ForeignKey("locais_estoque.id"))
    estoque_minimo: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    quantidade_reposicao: Mapped[Decimal | None] = mapped_column(Numeric(15, 4))
    reposicao_prevista: Mapped[date | None]
    requisicao_id: Mapped[int | None]  # requisição de compra (compras)
    ativo: Mapped[bool] = mapped_column(default=True)


# ---- ERP-0276 contratos de manutenção ---------------------------------------------------------------------------

class ContratoManutencao(Timestamped, Base):
    __tablename__ = "man_contratos"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    prestador_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    escopo: Mapped[str] = mapped_column(Text)
    unidades_cobertas: Mapped[str] = mapped_column(String(200))
    periodicidade: Mapped[str] = mapped_column(String(12))  # MENSAL | TRIMESTRAL | SEMESTRAL | ANUAL
    modalidade: Mapped[str] = mapped_column(String(12), default="FIXO")  # FIXO | POR_CHAMADO | MISTO
    sla_resposta_horas: Mapped[int]
    sla_solucao_horas: Mapped[int]
    vigencia_inicio: Mapped[date]
    vigencia_fim: Mapped[date]
    valor_fixo: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    valor_chamado: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    natureza_id: Mapped[int | None] = mapped_column(ForeignKey("naturezas_financeiras.id"))
    status: Mapped[str] = mapped_column(String(10), default="RASCUNHO", index=True)
    # RASCUNHO | VIGENTE | ENCERRADO | CANCELADO
    motivo: Mapped[str | None] = mapped_column(String(255))

    equipamentos: Mapped[list["EquipamentoContrato"]] = relationship(cascade="all, delete-orphan", lazy="selectin")
    chamados: Mapped[list["ChamadoContrato"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                             order_by="ChamadoContrato.id")


class EquipamentoContrato(Base):
    __tablename__ = "man_contrato_equipamentos"

    id: Mapped[int] = mapped_column(primary_key=True)
    contrato_id: Mapped[int] = mapped_column(ForeignKey("man_contratos.id", ondelete="CASCADE"), index=True)
    equipamento_id: Mapped[int] = mapped_column(ForeignKey("man_equipamentos.id"), index=True)


class ChamadoContrato(Base):
    __tablename__ = "man_contrato_chamados"
    __table_args__ = (UniqueConstraint("contrato_id", "ticket", name="uq_man_chamado_ticket"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    contrato_id: Mapped[int] = mapped_column(ForeignKey("man_contratos.id", ondelete="CASCADE"), index=True)
    ticket: Mapped[str] = mapped_column(String(40))
    ordem_id: Mapped[int | None] = mapped_column(ForeignKey("man_ordens.id"))
    abertura: Mapped[datetime]
    prazo_resposta: Mapped[datetime]
    prazo_solucao: Mapped[datetime]
    resposta_em: Mapped[datetime | None]
    solucao_em: Mapped[datetime | None]
    medicao_id: Mapped[int | None]


class MedicaoContrato(Base):
    __tablename__ = "man_contrato_medicoes"
    __table_args__ = (UniqueConstraint("contrato_id", "competencia", name="uq_man_medicao_competencia"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    contrato_id: Mapped[int] = mapped_column(ForeignKey("man_contratos.id"), index=True)
    competencia: Mapped[str] = mapped_column(String(7))  # AAAA-MM
    valor_fixo: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    chamados: Mapped[int] = mapped_column(default=0)
    chamados_fora_sla: Mapped[int] = mapped_column(default=0)
    valor_chamados: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    glosa: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_total: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    vencimento: Mapped[date]
    titulo_id: Mapped[int | None]
    status: Mapped[str] = mapped_column(String(10), default="LANCADA")  # LANCADA | CANCELADA
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    criado_em: Mapped[datetime]


# ---- ERP-0277 inspeção de facilities -----------------------------------------------------------------------------

class InspecaoFacilities(Timestamped, Base):
    __tablename__ = "man_inspecoes"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    unidade: Mapped[str] = mapped_column(String(80))
    local: Mapped[str] = mapped_column(String(80))
    equipamento_id: Mapped[int | None] = mapped_column(ForeignKey("man_equipamentos.id"))
    checklist: Mapped[str] = mapped_column(String(120))
    tecnico: Mapped[str] = mapped_column(String(80))
    data: Mapped[date]
    risco_detectado: Mapped[str | None] = mapped_column(String(8))  # NENHUM | BAIXO | MEDIO | ALTO | CRITICO
    plano_de_adequacao: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10), default="PROGRAMADA", index=True)
    # PROGRAMADA | REALIZADA | CANCELADA
    solicitacao_id: Mapped[int | None]
    motivo: Mapped[str | None] = mapped_column(String(255))

    itens: Mapped[list["ItemInspecao"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                       order_by="ItemInspecao.id")


class ItemInspecao(Base):
    __tablename__ = "man_inspecao_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    inspecao_id: Mapped[int] = mapped_column(ForeignKey("man_inspecoes.id", ondelete="CASCADE"), index=True)
    criterio: Mapped[str] = mapped_column(String(200))
    resultado: Mapped[str] = mapped_column(String(14), default="PENDENTE")
    # PENDENTE | CONFORME | NAO_CONFORME | NAO_APLICAVEL
    foto: Mapped[str | None] = mapped_column(String(255))
    observacao: Mapped[str | None] = mapped_column(String(255))


# claude-2 — V10 pacote B: leitura de contador do equipamento (horímetro digitado ou importado)
class LeituraEquipamento(Base):
    __tablename__ = "man_leituras"

    id: Mapped[int] = mapped_column(primary_key=True)
    equipamento_id: Mapped[int] = mapped_column(ForeignKey("man_equipamentos.id"), index=True)
    data: Mapped[date]
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    unidade: Mapped[str] = mapped_column(String(12), default="HORAS")  # HORAS | CICLOS | KM
    origem: Mapped[str] = mapped_column(String(10), default="MANUAL")  # MANUAL | IMPORTADA
    observacao: Mapped[str | None] = mapped_column(String(200))
    registrado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    criado_em: Mapped[datetime]
