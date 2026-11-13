"""Tabelas de Projetos e obras (Atlas ERP-0232 a ERP-0243).

O projeto é o agregado: equipe, EAP (atividades com dependências), marcos, alocações semanais, apontamentos de
horas, despesas, consumo de material da obra, vínculos com requisições de compra, medições, mudanças de escopo,
riscos, entregas com aceite e o encerramento. O custo realizado e o comprometido são calculados no serviço a
partir desses documentos e das ordens de compra — não há saldo gravado que possa divergir.

Os outros módulos só são chamados pelo serviço deles: compras (requisição), estoque (baixa do consumo),
financeiro (títulos da medição e da despesa) e contábil (apropriação). O contrato jurídico (módulo `contratos`)
é só uma referência opcional (`contrato_id`, sem chave estrangeira).
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped


class ParametroProjeto(Base):
    """Parâmetros por coligada: contas da apropriação, naturezas dos títulos e limites das regras."""
    __tablename__ = "prj_parametros"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), primary_key=True)
    conta_custo_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))  # custo de obras/projetos (D)
    conta_mao_obra_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))  # mão de obra apropriada (C)
    conta_estoque_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))  # estoque consumido (C)
    conta_fornecedores_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))  # despesa (C)
    conta_clientes_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))  # medição faturada (D)
    conta_receita_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))  # receita de obras (C)
    natureza_receber_id: Mapped[int | None] = mapped_column(ForeignKey("naturezas_financeiras.id"))
    natureza_pagar_id: Mapped[int | None] = mapped_column(ForeignKey("naturezas_financeiras.id"))
    prazo_faturamento_dias: Mapped[int] = mapped_column(default=30)
    capacidade_semanal_horas: Mapped[Decimal] = mapped_column(Numeric(7, 2), default=44)
    limite_risco_alto: Mapped[int] = mapped_column(default=15)  # exposição (probabilidade × impacto) a partir da qual é alto
    taxa_hora_padrao: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    permite_estouro_orcamento: Mapped[bool] = mapped_column(default=False)


class Projeto(Timestamped, Base):
    __tablename__ = "prj_projetos"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo", name="uq_prj_codigo"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    nome: Mapped[str] = mapped_column(String(150))
    tipo_projeto: Mapped[str] = mapped_column(String(12))  # OBRA | IMPLANTACAO | SERVICO | INTERNO | PD
    cliente_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    area_solicitante: Mapped[str | None] = mapped_column(String(80))
    patrocinador: Mapped[str] = mapped_column(String(120))
    gerente_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    objetivo: Mapped[str] = mapped_column(Text)
    data_inicio: Mapped[date]
    fim_previsto: Mapped[date]
    local_execucao: Mapped[str | None] = mapped_column(String(200))
    orcamento: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    orcamento_original: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)  # linha de base no início
    fim_previsto_original: Mapped[date | None]
    valor_contratado: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)  # receita prevista
    prioridade: Mapped[str] = mapped_column(String(8), default="MEDIA")  # BAIXA | MEDIA | ALTA | CRITICA
    moeda: Mapped[str] = mapped_column(String(3), default="BRL")
    centro_custo_id: Mapped[int | None] = mapped_column(ForeignKey("centros_custo.id"))
    centro_resultado: Mapped[str | None] = mapped_column(String(60))
    contrato_id: Mapped[int | None]  # referência opcional ao contrato do módulo contratos (sem FK)
    local_estoque_id: Mapped[int | None] = mapped_column(ForeignKey("locais_estoque.id"))  # almoxarifado da obra
    status: Mapped[str] = mapped_column(String(12), default="PLANEJAMENTO", index=True)
    # PLANEJAMENTO | EM_ANDAMENTO | SUSPENSO | ENCERRADO | CANCELADO
    data_inicio_real: Mapped[date | None]
    data_encerramento: Mapped[date | None]
    motivo: Mapped[str | None] = mapped_column(String(255))
    criado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))

    equipe: Mapped[list["MembroEquipe"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                        order_by="MembroEquipe.id")


class MembroEquipe(Base):
    __tablename__ = "prj_equipe"

    id: Mapped[int] = mapped_column(primary_key=True)
    projeto_id: Mapped[int] = mapped_column(ForeignKey("prj_projetos.id"), index=True)
    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"))
    funcao: Mapped[str] = mapped_column(String(60))
    dedicacao_percentual: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=100)
    inicio: Mapped[date]
    fim: Mapped[date | None]


class Atividade(Timestamped, Base):
    """Item da EAP; com datas, vira tarefa do cronograma. Atividade com filhas é resumo (não recebe apontamento)."""
    __tablename__ = "prj_atividades"
    __table_args__ = (UniqueConstraint("projeto_id", "codigo", name="uq_prj_atividade_codigo"),)

    projeto_id: Mapped[int] = mapped_column(ForeignKey("prj_projetos.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    pai_id: Mapped[int | None] = mapped_column(ForeignKey("prj_atividades.id"))
    descricao: Mapped[str] = mapped_column(Text)
    marco: Mapped[bool] = mapped_column(default=False)
    entregavel: Mapped[str] = mapped_column(String(150))
    esforco_previsto: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)  # horas
    custo_previsto: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    inicio_previsto: Mapped[date | None]
    fim_previsto: Mapped[date | None]
    inicio_real: Mapped[date | None]
    fim_real: Mapped[date | None]
    percentual_concluido: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    status: Mapped[str] = mapped_column(String(12), default="PLANEJADA")  # PLANEJADA | EM_EXECUCAO | CONCLUIDA | CANCELADA
    # claude-2 — V10 pacote B2 (AUT-035): documento de origem e previsão em modo estimativa
    origem_tipo: Mapped[str | None] = mapped_column(String(30), index=True)  # ex.: ORDEM_COMPRA, ORDEM_SERVICO
    origem_id: Mapped[int | None] = mapped_column(index=True)
    previsao_estimada: Mapped[bool] = mapped_column(default=False)  # data movida por evento, ainda não confirmada

    dependencias: Mapped[list["Dependencia"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", foreign_keys="Dependencia.atividade_id",
        order_by="Dependencia.id")


class Dependencia(Base):
    __tablename__ = "prj_dependencias"

    id: Mapped[int] = mapped_column(primary_key=True)
    atividade_id: Mapped[int] = mapped_column(ForeignKey("prj_atividades.id"), index=True)
    antecessora_id: Mapped[int] = mapped_column(ForeignKey("prj_atividades.id"))
    tipo: Mapped[str] = mapped_column(String(2), default="FS")  # FS | SS | FF | SF
    defasagem_dias: Mapped[int] = mapped_column(default=0)


class Marco(Timestamped, Base):
    __tablename__ = "prj_marcos"

    projeto_id: Mapped[int] = mapped_column(ForeignKey("prj_projetos.id"), index=True)
    atividade_id: Mapped[int | None] = mapped_column(ForeignKey("prj_atividades.id"))
    descricao: Mapped[str] = mapped_column(Text)
    data_alvo: Mapped[date]
    criterio_aceite: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(10), default="PENDENTE")  # PENDENTE | ATINGIDO | CANCELADO
    data_atingido: Mapped[date | None]
    evidencia: Mapped[str | None] = mapped_column(String(255))


class Alocacao(Timestamped, Base):
    __tablename__ = "prj_alocacoes"

    projeto_id: Mapped[int] = mapped_column(ForeignKey("prj_projetos.id"), index=True)
    atividade_id: Mapped[int | None] = mapped_column(ForeignKey("prj_atividades.id"))
    papel: Mapped[str] = mapped_column(String(60))
    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    horas_previstas: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    taxa_custo: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    status: Mapped[str] = mapped_column(String(10), default="RASCUNHO")  # RASCUNHO | CONFIRMADA | ENCERRADA | CANCELADA
    observacao: Mapped[str | None] = mapped_column(String(255))

    semanas: Mapped[list["AlocacaoSemana"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                           order_by="AlocacaoSemana.semana")


class AlocacaoSemana(Base):
    __tablename__ = "prj_alocacao_semanas"

    id: Mapped[int] = mapped_column(primary_key=True)
    alocacao_id: Mapped[int] = mapped_column(ForeignKey("prj_alocacoes.id"), index=True)
    semana: Mapped[date]  # segunda-feira da semana
    horas: Mapped[Decimal] = mapped_column(Numeric(7, 2))
    centro_custo_id: Mapped[int | None] = mapped_column(ForeignKey("centros_custo.id"))


class Apontamento(Timestamped, Base):
    __tablename__ = "prj_apontamentos"

    projeto_id: Mapped[int] = mapped_column(ForeignKey("prj_projetos.id"), index=True)
    numero: Mapped[int]
    atividade_id: Mapped[int] = mapped_column(ForeignKey("prj_atividades.id"))
    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    data_trabalho: Mapped[date]
    horas_efetivas: Mapped[Decimal] = mapped_column(Numeric(7, 2))
    tipo_apontamento: Mapped[str] = mapped_column(String(12), default="NORMAL")  # NORMAL | EXTRA | DESLOCAMENTO | RETRABALHO
    atividade_executada: Mapped[str] = mapped_column(String(255))
    taxa_aprovada: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    status: Mapped[str] = mapped_column(String(10), default="RASCUNHO")  # RASCUNHO | ENVIADO | APROVADO | REPROVADO | ESTORNADO
    aprovador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_em: Mapped[datetime | None]
    contabilizado: Mapped[bool] = mapped_column(default=False)
    motivo: Mapped[str | None] = mapped_column(String(255))
    criado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))

    eventos: Mapped[list["ApontamentoEvento"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                              order_by="ApontamentoEvento.id")


class ApontamentoEvento(Base):
    __tablename__ = "prj_apontamento_eventos"

    id: Mapped[int] = mapped_column(primary_key=True)
    apontamento_id: Mapped[int] = mapped_column(ForeignKey("prj_apontamentos.id"), index=True)
    horas: Mapped[Decimal] = mapped_column(Numeric(7, 2))
    descricao: Mapped[str] = mapped_column(String(255))
    conta_custo_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))


class Despesa(Timestamped, Base):
    __tablename__ = "prj_despesas"

    projeto_id: Mapped[int] = mapped_column(ForeignKey("prj_projetos.id"), index=True)
    numero: Mapped[int]
    atividade_id: Mapped[int | None] = mapped_column(ForeignKey("prj_atividades.id"))
    origem: Mapped[str] = mapped_column(String(80))  # solicitação/lançamento de origem
    categoria: Mapped[str] = mapped_column(String(12))  # MATERIAL | SERVICO | VIAGEM | EQUIPAMENTO | TERCEIROS | OUTROS
    fornecedor_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    documento_fiscal: Mapped[str | None] = mapped_column(String(60))
    data_competencia: Mapped[date]
    vencimento: Mapped[date | None]
    valor_total: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    status: Mapped[str] = mapped_column(String(10), default="RASCUNHO")  # RASCUNHO | APROVADA | LANCADA | CANCELADA
    aprovador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    titulo_id: Mapped[int | None]
    contabilizado: Mapped[bool] = mapped_column(default=False)
    motivo: Mapped[str | None] = mapped_column(String(255))
    criado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))

    itens: Mapped[list["DespesaItem"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                      order_by="DespesaItem.id")


class DespesaItem(Base):
    __tablename__ = "prj_despesa_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    despesa_id: Mapped[int] = mapped_column(ForeignKey("prj_despesas.id"), index=True)
    documento: Mapped[str] = mapped_column(String(60))
    tipo: Mapped[str] = mapped_column(String(12))
    descricao: Mapped[str | None] = mapped_column(String(200))
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    status: Mapped[str] = mapped_column(String(12), default="PREVISTO")  # PREVISTO | COMPROMETIDO | INCORRIDO | CANCELADO


class ConsumoMaterial(Timestamped, Base):
    __tablename__ = "prj_consumos"

    projeto_id: Mapped[int] = mapped_column(ForeignKey("prj_projetos.id"), index=True)
    numero: Mapped[int]
    atividade_id: Mapped[int | None] = mapped_column(ForeignKey("prj_atividades.id"))
    local_id: Mapped[int] = mapped_column(ForeignKey("locais_estoque.id"))
    data: Mapped[date]
    responsavel: Mapped[str] = mapped_column(String(120))
    valor_total: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    status: Mapped[str] = mapped_column(String(10), default="RASCUNHO")  # RASCUNHO | BAIXADO | ESTORNADO | CANCELADO
    contabilizado: Mapped[bool] = mapped_column(default=False)
    motivo: Mapped[str | None] = mapped_column(String(255))
    criado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))

    linhas: Mapped[list["ConsumoLinha"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                        order_by="ConsumoLinha.id")


class ConsumoLinha(Base):
    __tablename__ = "prj_consumo_linhas"

    id: Mapped[int] = mapped_column(primary_key=True)
    consumo_id: Mapped[int] = mapped_column(ForeignKey("prj_consumos.id"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    lote_id: Mapped[int | None]
    custo_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)


class RequisicaoProjeto(Base):
    """Vínculo da requisição de compra (módulo compras) com o projeto e a atividade."""
    __tablename__ = "prj_requisicoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    projeto_id: Mapped[int] = mapped_column(ForeignKey("prj_projetos.id"), index=True)
    atividade_id: Mapped[int | None] = mapped_column(ForeignKey("prj_atividades.id"))
    requisicao_id: Mapped[int] = mapped_column(ForeignKey("requisicoes.id"), unique=True)
    criado_em: Mapped[datetime]
    criado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class Medicao(Timestamped, Base):
    __tablename__ = "prj_medicoes"

    projeto_id: Mapped[int] = mapped_column(ForeignKey("prj_projetos.id"), index=True)
    numero: Mapped[int]
    contrato_id: Mapped[int | None]  # contrato do módulo contratos (referência opcional)
    atividade_id: Mapped[int | None] = mapped_column(ForeignKey("prj_atividades.id"))  # etapa
    periodo_inicio: Mapped[date]
    periodo_fim: Mapped[date]
    percentual_fisico_medido: Mapped[Decimal] = mapped_column(Numeric(5, 2))  # acumulado da obra
    quantidade_medida: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    unidade: Mapped[str] = mapped_column(String(6), default="UN")
    preco_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    valor_medicao: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    evidencia: Mapped[str | None] = mapped_column(String(255))
    fiscal_responsavel_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    status: Mapped[str] = mapped_column(String(12), default="RASCUNHO")
    # RASCUNHO | EM_APROVACAO | APROVADA | REPROVADA | FATURADA | CANCELADA
    aprovador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_em: Mapped[datetime | None]
    vencimento: Mapped[date | None]
    titulo_id: Mapped[int | None]
    contabilizado: Mapped[bool] = mapped_column(default=False)
    motivo: Mapped[str | None] = mapped_column(String(255))
    criado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))

    itens: Mapped[list["MedicaoItem"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                      order_by="MedicaoItem.id")


class MedicaoItem(Base):
    __tablename__ = "prj_medicao_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    medicao_id: Mapped[int] = mapped_column(ForeignKey("prj_medicoes.id"), index=True)
    servico: Mapped[str] = mapped_column(String(120))
    unidade: Mapped[str] = mapped_column(String(6), default="UN")
    qtd_contratada: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    qtd_medida: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    preco_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)


class Mudanca(Timestamped, Base):
    __tablename__ = "prj_mudancas"

    projeto_id: Mapped[int] = mapped_column(ForeignKey("prj_projetos.id"), index=True)
    numero: Mapped[int]
    solicitante: Mapped[str] = mapped_column(String(120))
    descricao: Mapped[str] = mapped_column(Text)
    justificativa: Mapped[str] = mapped_column(Text)
    risco: Mapped[str | None] = mapped_column(String(255))
    aprovacao_patrocinador: Mapped[str | None] = mapped_column(String(120))
    impacto_custo: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    impacto_prazo: Mapped[int] = mapped_column(default=0)  # dias
    orcamento_anterior: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    fim_anterior: Mapped[date | None]
    status: Mapped[str] = mapped_column(String(10), default="RASCUNHO")  # RASCUNHO | EM_ANALISE | APROVADA | REPROVADA | CANCELADA
    aprovador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    motivo: Mapped[str | None] = mapped_column(String(255))
    criado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))

    itens: Mapped[list["MudancaItem"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                      order_by="MudancaItem.id")


class MudancaItem(Base):
    __tablename__ = "prj_mudanca_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    mudanca_id: Mapped[int] = mapped_column(ForeignKey("prj_mudancas.id"), index=True)
    entregavel: Mapped[str] = mapped_column(String(150))
    atividade_id: Mapped[int | None] = mapped_column(ForeignKey("prj_atividades.id"))
    custo_delta: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    prazo_delta: Mapped[int] = mapped_column(default=0)


class Risco(Timestamped, Base):
    __tablename__ = "prj_riscos"

    projeto_id: Mapped[int] = mapped_column(ForeignKey("prj_projetos.id"), index=True)
    numero: Mapped[int]
    tipo: Mapped[str] = mapped_column(String(11), default="RISCO")  # RISCO | IMPEDIMENTO
    titulo: Mapped[str] = mapped_column(String(150))
    categoria: Mapped[str] = mapped_column(String(12))
    probabilidade: Mapped[int]  # 1 a 5
    impacto: Mapped[int]  # 1 a 5
    exposicao: Mapped[int] = mapped_column(default=0)
    responsavel_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    plano_resposta: Mapped[str] = mapped_column(Text)
    prazo_acao: Mapped[date]
    status: Mapped[str] = mapped_column(String(14), default="ABERTO")  # ABERTO | EM_TRATAMENTO | MITIGADO | ENCERRADO
    motivo: Mapped[str | None] = mapped_column(String(255))

    planos: Mapped[list["PlanoRisco"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                      order_by="PlanoRisco.id")


class PlanoRisco(Base):
    __tablename__ = "prj_risco_planos"

    id: Mapped[int] = mapped_column(primary_key=True)
    risco_id: Mapped[int] = mapped_column(ForeignKey("prj_riscos.id"), index=True)
    acao: Mapped[str] = mapped_column(String(200))
    responsavel_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    prazo: Mapped[date]
    evidencia: Mapped[str | None] = mapped_column(String(255))
    concluido: Mapped[bool] = mapped_column(default=False)


class Entrega(Timestamped, Base):
    __tablename__ = "prj_entregas"

    projeto_id: Mapped[int] = mapped_column(ForeignKey("prj_projetos.id"), index=True)
    numero: Mapped[int]
    atividade_id: Mapped[int | None] = mapped_column(ForeignKey("prj_atividades.id"))
    entregavel: Mapped[str] = mapped_column(String(150))
    versao: Mapped[str] = mapped_column(String(20))
    data_entrega: Mapped[date]
    responsavel_entrega_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    aceitador: Mapped[str] = mapped_column(String(120))
    criterio_aceite: Mapped[str] = mapped_column(String(255))
    termo_assinado: Mapped[str | None] = mapped_column(String(255))
    pendencias: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="RASCUNHO")
    # RASCUNHO | ENTREGUE | ACEITA | ACEITA_COM_RESSALVA | RECUSADA | CANCELADA
    data_aceite: Mapped[date | None]
    motivo: Mapped[str | None] = mapped_column(String(255))

    checkpoints: Mapped[list["Checkpoint"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                           order_by="Checkpoint.id")


class Checkpoint(Base):
    __tablename__ = "prj_entrega_checkpoints"

    id: Mapped[int] = mapped_column(primary_key=True)
    entrega_id: Mapped[int] = mapped_column(ForeignKey("prj_entregas.id"), index=True)
    criterio: Mapped[str] = mapped_column(String(200))
    evidencia: Mapped[str] = mapped_column(String(255))
    resultado: Mapped[str] = mapped_column(String(12), default="PENDENTE")  # PENDENTE | CONFORME | NAO_CONFORME


class Encerramento(Timestamped, Base):
    __tablename__ = "prj_encerramentos"

    projeto_id: Mapped[int] = mapped_column(ForeignKey("prj_projetos.id"), unique=True)
    receitas_finais: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    custos_finais: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    margem: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    pendencias: Mapped[str] = mapped_column(Text)
    termo_encerramento: Mapped[str] = mapped_column(String(255))
    data_encerramento: Mapped[date]
    resultados_entregues: Mapped[str] = mapped_column(Text)
    aprovador_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    status: Mapped[str] = mapped_column(String(12), default="RASCUNHO")  # RASCUNHO | EM_APROVACAO | APROVADO | REPROVADO
    aprovado_em: Mapped[datetime | None]
    motivo: Mapped[str | None] = mapped_column(String(255))
    criado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))

    licoes: Mapped[list["Licao"]] = relationship(cascade="all, delete-orphan", lazy="selectin", order_by="Licao.id")


class Licao(Base):
    __tablename__ = "prj_licoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    encerramento_id: Mapped[int] = mapped_column(ForeignKey("prj_encerramentos.id"), index=True)
    tema: Mapped[str] = mapped_column(String(120))
    ocorrencia: Mapped[str] = mapped_column(Text)
    acao_futura: Mapped[str] = mapped_column(Text)


class EventoProjeto(Base):
    """Trilha dos documentos do projeto (linha do tempo)."""
    __tablename__ = "prj_eventos"

    id: Mapped[int] = mapped_column(primary_key=True)
    projeto_id: Mapped[int] = mapped_column(ForeignKey("prj_projetos.id"), index=True)
    documento_tipo: Mapped[str] = mapped_column(String(20))
    documento_id: Mapped[int]
    acao: Mapped[str] = mapped_column(String(40))
    descricao: Mapped[str] = mapped_column(String(500))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    data_hora: Mapped[datetime] = mapped_column(index=True)


class ImportacaoProjeto(Base):
    """Registro de cada carga de projetos/atividades (simulação ou execução) com o resultado por linha."""
    __tablename__ = "prj_importacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    entidade: Mapped[str] = mapped_column(String(12))  # PROJETOS | ATIVIDADES
    arquivo: Mapped[str] = mapped_column(String(120))
    simulacao: Mapped[bool] = mapped_column(default=True)
    linhas: Mapped[int] = mapped_column(default=0)
    criadas: Mapped[int] = mapped_column(default=0)
    rejeitadas: Mapped[int] = mapped_column(default=0)
    resultado: Mapped[str] = mapped_column(Text, default="[]")
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    data_hora: Mapped[datetime] = mapped_column(index=True)


# claude-2 — V10 pacote B2 (V10-PROJ-05): punch list do aceite com ressalva
class EntregaRessalva(Timestamped, Base):
    __tablename__ = "prj_entrega_ressalvas"

    entrega_id: Mapped[int] = mapped_column(ForeignKey("prj_entregas.id"), index=True)
    descricao: Mapped[str] = mapped_column(String(255))
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    prazo: Mapped[date]
    estado: Mapped[str] = mapped_column(String(12), default="ABERTA")  # ABERTA | RESOLVIDA | TRANSFERIDA
    chamado_id: Mapped[int | None] = mapped_column(ForeignKey("srv_chamados.id"), index=True)  # destino no pós-venda
    resolvida_em: Mapped[date | None]
