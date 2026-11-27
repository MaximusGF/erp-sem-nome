"""Serviços e assistência técnica (Atlas ERP-0279 a ERP-0290).

Fluxo: chamado (com SLA por prioridade) → triagem técnica → orçamento ou OS em garantia → agenda do técnico →
execução com checklist e consumo de peças do estoque → aceite do cliente (gera a garantia) → faturamento (NFS-e pelo
Fiscal ou recibo com títulos no Financeiro).
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import JSON, DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped

PRIORIDADES = ("CRITICA", "ALTA", "MEDIA", "BAIXA")


# ---- catálogo e checklists (ERP-0279, ERP-0285) -------------------------------------------------

class ModeloChecklist(Timestamped, Base):
    """Checklist configurável: critérios OK/NOK ou medição com faixa aceitável, evidência obrigatória por item."""
    __tablename__ = "srv_checklists"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    descricao: Mapped[str] = mapped_column(String(120))
    categoria: Mapped[str | None] = mapped_column(String(30))
    # JSON: [{"criterio", "tipo": OK_NOK|MEDICAO, "obrigatorio", "exige_evidencia", "minimo", "maximo", "unidade"}]
    itens: Mapped[str] = mapped_column(Text, default="[]")
    ativo: Mapped[bool] = mapped_column(default=True)


class ServicoCatalogo(Timestamped, Base):
    __tablename__ = "srv_catalogo"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo", name="uq_srv_catalogo_codigo"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    descricao: Mapped[str] = mapped_column(String(120))
    # INSTALACAO | MONTAGEM | MANUTENCAO_PREVENTIVA | MANUTENCAO_CORRETIVA | VISTORIA | CONSULTORIA
    categoria: Mapped[str] = mapped_column(String(30))
    prazo_padrao_horas: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=1)
    garantia_dias: Mapped[int] = mapped_column(default=90)
    preco_base: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    unidade_cobranca: Mapped[str] = mapped_column(String(10), default="SERVICO")  # HORA | SERVICO | VISITA | M2
    codigo_tributacao_nacional: Mapped[str] = mapped_column(String(6))  # cTribNac (LC 116)
    codigo_nbs: Mapped[str | None] = mapped_column(String(9))
    aliquota_iss: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=5)
    iss_retido: Mapped[bool] = mapped_column(default=False)  # retido pelo tomador PJ
    retem_inss: Mapped[bool] = mapped_column(default=False)  # cessão de mão de obra
    checklist_id: Mapped[int | None] = mapped_column(ForeignKey("srv_checklists.id"))
    ativo: Mapped[bool] = mapped_column(default=True)
    exige_previsita: Mapped[bool] = mapped_column(default=False)  # claude-2 — V10-SER-02

    componentes: Mapped[list["ComponenteServico"]] = relationship(
        cascade="all, delete-orphan", order_by="ComponenteServico.id", lazy="selectin")


class ComponenteServico(Base):
    __tablename__ = "srv_catalogo_componentes"

    id: Mapped[int] = mapped_column(primary_key=True)
    servico_id: Mapped[int] = mapped_column(ForeignKey("srv_catalogo.id", ondelete="CASCADE"), index=True)
    tipo: Mapped[str] = mapped_column(String(10))  # MATERIAL | MAO_OBRA
    produto_id: Mapped[int | None] = mapped_column(ForeignKey("produtos.id"))
    descricao: Mapped[str] = mapped_column(String(120))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=1)  # horas, na mão de obra
    custo_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    preco_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)


# ---- SLA (ERP-0289) ------------------------------------------------------------------------------

class PoliticaSla(Timestamped, Base):
    """Prazos de primeira resposta e resolução por prioridade, contados em horas úteis do expediente."""
    __tablename__ = "srv_sla_politicas"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo", name="uq_srv_sla_codigo"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    descricao: Mapped[str] = mapped_column(String(120))
    contrato: Mapped[str | None] = mapped_column(String(60))
    cliente_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"), index=True)  # vazio = padrão
    expediente_inicio: Mapped[str] = mapped_column(String(5), default="08:00")
    expediente_fim: Mapped[str] = mapped_column(String(5), default="18:00")
    usa_calendario: Mapped[bool] = mapped_column(default=True)  # fins de semana e feriados da filial não contam
    regras: Mapped[str] = mapped_column(Text)  # [{"prioridade", "resposta_horas", "resolucao_horas"}]
    niveis: Mapped[str] = mapped_column(Text, default="[]")  # [{"nivel", "percentual", "responsavel"}]
    ativo: Mapped[bool] = mapped_column(default=True)


# ---- chamados (ERP-0280) ---------------------------------------------------------------------------

class Chamado(Timestamped, Base):
    __tablename__ = "srv_chamados"
    __table_args__ = (UniqueConstraint("filial_id", "numero", name="uq_srv_chamado_numero"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    cliente_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    contato: Mapped[str | None] = mapped_column(String(120))
    canal: Mapped[str] = mapped_column(String(12), default="TELEFONE")  # TELEFONE|EMAIL|PORTAL|WHATSAPP|PRESENCIAL
    assunto: Mapped[str] = mapped_column(String(120))
    descricao: Mapped[str] = mapped_column(Text)
    produto_id: Mapped[int | None] = mapped_column(ForeignKey("produtos.id"))
    servico_id: Mapped[int | None] = mapped_column(ForeignKey("srv_catalogo.id"))
    numero_serie: Mapped[str | None] = mapped_column(String(60), index=True)
    nf_origem_id: Mapped[int | None] = mapped_column(ForeignKey("movimentos.id"))
    formalizacao_id: Mapped[int | None] = mapped_column(ForeignKey("cml_formalizacoes.id"))
    foto: Mapped[str | None] = mapped_column(String(500))  # evidência (URL/arquivo)
    prioridade: Mapped[str] = mapped_column(String(8), default="MEDIA")
    # ABERTO | EM_TRIAGEM | EM_ATENDIMENTO | AGUARDANDO_CLIENTE | RESOLVIDO | ENCERRADO | CANCELADO
    estado: Mapped[str] = mapped_column(String(20), default="ABERTO", index=True)
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    politica_id: Mapped[int | None] = mapped_column(ForeignKey("srv_sla_politicas.id"))
    aberto_em: Mapped[datetime] = mapped_column(DateTime)
    prazo_resposta: Mapped[datetime | None] = mapped_column(DateTime)
    prazo_resolucao: Mapped[datetime | None] = mapped_column(DateTime)
    primeira_resposta_em: Mapped[datetime | None] = mapped_column(DateTime)
    resolvido_em: Mapped[datetime | None] = mapped_column(DateTime)
    encerrado_em: Mapped[datetime | None] = mapped_column(DateTime)
    pausado_desde: Mapped[datetime | None] = mapped_column(DateTime)
    minutos_pausados: Mapped[int] = mapped_column(default=0)
    nivel_escalonamento: Mapped[int] = mapped_column(default=0)
    resolucao: Mapped[str | None] = mapped_column(Text)
    # claude-2 — V10 pacote C2 (AUT-011, SER-01, SER-05)
    motivo_codigo: Mapped[str | None] = mapped_column(String(30), index=True)
    reincidente: Mapped[bool] = mapped_column(default=False)
    chamado_anterior_id: Mapped[int | None] = mapped_column(ForeignKey("srv_chamados.id"))
    reaberturas: Mapped[int] = mapped_column(default=0)


class EventoChamado(Base):
    __tablename__ = "srv_chamado_eventos"

    id: Mapped[int] = mapped_column(primary_key=True)
    chamado_id: Mapped[int] = mapped_column(ForeignKey("srv_chamados.id", ondelete="CASCADE"), index=True)
    data: Mapped[datetime] = mapped_column(DateTime)
    tipo: Mapped[str] = mapped_column(String(15))  # ABERTURA|INTERACAO|RESPOSTA|ESTADO|ESCALONAMENTO|TRIAGEM|OS
    canal: Mapped[str | None] = mapped_column(String(12))
    responsavel: Mapped[str | None] = mapped_column(String(120))
    resumo: Mapped[str] = mapped_column(String(500))


class Escalonamento(Base):
    __tablename__ = "srv_escalonamentos"

    id: Mapped[int] = mapped_column(primary_key=True)
    chamado_id: Mapped[int] = mapped_column(ForeignKey("srv_chamados.id", ondelete="CASCADE"), index=True)
    nivel: Mapped[int]
    responsavel: Mapped[str] = mapped_column(String(120))
    data: Mapped[datetime] = mapped_column(DateTime)
    acao: Mapped[str] = mapped_column(String(255))
    motivo: Mapped[str] = mapped_column(String(255))
    automatico: Mapped[bool] = mapped_column(default=True)


# ---- triagem (ERP-0281) ------------------------------------------------------------------------------

class Triagem(Timestamped, Base):
    __tablename__ = "srv_triagens"

    chamado_id: Mapped[int] = mapped_column(ForeignKey("srv_chamados.id"), unique=True)
    sintoma: Mapped[str] = mapped_column(Text)
    diagnostico_inicial: Mapped[str | None] = mapped_column(Text)
    pecas: Mapped[str] = mapped_column(Text, default="[]")  # [{"produto_id", "quantidade"}]
    garantia_id: Mapped[int | None] = mapped_column(ForeignKey("srv_garantias.id"))
    elegivel_garantia: Mapped[bool] = mapped_column(default=False)
    contrato_ativo: Mapped[str | None] = mapped_column(String(60))
    sla_contratado: Mapped[str | None] = mapped_column(String(120))
    tecnico_id: Mapped[int | None] = mapped_column(ForeignKey("srv_tecnicos.id"))
    estado: Mapped[str] = mapped_column(String(10), default="ABERTA")  # ABERTA | CONCLUIDA
    decisao: Mapped[str | None] = mapped_column(String(12))  # GARANTIA | ORCAMENTO | IMPROCEDENTE
    justificativa: Mapped[str | None] = mapped_column(String(500))
    orcamento_id: Mapped[int | None] = mapped_column(ForeignKey("srv_orcamentos.id"))
    os_id: Mapped[int | None] = mapped_column(ForeignKey("srv_ordens.id"))
    concluida_em: Mapped[datetime | None] = mapped_column(DateTime)

    criterios: Mapped[list["CriterioTriagem"]] = relationship(
        cascade="all, delete-orphan", order_by="CriterioTriagem.id", lazy="selectin")


class CriterioTriagem(Base):
    __tablename__ = "srv_triagem_criterios"

    id: Mapped[int] = mapped_column(primary_key=True)
    triagem_id: Mapped[int] = mapped_column(ForeignKey("srv_triagens.id", ondelete="CASCADE"), index=True)
    validacao: Mapped[str] = mapped_column(String(120))
    resultado: Mapped[str] = mapped_column(String(8), default="PENDENTE")  # PENDENTE | OK | NOK | NA
    observacao: Mapped[str | None] = mapped_column(String(255))


# ---- orçamento (ERP-0282) -------------------------------------------------------------------------------

class OrcamentoServico(Timestamped, Base):
    __tablename__ = "srv_orcamentos"
    __table_args__ = (UniqueConstraint("filial_id", "numero", name="uq_srv_orcamento_numero"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    cliente_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    chamado_id: Mapped[int | None] = mapped_column(ForeignKey("srv_chamados.id"), index=True)
    validade: Mapped[date]
    horas_previstas: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    desconto: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_iss: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)  # estimado, incluso no preço
    total: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    # RASCUNHO | ENVIADO | APROVADO | REPROVADO | CANCELADO
    estado: Mapped[str] = mapped_column(String(10), default="RASCUNHO", index=True)
    observacao: Mapped[str | None] = mapped_column(Text)
    motivo: Mapped[str | None] = mapped_column(String(255))
    decidido_em: Mapped[datetime | None] = mapped_column(DateTime)
    os_id: Mapped[int | None]  # OS gerada na aprovação (sem FK: a OS já aponta para o orçamento)

    itens: Mapped[list["ItemOrcamento"]] = relationship(
        cascade="all, delete-orphan", order_by="ItemOrcamento.id", lazy="selectin")


class ItemOrcamento(Base):
    __tablename__ = "srv_orcamento_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    orcamento_id: Mapped[int] = mapped_column(ForeignKey("srv_orcamentos.id", ondelete="CASCADE"), index=True)
    tipo: Mapped[str] = mapped_column(String(8))  # SERVICO | MATERIAL
    servico_id: Mapped[int | None] = mapped_column(ForeignKey("srv_catalogo.id"))
    produto_id: Mapped[int | None] = mapped_column(ForeignKey("produtos.id"))
    descricao: Mapped[str] = mapped_column(String(120))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    preco_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    total: Mapped[Decimal] = mapped_column(Numeric(15, 2))


# ---- técnicos e agenda (ERP-0284) ---------------------------------------------------------------------

class Tecnico(Timestamped, Base):
    __tablename__ = "srv_tecnicos"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    nome: Mapped[str] = mapped_column(String(120))
    funcionario_id: Mapped[int | None] = mapped_column(ForeignKey("funcionarios.id"))
    telefone: Mapped[str | None] = mapped_column(String(30))
    regiao_ufs: Mapped[str] = mapped_column(String(80), default="")  # "SP,RJ"; vazio = todas
    habilidades: Mapped[str] = mapped_column(String(255), default="")  # categorias do catálogo; vazio = todas
    jornada_inicio: Mapped[str] = mapped_column(String(5), default="08:00")
    jornada_fim: Mapped[str] = mapped_column(String(5), default="17:00")
    deslocamento_padrao_min: Mapped[int] = mapped_column(default=30)
    atende_fim_semana: Mapped[bool] = mapped_column(default=False)
    ativo: Mapped[bool] = mapped_column(default=True)
    local_id: Mapped[int | None] = mapped_column(ForeignKey("locais_estoque.id"))  # claude-2 — V10-SER-04: estoque em poder do técnico


class Visita(Timestamped, Base):
    __tablename__ = "srv_visitas"

    tecnico_id: Mapped[int] = mapped_column(ForeignKey("srv_tecnicos.id"), index=True)
    os_id: Mapped[int | None] = mapped_column(ForeignKey("srv_ordens.id"), index=True)
    cliente_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    endereco: Mapped[str | None] = mapped_column(String(255))
    uf: Mapped[str | None] = mapped_column(String(2))
    inicio: Mapped[datetime] = mapped_column(DateTime, index=True)
    fim: Mapped[datetime] = mapped_column(DateTime)
    deslocamento_min: Mapped[int] = mapped_column(default=0)
    estado: Mapped[str] = mapped_column(String(10), default="AGENDADA")  # AGENDADA | REALIZADA | CANCELADA
    observacao: Mapped[str | None] = mapped_column(String(255))


# ---- ordem de serviço (ERP-0283) ------------------------------------------------------------------------

class OrdemServico(Timestamped, Base):
    __tablename__ = "srv_ordens"
    __table_args__ = (UniqueConstraint("filial_id", "numero", name="uq_srv_os_numero"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    tipo: Mapped[str] = mapped_column(String(10), default="AVULSA")  # AVULSA | GARANTIA | CONTRATO | ORCAMENTO
    cliente_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    chamado_id: Mapped[int | None] = mapped_column(ForeignKey("srv_chamados.id"), index=True)
    orcamento_id: Mapped[int | None] = mapped_column(ForeignKey("srv_orcamentos.id"))
    servico_id: Mapped[int | None] = mapped_column(ForeignKey("srv_catalogo.id"))
    em_garantia: Mapped[bool] = mapped_column(default=False)
    garantia_id: Mapped[int | None] = mapped_column(ForeignKey("srv_garantias.id"))
    endereco: Mapped[str | None] = mapped_column(String(255))
    uf: Mapped[str | None] = mapped_column(String(2))
    descricao_escopo: Mapped[str] = mapped_column(Text)
    tecnico_id: Mapped[int | None] = mapped_column(ForeignKey("srv_tecnicos.id"))
    agendamento_inicio: Mapped[datetime | None] = mapped_column(DateTime)
    agendamento_fim: Mapped[datetime | None] = mapped_column(DateTime)
    local_id: Mapped[int | None] = mapped_column(ForeignKey("locais_estoque.id"))
    valor_previsto: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    # ABERTA | AGENDADA | EM_EXECUCAO | CONCLUIDA | ACEITA | FATURADA | ENCERRADA | CANCELADA
    estado: Mapped[str] = mapped_column(String(12), default="ABERTA", index=True)
    concluida_em: Mapped[datetime | None] = mapped_column(DateTime)
    responsavel_cliente: Mapped[str | None] = mapped_column(String(120))
    assinatura_aceite: Mapped[str | None] = mapped_column(Text)
    pendencias_aceite: Mapped[str | None] = mapped_column(String(500))
    observacao_cliente: Mapped[str | None] = mapped_column(String(500))
    aceite_em: Mapped[datetime | None] = mapped_column(DateTime)
    motivo_cancelamento: Mapped[str | None] = mapped_column(String(255))
    requisicao_falta_id: Mapped[int | None] = mapped_column()  # claude-2 — V10 AUT-013: requisição de compra da falta de peças

    atividades: Mapped[list["AtividadeOS"]] = relationship(
        cascade="all, delete-orphan", order_by="AtividadeOS.id", lazy="selectin")
    materiais: Mapped[list["MaterialOS"]] = relationship(
        cascade="all, delete-orphan", order_by="MaterialOS.id", lazy="selectin")


class AtividadeOS(Base):
    __tablename__ = "srv_os_atividades"

    id: Mapped[int] = mapped_column(primary_key=True)
    os_id: Mapped[int] = mapped_column(ForeignKey("srv_ordens.id", ondelete="CASCADE"), index=True)
    tarefa: Mapped[str] = mapped_column(String(160))
    responsavel: Mapped[str | None] = mapped_column(String(120))
    servico_id: Mapped[int | None] = mapped_column(ForeignKey("srv_catalogo.id"))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=1)  # unidades de cobrança (não hora)
    horas_previstas: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    horas_realizadas: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    preco_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)  # por hora ou por serviço
    concluida: Mapped[bool] = mapped_column(default=False)


class MaterialOS(Base):
    __tablename__ = "srv_os_materiais"

    id: Mapped[int] = mapped_column(primary_key=True)
    os_id: Mapped[int] = mapped_column(ForeignKey("srv_ordens.id", ondelete="CASCADE"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    quantidade_prevista: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    quantidade_consumida: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    quantidade_devolvida: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    custo_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    preco_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    cobrar: Mapped[bool] = mapped_column(default=True)
    # claude-2 — V10-SER-04: kit do técnico e peça substituta
    quantidade_kit: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)  # retirada para o estoque do técnico e ainda não consumida/devolvida
    quantidade_retirada_kit: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)  # total já levado no kit
    substitui_produto_id: Mapped[int | None] = mapped_column(ForeignKey("produtos.id"))
    motivo_substituicao: Mapped[str | None] = mapped_column(String(200))


# ---- execução e checklist (ERP-0285) ----------------------------------------------------------------------

class ExecucaoOS(Timestamped, Base):
    __tablename__ = "srv_execucoes"

    os_id: Mapped[int] = mapped_column(ForeignKey("srv_ordens.id"), index=True)
    tecnico_id: Mapped[int | None] = mapped_column(ForeignKey("srv_tecnicos.id"))
    checklist_id: Mapped[int | None] = mapped_column(ForeignKey("srv_checklists.id"))
    chegada: Mapped[datetime | None] = mapped_column(DateTime)
    saida: Mapped[datetime | None] = mapped_column(DateTime)
    horas: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    procedimentos: Mapped[str | None] = mapped_column(Text)
    medicoes: Mapped[str | None] = mapped_column(Text)
    fotos_antes: Mapped[str | None] = mapped_column(Text)
    fotos_depois: Mapped[str | None] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(String(12), default="EM_ANDAMENTO")  # EM_ANDAMENTO | CONCLUIDA

    itens: Mapped[list["ItemChecklistExecucao"]] = relationship(
        cascade="all, delete-orphan", order_by="ItemChecklistExecucao.id", lazy="selectin")


class ItemChecklistExecucao(Base):
    __tablename__ = "srv_execucao_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    execucao_id: Mapped[int] = mapped_column(ForeignKey("srv_execucoes.id", ondelete="CASCADE"), index=True)
    criterio: Mapped[str] = mapped_column(String(160))
    tipo: Mapped[str] = mapped_column(String(8), default="OK_NOK")  # OK_NOK | MEDICAO
    obrigatorio: Mapped[bool] = mapped_column(default=True)
    exige_evidencia: Mapped[bool] = mapped_column(default=False)
    minimo: Mapped[Decimal | None] = mapped_column(Numeric(15, 4))
    maximo: Mapped[Decimal | None] = mapped_column(Numeric(15, 4))
    unidade: Mapped[str | None] = mapped_column(String(10))
    valor_medido: Mapped[Decimal | None] = mapped_column(Numeric(15, 4))
    resultado: Mapped[str] = mapped_column(String(8), default="PENDENTE")  # PENDENTE | OK | NOK | NA
    evidencia: Mapped[str | None] = mapped_column(String(500))


# ---- faturamento (ERP-0287) ----------------------------------------------------------------------------------

class FaturamentoServico(Timestamped, Base):
    __tablename__ = "srv_faturamentos"
    __table_args__ = (UniqueConstraint("filial_id", "numero", name="uq_srv_faturamento_numero"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    os_id: Mapped[int] = mapped_column(ForeignKey("srv_ordens.id"), index=True)
    tomador_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    documento: Mapped[str] = mapped_column(String(6), default="NFSE")  # NFSE | RECIBO
    municipio_servico: Mapped[str] = mapped_column(String(7))
    codigo_servico: Mapped[str] = mapped_column(String(6))
    discriminacao: Mapped[str] = mapped_column(Text)
    condicao_pagamento_id: Mapped[int | None] = mapped_column(ForeignKey("condicoes_pagamento.id"))
    natureza_id: Mapped[int | None] = mapped_column(ForeignKey("naturezas_financeiras.id"))
    valor_servicos: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    desconto: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    aliquota_iss: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    valor_iss: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    iss_retido: Mapped[bool] = mapped_column(default=False)
    retencao_irrf: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    retencao_pis: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    retencao_cofins: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    retencao_csll: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    retencao_inss: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_liquido: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    estado: Mapped[str] = mapped_column(String(10), default="RASCUNHO", index=True)  # RASCUNHO|EMITIDO|REJEITADO|CANCELADO
    nfse_id: Mapped[int | None] = mapped_column(ForeignKey("fis_nfse.id"))
    titulos: Mapped[str] = mapped_column(Text, default="[]")  # ids dos títulos a receber
    motivo: Mapped[str | None] = mapped_column(String(255))
    emitido_em: Mapped[datetime | None] = mapped_column(DateTime)

    itens: Mapped[list["ItemFaturamento"]] = relationship(
        cascade="all, delete-orphan", order_by="ItemFaturamento.id", lazy="selectin")


class ItemFaturamento(Base):
    __tablename__ = "srv_faturamento_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    faturamento_id: Mapped[int] = mapped_column(ForeignKey("srv_faturamentos.id", ondelete="CASCADE"), index=True)
    descricao: Mapped[str] = mapped_column(String(160))
    servico_id: Mapped[int | None] = mapped_column(ForeignKey("srv_catalogo.id"))
    produto_id: Mapped[int | None] = mapped_column(ForeignKey("produtos.id"))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    valor_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    total: Mapped[Decimal] = mapped_column(Numeric(15, 2))


# ---- garantias (ERP-0288) --------------------------------------------------------------------------------------

class Garantia(Timestamped, Base):
    __tablename__ = "srv_garantias"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    os_id: Mapped[int | None] = mapped_column(index=True)  # OS de origem (sem FK: a OS aponta para a garantia)
    cliente_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    servico_id: Mapped[int | None] = mapped_column(ForeignKey("srv_catalogo.id"))
    produto_id: Mapped[int | None] = mapped_column(ForeignKey("produtos.id"))
    numero_serie: Mapped[str | None] = mapped_column(String(60), index=True)
    data_inicio: Mapped[date]
    prazo_dias: Mapped[int]
    data_fim: Mapped[date] = mapped_column(index=True)
    cobertura: Mapped[str] = mapped_column(Text)
    exclusoes: Mapped[str | None] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(String(10), default="ATIVA")  # ATIVA | CANCELADA
    motivo_cancelamento: Mapped[str | None] = mapped_column(String(255))

    ocorrencias: Mapped[list["OcorrenciaGarantia"]] = relationship(
        cascade="all, delete-orphan", order_by="OcorrenciaGarantia.id", lazy="selectin")


class OcorrenciaGarantia(Base):
    __tablename__ = "srv_garantia_ocorrencias"

    id: Mapped[int] = mapped_column(primary_key=True)
    garantia_id: Mapped[int] = mapped_column(ForeignKey("srv_garantias.id", ondelete="CASCADE"), index=True)
    data: Mapped[date]
    problema: Mapped[str] = mapped_column(String(500))
    decisao: Mapped[str] = mapped_column(String(12), default="EM_ANALISE")  # EM_ANALISE | COBERTA | NAO_COBERTA
    justificativa: Mapped[str | None] = mapped_column(String(500))
    chamado_id: Mapped[int | None] = mapped_column(ForeignKey("srv_chamados.id"))


# claude-2 — V10 pacote C2 (SER-02): pré-visita versionada da OS
class PreVisita(Base):
    """Checklist de pré-visita (acesso, elevador, cliente presente, obra apta): cada registro é uma versão."""
    __tablename__ = "srv_previsitas"

    id: Mapped[int] = mapped_column(primary_key=True)
    os_id: Mapped[int] = mapped_column(ForeignKey("srv_ordens.id"), index=True)
    versao: Mapped[int] = mapped_column(default=1)
    respostas: Mapped[list] = mapped_column(JSON, default=list)  # [{criterio, resposta SIM|NAO|NA, evidencia}]
    resultado: Mapped[str] = mapped_column(String(10))  # APROVADA | REPROVADA
    pendencias: Mapped[str | None] = mapped_column(String(500))
    registrado_por: Mapped[str | None] = mapped_column(String(120))
    criado_em: Mapped[datetime] = mapped_column(DateTime)


# claude-2 — V10 pacote C2
class PesquisaSatisfacao(Base):
    """Pesquisa de satisfação aberta no aceite da OS (V10-SER-05); a nota baixa vira alerta para a coordenação."""
    __tablename__ = "srv_pesquisas_satisfacao"

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    os_id: Mapped[int] = mapped_column(ForeignKey("srv_ordens.id"), unique=True)
    chamado_id: Mapped[int | None] = mapped_column(ForeignKey("srv_chamados.id"))
    cliente_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    estado: Mapped[str] = mapped_column(String(10), default="PENDENTE", index=True)  # PENDENTE | RESPONDIDA
    nota: Mapped[int | None] = mapped_column()  # 1 a 5
    comentario: Mapped[str | None] = mapped_column(String(500))
    criada_em: Mapped[datetime] = mapped_column(DateTime)
    respondida_em: Mapped[datetime | None] = mapped_column(DateTime)


class RelatorioOS(Base):
    """Relatório da OS: rascunho montado do que foi registrado e versões revisadas pelo técnico (AUT-014 / SER-03)."""
    __tablename__ = "srv_relatorios_os"

    id: Mapped[int] = mapped_column(primary_key=True)
    os_id: Mapped[int] = mapped_column(ForeignKey("srv_ordens.id"), index=True)
    versao: Mapped[int] = mapped_column(default=1)
    origem: Mapped[str] = mapped_column(String(12))  # RASCUNHO_AUTO | REVISADO | VOZ
    texto: Mapped[str] = mapped_column(Text)
    revisado_por: Mapped[str | None] = mapped_column(String(120))
    criado_em: Mapped[datetime] = mapped_column(DateTime)


class TarefaLiberacao(Base):
    """Tarefa de planejamento aberta pela liberação técnica da engenharia (F03): Serviços e Logística."""
    __tablename__ = "srv_tarefas_liberacao"

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    evento_id: Mapped[str] = mapped_column(String(60), index=True)  # event_id do envelope: idempotência
    setor: Mapped[str] = mapped_column(String(10))  # SERVICOS | LOGISTICA
    contrato: Mapped[str | None] = mapped_column(String(60))
    ambiente: Mapped[str | None] = mapped_column(String(120))
    revisao: Mapped[int | None] = mapped_column()
    descricao: Mapped[str] = mapped_column(String(300))
    estado: Mapped[str] = mapped_column(String(10), default="ABERTA", index=True)  # ABERTA | CONCLUIDA
    criada_em: Mapped[datetime] = mapped_column(DateTime)
    concluida_em: Mapped[datetime | None] = mapped_column(DateTime)
    concluida_por: Mapped[str | None] = mapped_column(String(120))
    __table_args__ = (UniqueConstraint("evento_id", "setor", name="uq_srv_tarefa_liberacao"),)


class AcaoOffline(Base):
    """Ação do técnico enviada pela fila offline: a chave do cliente garante que o reenvio não duplica (SER-03)."""
    __tablename__ = "srv_acoes_offline"

    id: Mapped[int] = mapped_column(primary_key=True)
    chave: Mapped[str] = mapped_column(String(80), unique=True)
    os_id: Mapped[int] = mapped_column(ForeignKey("srv_ordens.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(30))
    resultado: Mapped[str] = mapped_column(String(10))  # OK | ERRO
    detalhe: Mapped[str | None] = mapped_column(String(300))
    registrada_em: Mapped[datetime] = mapped_column(DateTime)
