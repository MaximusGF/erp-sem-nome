"""Engenharia de projetos Bontempo: contrato → documentos e ambientes → vistoria/medição → passagem de pasta.

O fluxo anda em três ritmos ao mesmo tempo: por contrato, por solicitação de visita e por ambiente. Um contrato com
oito ambientes pode ter cinco aprovados, dois aguardando medição e um em revisão comercial.

Toda tabela de agregado tem `versao` (controle otimista: a gravação confere a versão lida pela tela).
"""
from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Integer, LargeBinary, Numeric, String, Text, Time, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped

# categorias de documento (as sete do processo)
CONTRATO_ASSINADO, CADERNO_VENDAS, FOLHAS_MEDICAO, LISTA_ELETROS, PROJETO_ELETRICO, PROJETO_HIDRAULICO, BANCADAS = (
    "CONTRATO_ASSINADO", "CADERNO_VENDAS", "FOLHAS_MEDICAO", "LISTA_ELETROS", "PROJETO_ELETRICO",
    "PROJETO_HIDRAULICO", "BANCADAS")
CATEGORIAS_DOCUMENTO = {
    CONTRATO_ASSINADO: "Contrato assinado", CADERNO_VENDAS: "Caderno de vendas assinado",
    FOLHAS_MEDICAO: "Folhas de medição", LISTA_ELETROS: "Lista de eletrodomésticos",
    PROJETO_ELETRICO: "Projeto elétrico complementar", PROJETO_HIDRAULICO: "Projeto hidráulico complementar",
    BANCADAS: "Detalhamento de bancadas",
}

# etapas e estados da solicitação de visita
VISTORIA, MEDICAO = "VISTORIA", "MEDICAO"
AGUARDANDO_GERENTE, AGUARDANDO_LIDER, CONFIRMADA, REAGENDADA, EM_EXECUCAO, CONCLUIDA, CANCELADA, RECUSADA = (
    "AGUARDANDO_GERENTE", "AGUARDANDO_LIDER", "CONFIRMADA", "REAGENDADA", "EM_EXECUCAO", "CONCLUIDA", "CANCELADA",
    "RECUSADA")
SOLICITACAO_ATIVA = (AGUARDANDO_GERENTE, AGUARDANDO_LIDER, CONFIRMADA, REAGENDADA, EM_EXECUCAO)
COMPLETA, PARCIAL, PENDENTES = "COMPLETA", "PARCIAL", "PENDENTES"

# resultado técnico por ambiente
CONFORME, NAO_CONFORME, PENDENTE, NAO_REALIZADO = "CONFORME", "NAO_CONFORME", "PENDENTE", "NAO_REALIZADO"

# situação técnica do ambiente (derivada dos fatos, gravada para filtrar e medir)
AMB_CADASTRADO, AMB_REVISAO_COMERCIAL, AMB_VISTORIA_APROVADA, AMB_NOVA_MEDICAO, AMB_APROVADO, AMB_PASSADO = (
    "CADASTRADO", "REVISAO_COMERCIAL", "VISTORIA_APROVADA", "NOVA_MEDICAO", "APROVADO", "PASSADO")

