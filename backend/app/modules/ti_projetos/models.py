"""Engenharia de Sistemas (claude-2, 03-04/12/2026) — Demand Management · ITSM · ALM · gestão ágil.

Segue o fluxo do Setor de Dados e Sistemas (PDF "Processo_dados_sistemas"): solicitação do usuário → classificação de
prioridade (extra alto, alto, médio, baixo) → backlog com fila equilibrada (1 · 2 · 1 · 3) → sprint Scrum de até 1 mês
(planejamento, sprint backlog, daily, desenvolvimento em 5 etapas, incremento, revisão, retrospectiva) → entrega.
Acrescenta o que a especificação de 04/12 pede: tipo × criticidade × urgência ×
prioridade, triagem técnica com decisão formal, Scrum + Kanban + fluxo emergencial com limite de WIP, requisitos e
rastreabilidade, qualidade (casos e execuções de teste, revisão de código), release, pós-implantação, base de
conhecimento, SLA dinâmico, capacidade, mudanças de escopo/prazo/orçamento, papéis e indicadores.

Reaproveita a administração técnica em vez de duplicar: incidentes (`adm_incidentes_ti`), problemas (`adm_problemas`),
mudanças (`adm_mudancas`), releases (`adm_releases`), suítes de teste (`adm_suites_teste`) e o CMDB
(`adm_itens_configuracao`). Departamentos vêm do RH (`departamentos`). Cada empresa vê só os próprios dados.
"""
from datetime import date, datetime

