"""Central de Formalizações e Carteira de Vendas do Grupo IJP — multimarca, multiempresa e multissistema.

A estrutura segue o briefing: acima das vendas existe o **dossiê comercial do projeto** (cliente + obra +
arquiteto + ambientes), e abaixo dele uma **formalização por marca/empresa emitente**. O cliente tem uma
experiência única (One Stop Shop) sem misturar as obrigações jurídicas e fiscais de cada empresa do grupo.

Identificadores externos (Salesforce, Focco Lojas) ficam nas colunas `origem*` e na tabela de referências
do módulo de integrações, para que o mesmo cliente, orçamento, contrato ou título não vire dois registros.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped

# fluxos operacionais por linha de negócio (a matriz está em fluxos.py)
REVESTIMENTO, PLANEJADOS, MOBILIARIO, DECORACAO, METAIS, SOB_MEDIDA = (
    "REVESTIMENTO", "PLANEJADOS", "MOBILIARIO", "DECORACAO", "METAIS", "SOB_MEDIDA")

# estados da formalização (as filas do menu do briefing)
RASCUNHO, EM_CONFERENCIA, AGUARDANDO_DOCUMENTACAO, APROVACAO_COMERCIAL, APROVACAO_FINANCEIRA = (
    "RASCUNHO", "EM_CONFERENCIA", "AGUARDANDO_DOCUMENTACAO", "APROVACAO_COMERCIAL", "APROVACAO_FINANCEIRA")
AGUARDANDO_ASSINATURA, REVISAO_TECNICA, LIBERADA, EM_SUPRIMENTOS, EM_EXPEDICAO = (
    "AGUARDANDO_ASSINATURA", "REVISAO_TECNICA", "LIBERADA", "EM_SUPRIMENTOS", "EM_EXPEDICAO")
EM_ENTREGA, EM_MONTAGEM, CONCLUIDA, DEVOLVIDA, REPROVADA, CANCELADA, DISTRATADA = (
    "EM_ENTREGA", "EM_MONTAGEM", "CONCLUIDA", "DEVOLVIDA", "REPROVADA", "CANCELADA", "DISTRATADA")
ABERTAS = (RASCUNHO, EM_CONFERENCIA, AGUARDANDO_DOCUMENTACAO, APROVACAO_COMERCIAL, APROVACAO_FINANCEIRA,
           AGUARDANDO_ASSINATURA, REVISAO_TECNICA, LIBERADA, EM_SUPRIMENTOS, EM_EXPEDICAO, EM_ENTREGA,
           EM_MONTAGEM, DEVOLVIDA)
ENCERRADAS = (CONCLUIDA, REPROVADA, CANCELADA, DISTRATADA)

# de onde o item será atendido
ESTOQUE, ENCOMENDA, FABRICA, MOSTRUARIO, EXPOSICAO, SERVICO = (
    "ESTOQUE", "ENCOMENDA", "FABRICA", "MOSTRUARIO", "EXPOSICAO", "SERVICO")

# setores que podem ter pendência numa formalização
SETORES = ("COMERCIAL", "FINANCEIRO", "CREDITO", "ESTOQUE", "COMPRAS", "FISCAL", "REVISAO_TECNICA",
           "LOGISTICA", "MONTAGEM", "POS_VENDA", "CADASTRO", "INTEGRACAO")

ORIGENS = ("MANUAL", "SALESFORCE", "FOCCO", "OUTRO")


class Marca(Timestamped, Base):
    """Marca do grupo (Portobello, Bontempo, Artefacto, Smart Design, Vallvé, Hunter Douglas…).

    O fluxo define o caminho operacional padrão; as colunas `exige_*` permitem ajustar marca a marca sem
    mexer em código, porque duas marcas do mesmo segmento podem operar diferente.
    """
    __tablename__ = "cml_marcas"
    __table_args__ = (UniqueConstraint("codigo"),)

    codigo: Mapped[str] = mapped_column(String(20), index=True)
    nome: Mapped[str] = mapped_column(String(80))
    fluxo: Mapped[str] = mapped_column(String(12), default=MOBILIARIO)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)  # empresa emitente padrão
    fornecedor_padrao_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    sistema_origem: Mapped[str] = mapped_column(String(12), default="MANUAL")  # SALESFORCE | FOCCO | MANUAL
    # ajustes do fluxo (vazio = usa o padrão do fluxo em fluxos.py)
    exige_ambientes: Mapped[bool | None]
    exige_medicao: Mapped[bool | None]
    exige_revisao_tecnica: Mapped[bool | None]
    exige_montagem: Mapped[bool | None]
    exige_instalacao: Mapped[bool | None]
    exige_conferencia_lote: Mapped[bool | None]
    exige_medidas_item: Mapped[bool | None]
    exige_custo_para_margem: Mapped[bool | None]
    entrada_antes_da_compra: Mapped[bool | None]
    permite_mostruario: Mapped[bool | None]
    margem_minima: Mapped[Decimal | None] = mapped_column(Numeric(7, 4))
    ativo: Mapped[bool] = mapped_column(default=True)


class Loja(Timestamped, Base):
    """Ponto de venda. Pertence a uma filial (CNPJ) e pode operar mais de uma marca."""
    __tablename__ = "cml_lojas"
    __table_args__ = (UniqueConstraint("codigo"),)

    codigo: Mapped[str] = mapped_column(String(20), index=True)
    nome: Mapped[str] = mapped_column(String(80))
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    endereco: Mapped[str | None] = mapped_column(String(200))
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    ativo: Mapped[bool] = mapped_column(default=True)


class DossieProjeto(Timestamped, Base):
    """Dossiê comercial do projeto: o vínculo acima das formalizações (One Stop Shop)."""
    __tablename__ = "cml_dossies"
    __table_args__ = (UniqueConstraint("codigo"),)
    # claude-2 — decisão de 27/11 (PT09): empresa dona; vazio = do grupo (antigos, até o administrador distribuir).
    # Também enxergam o dossiê as empresas que têm formalização nele — cada uma só com as próprias formalizações.
    coligada_id: Mapped[int | None] = mapped_column(ForeignKey("coligadas.id"), index=True)

    codigo: Mapped[str] = mapped_column(String(24), index=True)  # IJP-2026-00125
    cliente_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    nome_projeto: Mapped[str] = mapped_column(String(150))
    tipo_projeto: Mapped[str] = mapped_column(String(20), default="RESIDENCIAL")  # RESIDENCIAL|CORPORATIVO|REFORMA
    endereco_obra: Mapped[str | None] = mapped_column(String(200))
    cidade: Mapped[str | None] = mapped_column(String(80))
    uf: Mapped[str | None] = mapped_column(String(2))
    arquiteto_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    responsavel_comercial_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    previsao_conclusao: Mapped[date | None]
    observacao: Mapped[str | None] = mapped_column(Text)
    origem: Mapped[str] = mapped_column(String(12), default="MANUAL")
    origem_externa_id: Mapped[str | None] = mapped_column(String(80), index=True)
    encerrado_em: Mapped[datetime | None] = mapped_column(DateTime)

    especificadores: Mapped[list["DossieEspecificador"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin")
    ambientes: Mapped[list["Ambiente"]] = relationship(
        cascade="all, delete-orphan", order_by="Ambiente.ordem", lazy="selectin")


class DossieEspecificador(Base):
    """Arquitetos e especificadores envolvidos no projeto (entram na comissão quando a política prevê)."""
    __tablename__ = "cml_dossie_especificadores"
    __table_args__ = (UniqueConstraint("dossie_id", "parceiro_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    dossie_id: Mapped[int] = mapped_column(ForeignKey("cml_dossies.id", ondelete="CASCADE"), index=True)
    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    papel: Mapped[str] = mapped_column(String(20), default="ESPECIFICADOR")  # ARQUITETO|ESPECIFICADOR|ENGENHEIRO
    percentual_indicado: Mapped[Decimal | None] = mapped_column(Numeric(7, 4))


class Ambiente(Base):
    """Ambiente da obra (cozinha, banheiro, varanda…). As formalizações apontam itens para ele."""
    __tablename__ = "cml_ambientes"

    id: Mapped[int] = mapped_column(primary_key=True)
    dossie_id: Mapped[int] = mapped_column(ForeignKey("cml_dossies.id", ondelete="CASCADE"), index=True)
    ordem: Mapped[int] = mapped_column(default=1)
    nome: Mapped[str] = mapped_column(String(80))
    area_m2: Mapped[Decimal | None] = mapped_column(Numeric(15, 4))
    marca_id: Mapped[int | None] = mapped_column(ForeignKey("cml_marcas.id"))
    situacao: Mapped[str] = mapped_column(String(14), default="EM_PROJETO")  # EM_PROJETO|APROVADO|REVISAO|ENTREGUE
    observacao: Mapped[str | None] = mapped_column(String(255))
    origem_externa_id: Mapped[str | None] = mapped_column(String(80))  # ambiente no Focco


class OrcamentoExterno(Timestamped, Base):
    """Orçamento recebido de Salesforce, Focco ou outro sistema, preservado como veio (ERP-0303 do briefing).

    A formalização nasce dele por cópia; a versão importada nunca é reescrita, para que a conferência possa
    comparar o que foi negociado lá fora com o que está sendo formalizado aqui.
    """
    __tablename__ = "cml_orcamentos_externos"
    __table_args__ = (UniqueConstraint("origem", "external_quote_id", "versao"),)

    origem: Mapped[str] = mapped_column(String(12), index=True)
    sistema_id: Mapped[int | None] = mapped_column(ForeignKey("int_sistemas.id"))
    external_quote_id: Mapped[str] = mapped_column(String(80), index=True)
    versao: Mapped[str] = mapped_column(String(20), default="1")
    external_account_id: Mapped[str | None] = mapped_column(String(80))
    external_opportunity_id: Mapped[str | None] = mapped_column(String(80))
    external_project_id: Mapped[str | None] = mapped_column(String(80))  # projeto no Focco
    cliente_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    marca_id: Mapped[int | None] = mapped_column(ForeignKey("cml_marcas.id"))
    vendedor_externo: Mapped[str | None] = mapped_column(String(120))
    valor_total: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    moeda: Mapped[str] = mapped_column(String(3), default="BRL")
    payload: Mapped[str] = mapped_column(Text)  # JSON original
    # SINCRONIZADO | PENDENTE | DIVERGENTE | ERRO
    sync_status: Mapped[str] = mapped_column(String(12), default="SINCRONIZADO")
    last_synced_at: Mapped[datetime] = mapped_column(DateTime)
    pendencias_cadastro: Mapped[str | None] = mapped_column(Text)  # o que falta cadastrar para formalizar
    formalizacao_id: Mapped[int | None]  # preenchido quando o rascunho é criado


class Formalizacao(Timestamped, Base):
    """A venda formalizada de **uma marca** por **uma empresa emitente**, dentro de um dossiê."""
    __tablename__ = "cml_formalizacoes"
    __table_args__ = (UniqueConstraint("coligada_id", "numero", "versao"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)  # empresa emitente
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    versao: Mapped[int] = mapped_column(default=1)
    dossie_id: Mapped[int] = mapped_column(ForeignKey("cml_dossies.id"), index=True)
    marca_id: Mapped[int] = mapped_column(ForeignKey("cml_marcas.id"), index=True)
    loja_id: Mapped[int | None] = mapped_column(ForeignKey("cml_lojas.id"))
    estado: Mapped[str] = mapped_column(String(24), default=RASCUNHO, index=True)
    # partes
    cliente_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    contratante_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    responsavel_financeiro_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    destinatario_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    vendedor_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    contato_obra: Mapped[str | None] = mapped_column(String(120))
    # origem
    origem: Mapped[str] = mapped_column(String(12), default="MANUAL")
    orcamento_externo_id: Mapped[int | None] = mapped_column(ForeignKey("cml_orcamentos_externos.id"))
    origem_externa_id: Mapped[str | None] = mapped_column(String(80), index=True)
    # V10 AUT-008: orçamento interno (CRM) aceito que originou a formalização, com o hash da versão travada
    orcamento_crm_id: Mapped[int | None] = mapped_column(ForeignKey("crm_orcamentos.id"), index=True)
    hash_orcamento: Mapped[str | None] = mapped_column(String(64))
    # condições comerciais
    tabela_preco_id: Mapped[int | None] = mapped_column(ForeignKey("tabelas_preco.id"))
    condicao_pagamento_id: Mapped[int | None] = mapped_column(ForeignKey("condicoes_pagamento.id"))
    valor_bruto: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_desconto: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_liquido: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_frete: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_entrada: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    parcelas: Mapped[int] = mapped_column(default=1)
    # custo e margem
    custo_total: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    tributos_estimados: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    comissao_estimada: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    margem_valor: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    margem_percentual: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)
    margem_aprovada_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    # contrato e liberações
    contrato_modelo: Mapped[str | None] = mapped_column(String(60))
    contrato_numero: Mapped[str | None] = mapped_column(String(40), index=True)
    contrato_origem: Mapped[str | None] = mapped_column(String(12))  # quem é o dono do contrato
    assinado_em: Mapped[date | None]
    assinantes: Mapped[str | None] = mapped_column(String(255))
    liberacao_comercial_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    liberacao_comercial_em: Mapped[datetime | None] = mapped_column(DateTime)
    liberacao_comercial_parecer: Mapped[str | None] = mapped_column(String(255))
    liberacao_financeira_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    liberacao_financeira_em: Mapped[datetime | None] = mapped_column(DateTime)
    liberacao_financeira_parecer: Mapped[str | None] = mapped_column(String(255))
    liberada_producao_em: Mapped[datetime | None] = mapped_column(DateTime)
    # execução
    movimento_id: Mapped[int | None] = mapped_column(ForeignKey("movimentos.id"))  # pedido de venda gerado
    pedido_compra_externo: Mapped[str | None] = mapped_column(String(40))
    previsao_entrega: Mapped[date | None]
    data_necessidade: Mapped[date | None]
    endereco_entrega: Mapped[str | None] = mapped_column(String(200))
    # encerramento
    motivo: Mapped[str | None] = mapped_column(String(255))
    formalizacao_origem_id: Mapped[int | None] = mapped_column(ForeignKey("cml_formalizacoes.id"))  # aditivo
    tipo_documento: Mapped[str] = mapped_column(String(14), default="VENDA")  # VENDA|ADITIVO|COMPLEMENTAR|DISTRATO
    enviada_em: Mapped[datetime | None] = mapped_column(DateTime)
    formalizada_em: Mapped[datetime | None] = mapped_column(DateTime)
    encerrada_em: Mapped[datetime | None] = mapped_column(DateTime)
    observacao: Mapped[str | None] = mapped_column(Text)

    itens: Mapped[list["FormalizacaoItem"]] = relationship(
        cascade="all, delete-orphan", order_by="FormalizacaoItem.item", lazy="selectin")
    participantes: Mapped[list["Participante"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin")
    eventos: Mapped[list["EventoFormalizacao"]] = relationship(
        cascade="all, delete-orphan", order_by="EventoFormalizacao.id", lazy="selectin")
    pendencias: Mapped[list["Pendencia"]] = relationship(
        cascade="all, delete-orphan", order_by="Pendencia.id", lazy="selectin")
    documentos: Mapped[list["DocumentoVinculado"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin")


class FormalizacaoItem(Base):
    """Item da venda, sempre ligado a um ambiente quando o fluxo trabalha por ambiente."""
    __tablename__ = "cml_formalizacao_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    formalizacao_id: Mapped[int] = mapped_column(ForeignKey("cml_formalizacoes.id", ondelete="CASCADE"),
                                                 index=True)
    item: Mapped[int]
    ambiente_id: Mapped[int | None] = mapped_column(ForeignKey("cml_ambientes.id"))
    produto_id: Mapped[int | None] = mapped_column(ForeignKey("produtos.id"))
    descricao: Mapped[str] = mapped_column(String(200))
    acabamento: Mapped[str | None] = mapped_column(String(80))
    unidade: Mapped[str] = mapped_column(String(6), default="UN")
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    # revestimentos: conferência de embalagem, lote e tonalidade
    quantidade_por_embalagem: Mapped[Decimal | None] = mapped_column(Numeric(15, 4))
    embalagens: Mapped[Decimal | None] = mapped_column(Numeric(15, 4))
    lote: Mapped[str | None] = mapped_column(String(30))
    tonalidade: Mapped[str | None] = mapped_column(String(30))
    # sob medida
    largura_cm: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    altura_cm: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    profundidade_cm: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    acionamento: Mapped[str | None] = mapped_column(String(40))
    medidas_aprovadas: Mapped[bool] = mapped_column(default=False)
    # preços e margem
    preco_tabela: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    desconto_percentual: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)
    preco_negociado: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    valor_total: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    custo_unitario: Mapped[Decimal | None] = mapped_column(Numeric(15, 4))
    tributos_estimados: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    frete_rateado: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    comissao_estimada: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    margem_valor: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    margem_percentual: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)
    # atendimento
    origem_atendimento: Mapped[str] = mapped_column(String(11), default=ESTOQUE)
    fornecedor_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    condicao_peca: Mapped[str | None] = mapped_column(String(40))  # mostruário: estado da peça
    autorizacao_mostruario: Mapped[str | None] = mapped_column(String(120))
    previsao_entrega: Mapped[date | None]
    quantidade_reservada: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    quantidade_comprada: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    quantidade_entregue: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    quantidade_aceita: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    quantidade_avariada: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    observacao: Mapped[str | None] = mapped_column(String(255))
    external_quote_line_id: Mapped[str | None] = mapped_column(String(80))


class Participante(Base):
    """Quem participa da venda e entra na comissão (vendedor, gerente, equipe, especificador)."""
    __tablename__ = "cml_participantes"

    id: Mapped[int] = mapped_column(primary_key=True)
    formalizacao_id: Mapped[int] = mapped_column(ForeignKey("cml_formalizacoes.id", ondelete="CASCADE"),
                                                 index=True)
    papel: Mapped[str] = mapped_column(String(14))  # VENDEDOR|GERENTE|EQUIPE|ESPECIFICADOR|ARQUITETO
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    parceiro_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    nome: Mapped[str] = mapped_column(String(120))
    percentual: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)
    base_calculo: Mapped[str] = mapped_column(String(16), default="VALOR_LIQUIDO")  # VALOR_LIQUIDO|MARGEM
    gatilho: Mapped[str] = mapped_column(String(14), default="FORMALIZACAO")  # FORMALIZACAO|RECEBIMENTO|ENTREGA
    valor_previsto: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_apurado: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    estado: Mapped[str] = mapped_column(String(10), default="PREVISTA")  # PREVISTA|APURADA|PAGA|ESTORNADA
    apurada_em: Mapped[datetime | None] = mapped_column(DateTime)
    observacao: Mapped[str | None] = mapped_column(String(255))


class PoliticaComissao(Timestamped, Base):
    """Política por marca e papel: percentual, base e o gatilho da apuração."""
    __tablename__ = "cml_politicas_comissao"
    __table_args__ = (UniqueConstraint("marca_id", "papel"),)

    marca_id: Mapped[int | None] = mapped_column(ForeignKey("cml_marcas.id"))  # vazio = todas
    papel: Mapped[str] = mapped_column(String(14))
    percentual: Mapped[Decimal] = mapped_column(Numeric(7, 4))
    base_calculo: Mapped[str] = mapped_column(String(16), default="VALOR_LIQUIDO")
    gatilho: Mapped[str] = mapped_column(String(14), default="FORMALIZACAO")
    margem_minima: Mapped[Decimal | None] = mapped_column(Numeric(7, 4))
    ativo: Mapped[bool] = mapped_column(default=True)


class Medicao(Timestamped, Base):
    """Medição em obra (sob medida, planejados): sem ela não se especifica nem se produz."""
    __tablename__ = "cml_medicoes"

    formalizacao_id: Mapped[int] = mapped_column(ForeignKey("cml_formalizacoes.id"), index=True)
    ambiente_id: Mapped[int | None] = mapped_column(ForeignKey("cml_ambientes.id"))
    data_prevista: Mapped[date | None]
    data_execucao: Mapped[date | None]
    responsavel: Mapped[str | None] = mapped_column(String(120))
    medidas: Mapped[str | None] = mapped_column(Text)  # JSON livre com as cotas
    situacao: Mapped[str] = mapped_column(String(10), default="PREVISTA")  # PREVISTA|EXECUTADA|APROVADA|REFEITA
    aprovada_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    observacao: Mapped[str | None] = mapped_column(String(255))


class RevisaoTecnica(Timestamped, Base):
    """Revisão de ambiente antes de liberar a fábrica (fluxo dos planejados / Focco Lojas).

    Divergência encontrada aqui pode exigir contrato complementar: é a regra que impede transformar todo
    contrato assinado em pedido de compra automático.
    """
    __tablename__ = "cml_revisoes_tecnicas"

    formalizacao_id: Mapped[int] = mapped_column(ForeignKey("cml_formalizacoes.id"), index=True)
    ambiente_id: Mapped[int | None] = mapped_column(ForeignKey("cml_ambientes.id"))
    revisor_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    data: Mapped[date | None]
    situacao: Mapped[str] = mapped_column(String(12), default="PENDENTE")  # PENDENTE|APROVADA|DIVERGENTE
    checklist: Mapped[str | None] = mapped_column(Text)
    divergencias: Mapped[str | None] = mapped_column(Text)
    exige_aditivo: Mapped[bool] = mapped_column(default=False)
    aditivo_id: Mapped[int | None] = mapped_column(ForeignKey("cml_formalizacoes.id"))
    valor_divergencia: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    observacao: Mapped[str | None] = mapped_column(String(255))


class Execucao(Timestamped, Base):
    """Agenda e execução de entrega, montagem, instalação e assistência, com aceite do cliente."""
    __tablename__ = "cml_execucoes"

    formalizacao_id: Mapped[int] = mapped_column(ForeignKey("cml_formalizacoes.id"), index=True)
    ambiente_id: Mapped[int | None] = mapped_column(ForeignKey("cml_ambientes.id"))
    tipo: Mapped[str] = mapped_column(String(12), index=True)  # ENTREGA|MONTAGEM|INSTALACAO|ASSISTENCIA|RETIRADA
    etapa: Mapped[int] = mapped_column(default=1)  # entrega por etapas
    data_prevista: Mapped[date | None]
    janela: Mapped[str | None] = mapped_column(String(40))  # manhã/tarde, horário combinado
    data_execucao: Mapped[date | None]
    prestador: Mapped[str | None] = mapped_column(String(120))
    transportadora_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    # AGENDADA | EXECUTADA | ACEITA | REAGENDADA | CANCELADA
    situacao: Mapped[str] = mapped_column(String(12), default="AGENDADA")
    aceite_cliente: Mapped[str | None] = mapped_column(String(120))
    aceite_em: Mapped[datetime | None] = mapped_column(DateTime)
    evidencia: Mapped[str | None] = mapped_column(String(255))
    ocorrencia: Mapped[str | None] = mapped_column(String(255))
    observacao: Mapped[str | None] = mapped_column(String(255))


class Pendencia(Base):
    """Pendência entre setores: quem recebeu, quando, o que decidiu e para quem devolveu."""
    __tablename__ = "cml_pendencias"

    id: Mapped[int] = mapped_column(primary_key=True)
    formalizacao_id: Mapped[int] = mapped_column(ForeignKey("cml_formalizacoes.id", ondelete="CASCADE"),
                                                 index=True)
    setor: Mapped[str] = mapped_column(String(16), index=True)
    tipo: Mapped[str] = mapped_column(String(40))
    descricao: Mapped[str] = mapped_column(String(255))
    proxima_acao: Mapped[str | None] = mapped_column(String(255))
    criticidade: Mapped[str] = mapped_column(String(8), default="MEDIA")  # BAIXA|MEDIA|ALTA|CRITICA
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    prazo: Mapped[date | None]
    # ABERTA | EM_ANDAMENTO | RESOLVIDA | CANCELADA
    estado: Mapped[str] = mapped_column(String(12), default="ABERTA", index=True)
    aberta_em: Mapped[datetime] = mapped_column(DateTime)
    assumida_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    assumida_em: Mapped[datetime | None] = mapped_column(DateTime)
    resolvida_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    resolvida_em: Mapped[datetime | None] = mapped_column(DateTime)
    resolucao: Mapped[str | None] = mapped_column(String(255))
    devolvida_para: Mapped[str | None] = mapped_column(String(16))


class DocumentoVinculado(Base):
    """Documento que a formalização aponta — criado aqui ou **pertencente a outro sistema**.

    É o que evita duplicar: se o Focco já gerou o contrato e os títulos, aqui fica o vínculo, com o dono
    (`sistema_dono`) e o identificador de lá, em vez de um segundo registro.
    """
    __tablename__ = "cml_documentos"
    __table_args__ = (UniqueConstraint("formalizacao_id", "tipo", "identificador"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    formalizacao_id: Mapped[int] = mapped_column(ForeignKey("cml_formalizacoes.id", ondelete="CASCADE"),
                                                 index=True)
    tipo: Mapped[str] = mapped_column(String(20), index=True)  # CONTRATO|TITULO|PEDIDO_COMPRA|NFE|MOVIMENTO|ORCAMENTO
    sistema_dono: Mapped[str] = mapped_column(String(12), default="ERP")  # ERP|FOCCO|SALESFORCE|OUTRO
    identificador: Mapped[str] = mapped_column(String(80))
    registro_id: Mapped[int | None]  # id interno quando o documento é nosso
    valor: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    data: Mapped[date | None]
    situacao: Mapped[str | None] = mapped_column(String(20))
    observacao: Mapped[str | None] = mapped_column(String(255))
    criado_em: Mapped[datetime] = mapped_column(DateTime)


class EventoFormalizacao(Base):
    """Trilha da formalização: estado anterior, ação, estado posterior, autor, setor e motivo."""
    __tablename__ = "cml_eventos"

    id: Mapped[int] = mapped_column(primary_key=True)
    formalizacao_id: Mapped[int] = mapped_column(ForeignKey("cml_formalizacoes.id", ondelete="CASCADE"),
                                                 index=True)
    data: Mapped[datetime] = mapped_column(DateTime)
    setor: Mapped[str] = mapped_column(String(16), default="COMERCIAL")
    acao: Mapped[str] = mapped_column(String(30))
    estado_anterior: Mapped[str | None] = mapped_column(String(24))
    estado_posterior: Mapped[str] = mapped_column(String(24))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    motivo: Mapped[str | None] = mapped_column(Text)
    visivel_cliente: Mapped[bool] = mapped_column(default=True)