CATEGORIAS_REAGENDAMENTO = {
    "OBRA_NAO_LIBERADA": "Obra não liberada", "CLIENTE_INDISPONIVEL": "Cliente indisponível",
    "EQUIPE_SEM_DISPONIBILIDADE": "Equipe sem disponibilidade", "CONDICOES_ACESSO": "Condições de acesso",
    "DOCUMENTACAO_PENDENTE": "Documentação pendente", "CLIMA_SEGURANCA": "Clima ou segurança", "OUTRO": "Outro",
}
CATEGORIAS_ALTERACAO = {  # categoria: (descrição, a quem se atribui)
    "SOLICITACAO_CLIENTE": ("Solicitação do cliente", "Cliente"), "DIVERGENCIA_MEDIDA": ("Divergência de medida", "Medição"),
    "ERRO_PROJETO": ("Erro de projeto", "Projetista"), "CONDICAO_OBRA": ("Condição de obra", "Obra"),
    "AJUSTE_COMERCIAL": ("Ajuste comercial", "Comercial"), "OUTRO": ("Outro", "Outro"),
}
TIPOS_DESVIO = {
    "ANTECIPACAO_MEDICAO": "Antecipação de medição", "ANTECIPACAO_CONFERENCIA": "Antecipação de conferência",
    "ATENDIMENTO_PRIORITARIO": "Atendimento prioritário", "MEDICAO_FORA_CALENDARIO": "Medição fora do calendário",
    "EXCECAO_PRAZO": "Exceção de prazo", "OUTRO": "Outro motivo justificado",
    "LIBERACAO_ANTECIPADA": "Liberação antecipada de etapas", "PASSAGEM_PARCIAL": "Passagem parcial de pasta",
}
ETAPAS_DESVIO = ("MEDICAO", "CONFERENCIA", "AGENDA", "DOCUMENTACAO", "OUTRA")


class ConfiguracaoEngenharia(Base):
    """Parâmetros da agenda por empresa (o MASTER ajusta)."""
    __tablename__ = "eng_configuracoes"
    __table_args__ = (UniqueConstraint("coligada_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"))
    dias_regulares: Mapped[str] = mapped_column(String(20), default="0,1,2")  # weekday(): 0 = segunda
    capacidade_medicao: Mapped[int] = mapped_column(default=2)  # por conferente por dia
    capacidade_vistoria: Mapped[int] = mapped_column(default=2)
    antecedencia_dias_uteis: Mapped[int] = mapped_column(default=3)
    documentos_visita: Mapped[str] = mapped_column(String(200), default=f"{CONTRATO_ASSINADO},{CADERNO_VENDAS},{FOLHAS_MEDICAO}")
    emails_habilitados: Mapped[bool] = mapped_column(default=True)
    atualizado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    atualizado_em: Mapped[datetime | None] = mapped_column(DateTime)


class Projetista(Timestamped, Base):
    """Projetista do contrato (independente do cadastro de usuário)."""
    __tablename__ = "eng_projetistas"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    nome: Mapped[str] = mapped_column(String(120))
    email: Mapped[str | None] = mapped_column(String(160))
    ativo: Mapped[bool] = mapped_column(default=True)