from sqlalchemy import (Boolean, Date, DateTime, Float, ForeignKey, LargeBinary, String, Text, UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, Timestamped

# ---- vocabulário ------------------------------------------------------------------------------------------------

CRITICIDADES = ("CRITICA", "ALTA", "MEDIA", "BAIXA")                 # tamanho do impacto
URGENCIAS = ("IMEDIATA", "ALTA", "PLANEJADA", "BAIXA")               # quanto tempo temos para agir
PRIORIDADES = ("EXTRA_ALTO", "ALTO", "MEDIO", "BAIXO")               # ordem de execução (classificação do PDF)
FLUXOS = ("SCRUM", "KANBAN", "EMERGENCIAL")
METODOS = ("SCRUM", "KANBAN", "HIBRIDO")

# demanda
D_ABERTA = "ABERTA"
D_AGUARDANDO_GESTOR = "AGUARDANDO_GESTOR"          # aprovação do gestor da área (quando o tipo exige)
D_AGUARDANDO_TRIAGEM = "AGUARDANDO_TRIAGEM"
D_EM_TRIAGEM = "EM_TRIAGEM"
D_AGUARDANDO_APROVACAO = "AGUARDANDO_APROVACAO"    # a triagem recomendou um projeto: quem aprova é o gestor de TI
D_AGUARDANDO_INFO = "AGUARDANDO_INFORMACOES"       # pausa o SLA
D_DEVOLVIDA = "DEVOLVIDA"                          # complementação pelo solicitante; pausa o SLA
D_EM_ESTUDO = "EM_ESTUDO"                          # aprovada para estudo técnico
D_EM_BACKLOG = "EM_BACKLOG"                        # aprovada para planejamento / vinculada a projeto
D_EM_EXECUCAO = "EM_EXECUCAO"
D_EM_HOMOLOGACAO = "EM_HOMOLOGACAO"
D_IMPLANTADA = "IMPLANTADA"                        # tudo publicado: começa o acompanhamento pós-implantação
D_CONCLUIDA = "CONCLUIDA"                          # o solicitante confirmou que resolveu
D_DUPLICADA = "DUPLICADA"
D_REJEITADA = "REJEITADA"
D_TRANSFORMADA = "TRANSFORMADA"
D_CANCELADA = "CANCELADA"
D_FECHADAS = (D_CONCLUIDA, D_DUPLICADA, D_REJEITADA, D_TRANSFORMADA, D_CANCELADA)
D_PAUSADAS = (D_AGUARDANDO_INFO, D_DEVOLVIDA)
DECISOES = ("APROVADA_PLANEJAMENTO", "APROVADA_ESTUDO", "AGUARDANDO_INFORMACOES", "DEVOLVIDA", "DUPLICADA",
            "REJEITADA", "TRANSFORMADA", "VINCULADA")

# projeto
PROPOSTO, EM_ANDAMENTO, EM_HOMOLOGACAO, PUBLICADO, ENCERRADO, SUSPENSO, CANCELADO = (
    "PROPOSTO", "EM_ANDAMENTO", "EM_HOMOLOGACAO", "PUBLICADO", "ENCERRADO", "SUSPENSO", "CANCELADO")

# item de trabalho — colunas canônicas do quadro (os rótulos e o WIP são configurados por projeto)
BACKLOG, PRONTO_FAZER, EM_DESENVOLVIMENTO, EM_REVISAO, EM_TESTES, ITEM_HOMOLOGACAO, PRONTO_PUBLICAR, ITEM_PUBLICADO = (
    "BACKLOG", "PRONTO_PARA_FAZER", "EM_DESENVOLVIMENTO", "EM_REVISAO", "EM_TESTES", "EM_HOMOLOGACAO",
    "PRONTO_PARA_PUBLICAR", "PUBLICADO")
ITEM_CANCELADO = "CANCELADO"
COLUNAS = (BACKLOG, PRONTO_FAZER, EM_DESENVOLVIMENTO, EM_REVISAO, EM_TESTES, ITEM_HOMOLOGACAO, PRONTO_PUBLICAR,
           ITEM_PUBLICADO)
FEITO = (PRONTO_PUBLICAR, ITEM_PUBLICADO)          # incremento pronto (Definição de Pronto cumprida e aceita)
TIPOS_ITEM = ("HISTORIA", "TAREFA", "SUBTAREFA", "BUG", "DEFEITO", "DIVIDA_TECNICA", "ESTUDO", "INCIDENTE")
PONTOS = (1, 2, 3, 5, 8, 13, 21)
ETAPAS_DEV = ("DISCUSSAO", "IMAGINAR", "CRIAR", "TESTAR", "COMPARTILHAR")  # as 5 etapas do desenvolvimento (PDF)

# sprint (iteração)
PLANEJADA, ITERACAO_ANDAMENTO, ITERACAO_ENCERRADA = "PLANEJADA", "EM_ANDAMENTO", "ENCERRADA"
CERIMONIAS = ("PLANEJAMENTO", "DAILY", "REVISAO", "RETROSPECTIVA")
PAPEIS_PROJETO = ("PO", "SCRUM_MASTER", "DEV", "QA", "TECH_LEAD", "ANALISTA")


# ---- configuração por empresa ------------------------------------------------------------------------------------

class ConfiguracaoTI(Timestamped, Base):
    """Política de capacidade (proporção do PDF), envelhecimento, WIP padrão, sprint e pós-implantação."""
    __tablename__ = "ti_configuracao"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), unique=True)
    proporcao_extra_alto: Mapped[int] = mapped_column(default=1)
    proporcao_alto: Mapped[int] = mapped_column(default=2)
    proporcao_medio: Mapped[int] = mapped_column(default=1)
    proporcao_baixo: Mapped[int] = mapped_column(default=3)
    envelhecimento_dias: Mapped[int] = mapped_column(default=30)  # a cada N dias esperando, sobe um nível na fila
    wip_padrao: Mapped[str] = mapped_column(Text, default='{"EM_DESENVOLVIMENTO": 5, "EM_REVISAO": 3, '
                                                         '"EM_TESTES": 3, "EM_HOMOLOGACAO": 5}')
    sprint_max_dias: Mapped[int] = mapped_column(default=31)  # Scrum: ciclo de até 1 mês
    dias_verificacao_pos: Mapped[int] = mapped_column(default=15)  # confirmar com o solicitante se resolveu
    definicao_pronto: Mapped[str] = mapped_column(Text, default=(
        "Critérios de aceite atendidos\nCódigo revisado por outra pessoa\nTestes passando\n"
        "Documentação atualizada\nSem informação sensível em código ou log"))


class TipoDemanda(Timestamped, Base):
    """Tipo de demanda e o fluxo que ele segue (configurável): Scrum, Kanban ou emergencial; aprovação do gestor
    da área, aprovação automática por regra e se é restrito a quem tem a permissão."""
    __tablename__ = "ti_tipos_demanda"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    nome: Mapped[str] = mapped_column(String(80))
    ajuda: Mapped[str | None] = mapped_column(String(300))  # texto para o solicitante escolher sem saber engenharia
    fluxo: Mapped[str] = mapped_column(String(12), default="KANBAN")
    restrito: Mapped[bool] = mapped_column(default=False)
    exige_gestor_area: Mapped[bool] = mapped_column(default=False)
    aprovacao_automatica: Mapped[bool] = mapped_column(default=False)
    criticidade_max_automatica: Mapped[str] = mapped_column(String(8), default="MEDIA")  # até esta, aprova sozinha
    gera_incidente: Mapped[bool] = mapped_column(default=False)  # registra também o incidente na administração
    ativo: Mapped[bool] = mapped_column(default=True)
    ordem: Mapped[int] = mapped_column(default=0)


