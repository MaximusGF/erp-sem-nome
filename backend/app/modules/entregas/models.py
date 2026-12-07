"""Entregas por módulo — tabelas (claude-2 — 07/12/2026). Todas com `modulo` e `coligada_id` (dados por empresa)."""
from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, Timestamped

# situação do pedido
AGUARDANDO_GESTOR = "AGUARDANDO_GESTOR"        # gestor imediato de quem pediu (quando o tipo exige)
AGUARDANDO_TRIAGEM = "AGUARDANDO_TRIAGEM"
EM_TRIAGEM = "EM_TRIAGEM"
AGUARDANDO_APROVACAO = "AGUARDANDO_APROVACAO"  # gestor do setor (quando o tipo exige)
NA_FILA = "NA_FILA"                            # aprovado, no quadro, ainda não começou
EM_ANDAMENTO = "EM_ANDAMENTO"
AGUARDANDO_SOLICITANTE = "AGUARDANDO_SOLICITANTE"  # pausa o prazo
EM_VALIDACAO = "EM_VALIDACAO"                  # entregue; espera o aceite de quem pediu
CONCLUIDO = "CONCLUIDO"
REJEITADO, CANCELADO, DUPLICADO, ENCAMINHADO = "REJEITADO", "CANCELADO", "DUPLICADO", "ENCAMINHADO"
FECHADOS = (CONCLUIDO, REJEITADO, CANCELADO, DUPLICADO, ENCAMINHADO)
QUADRO = (NA_FILA, EM_ANDAMENTO, AGUARDANDO_SOLICITANTE, EM_VALIDACAO)
CRITICIDADES = ("CRITICA", "ALTA", "MEDIA", "BAIXA")
URGENCIAS = ("IMEDIATA", "ALTA", "PLANEJADA", "BAIXA")


