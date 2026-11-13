"""Agenda de entrega (V10-LOG-02, claude-2): proposta de slot por capacidade da equipe, prontidão da obra, confirmação
do cliente pelo portal e entrada da parada no roteiro.

Fluxo: pedido liberado -> `propor` sugere slots livres -> `criar` reserva (PROPOSTO, checa capacidade e aptidão do
ambiente na engenharia) -> cliente confirma (com quem vai receber) ou pede outra janela (slot liberado) ->
`incluir no roteiro` (CONFIRMADO, aptidão rechecada) vira a parada do roteiro com a janela do slot.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import ForeignKey, Numeric, String, Text, UniqueConstraint, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import ZERO, RegraNegocio, q
from app.database import Base, Timestamped, get_db
from app.modules.cadastros.models import Parceiro, Produto
from app.modules.core.service import proximo_numero
from app.modules.logistica import service
from app.modules.logistica.models import ParadaRoteiro, Roteiro
from app.modules.portal_cliente.contas import exigir_portal
from app.modules.seguranca.service import Contexto, perm

ENT = "LOG_AGENDA"
ATIVOS = ("PROPOSTO", "CONFIRMADO", "NO_ROTEIRO")  # ocupam o slot (OUTRA_JANELA e CANCELADO liberam)


class AgendaEquipe(Timestamped, Base):
    """Equipe de entrega/montagem com a jornada e a capacidade diária (uma entrega por slot)."""
    __tablename__ = "log_agenda_equipes"
    __table_args__ = (UniqueConstraint("filial_id", "nome", name="uq_log_agenda_equipe"),)

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    nome: Mapped[str] = mapped_column(String(80))
    hora_inicio: Mapped[str] = mapped_column(String(5), default="08:00")
    hora_fim: Mapped[str] = mapped_column(String(5), default="17:00")
    duracao_slot_min: Mapped[int] = mapped_column(default=120)
    capacidade_kg_dia: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=5000)
    ativa: Mapped[bool] = mapped_column(default=True)


class AgendamentoEntrega(Timestamped, Base):
    __tablename__ = "log_agendamentos"
    __table_args__ = (UniqueConstraint("filial_id", "numero", name="uq_log_agendamento"),)

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int]
    movimento_id: Mapped[int] = mapped_column(ForeignKey("movimentos.id"), index=True)
    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    contrato_id: Mapped[int | None] = mapped_column(ForeignKey("eng_contratos.id"))
    ambiente_id: Mapped[int | None] = mapped_column(ForeignKey("eng_ambientes.id"))
    equipe_id: Mapped[int] = mapped_column(ForeignKey("log_agenda_equipes.id"), index=True)
    data: Mapped[date] = mapped_column(index=True)
    slot_inicio: Mapped[str] = mapped_column(String(5))
    slot_fim: Mapped[str] = mapped_column(String(5))
    peso_kg: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    # PROPOSTO | CONFIRMADO | OUTRA_JANELA | NO_ROTEIRO | CANCELADO
    status: Mapped[str] = mapped_column(String(14), default="PROPOSTO", index=True)
    prontidao_ok: Mapped[bool] = mapped_column(default=True)
    prontidao_obs: Mapped[str | None] = mapped_column(Text)
    cliente_resposta: Mapped[str | None] = mapped_column(String(20))  # CONFIRMOU | PEDIU_OUTRA_JANELA
    cliente_resposta_em: Mapped[datetime | None]
    cliente_resposta_canal: Mapped[str | None] = mapped_column(String(10))  # PORTAL | TELEFONE | EMAIL
    responsavel_recebimento: Mapped[str | None] = mapped_column(String(120))  # cliente presente
    janela_sugerida: Mapped[str | None] = mapped_column(String(120))
    cliente_observacao: Mapped[str | None] = mapped_column(String(255))
    roteiro_id: Mapped[int | None] = mapped_column(ForeignKey("log_roteiros.id"))
    motivo_cancelamento: Mapped[str | None] = mapped_column(String(255))


# ---- regras ------------------------------------------------------------------------------------------------

def slots_da_equipe(e: AgendaEquipe) -> list[tuple[str, str]]:
    ini, fim, passo = service.minutos(e.hora_inicio), service.minutos(e.hora_fim), e.duracao_slot_min
    saida, t = [], ini
    while t + passo <= fim:
        saida.append((f"{t // 60:02d}:{t % 60:02d}", f"{(t + passo) // 60:02d}:{(t + passo) % 60:02d}"))
        t += passo
    return saida


def _peso_pedido(db: Session, m) -> Decimal:
    peso = ZERO
    for mi in m.itens:
        saldo = service.saldo_item(db, mi)
        if saldo > 0:
            peso += saldo * (db.get(Produto, mi.produto_id).peso_bruto or ZERO)
    return q(peso, 4)


def prontidao(db: Session, contrato_id: int | None, ambiente_id: int | None, cliente_id: int) -> tuple[bool, str | None]:
    """Obra apta na engenharia: o ambiente (ou todos do contrato) sem impedimento no checklist."""
    from app.modules.engenharia.models import AmbienteEngenharia, ContratoEngenharia
    if not contrato_id and not ambiente_id:
        return True, None
    amb = db.get(AmbienteEngenharia, ambiente_id) if ambiente_id else None
    if ambiente_id and amb is None:
        raise RegraNegocio("Ambiente da engenharia não encontrado")
    if amb is not None and contrato_id and amb.contrato_id != contrato_id:
        raise RegraNegocio("O ambiente não pertence ao contrato informado")
    contrato = db.get(ContratoEngenharia, contrato_id or amb.contrato_id)
    if contrato is None:
        raise RegraNegocio("Contrato da engenharia não encontrado")
    if contrato.cliente_id != cliente_id:
        raise RegraNegocio("O contrato da engenharia é de outro cliente")
    alvo = [amb] if amb is not None else list(contrato.ambientes)
    ruins = [f"{a.nome}: {(a.impedimentos or 'precisa de revisão comercial').replace(chr(10), '; ')}"
             for a in alvo if not a.apto]
    return (not ruins), ("; ".join(ruins) if ruins else None)


def _ocupacao_dia(db: Session, equipe_id: int, dia: date, ignorar_id: int | None = None) -> tuple[set[str], Decimal]:
    st = select(AgendamentoEntrega).where(AgendamentoEntrega.equipe_id == equipe_id, AgendamentoEntrega.data == dia,
                                          AgendamentoEntrega.status.in_(ATIVOS))
    if ignorar_id:
        st = st.where(AgendamentoEntrega.id != ignorar_id)
    ags = db.scalars(st).all()
    return {a.slot_inicio for a in ags}, sum((a.peso_kg for a in ags), ZERO)


def _equipe(db: Session, id: int, filial_ids: list[int]) -> AgendaEquipe:
    e = db.get(AgendaEquipe, id)
    if e is None or e.filial_id not in filial_ids:
        raise RegraNegocio("Equipe de entrega não encontrada")
    if not e.ativa:
        raise RegraNegocio("Equipe de entrega inativa")
    return e


def checar_slot(db: Session, e: AgendaEquipe, dia: date, inicio: str, peso: Decimal, ignorar_id: int | None = None) -> str:
    """Valida o slot contra a jornada e a capacidade da equipe; devolve o fim do slot."""
    if dia < date.today():
        raise RegraNegocio("Data no passado")
    slot = next((s for s in slots_da_equipe(e) if s[0] == inicio), None)
    if slot is None:
        raise RegraNegocio(f"Horário {inicio} não é um slot da equipe {e.nome} ({e.hora_inicio}–{e.hora_fim}, "
                           f"{e.duracao_slot_min} min)")
    usados, kg = _ocupacao_dia(db, e.id, dia, ignorar_id)
    if inicio in usados:
        raise RegraNegocio(f"Slot {inicio} de {dia:%d/%m} já está ocupado na equipe {e.nome}")
    if kg + peso > e.capacidade_kg_dia:
        raise RegraNegocio(f"Capacidade do dia excedida na equipe {e.nome}: {q(kg + peso)} kg para "
                           f"{q(e.capacidade_kg_dia)} kg")
    return slot[1]


def propor(db: Session, movimento_id: int, filial_ids: list[int], a_partir_de: date | None, dias: int,
           limite: int) -> list[dict]:
    m = service._movimento(db, movimento_id, filial_ids)
    peso = _peso_pedido(db, m)
    inicio = max(a_partir_de or date.today(), date.today())
    saida = []
    for e in db.scalars(select(AgendaEquipe).where(AgendaEquipe.filial_id == m.filial_id, AgendaEquipe.ativa.is_(True))
                        .order_by(AgendaEquipe.nome)):
        for d in range(dias):
            dia = inicio + timedelta(days=d)
            if dia.weekday() == 6:  # domingo
                continue
            usados, kg = _ocupacao_dia(db, e.id, dia)
            if kg + peso > e.capacidade_kg_dia:
                continue
            for ini, fim in slots_da_equipe(e):
                if ini not in usados:
                    saida.append({"data": dia, "slot_inicio": ini, "slot_fim": fim, "equipe_id": e.id, "equipe": e.nome,
                                  "peso_kg": peso, "capacidade_restante_kg": q(e.capacidade_kg_dia - kg - peso)})
    saida.sort(key=lambda s: (s["data"], s["slot_inicio"], s["equipe"]))
    return saida[:limite]


def criar(db: Session, dados: "AgendaIn", filial_ids: list[int]) -> AgendamentoEntrega:
    m = service._movimento(db, dados.movimento_id, filial_ids)
    e = _equipe(db, dados.equipe_id, filial_ids)
    if e.filial_id != m.filial_id:
        raise RegraNegocio("A equipe é de outra filial")
    if db.scalar(select(func.count()).select_from(AgendamentoEntrega).where(
            AgendamentoEntrega.movimento_id == m.id, AgendamentoEntrega.status.in_(ATIVOS))):
        raise RegraNegocio("O pedido já tem entrega agendada: reagende ou cancele a existente")
    peso = _peso_pedido(db, m)
    if peso <= 0:
        raise RegraNegocio("Pedido sem saldo a entregar")
    ok, obs = prontidao(db, dados.contrato_id, dados.ambiente_id, m.parceiro_id)
    if not ok:
        raise RegraNegocio(f"Obra não apta para entrega — {obs}")
    fim = checar_slot(db, e, dados.data, dados.slot_inicio, peso)
    a = AgendamentoEntrega(filial_id=m.filial_id, numero=proximo_numero(db, m.filial_id, "LOG-AGE"), movimento_id=m.id,
                           parceiro_id=m.parceiro_id, contrato_id=dados.contrato_id, ambiente_id=dados.ambiente_id,
                           equipe_id=e.id, data=dados.data, slot_inicio=dados.slot_inicio, slot_fim=fim, peso_kg=peso,
                           prontidao_ok=True)
    db.add(a)
    db.flush()
    return a


def responder_cliente(db: Session, a: AgendamentoEntrega, acao: str, canal: str, responsavel: str | None,
                      janela: str | None, observacao: str | None) -> AgendamentoEntrega:
    if a.status != "PROPOSTO":
        raise RegraNegocio(f"Agendamento {a.status.lower().replace('_', ' ')} não aguarda resposta do cliente")
    if acao == "CONFIRMAR":
        if len((responsavel or "").strip()) < 3:
            raise RegraNegocio("Informe quem vai receber a entrega (cliente presente)")
        a.status, a.cliente_resposta, a.responsavel_recebimento = "CONFIRMADO", "CONFIRMOU", responsavel.strip()
    else:
        if len((janela or "").strip()) < 3:
            raise RegraNegocio("Informe a janela desejada (ex.: semana de 12/10, de manhã)")
        a.status, a.cliente_resposta, a.janela_sugerida = "OUTRA_JANELA", "PEDIU_OUTRA_JANELA", janela.strip()
    a.cliente_resposta_em, a.cliente_resposta_canal = datetime.now(), canal
    a.cliente_observacao = observacao or None
    db.flush()
    return a


def reagendar(db: Session, a: AgendamentoEntrega, dados: "ReagendarIn", filial_ids: list[int]) -> AgendamentoEntrega:
    if a.status not in ("PROPOSTO", "OUTRA_JANELA", "CONFIRMADO"):
        raise RegraNegocio(f"Agendamento {a.status.lower().replace('_', ' ')} não é reagendado")
    e = _equipe(db, dados.equipe_id or a.equipe_id, filial_ids)
    ok, obs = prontidao(db, a.contrato_id, a.ambiente_id, a.parceiro_id)
    if not ok:
        raise RegraNegocio(f"Obra não apta para entrega — {obs}")
    fim = checar_slot(db, e, dados.data, dados.slot_inicio, a.peso_kg, ignorar_id=a.id)
    a.equipe_id, a.data, a.slot_inicio, a.slot_fim = e.id, dados.data, dados.slot_inicio, fim
    a.status, a.cliente_resposta, a.cliente_resposta_em, a.responsavel_recebimento = "PROPOSTO", None, None, None
    a.janela_sugerida = a.cliente_observacao = None
    db.flush()
    return a


def incluir_no_roteiro(db: Session, a: AgendamentoEntrega, roteiro: Roteiro, lat: Decimal, lon: Decimal) -> ParadaRoteiro:
    if a.status != "CONFIRMADO":
        raise RegraNegocio("Só entrega confirmada pelo cliente entra no roteiro")
    if roteiro.filial_id != a.filial_id or roteiro.estado not in ("RASCUNHO", "SUGERIDO"):
        raise RegraNegocio("Roteiro de outra filial ou já aprovado")
    if roteiro.data != a.data:
        raise RegraNegocio(f"O roteiro é de {roteiro.data:%d/%m/%Y}; a entrega foi agendada para {a.data:%d/%m/%Y}")
    if any(p.movimento_id == a.movimento_id for p in roteiro.paradas):
        raise RegraNegocio("Pedido repetido no roteiro")
    ok, obs = prontidao(db, a.contrato_id, a.ambiente_id, a.parceiro_id)
    if not ok:
        a.prontidao_ok, a.prontidao_obs = False, obs
        raise RegraNegocio(f"Obra deixou de estar apta — {obs}")
    p = db.get(Parceiro, a.parceiro_id)
    parada = ParadaRoteiro(movimento_id=a.movimento_id, parceiro_id=a.parceiro_id, latitude=lat, longitude=lon,
                           janela_inicio=a.slot_inicio, janela_fim=a.slot_fim, peso=a.peso_kg,
                           endereco=f"{p.nome} — {p.logradouro or ''} {p.numero or ''}, {p.cidade or ''}/{p.uf}"[:255])
    roteiro.paradas.append(parada)
    roteiro.estado = "RASCUNHO"
    a.status, a.roteiro_id = "NO_ROTEIRO", roteiro.id
    db.flush()
    return parada


# ---- API ---------------------------------------------------------------------------------------------------

router = APIRouter(prefix="/logistica/agenda", tags=["Logística — agenda de entrega"])
portal = APIRouter(prefix="/portal-cliente/agenda-entregas", tags=["Portal do cliente — agenda de entrega"])
HORA = r"^([01]\d|2[0-3]):[0-5]\d$"


class EquipeIn(BaseModel):
    nome: str = Field(min_length=2, max_length=80)
    hora_inicio: str = Field(default="08:00", pattern=HORA)
    hora_fim: str = Field(default="17:00", pattern=HORA)
    duracao_slot_min: int = Field(default=120, ge=30, le=480)
    capacidade_kg_dia: Decimal = Field(default=Decimal(5000), gt=0)
    ativa: bool = True


class AgendaIn(BaseModel):
    movimento_id: int
    equipe_id: int
    data: date
    slot_inicio: str = Field(pattern=HORA)
    contrato_id: int | None = None
    ambiente_id: int | None = None


class ReagendarIn(BaseModel):
    data: date
    slot_inicio: str = Field(pattern=HORA)
    equipe_id: int | None = None


class RespostaIn(BaseModel):
    acao: Literal["CONFIRMAR", "OUTRA_JANELA"]
    responsavel_recebimento: str | None = Field(default=None, max_length=120)
    janela_sugerida: str | None = Field(default=None, max_length=120)
    observacao: str | None = Field(default=None, max_length=255)


class RespostaInternaIn(RespostaIn):
    canal: Literal["TELEFONE", "EMAIL", "PORTAL"] = "TELEFONE"


class RoteiroParadaIn(BaseModel):
    roteiro_id: int
    latitude: Decimal = Field(ge=-90, le=90)
    longitude: Decimal = Field(ge=-180, le=180)


class CancelarIn(BaseModel):
    motivo: str = Field(min_length=5, max_length=255)


def _campos(o) -> dict:
    return {c.name: getattr(o, c.name) for c in o.__table__.columns}


def _out(db: Session, a: AgendamentoEntrega) -> dict:
    e = db.get(AgendaEquipe, a.equipe_id)
    p = db.get(Parceiro, a.parceiro_id)
    return {**_campos(a), "equipe": e.nome if e else None, "cliente": p.nome if p else None,
            "pode_incluir_no_roteiro": a.status == "CONFIRMADO"}


def _agenda(db: Session, id: int, ctx: Contexto) -> AgendamentoEntrega:
    a = db.get(AgendamentoEntrega, id)
    if a is None or a.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Agendamento não encontrado")
    return a


@router.get("/equipes")
def listar_equipes(ctx: Contexto = Depends(perm(ENT, "consultar")), db: Session = Depends(get_db)):
    return [{**_campos(e), "slots": [{"inicio": i, "fim": f} for i, f in slots_da_equipe(e)]}
            for e in db.scalars(select(AgendaEquipe).where(AgendaEquipe.filial_id.in_(ctx.filiais_ids))
                                .order_by(AgendaEquipe.nome))]


@router.post("/equipes", status_code=201)
def criar_equipe(dados: EquipeIn, ctx: Contexto = Depends(perm(ENT, "incluir")), db: Session = Depends(get_db)):
    filial = ctx.exigir_filial()
    if service.minutos(dados.hora_fim) - service.minutos(dados.hora_inicio) < dados.duracao_slot_min:
        raise RegraNegocio("A jornada não comporta nenhum slot da duração informada")
    if db.scalar(select(AgendaEquipe.id).where(AgendaEquipe.filial_id == filial.id, AgendaEquipe.nome == dados.nome)):
        raise RegraNegocio("Já existe equipe com este nome na filial")
    e = AgendaEquipe(filial_id=filial.id, **dados.model_dump())
    db.add(e)
    db.commit()
    return _campos(e)


@router.get("/propostas")
def propor_slots(movimento_id: int, a_partir_de: date | None = None, dias: int = 14, limite: int = 12,
                 ctx: Contexto = Depends(perm(ENT, "consultar")), db: Session = Depends(get_db)):
    return propor(db, movimento_id, ctx.filiais_ids, a_partir_de, max(1, min(dias, 60)), max(1, min(limite, 50)))


@router.get("")
def listar(status: str | None = None, ctx: Contexto = Depends(perm(ENT, "consultar")), db: Session = Depends(get_db)):
    st = select(AgendamentoEntrega).where(AgendamentoEntrega.filial_id.in_(ctx.filiais_ids))
    if status:
        st = st.where(AgendamentoEntrega.status == status)
    return [_out(db, a) for a in db.scalars(st.order_by(AgendamentoEntrega.data, AgendamentoEntrega.slot_inicio).limit(300))]


@router.post("", status_code=201)
def agendar(dados: AgendaIn, ctx: Contexto = Depends(perm(ENT, "incluir")), db: Session = Depends(get_db)):
    a = criar(db, dados, ctx.filiais_ids)
    db.commit()
    return _out(db, a)


@router.get("/{id}")
def obter(id: int, ctx: Contexto = Depends(perm(ENT, "consultar")), db: Session = Depends(get_db)):
    return _out(db, _agenda(db, id, ctx))


@router.post("/{id}/resposta-cliente")
def registrar_resposta(id: int, dados: RespostaInternaIn, ctx: Contexto = Depends(perm(ENT, "alterar")),
                       db: Session = Depends(get_db)):
    a = responder_cliente(db, _agenda(db, id, ctx), dados.acao, dados.canal, dados.responsavel_recebimento,
                          dados.janela_sugerida, dados.observacao)
    db.commit()
    return _out(db, a)


@router.post("/{id}/reagendar")
def reagendar_entrega(id: int, dados: ReagendarIn, ctx: Contexto = Depends(perm(ENT, "alterar")),
                      db: Session = Depends(get_db)):
    a = reagendar(db, _agenda(db, id, ctx), dados, ctx.filiais_ids)
    db.commit()
    return _out(db, a)


@router.post("/{id}/roteiro")
def para_o_roteiro(id: int, dados: RoteiroParadaIn, ctx: Contexto = Depends(perm(ENT, "alterar")),
                   db: Session = Depends(get_db)):
    a = _agenda(db, id, ctx)
    r = db.get(Roteiro, dados.roteiro_id)
    if r is None or r.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Roteiro não encontrado")
    try:
        incluir_no_roteiro(db, a, r, dados.latitude, dados.longitude)
    except RegraNegocio:
        db.commit()  # guarda a marca de "obra deixou de estar apta", se for o caso
        raise
    db.commit()
    return _out(db, a)


@router.post("/{id}/cancelar")
def cancelar(id: int, dados: CancelarIn, ctx: Contexto = Depends(perm(ENT, "cancelar")), db: Session = Depends(get_db)):
    a = _agenda(db, id, ctx)
    if a.status in ("CANCELADO", "NO_ROTEIRO"):
        raise RegraNegocio(f"Agendamento {a.status.lower().replace('_', ' ')} não é cancelado"
                           + ("; retire a parada do roteiro" if a.status == "NO_ROTEIRO" else ""))
    a.status, a.motivo_cancelamento = "CANCELADO", dados.motivo
    db.commit()
    return _out(db, a)


# ---- portal do cliente ---------------------------------------------------------------------------------------

CLI = exigir_portal("CLIENTE")


def _do_cliente(db: Session, id: int, ctx) -> AgendamentoEntrega:
    a = db.get(AgendamentoEntrega, id)
    if a is None or a.parceiro_id != ctx.parceiro.id:
        raise HTTPException(404, "Entrega agendada não encontrada")
    return a


def _out_portal(a: AgendamentoEntrega) -> dict:
    return {"id": a.id, "numero": a.numero, "data": a.data, "slot_inicio": a.slot_inicio, "slot_fim": a.slot_fim,
            "status": a.status, "pode_responder": a.status == "PROPOSTO", "janela_sugerida": a.janela_sugerida,
            "responsavel_recebimento": a.responsavel_recebimento}


@portal.get("")
def minhas_entregas(ctx=Depends(CLI), db: Session = Depends(get_db)):
    return [_out_portal(a) for a in db.scalars(select(AgendamentoEntrega).where(
        AgendamentoEntrega.parceiro_id == ctx.parceiro.id, AgendamentoEntrega.status != "CANCELADO")
        .order_by(AgendamentoEntrega.data).limit(100))]


@portal.post("/{id}/responder")
def responder(id: int, dados: RespostaIn, ctx=Depends(CLI), db: Session = Depends(get_db)):
    a = responder_cliente(db, _do_cliente(db, id, ctx), dados.acao, "PORTAL", dados.responsavel_recebimento,
                          dados.janela_sugerida, dados.observacao)
    db.commit()
    return _out_portal(a)