class RegraSLA(Timestamped, Base):
    """SLA dinâmico: primeira resposta e solução por criticidade, opcionalmente por tipo (o específico vence)."""
    __tablename__ = "ti_sla"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    tipo_codigo: Mapped[str | None] = mapped_column(String(20))
    criticidade: Mapped[str] = mapped_column(String(8))
    primeira_resposta_horas: Mapped[int]
    solucao_horas: Mapped[int | None]  # vazio: o prazo é o compromisso da triagem (trabalho planejado)


# ---- portfólio ---------------------------------------------------------------------------------------------------

class ProdutoTI(Timestamped, Base):
    """Produto ou sistema mantido pelo setor (ERP, app, integração, automação), ligado ao CMDB."""
    __tablename__ = "ti_produtos"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    nome: Mapped[str] = mapped_column(String(120))
    descricao: Mapped[str | None] = mapped_column(Text)
    dono_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))  # Product Owner
    tech_lead_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    item_configuracao_id: Mapped[int | None] = mapped_column(ForeignKey("adm_itens_configuracao.id"))
    repositorio_url: Mapped[str | None] = mapped_column(String(300))
    meta_produto: Mapped[str | None] = mapped_column(Text)  # Product Goal
    status: Mapped[str] = mapped_column(String(14), default="ATIVO")  # EM_CONSTRUCAO | ATIVO | DESCONTINUADO


class ProjetoTI(Timestamped, Base):
    """Projeto ou sistema da Engenharia de Sistemas, com método, equipe, prazo, orçamento e aprovação do gestor de TI."""
    __tablename__ = "ti_projetos"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20), index=True)  # PTI-AAAA-NNN
    nome: Mapped[str] = mapped_column(String(150))
    objetivo: Mapped[str] = mapped_column(Text)
    produto_id: Mapped[int | None] = mapped_column(ForeignKey("ti_produtos.id"), index=True)
    categoria: Mapped[str] = mapped_column(String(12), default="PROJETO")  # PROJETO | INICIATIVA | SUSTENTACAO
    metodo: Mapped[str] = mapped_column(String(8), default="SCRUM")
    modulo_erp: Mapped[str | None] = mapped_column(String(14))
    patrocinador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))  # dono do resultado na área
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))  # gestor do projeto no TI
    po_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    scrum_master_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    tech_lead_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    inicio: Mapped[date | None] = mapped_column(Date)
    previsao_fim: Mapped[date | None] = mapped_column(Date)
    orcamento_horas: Mapped[int | None] = mapped_column()
    exige_revisao_codigo: Mapped[bool] = mapped_column(default=True)
    exige_testes: Mapped[bool] = mapped_column(default=True)
    definicao_pronto: Mapped[str | None] = mapped_column(Text)  # vazio: a da empresa
    colunas: Mapped[str | None] = mapped_column(Text)  # JSON {status: {"rotulo": .., "wip": n}}
    status: Mapped[str] = mapped_column(String(14), default=PROPOSTO, index=True)
    encerrado_em: Mapped[datetime | None] = mapped_column(DateTime)
    observacao: Mapped[str | None] = mapped_column(Text)
    # aprovação do projeto pelo gestor de TI (04/12/2026); sem ela o projeto proposto não anda
    aprovado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_em: Mapped[datetime | None] = mapped_column(DateTime)
    parecer_aprovacao: Mapped[str | None] = mapped_column(Text)