class ConfiguracaoEntregas(Base):
    """Configuração das entregas de um setor na empresa, com limite em andamento, aceite automático e orientação."""
    __tablename__ = "ent_configuracao"
    __table_args__ = (UniqueConstraint("coligada_id", "modulo"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    modulo: Mapped[str] = mapped_column(String(12))
    wip_andamento: Mapped[int] = mapped_column(Integer, default=10)  # limite de pedidos em andamento ao mesmo tempo
    dias_aceite_automatico: Mapped[int] = mapped_column(Integer, default=5)  # sem resposta de quem pediu: concluído
    orientacao: Mapped[str | None] = mapped_column(Text)  # texto que aparece para quem vai pedir


class TipoEntrega(Base):
    """Tipo de pedido que um setor recebe, com campos, prazos de resposta e solução, checklist e quem aprova."""
    __tablename__ = "ent_tipos"
    __table_args__ = (UniqueConstraint("coligada_id", "modulo", "codigo"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    modulo: Mapped[str] = mapped_column(String(12), index=True)
    codigo: Mapped[str] = mapped_column(String(24))
    nome: Mapped[str] = mapped_column(String(80))
    ajuda: Mapped[str | None] = mapped_column(String(300))
    exige_gestor: Mapped[bool] = mapped_column(Boolean, default=False)     # gestor imediato de quem pede
    exige_aprovacao: Mapped[bool] = mapped_column(Boolean, default=False)  # gestor do setor
    sla_resposta_horas: Mapped[int] = mapped_column(Integer, default=8)
    sla_solucao_horas: Mapped[int] = mapped_column(Integer, default=72)
    campos: Mapped[list] = mapped_column(JSON, default=list)
    checklist: Mapped[list] = mapped_column(JSON, default=list)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    ordem: Mapped[int] = mapped_column(Integer, default=0)


class PedidoEntrega(Timestamped, Base):
    """Pedido de um colaborador a um setor, com triagem, aprovações, execução no quadro, entrega e aceite com nota."""
    __tablename__ = "ent_pedidos"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    modulo: Mapped[str] = mapped_column(String(12), index=True)
    numero: Mapped[str] = mapped_column(String(24), index=True)  # ENT-FIN-2026-0001
    tipo_codigo: Mapped[str] = mapped_column(String(24))
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    filial_id: Mapped[int | None] = mapped_column(ForeignKey("filiais.id"))
    area: Mapped[str | None] = mapped_column(String(80))
    titulo: Mapped[str] = mapped_column(String(150))
    descricao: Mapped[str] = mapped_column(Text)
    campos_valores: Mapped[dict] = mapped_column(JSON, default=dict)
    criticidade: Mapped[str] = mapped_column(String(8), default="MEDIA")
    urgencia: Mapped[str] = mapped_column(String(9), default="PLANEJADA")
    prioridade: Mapped[str] = mapped_column(String(10), default="MEDIA")  # URGENTE | ALTA | MEDIA | BAIXA
    prazo_desejado: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(24), index=True)
    # gestor imediato de quem pediu
    gestor_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    gestor_decidido_em: Mapped[datetime | None] = mapped_column(DateTime)
    gestor_parecer: Mapped[str | None] = mapped_column(Text)
    # triagem e aprovação do gestor do setor
    triador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    triado_em: Mapped[datetime | None] = mapped_column(DateTime)
    parecer: Mapped[str | None] = mapped_column(Text)
    aprovador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_em: Mapped[datetime | None] = mapped_column(DateTime)
    parecer_aprovacao: Mapped[str | None] = mapped_column(Text)
    duplicado_de_id: Mapped[int | None] = mapped_column(ForeignKey("ent_pedidos.id"))
    encaminhado_para_id: Mapped[int | None] = mapped_column(ForeignKey("ent_pedidos.id"))
    origem_id: Mapped[int | None] = mapped_column(ForeignKey("ent_pedidos.id"))
    # execução
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), index=True)
    iniciado_em: Mapped[datetime | None] = mapped_column(DateTime)
    checklist_feito: Mapped[list] = mapped_column(JSON, default=list)  # índices do checklist do tipo
    entrega_descricao: Mapped[str | None] = mapped_column(Text)
    entregue_em: Mapped[datetime | None] = mapped_column(DateTime)
    pergunta: Mapped[str | None] = mapped_column(Text)  # o que o setor perguntou a quem pediu
    status_antes_pausa: Mapped[str | None] = mapped_column(String(24))
    # aceite
    concluido_em: Mapped[datetime | None] = mapped_column(DateTime)
    satisfacao: Mapped[int | None] = mapped_column(Integer)
    comentario_aceite: Mapped[str | None] = mapped_column(Text)
    aceite_automatico: Mapped[bool] = mapped_column(Boolean, default=False)
    reaberto_vezes: Mapped[int] = mapped_column(Integer, default=0)
    # prazos (horas úteis não; corridas, como o SLA do portal de serviços)
    prazo_resposta: Mapped[datetime | None] = mapped_column(DateTime)
    prazo_solucao: Mapped[datetime | None] = mapped_column(DateTime)
    primeira_resposta_em: Mapped[datetime | None] = mapped_column(DateTime)
    pausado_em: Mapped[datetime | None] = mapped_column(DateTime)
    servico_portal_id: Mapped[int | None] = mapped_column()  # aberto pelo catálogo do Portal de serviços


class ComentarioEntrega(Base):
    """Conversa do pedido ao setor; o comentário interno só o setor vê."""
    __tablename__ = "ent_comentarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    pedido_id: Mapped[int] = mapped_column(ForeignKey("ent_pedidos.id", ondelete="CASCADE"), index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    texto: Mapped[str] = mapped_column(Text)
    interno: Mapped[bool] = mapped_column(Boolean, default=False)  # só o setor vê
    em: Mapped[datetime] = mapped_column(DateTime)


class HistoricoEntrega(Base):
    """Histórico de situação do pedido ao setor, com de, para, quem e quando."""
    __tablename__ = "ent_historico"

    id: Mapped[int] = mapped_column(primary_key=True)
    pedido_id: Mapped[int] = mapped_column(ForeignKey("ent_pedidos.id", ondelete="CASCADE"), index=True)
    de: Mapped[str | None] = mapped_column(String(24))
    para: Mapped[str] = mapped_column(String(24))
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    em: Mapped[datetime] = mapped_column(DateTime)
    comentario: Mapped[str | None] = mapped_column(Text)
