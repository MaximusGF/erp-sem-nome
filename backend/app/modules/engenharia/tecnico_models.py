"""Engenharia — briefing (16-02), desenvolvimento técnico (16-05), revisões (16-06, IJPX-006) e aceite (16-11).

Ambiente com medição aprovada → desenvolvimento → revisão N submetida (congelada) → apontamentos → devolução →
revisão N+1 (diff) → aprovação presa ao hash do documento → liberação (technical_revision_released) → aceite do
cliente separado do aceite técnico → mudança depois do aceite abre nova revisão sem apagar a anterior.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, LargeBinary, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped


class BriefingEngenharia(Timestamped, Base):
    __tablename__ = "eng_briefings"

    contrato_id: Mapped[int] = mapped_column(ForeignKey("eng_contratos.id"), index=True)
    numero: Mapped[int] = mapped_column(default=1)  # versão do briefing
    estilo: Mapped[str] = mapped_column(String(120))
    moradores: Mapped[str] = mapped_column(Text)  # quem usa os ambientes, rotina, necessidades especiais
    necessidades: Mapped[str] = mapped_column(Text)
    restricoes: Mapped[str | None] = mapped_column(Text)
    orcamento_referencia: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    prazo_desejado: Mapped[date | None]
    stakeholders: Mapped[list] = mapped_column(JSON, default=list)  # [{nome, papel, contato, decisor}]
    status: Mapped[str] = mapped_column(String(11), default="RASCUNHO")  # RASCUNHO | APROVADO | SUBSTITUIDO
    aprovado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_em: Mapped[datetime | None] = mapped_column(DateTime)
    evidencia_aprovacao: Mapped[str | None] = mapped_column(Text)
    criado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    versao: Mapped[int] = mapped_column(default=1)

    __mapper_args__ = {"version_id_col": versao}


class DesenvolvimentoTecnico(Timestamped, Base):
    __tablename__ = "eng_desenvolvimentos"

    contrato_id: Mapped[int] = mapped_column(ForeignKey("eng_contratos.id"), index=True)
    ambiente_id: Mapped[int] = mapped_column(ForeignKey("eng_ambientes.id"), index=True)
    briefing_id: Mapped[int] = mapped_column(ForeignKey("eng_briefings.id"))
    projetista_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    status: Mapped[str] = mapped_column(String(18), default="EM_DESENVOLVIMENTO", index=True)
    # EM_DESENVOLVIMENTO | EM_CONFERENCIA | REVISAO_REQUERIDA | APROVADO | LIBERADO | AGUARDANDO_ACEITE | ACEITO | CANCELADO
    revisao_atual: Mapped[int] = mapped_column(default=0)
    aprovada_numero: Mapped[int | None]
    aprovada_hash: Mapped[str | None] = mapped_column(String(64))
    liberado_em: Mapped[datetime | None] = mapped_column(DateTime)
    liberado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    entregue_em: Mapped[datetime | None] = mapped_column(DateTime)
    aceito_em: Mapped[datetime | None] = mapped_column(DateTime)
    aceite_cliente_nome: Mapped[str | None] = mapped_column(String(120))
    aceite_evidencia: Mapped[str | None] = mapped_column(Text)
    aceite_registrado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    ressalvas: Mapped[list] = mapped_column(JSON, default=list)
    motivo: Mapped[str | None] = mapped_column(Text)
    versao: Mapped[int] = mapped_column(default=1)

    revisoes: Mapped[list["RevisaoEngenharia"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                            order_by="RevisaoEngenharia.numero")
    pendencias: Mapped[list["PendenciaTecnica"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                                order_by="PendenciaTecnica.id")

    __mapper_args__ = {"version_id_col": versao}


class RevisaoEngenharia(Base):
    """technical_reviews: revisão N. Submetida, não muda mais (documento, itens e hash congelados)."""
    __tablename__ = "eng_revisoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    desenvolvimento_id: Mapped[int] = mapped_column(ForeignKey("eng_desenvolvimentos.id", ondelete="CASCADE"), index=True)
    numero: Mapped[int]
    versao_descritivo: Mapped[str | None] = mapped_column(String(120))
    motivo: Mapped[str | None] = mapped_column(Text)  # por que esta revisão existe (correção, mudança após aceite)
    documento_nome: Mapped[str | None] = mapped_column(String(200))
    documento_tipo: Mapped[str | None] = mapped_column(String(100))
    documento_tamanho: Mapped[int | None]
    documento_sha256: Mapped[str | None] = mapped_column(String(64))
    documento: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    itens: Mapped[list] = mapped_column(JSON, default=list)
    # [{codigo, descricao, material, acabamento, largura_mm, altura_mm, profundidade_mm, eletrica, observacao}]
    autor_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    status: Mapped[str] = mapped_column(String(10), default="ELABORACAO")  # ELABORACAO | SUBMETIDA | DEVOLVIDA | APROVADA | SUPERADA
    submetida_em: Mapped[datetime | None] = mapped_column(DateTime)
    revisor_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    decidida_em: Mapped[datetime | None] = mapped_column(DateTime)
    parecer: Mapped[str | None] = mapped_column(Text)
    hash_aprovado: Mapped[str | None] = mapped_column(String(64))

    apontamentos: Mapped[list["ApontamentoRevisao"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                                    order_by="ApontamentoRevisao.id")


class ApontamentoRevisao(Base):
    __tablename__ = "eng_apontamentos"

    id: Mapped[int] = mapped_column(primary_key=True)
    revisao_id: Mapped[int] = mapped_column(ForeignKey("eng_revisoes.id", ondelete="CASCADE"), index=True)
    item: Mapped[str] = mapped_column(String(120))
    gravidade: Mapped[str] = mapped_column(String(8))  # CRITICA | MAIOR | MENOR
    localizacao: Mapped[str] = mapped_column(String(150))
    descricao: Mapped[str] = mapped_column(Text)
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    estado: Mapped[str] = mapped_column(String(15), default="ABERTO")  # ABERTO | CORRIGIDO | ACEITO_RESSALVA
    tratativa: Mapped[str | None] = mapped_column(Text)
    tratado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    tratado_em: Mapped[datetime | None] = mapped_column(DateTime)
    registrado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    registrado_em: Mapped[datetime] = mapped_column(DateTime)


class PendenciaTecnica(Base):
    __tablename__ = "eng_pendencias_tecnicas"

    id: Mapped[int] = mapped_column(primary_key=True)
    desenvolvimento_id: Mapped[int] = mapped_column(ForeignKey("eng_desenvolvimentos.id", ondelete="CASCADE"), index=True)
    descricao: Mapped[str] = mapped_column(Text)
    prazo: Mapped[date]
    critica: Mapped[bool] = mapped_column(Boolean, default=False)
    estado: Mapped[str] = mapped_column(String(9), default="ABERTA")  # ABERTA | RESOLVIDA | CANCELADA
    evidencia: Mapped[str | None] = mapped_column(Text)
    registrada_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    registrada_em: Mapped[datetime] = mapped_column(DateTime)
    resolvida_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    resolvida_em: Mapped[datetime | None] = mapped_column(DateTime)