class MembroProjeto(Base):
    """Papel de cada pessoa no projeto (uma pessoa pode acumular papéis) e a capacidade semanal em horas."""
    __tablename__ = "ti_membros"
    __table_args__ = (UniqueConstraint("projeto_id", "usuario_id", "papel"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    projeto_id: Mapped[int] = mapped_column(ForeignKey("ti_projetos.id", ondelete="CASCADE"), index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    papel: Mapped[str] = mapped_column(String(14))
    horas_semana: Mapped[int] = mapped_column(default=40)


class EpicoTI(Timestamped, Base):
    """Épico do projeto, que agrupa itens do backlog de uma mesma entrega grande."""
    __tablename__ = "ti_epicos"

    projeto_id: Mapped[int] = mapped_column(ForeignKey("ti_projetos.id", ondelete="CASCADE"), index=True)
    titulo: Mapped[str] = mapped_column(String(150))
    descricao: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10), default="ABERTO")  # ABERTO | CONCLUIDO | CANCELADO
    ordem: Mapped[int] = mapped_column(default=0)


class MudancaEscopo(Timestamped, Base):
    """Mudança de escopo, prazo ou orçamento técnico do projeto, com aprovação formal."""
    __tablename__ = "ti_mudancas_escopo"

    projeto_id: Mapped[int] = mapped_column(ForeignKey("ti_projetos.id", ondelete="CASCADE"), index=True)
    numero: Mapped[str] = mapped_column(String(20))
    tipo: Mapped[str] = mapped_column(String(10))  # ESCOPO | PRAZO | ORCAMENTO
    descricao: Mapped[str] = mapped_column(Text)
    valor_anterior: Mapped[str | None] = mapped_column(String(120))
    valor_novo: Mapped[str | None] = mapped_column(String(120))
    impacto: Mapped[str | None] = mapped_column(Text)
    justificativa: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10), default="SOLICITADA")  # SOLICITADA | APROVADA | REJEITADA
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    decidido_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    decidido_em: Mapped[datetime | None] = mapped_column(DateTime)
    parecer: Mapped[str | None] = mapped_column(Text)


# ---- demandas ----------------------------------------------------------------------------------------------------

class DemandaTI(Timestamped, Base):
    """Solicitação de qualquer setor: classificação em 4 dimensões, triagem com decisão formal, SLA e pós-implantação."""
    __tablename__ = "ti_demandas"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    numero: Mapped[str] = mapped_column(String(20), index=True)  # DEM-AAAA-NNNN
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    departamento_id: Mapped[int | None] = mapped_column(ForeignKey("departamentos.id"), index=True)
    area: Mapped[str] = mapped_column(String(80))  # texto livre (setor, loja)
    tipo_codigo: Mapped[str] = mapped_column(String(20), index=True)
    titulo: Mapped[str] = mapped_column(String(150))
    descricao: Mapped[str] = mapped_column(Text)
    resultado_esperado: Mapped[str | None] = mapped_column(Text)
    beneficio: Mapped[str | None] = mapped_column(Text)
    modulo_erp: Mapped[str | None] = mapped_column(String(14))
    sistema_origem: Mapped[str | None] = mapped_column(String(60))
    produto_id: Mapped[int | None] = mapped_column(ForeignKey("ti_produtos.id"))
    pessoas_afetadas: Mapped[int] = mapped_column(default=1)
    prazo_desejado: Mapped[date | None] = mapped_column(Date)
    # classificação (o solicitante sugere criticidade e urgência; a triagem confirma)
    criticidade: Mapped[str] = mapped_column(String(8), default="MEDIA")
    urgencia: Mapped[str] = mapped_column(String(9), default="PLANEJADA")
    impacto_negocio: Mapped[int] = mapped_column(default=3)  # 1 … 5
    risco: Mapped[int] = mapped_column(default=2)  # 1 … 5 (segurança, legal, operação)
    prioridade: Mapped[str | None] = mapped_column(String(10), index=True)
    prioridade_score: Mapped[float | None] = mapped_column(Float)
    prioridade_sugerida: Mapped[str | None] = mapped_column(String(10))
    justificativa_prioridade: Mapped[str | None] = mapped_column(Text)  # memória auditável da classificação
    classificado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    classificado_em: Mapped[datetime | None] = mapped_column(DateTime)
    # fluxo
    status: Mapped[str] = mapped_column(String(22), default=D_ABERTA, index=True)
    gestor_aprovador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    gestor_aprovado_em: Mapped[datetime | None] = mapped_column(DateTime)
    gestor_parecer: Mapped[str | None] = mapped_column(Text)
    triador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    triado_em: Mapped[datetime | None] = mapped_column(DateTime)
    decisao: Mapped[str | None] = mapped_column(String(24))
    parecer: Mapped[str | None] = mapped_column(Text)
    aprovada_automaticamente: Mapped[bool] = mapped_column(default=False)
    # decisão recomendada pela triagem que leva a projeto: espera o gestor de TI (JSON com os dados da decisão)
    pedido_aprovacao: Mapped[str | None] = mapped_column(Text)
    pedido_aprovacao_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    pedido_aprovacao_em: Mapped[datetime | None] = mapped_column(DateTime)
    aprovador_ti_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_ti_em: Mapped[datetime | None] = mapped_column(DateTime)
    parecer_aprovacao_ti: Mapped[str | None] = mapped_column(Text)
    # avaliação técnica da triagem
    av_problema_existe: Mapped[bool | None] = mapped_column(Boolean)
    av_sistema_existente: Mapped[str | None] = mapped_column(Text)
    av_corrigir_existente: Mapped[bool | None] = mapped_column(Boolean)
    av_nova_aplicacao: Mapped[bool | None] = mapped_column(Boolean)
    av_integracoes: Mapped[str | None] = mapped_column(Text)
    av_setores_afetados: Mapped[str | None] = mapped_column(Text)
    av_custo_horas: Mapped[int | None] = mapped_column()
    av_riscos_seguranca: Mapped[str | None] = mapped_column(Text)
    av_dependencias: Mapped[str | None] = mapped_column(Text)
    av_beneficio: Mapped[str | None] = mapped_column(Text)
    # ligações
    duplicada_de_id: Mapped[int | None] = mapped_column(ForeignKey("ti_demandas.id"))
    transformada_em_id: Mapped[int | None] = mapped_column(ForeignKey("ti_demandas.id"))
    origem_id: Mapped[int | None] = mapped_column(ForeignKey("ti_demandas.id"))  # veio de uma transformação
    projeto_id: Mapped[int | None] = mapped_column(ForeignKey("ti_projetos.id"), index=True)
    incidente_id: Mapped[int | None] = mapped_column(ForeignKey("adm_incidentes_ti.id"))
    # SLA
    prazo_primeira_resposta: Mapped[datetime | None] = mapped_column(DateTime)
    primeira_resposta_em: Mapped[datetime | None] = mapped_column(DateTime)
    prazo_solucao: Mapped[datetime | None] = mapped_column(DateTime)
    prazo_compromisso: Mapped[date | None] = mapped_column(Date)  # data assumida na triagem (trabalho planejado)
    pausado_em: Mapped[datetime | None] = mapped_column(DateTime)
    horas_pausadas: Mapped[float] = mapped_column(Float, default=0)
    # encerramento
    implantada_em: Mapped[datetime | None] = mapped_column(DateTime)
    verificacao_prevista: Mapped[date | None] = mapped_column(Date)
    resolveu: Mapped[bool | None] = mapped_column(Boolean)
    verificacao_comentario: Mapped[str | None] = mapped_column(Text)
    satisfacao: Mapped[int | None] = mapped_column()  # 1 … 5
    satisfacao_comentario: Mapped[str | None] = mapped_column(Text)
    concluida_em: Mapped[datetime | None] = mapped_column(DateTime)
    reaberta_vezes: Mapped[int] = mapped_column(default=0)