class TipoEletro(Base):
    __tablename__ = "eng_tipos_eletro"
    __table_args__ = (UniqueConstraint("coligada_id", "nome"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    nome: Mapped[str] = mapped_column(String(80))
    ativo: Mapped[bool] = mapped_column(default=True)


class ItemChecklist(Base):
    """Requisito do checklist comercial (contrato em obra ou sem obra) — a gerência cria, ordena e desativa."""
    __tablename__ = "eng_checklist_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    contexto: Mapped[str] = mapped_column(String(10), index=True)  # EM_OBRA | SEM_OBRA
    descricao: Mapped[str] = mapped_column(String(200))
    ordem: Mapped[int] = mapped_column(default=1)
    ativo: Mapped[bool] = mapped_column(default=True)


class ContratoEngenharia(Timestamped, Base):
    """Cadastro comercial do contrato: cliente, responsáveis e condições da obra."""
    __tablename__ = "eng_contratos"
    __table_args__ = (UniqueConstraint("coligada_id", "numero_cadastro"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    numero_cadastro: Mapped[str] = mapped_column(String(20), index=True)  # gerado: ENG-2026-00001
    numero_contrato: Mapped[str | None] = mapped_column(String(40), index=True)  # único quando informado
    cliente_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    tipo_venda: Mapped[str] = mapped_column(String(8), default="NORMAL")  # NORMAL | FUTURA
    quantidade_ambientes: Mapped[int | None]
    consultor_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    projetista_id: Mapped[int | None] = mapped_column(ForeignKey("eng_projetistas.id"))
    especificador: Mapped[str | None] = mapped_column(String(120))
    em_obra: Mapped[bool]
    endereco_montagem: Mapped[str | None] = mapped_column(String(250))
    responsavel_obra: Mapped[str | None] = mapped_column(String(120))
    contato_obra: Mapped[str | None] = mapped_column(String(80))
    reaproveitamento: Mapped[str | None] = mapped_column(String(250))
    fechamento_outras_lojas: Mapped[str | None] = mapped_column(String(250))
    espessura_bancada: Mapped[str | None] = mapped_column(String(40))  # substitui o anexo de bancadas na completude
    observacao: Mapped[str | None] = mapped_column(Text)
    dossie_id: Mapped[int | None] = mapped_column(ForeignKey("cml_dossies.id"))  # vínculo opcional com o Comercial IJP
    # claude-2 — V10 pacote B (AUT-031 / V10-PROJ-01): formalização que originou o contrato (fonte comercial, só leitura)
    formalizacao_id: Mapped[int | None] = mapped_column(ForeignKey("cml_formalizacoes.id"), index=True)
    # liberação das etapas seguintes: INTEGRAL quando todos os ambientes estão aprovados; ANTECIPADA por decisão da gerência
    liberacao_etapas: Mapped[str | None] = mapped_column(String(10))
    liberacao_em: Mapped[datetime | None] = mapped_column(DateTime)
    # passagem de pasta: NAO_INICIADA | PARCIAL | AGENDADA | REALIZADA
    situacao_pasta: Mapped[str] = mapped_column(String(12), default="NAO_INICIADA")
    criado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    atualizado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    versao: Mapped[int] = mapped_column(default=1)

    ambientes: Mapped[list["AmbienteEngenharia"]] = relationship(
        cascade="all, delete-orphan", order_by="AmbienteEngenharia.ordem", lazy="selectin")
    __mapper_args__ = {"version_id_col": versao}


class DocumentoEngenharia(Base):
    """Anexo do contrato. Presença do arquivo ≠ validação de conteúdo (registrada à parte)."""
    __tablename__ = "eng_documentos"

    id: Mapped[int] = mapped_column(primary_key=True)
    contrato_id: Mapped[int] = mapped_column(ForeignKey("eng_contratos.id", ondelete="CASCADE"), index=True)
    categoria: Mapped[str] = mapped_column(String(20), index=True)
    nome: Mapped[str] = mapped_column(String(200))
    tipo: Mapped[str] = mapped_column(String(80))
    tamanho: Mapped[int]
    sha256: Mapped[str] = mapped_column(String(64))
    conteudo: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    enviado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    enviado_em: Mapped[datetime] = mapped_column(DateTime)
    validacao: Mapped[str] = mapped_column(String(10), default="PENDENTE")  # PENDENTE | VALIDADO | REJEITADO
    validado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    validado_em: Mapped[datetime | None] = mapped_column(DateTime)
    observacao_validacao: Mapped[str | None] = mapped_column(String(255))


class AmbienteEngenharia(Base):
    """Ambiente do contrato, com checklist comercial, aptidão e situação técnica própria."""
    __tablename__ = "eng_ambientes"

    id: Mapped[int] = mapped_column(primary_key=True)
    contrato_id: Mapped[int] = mapped_column(ForeignKey("eng_contratos.id", ondelete="CASCADE"), index=True)
    ordem: Mapped[int] = mapped_column(default=1)
    nome: Mapped[str] = mapped_column(String(80))
    valor: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    previsao: Mapped[date | None]
    observacao: Mapped[str | None] = mapped_column(Text)
    reaproveitamento: Mapped[str | None] = mapped_column(String(250))  # móveis, eletros e bancadas reaproveitados
    apto: Mapped[bool] = mapped_column(default=True)
    impedimentos: Mapped[str | None] = mapped_column(Text)  # requisitos respondidos "Não", um por linha
    situacao: Mapped[str] = mapped_column(String(18), default=AMB_CADASTRADO, index=True)
    solicitacao_ativa_id: Mapped[int | None] = mapped_column(index=True)  # eng_solicitacoes.id
    precisa_revisao: Mapped[bool] = mapped_column(default=False)  # não conformidade: o comercial revisa antes
    motivo_revisao: Mapped[str | None] = mapped_column(Text)
    vistoria_aprovada_em: Mapped[datetime | None] = mapped_column(DateTime)
    medicao_aprovada_em: Mapped[datetime | None] = mapped_column(DateTime)
    passado_em: Mapped[datetime | None] = mapped_column(DateTime)
    passagem_id: Mapped[int | None]  # eng_passagens.id do lote em que foi passado
    alterado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    alterado_em: Mapped[datetime | None] = mapped_column(DateTime)
    # claude-2 — V10 pacote B: ambiente do dossiê comercial (cml_ambientes) de onde este foi copiado
    ambiente_comercial_id: Mapped[int | None] = mapped_column(ForeignKey("cml_ambientes.id"), index=True)

    respostas: Mapped[list["RespostaChecklist"]] = relationship(cascade="all, delete-orphan", lazy="selectin")
    eletros: Mapped[list["EletroAmbiente"]] = relationship(cascade="all, delete-orphan", lazy="selectin")


class RespostaChecklist(Base):
    __tablename__ = "eng_ambiente_respostas"
    __table_args__ = (UniqueConstraint("ambiente_id", "item_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    ambiente_id: Mapped[int] = mapped_column(ForeignKey("eng_ambientes.id", ondelete="CASCADE"), index=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("eng_checklist_itens.id"))
    resposta: Mapped[str | None] = mapped_column(String(3))  # SIM | NAO | vazio (o checklist comercial é opcional)
    observacao: Mapped[str | None] = mapped_column(String(255))


class EletroAmbiente(Base):
    __tablename__ = "eng_ambiente_eletros"

    id: Mapped[int] = mapped_column(primary_key=True)
    ambiente_id: Mapped[int] = mapped_column(ForeignKey("eng_ambientes.id", ondelete="CASCADE"), index=True)
    tipo_eletro_id: Mapped[int] = mapped_column(ForeignKey("eng_tipos_eletro.id"))
    modelo: Mapped[str | None] = mapped_column(String(120))


class ReaberturaAmbiente(Base):
    """Reabertura de ambiente aprovado: guarda a aprovação anterior."""
    __tablename__ = "eng_reaberturas"

    id: Mapped[int] = mapped_column(primary_key=True)
    ambiente_id: Mapped[int] = mapped_column(ForeignKey("eng_ambientes.id", ondelete="CASCADE"), index=True)
    tipo: Mapped[str] = mapped_column(String(22))  # MEDICAO | VISTORIA_E_MEDICAO
    motivo: Mapped[str] = mapped_column(Text)
    situacao_anterior: Mapped[str] = mapped_column(String(18))
    vistoria_aprovada_em: Mapped[datetime | None] = mapped_column(DateTime)
    medicao_aprovada_em: Mapped[datetime | None] = mapped_column(DateTime)
    reaberto_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    reaberto_em: Mapped[datetime] = mapped_column(DateTime)


class SolicitacaoVisita(Timestamped, Base):
    """Pedido de vistoria ou medição para um conjunto de ambientes."""
    __tablename__ = "eng_solicitacoes"

    contrato_id: Mapped[int] = mapped_column(ForeignKey("eng_contratos.id"), index=True)
    numero: Mapped[str] = mapped_column(String(20), index=True)  # SOL-2026-00001
    etapa: Mapped[str] = mapped_column(String(10), index=True)  # VISTORIA | MEDICAO (a conferência pode converter)
    etapa_solicitada: Mapped[str] = mapped_column(String(10))
    tipo: Mapped[str] = mapped_column(String(10))  # COMPLETA | PARCIAL | PENDENTES
    estado: Mapped[str] = mapped_column(String(20), default=AGUARDANDO_LIDER, index=True)
    data_desejada: Mapped[date]
    hora_desejada: Mapped[time] = mapped_column(Time)
    data_confirmada: Mapped[date | None] = mapped_column(index=True)
    hora_confirmada: Mapped[time | None] = mapped_column(Time)
    conferente_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), index=True)
    # exceções que pedem a gerência
    excecao_parcial: Mapped[bool] = mapped_column(default=False)
    excecao_calendario: Mapped[bool] = mapped_column(default=False)
    excecao_antecedencia: Mapped[bool] = mapped_column(default=False)
    justificativa: Mapped[str | None] = mapped_column(Text)
    desvio_id: Mapped[int | None]  # eng_desvios.id que autoriza a exceção (autorização prévia)
    decisao_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    decisao_em: Mapped[datetime | None] = mapped_column(DateTime)
    parecer: Mapped[str | None] = mapped_column(Text)
    origem_id: Mapped[int | None] = mapped_column(ForeignKey("eng_solicitacoes.id"))  # "pendentes" de uma visita
    reagendamentos: Mapped[int] = mapped_column(default=0)
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    confirmada_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    iniciada_em: Mapped[datetime | None] = mapped_column(DateTime)
    concluida_em: Mapped[datetime | None] = mapped_column(DateTime)
    motivo_cancelamento: Mapped[str | None] = mapped_column(Text)
    observacao: Mapped[str | None] = mapped_column(Text)
    versao: Mapped[int] = mapped_column(default=1)

    ambientes: Mapped[list["SolicitacaoAmbiente"]] = relationship(cascade="all, delete-orphan", lazy="selectin")
    __mapper_args__ = {"version_id_col": versao}


class SolicitacaoAmbiente(Base):
    __tablename__ = "eng_solicitacao_ambientes"
    __table_args__ = (UniqueConstraint("solicitacao_id", "ambiente_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    solicitacao_id: Mapped[int] = mapped_column(ForeignKey("eng_solicitacoes.id", ondelete="CASCADE"), index=True)
    ambiente_id: Mapped[int] = mapped_column(ForeignKey("eng_ambientes.id"), index=True)


class Reagendamento(Base):
    """Remarcação: aplicada na hora, ou aguardando a gerência quando a nova data foge do calendário regular."""
    __tablename__ = "eng_reagendamentos"

    id: Mapped[int] = mapped_column(primary_key=True)
    solicitacao_id: Mapped[int] = mapped_column(ForeignKey("eng_solicitacoes.id", ondelete="CASCADE"), index=True)
    categoria: Mapped[str] = mapped_column(String(28))
    motivo: Mapped[str] = mapped_column(Text)
    data_anterior: Mapped[date | None]
    hora_anterior: Mapped[time | None] = mapped_column(Time)
    nova_data: Mapped[date]
    nova_hora: Mapped[time] = mapped_column(Time)
    conferente_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    situacao: Mapped[str] = mapped_column(String(18), default="APLICADO")  # APLICADO | AGUARDANDO_GERENTE | RECUSADO
    proposto_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    proposto_em: Mapped[datetime] = mapped_column(DateTime)
    decidido_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    decidido_em: Mapped[datetime | None] = mapped_column(DateTime)


class ExecucaoAmbiente(Base):
    """Registro técnico do conferente para um ambiente numa visita. Finalizado, não se reedita."""
    __tablename__ = "eng_execucoes"
    __table_args__ = (UniqueConstraint("solicitacao_id", "ambiente_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    solicitacao_id: Mapped[int] = mapped_column(ForeignKey("eng_solicitacoes.id"), index=True)
    ambiente_id: Mapped[int] = mapped_column(ForeignKey("eng_ambientes.id"), index=True)
    etapa: Mapped[str] = mapped_column(String(10))
    conferente_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    resultado: Mapped[str | None] = mapped_column(String(14))  # CONFORME | NAO_CONFORME | PENDENTE | NAO_REALIZADO
    motivo_nao_realizado: Mapped[str | None] = mapped_column(Text)
    pendencias: Mapped[str | None] = mapped_column(Text)
    pendencia_impeditiva: Mapped[bool] = mapped_column(default=False)
    observacao: Mapped[str | None] = mapped_column(Text)
    # acesso ao imóvel (obrigatório na medição realizada)
    acesso_tipo: Mapped[str | None] = mapped_column(String(20))  # CASA | APARTAMENTO | SALA_COMERCIAL | OUTRO
    acesso_pavimento: Mapped[str | None] = mapped_column(String(20))
    acesso_elevador: Mapped[bool | None]
    acesso_escada: Mapped[bool | None]
    acesso_porta_largura_mm: Mapped[int | None]
    acesso_observacao: Mapped[str | None] = mapped_column(String(255))
    finalizado_em: Mapped[datetime | None] = mapped_column(DateTime)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime)
    versao: Mapped[int] = mapped_column(default=1)

    itens: Mapped[list["ItemTecnico"]] = relationship(cascade="all, delete-orphan", lazy="selectin")
    medidas: Mapped[list["MedidaAmbiente"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                           order_by="MedidaAmbiente.ordem")
    arquivos: Mapped[list["ArquivoExecucao"]] = relationship(cascade="all, delete-orphan", lazy="selectin")
    __mapper_args__ = {"version_id_col": versao}


class ItemTecnico(Base):
    """Item do checklist técnico conferido na visita (Não exige motivo e foto)."""
    __tablename__ = "eng_execucao_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    execucao_id: Mapped[int] = mapped_column(ForeignKey("eng_execucoes.id", ondelete="CASCADE"), index=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("eng_checklist_itens.id"))
    resposta: Mapped[str | None] = mapped_column(String(3))  # SIM | NAO
    observacao: Mapped[str | None] = mapped_column(String(255))
    motivo_reprovacao: Mapped[str | None] = mapped_column(String(255))


class MedidaAmbiente(Base):
    """Linha de medida: título até 80 caracteres e valor em milímetros (até 30 por item)."""
    __tablename__ = "eng_medidas"

    id: Mapped[int] = mapped_column(primary_key=True)
    execucao_id: Mapped[int] = mapped_column(ForeignKey("eng_execucoes.id", ondelete="CASCADE"), index=True)
    item_id: Mapped[int | None] = mapped_column(ForeignKey("eng_checklist_itens.id"))  # medida complementar do item
    ordem: Mapped[int] = mapped_column(default=1)
    titulo: Mapped[str] = mapped_column(String(80))
    valor_mm: Mapped[Decimal] = mapped_column(Numeric(10, 1))
    chave: Mapped[str | None] = mapped_column(String(40), index=True)  # claude-2 — V10 B2 (AUT-033): id gerado no aparelho
    parede: Mapped[str | None] = mapped_column(String(40))  # parede, vão ou ponto medido


class ArquivoExecucao(Base):
    """Arquivo de medidas, foto ou vídeo da visita (foto pode ser de um item técnico)."""
    __tablename__ = "eng_execucao_arquivos"

    id: Mapped[int] = mapped_column(primary_key=True)
    execucao_id: Mapped[int] = mapped_column(ForeignKey("eng_execucoes.id", ondelete="CASCADE"), index=True)
    tipo: Mapped[str] = mapped_column(String(8))  # MEDIDAS | FOTO | VIDEO
    item_id: Mapped[int | None] = mapped_column(ForeignKey("eng_checklist_itens.id"))
    nome: Mapped[str] = mapped_column(String(200))
    mime: Mapped[str] = mapped_column(String(80))
    tamanho: Mapped[int]
    sha256: Mapped[str] = mapped_column(String(64))
    conteudo: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    enviado_em: Mapped[datetime] = mapped_column(DateTime)
    medida_chave: Mapped[str | None] = mapped_column(String(40), index=True)  # claude-2 — V10 B2 (AUT-033): foto ligada à medida


class Desvio(Timestamped, Base):
    """Exceção de processo autorizada pela gerência, com prazo, impacto e cumprimento."""
    __tablename__ = "eng_desvios"

    contrato_id: Mapped[int] = mapped_column(ForeignKey("eng_contratos.id"), index=True)
    numero: Mapped[str] = mapped_column(String(20), index=True)  # DSV-2026-00001
    tipo: Mapped[str] = mapped_column(String(26))
    motivo: Mapped[str] = mapped_column(Text)
    justificativa: Mapped[str] = mapped_column(Text)
    prioridade: Mapped[str] = mapped_column(String(8), default="MEDIA")  # MEDIA | ALTA | CRITICA
    prazo_normal: Mapped[date | None]
    prazo_especial: Mapped[date | None]
    dias_antecipados: Mapped[int | None]
    ambientes_afetados: Mapped[str | None] = mapped_column(Text)
    etapa_afetada: Mapped[str] = mapped_column(String(14), default="OUTRA")
    impacto_agenda: Mapped[str | None] = mapped_column(Text)
    fila_ultrapassada: Mapped[int] = mapped_column(default=0)  # quantas solicitações ficaram para trás
    impacto_avaliado: Mapped[bool] = mapped_column(default=False)
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    estado: Mapped[str] = mapped_column(String(12), default="ABERTO", index=True)  # ABERTO | CONCLUIDO | CANCELADO
    cumpriu_prazo: Mapped[bool | None]
    concluido_em: Mapped[datetime | None] = mapped_column(DateTime)
    criado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    versao: Mapped[int] = mapped_column(default=1)
    __mapper_args__ = {"version_id_col": versao}


class Liberacao(Timestamped, Base):
    """Pedido de liberação antecipada das próximas etapas (LIB), com o desvio que a acompanha."""
    __tablename__ = "eng_liberacoes"

    contrato_id: Mapped[int] = mapped_column(ForeignKey("eng_contratos.id"), index=True)
    numero: Mapped[str] = mapped_column(String(20))  # LIB-2026-00001
    aprovados: Mapped[str] = mapped_column(Text)  # nomes, no momento do pedido
    pendentes: Mapped[str] = mapped_column(Text)
    justificativa: Mapped[str] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(String(18), default=AGUARDANDO_GERENTE, index=True)  # APROVADA | RECUSADA
    desvio_id: Mapped[int | None] = mapped_column(ForeignKey("eng_desvios.id"))
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    decisao_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    decisao_em: Mapped[datetime | None] = mapped_column(DateTime)
    parecer: Mapped[str | None] = mapped_column(Text)


class PassagemPasta(Timestamped, Base):
    """Passagem de pasta para a conferência técnica: integral, ou em lote (parcial, com aprovação da gerência)."""
    __tablename__ = "eng_passagens"

    contrato_id: Mapped[int] = mapped_column(ForeignKey("eng_contratos.id"), index=True)
    numero: Mapped[str] = mapped_column(String(20))  # PAS-2026-00001
    tipo: Mapped[str] = mapped_column(String(8))  # INTEGRAL | PARCIAL
    # PARCIAL: AGUARDANDO_GERENTE → APROVADA → AGENDADA → REALIZADA; INTEGRAL: AGENDADA → REALIZADA
    estado: Mapped[str] = mapped_column(String(18), index=True)
    data_agendada: Mapped[date | None]
    observacao: Mapped[str | None] = mapped_column(Text)
    justificativa: Mapped[str | None] = mapped_column(Text)
    desvio_id: Mapped[int | None] = mapped_column(ForeignKey("eng_desvios.id"))
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    decisao_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    decisao_em: Mapped[datetime | None] = mapped_column(DateTime)
    parecer: Mapped[str | None] = mapped_column(Text)
    realizada_em: Mapped[datetime | None] = mapped_column(DateTime)
    realizada_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    versao: Mapped[int] = mapped_column(default=1)

    ambientes: Mapped[list["PassagemAmbiente"]] = relationship(cascade="all, delete-orphan", lazy="selectin")
    __mapper_args__ = {"version_id_col": versao}


class PassagemAmbiente(Base):
    __tablename__ = "eng_passagem_ambientes"
    __table_args__ = (UniqueConstraint("passagem_id", "ambiente_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    passagem_id: Mapped[int] = mapped_column(ForeignKey("eng_passagens.id", ondelete="CASCADE"), index=True)
    ambiente_id: Mapped[int] = mapped_column(ForeignKey("eng_ambientes.id"), index=True)


class AlteracaoProjeto(Timestamped, Base):
    """Mudança técnica em ambiente aprovado, depois da liberação das próximas etapas."""
    __tablename__ = "eng_alteracoes"

    contrato_id: Mapped[int] = mapped_column(ForeignKey("eng_contratos.id"), index=True)
    ambiente_id: Mapped[int] = mapped_column(ForeignKey("eng_ambientes.id"), index=True)
    data: Mapped[date]
    responsavel_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    perfil: Mapped[str] = mapped_column(String(12))
    categoria: Mapped[str] = mapped_column(String(22))
    responsabilidade: Mapped[str] = mapped_column(String(12))
    descricao: Mapped[str] = mapped_column(Text)
    evidencia: Mapped[str | None] = mapped_column(String(255))
    versao_anterior: Mapped[str] = mapped_column(String(20))
    versao_nova: Mapped[str] = mapped_column(String(20))
    impacto: Mapped[str | None] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(String(12), default="REGISTRADA", index=True)  # EM_ANALISE | APLICADA | DESCARTADA
    estado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    estado_em: Mapped[datetime | None] = mapped_column(DateTime)
    versao: Mapped[int] = mapped_column(default=1)
    __mapper_args__ = {"version_id_col": versao}


class EventoEngenharia(Base):
    """Histórico do contrato: o que aconteceu, quem fez, de qual entidade e com qual detalhe."""
    __tablename__ = "eng_eventos"

    id: Mapped[int] = mapped_column(primary_key=True)
    contrato_id: Mapped[int] = mapped_column(ForeignKey("eng_contratos.id"), index=True)
    data: Mapped[datetime] = mapped_column(DateTime, index=True)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    perfil: Mapped[str | None] = mapped_column(String(12))
    entidade: Mapped[str] = mapped_column(String(20))
    entidade_id: Mapped[int | None] = mapped_column(Integer)
    acao: Mapped[str] = mapped_column(String(40))
    detalhe: Mapped[str | None] = mapped_column(Text)


# claude-2 — V10 pacote B2 (AUT-033): envios feitos offline já aplicados (reenvio não duplica)
class EnvioOffline(Base):
    __tablename__ = "eng_envios_offline"
    __table_args__ = (UniqueConstraint("solicitacao_id", "chave_envio"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    solicitacao_id: Mapped[int] = mapped_column(ForeignKey("eng_solicitacoes.id"), index=True)
    ambiente_id: Mapped[int] = mapped_column(ForeignKey("eng_ambientes.id"))
    chave_envio: Mapped[str] = mapped_column(String(60))
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    recebido_em: Mapped[datetime] = mapped_column(DateTime)
    medidas_aplicadas: Mapped[int] = mapped_column(default=0)