class ObservadorDemanda(Base):
    """Quem acompanha a demanda (o solicitante de uma duplicada passa a acompanhar a original)."""
    __tablename__ = "ti_observadores"
    __table_args__ = (UniqueConstraint("demanda_id", "usuario_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    demanda_id: Mapped[int] = mapped_column(ForeignKey("ti_demandas.id", ondelete="CASCADE"), index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))


class ComentarioTI(Base):
    """Conversa na demanda ou no item. Comentário interno só o setor vê."""
    __tablename__ = "ti_comentarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    entidade: Mapped[str] = mapped_column(String(10))  # DEMANDA | ITEM | PROJETO
    entidade_id: Mapped[int] = mapped_column(index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    texto: Mapped[str] = mapped_column(Text)
    interno: Mapped[bool] = mapped_column(default=False)
    em: Mapped[datetime] = mapped_column(DateTime)


class AnexoTI(Base):
    """Arquivo anexado a uma demanda, item ou artigo da Engenharia de Sistemas."""
    __tablename__ = "ti_anexos"

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    entidade: Mapped[str] = mapped_column(String(12))  # DEMANDA | ITEM | ARTIGO
    entidade_id: Mapped[int] = mapped_column(index=True)
    nome: Mapped[str] = mapped_column(String(200))
    tipo: Mapped[str] = mapped_column(String(100))
    tamanho: Mapped[int]
    sha256: Mapped[str] = mapped_column(String(64))
    conteudo: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    enviado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    enviado_em: Mapped[datetime] = mapped_column(DateTime)


# ---- requisitos e itens de trabalho ------------------------------------------------------------------------------

class RequisitoTI(Timestamped, Base):
    """Requisito funcional ou não funcional de um projeto, ligado aos itens e aos testes (rastreabilidade)."""
    __tablename__ = "ti_requisitos"

    projeto_id: Mapped[int] = mapped_column(ForeignKey("ti_projetos.id", ondelete="CASCADE"), index=True)
    epico_id: Mapped[int | None] = mapped_column(ForeignKey("ti_epicos.id"))
    demanda_id: Mapped[int | None] = mapped_column(ForeignKey("ti_demandas.id"))
    codigo: Mapped[str] = mapped_column(String(20))  # REQ-NNN
    tipo: Mapped[str] = mapped_column(String(14))  # FUNCIONAL | NAO_FUNCIONAL | REGRA_NEGOCIO | PERMISSAO | SEGURANCA
    titulo: Mapped[str] = mapped_column(String(150))
    descricao: Mapped[str] = mapped_column(Text)
    prioridade: Mapped[str] = mapped_column(String(8), default="DEVE")  # DEVE | DEVERIA | PODERIA (MoSCoW)
    status: Mapped[str] = mapped_column(String(12), default="RASCUNHO")
    # RASCUNHO | APROVADO | IMPLEMENTADO | VALIDADO | DESCARTADO
    aprovado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class ItemTI(Timestamped, Base):
    """Item de trabalho (história, tarefa, subtarefa, bug, defeito, dívida técnica, estudo, incidente)."""
    __tablename__ = "ti_itens"

    projeto_id: Mapped[int] = mapped_column(ForeignKey("ti_projetos.id", ondelete="CASCADE"), index=True)
    demanda_id: Mapped[int | None] = mapped_column(ForeignKey("ti_demandas.id"), index=True)
    epico_id: Mapped[int | None] = mapped_column(ForeignKey("ti_epicos.id"))
    pai_id: Mapped[int | None] = mapped_column(ForeignKey("ti_itens.id"))
    iteracao_id: Mapped[int | None] = mapped_column(ForeignKey("ti_iteracoes.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(14), default="HISTORIA")
    titulo: Mapped[str] = mapped_column(String(150))
    descricao: Mapped[str | None] = mapped_column(Text)
    criterios_aceite: Mapped[str | None] = mapped_column(Text)
    prioridade: Mapped[str] = mapped_column(String(10), default="MEDIO")  # nível da fila (herda da demanda)
    prioridade_score: Mapped[float] = mapped_column(Float, default=0)
    emergencial: Mapped[bool] = mapped_column(default=False)  # fura a fila e o WIP, com registro
    origem_defeito: Mapped[str | None] = mapped_column(String(16))  # TESTE | POS_IMPLANTACAO | REVISAO
    esforco: Mapped[int | None] = mapped_column()  # pontos
    estimativa_horas: Mapped[float | None] = mapped_column(Float)
    ordem: Mapped[int] = mapped_column(default=0)
    status: Mapped[str] = mapped_column(String(22), default=BACKLOG, index=True)
    etapa_dev: Mapped[str | None] = mapped_column(String(12))  # DISCUSSAO … COMPARTILHAR
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    bloqueado: Mapped[bool] = mapped_column(default=False)
    motivo_bloqueio: Mapped[str | None] = mapped_column(String(300))
    bloqueado_em: Mapped[datetime | None] = mapped_column(DateTime)
    pronto_confirmado: Mapped[str | None] = mapped_column(Text)  # JSON: linhas da Definição de Pronto conferidas
    suite_teste_id: Mapped[int | None] = mapped_column(ForeignKey("adm_suites_teste.id"))
    mudanca_id: Mapped[int | None] = mapped_column(ForeignKey("adm_mudancas.id"))
    release_id: Mapped[int | None] = mapped_column(ForeignKey("adm_releases.id"))
    aceito_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aceito_em: Mapped[datetime | None] = mapped_column(DateTime)
    parecer_aceite: Mapped[str | None] = mapped_column(Text)
    homologacao_dispensada: Mapped[str | None] = mapped_column(String(300))  # emergencial: justificativa
    iniciado_em: Mapped[datetime | None] = mapped_column(DateTime)  # entrou em desenvolvimento (cycle time)
    publicado_em: Mapped[datetime | None] = mapped_column(DateTime)


class ItemRequisito(Base):
    """Rastreabilidade: o item implementa o requisito."""
    __tablename__ = "ti_item_requisitos"
    __table_args__ = (UniqueConstraint("item_id", "requisito_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("ti_itens.id", ondelete="CASCADE"), index=True)
    requisito_id: Mapped[int] = mapped_column(ForeignKey("ti_requisitos.id", ondelete="CASCADE"), index=True)


class DependenciaTI(Base):
    """O item só começa quando o outro (de qualquer projeto da empresa) estiver pronto."""
    __tablename__ = "ti_dependencias"
    __table_args__ = (UniqueConstraint("item_id", "depende_de_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("ti_itens.id", ondelete="CASCADE"), index=True)
    depende_de_id: Mapped[int] = mapped_column(ForeignKey("ti_itens.id", ondelete="CASCADE"), index=True)


class ApontamentoTI(Base):
    """Horas trabalhadas (capacidade planejada × realizada)."""
    __tablename__ = "ti_apontamentos"

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    item_id: Mapped[int | None] = mapped_column(ForeignKey("ti_itens.id", ondelete="CASCADE"), index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    data: Mapped[date] = mapped_column(Date, index=True)
    horas: Mapped[float] = mapped_column(Float)
    atividade: Mapped[str] = mapped_column(String(14), default="DESENVOLVIMENTO")
    # DESENVOLVIMENTO | REUNIAO | ESTUDO | SUPORTE
    descricao: Mapped[str | None] = mapped_column(String(300))


class RevisaoCodigo(Base):
    """Revisão de código de um item, com quem revisa, se aprovou e o comentário."""
    __tablename__ = "ti_revisoes_codigo"

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("ti_itens.id", ondelete="CASCADE"), index=True)
    repositorio: Mapped[str | None] = mapped_column(String(200))
    branch: Mapped[str | None] = mapped_column(String(120))
    pull_request: Mapped[str | None] = mapped_column(String(300))
    commit: Mapped[str | None] = mapped_column(String(64))
    autor_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    revisor_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    status: Mapped[str] = mapped_column(String(22), default="PENDENTE")  # PENDENTE | APROVADA | ALTERACOES_SOLICITADAS
    comentario: Mapped[str | None] = mapped_column(Text)
    solicitada_em: Mapped[datetime] = mapped_column(DateTime)
    revisada_em: Mapped[datetime | None] = mapped_column(DateTime)


# ---- qualidade ---------------------------------------------------------------------------------------------------

class CasoTesteTI(Timestamped, Base):
    """Caso de teste de um requisito ou item, com passos e resultado esperado."""
    __tablename__ = "ti_casos_teste"

    projeto_id: Mapped[int] = mapped_column(ForeignKey("ti_projetos.id", ondelete="CASCADE"), index=True)
    requisito_id: Mapped[int | None] = mapped_column(ForeignKey("ti_requisitos.id"))
    item_id: Mapped[int | None] = mapped_column(ForeignKey("ti_itens.id"))
    codigo: Mapped[str] = mapped_column(String(20))  # CT-NNN
    titulo: Mapped[str] = mapped_column(String(150))
    tipo: Mapped[str] = mapped_column(String(12), default="ACEITE")
    # UNITARIO | INTEGRACAO | REGRESSAO | SEGURANCA | ACEITE | DESEMPENHO
    pre_condicoes: Mapped[str | None] = mapped_column(Text)
    passos: Mapped[str] = mapped_column(Text)
    resultado_esperado: Mapped[str] = mapped_column(Text)
    automatizado: Mapped[bool] = mapped_column(default=False)
    ativo: Mapped[bool] = mapped_column(default=True)


class ExecucaoTeste(Base):
    """Execução de um caso de teste, com resultado (passou, falhou, bloqueado), quem executou e evidência."""
    __tablename__ = "ti_execucoes_teste"

    id: Mapped[int] = mapped_column(primary_key=True)
    caso_id: Mapped[int] = mapped_column(ForeignKey("ti_casos_teste.id", ondelete="CASCADE"), index=True)
    item_id: Mapped[int | None] = mapped_column(ForeignKey("ti_itens.id"), index=True)
    versao: Mapped[str | None] = mapped_column(String(40))
    resultado: Mapped[str] = mapped_column(String(10))  # PASSOU | FALHOU | BLOQUEADO
    observacao: Mapped[str | None] = mapped_column(Text)
    evidencia: Mapped[str | None] = mapped_column(String(300))
    defeito_id: Mapped[int | None] = mapped_column(ForeignKey("ti_itens.id"))
    executado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    executado_em: Mapped[datetime] = mapped_column(DateTime)


# ---- sprints e cerimônias ----------------------------------------------------------------------------------------

class IteracaoTI(Timestamped, Base):
    """Sprint (Scrum, até 1 mês) — meta, capacidade e resultado."""
    __tablename__ = "ti_iteracoes"

    projeto_id: Mapped[int] = mapped_column(ForeignKey("ti_projetos.id", ondelete="CASCADE"), index=True)
    nome: Mapped[str] = mapped_column(String(80))
    objetivo: Mapped[str | None] = mapped_column(String(300))  # Meta da Sprint
    inicio: Mapped[date] = mapped_column(Date)
    fim: Mapped[date] = mapped_column(Date)
    capacidade_pontos: Mapped[int | None] = mapped_column()
    capacidade_horas: Mapped[float | None] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(12), default=PLANEJADA, index=True)
    encerrada_em: Mapped[datetime | None] = mapped_column(DateTime)
    meta_atingida: Mapped[bool | None] = mapped_column(Boolean)
    pontos_comprometidos: Mapped[int | None] = mapped_column()
    pontos_entregues: Mapped[int | None] = mapped_column()


class CerimoniaTI(Timestamped, Base):
    """Cerimônia ágil registrada (planejamento, daily, revisão ou retrospectiva), com duração e anotações."""
    __tablename__ = "ti_cerimonias"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    projeto_id: Mapped[int | None] = mapped_column(ForeignKey("ti_projetos.id", ondelete="CASCADE"), index=True)
    iteracao_id: Mapped[int | None] = mapped_column(ForeignKey("ti_iteracoes.id", ondelete="CASCADE"), index=True)
    tipo: Mapped[str] = mapped_column(String(22))
    data: Mapped[date] = mapped_column(Date)
    duracao_min: Mapped[int]
    participantes: Mapped[str | None] = mapped_column(Text)
    notas: Mapped[str | None] = mapped_column(Text)
    impedimentos: Mapped[str | None] = mapped_column(Text)
    registrado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))


class AcaoMelhoria(Timestamped, Base):
    """Melhoria definida na retrospectiva (acompanhada até concluir)."""
    __tablename__ = "ti_acoes_melhoria"

    cerimonia_id: Mapped[int] = mapped_column(ForeignKey("ti_cerimonias.id", ondelete="CASCADE"), index=True)
    descricao: Mapped[str] = mapped_column(String(300))
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    prazo: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(10), default="ABERTA")  # ABERTA | CONCLUIDA | CANCELADA


# ---- conhecimento ------------------------------------------------------------------------------------------------

class ArtigoConhecimento(Timestamped, Base):
    """Base de conhecimento: solução de problema recorrente, procedimento, como usar."""
    __tablename__ = "ti_artigos"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))  # KB-NNNN
    titulo: Mapped[str] = mapped_column(String(150))
    categoria: Mapped[str] = mapped_column(String(14), default="SOLUCAO")  # SOLUCAO | PROCEDIMENTO | COMO_USAR | ERRO_CONHECIDO
    sintomas: Mapped[str | None] = mapped_column(Text)
    causa: Mapped[str | None] = mapped_column(Text)
    solucao: Mapped[str] = mapped_column(Text)
    tags: Mapped[str | None] = mapped_column(String(200))
    produto_id: Mapped[int | None] = mapped_column(ForeignKey("ti_produtos.id"))
    problema_id: Mapped[int | None] = mapped_column(ForeignKey("adm_problemas.id"))
    demanda_id: Mapped[int | None] = mapped_column(ForeignKey("ti_demandas.id"))
    publico: Mapped[bool] = mapped_column(default=False)  # aparece para todos no portal
    status: Mapped[str] = mapped_column(String(10), default="RASCUNHO")  # RASCUNHO | PUBLICADO | ARQUIVADO
    autor_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    util_sim: Mapped[int] = mapped_column(default=0)
    util_nao: Mapped[int] = mapped_column(default=0)


# ---- trilha ------------------------------------------------------------------------------------------------------

class HistoricoTI(Base):
    """Trilha de cada mudança de etapa, com quem moveu e o comentário (os campos também vão à auditoria geral)."""
    __tablename__ = "ti_historico"

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    entidade: Mapped[str] = mapped_column(String(12))  # DEMANDA | PROJETO | ITEM | ITERACAO | MUDANCA
    entidade_id: Mapped[int] = mapped_column(index=True)
    de: Mapped[str | None] = mapped_column(String(24))
    para: Mapped[str] = mapped_column(String(24))
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    em: Mapped[datetime] = mapped_column(DateTime)
    comentario: Mapped[str | None] = mapped_column(Text)
