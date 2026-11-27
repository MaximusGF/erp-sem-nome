"""SLA de confirmação da OC e proposta de nova data pelo fornecedor (V10 pacote A — AUT-018, V10-CPR-03).

- Parâmetro por coligada `horas_sla_confirmacao` (padrão 48 h, `cmp_parametros_v10`).
- Rotina `cobrar_confirmacoes` (agendador `v10a_cobrar_confirmacoes`): OC emitida sem resposta do fornecedor além do
  SLA ganha um follow-up COBRANCA (no máximo um por dia), um aviso ao comprador que emitiu e uma mensagem na conversa
  do portal do fornecedor.
- Proposta de alteração de data (`cmp_oc_propostas_data`): o fornecedor, pelo portal, propõe nova data para uma OC já
  confirmada; a OC não muda até o comprador aceitar. Aceitar registra a REPROGRAMACAO (com os avisos de F13/AUT-009);
  recusar mantém a data e registra o motivo. O aviso de embarque continua como antes (é fato de expedição).
"""
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import DateTime, ForeignKey, String, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, Timestamped, get_db
from app.modules.compras.models import OC_ABERTAS, OC_EMITIDA, OrdemCompra
from app.modules.compras.models_p2p import FollowUp
from app.modules.seguranca.service import Contexto, perm

SLA_PADRAO_HORAS = 48
RECURSO = "CMP_ORDENS"


class ParametroComprasV10(Base):
    __tablename__ = "cmp_parametros_v10"

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), unique=True)
    horas_sla_confirmacao: Mapped[int] = mapped_column(default=SLA_PADRAO_HORAS)


class PropostaDataOC(Timestamped, Base):
    __tablename__ = "cmp_oc_propostas_data"

    ordem_id: Mapped[int] = mapped_column(ForeignKey("ordens_compra.id", ondelete="CASCADE"), index=True)
    data_atual: Mapped[date | None]
    data_proposta: Mapped[date]
    motivo: Mapped[str] = mapped_column(String(300))
    origem: Mapped[str] = mapped_column(String(10), default="PORTAL")  # PORTAL | INTERNO
    autor: Mapped[str] = mapped_column(String(120))
    estado: Mapped[str] = mapped_column(String(10), default="PENDENTE", index=True)  # PENDENTE | ACEITA | RECUSADA
    decidido_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    decidido_em: Mapped[datetime | None] = mapped_column(DateTime)
    parecer: Mapped[str | None] = mapped_column(String(300))


def _coligada(db: Session, oc: OrdemCompra) -> int:
    from app.modules.core.models import Filial
    return db.get(Filial, oc.filial_id).coligada_id


def horas_sla(db: Session, coligada_id: int) -> int:
    p = db.scalar(select(ParametroComprasV10).where(ParametroComprasV10.coligada_id == coligada_id))
    return p.horas_sla_confirmacao if p else SLA_PADRAO_HORAS


def _mensagem_portal(db: Session, oc: OrdemCompra, texto: str) -> None:
    from app.modules.portal_fornecedor.models import MensagemPortal
    db.add(MensagemPortal(contexto="OC", referencia_id=oc.id, parceiro_id=oc.fornecedor_id, autor="EMPRESA",
                          autor_nome="Compras", data=datetime.now(), conteudo=texto[:2000]))


def cobrar_confirmacoes(db: Session, agora: datetime | None = None) -> dict:
    from app.modules.workflow import notificacoes
    agora = agora or datetime.now()
    hoje = agora.date()
    cobradas = 0
    for oc in db.scalars(select(OrdemCompra).where(OrdemCompra.status == OC_EMITIDA,
                                                   OrdemCompra.confirmacao == "PENDENTE")):
        sla = horas_sla(db, _coligada(db, oc))
        emitida = oc.criado_em or datetime.combine(oc.data_emissao, datetime.min.time())
        if agora < emitida + timedelta(hours=sla):
            continue
        ja = db.scalar(select(FollowUp.id).where(FollowUp.ordem_id == oc.id, FollowUp.tipo == "COBRANCA",
                                                 FollowUp.data_hora >= datetime.combine(hoje, datetime.min.time())))
        if ja:
            continue
        horas = int((agora - emitida).total_seconds() // 3600)
        texto = f"Confirmação da OC {oc.numero} pendente há {horas} h (SLA {sla} h): fornecedor cobrado"
        db.add(FollowUp(ordem_id=oc.id, tipo="COBRANCA", ocorrencia=texto, data_hora=agora))
        _mensagem_portal(db, oc, f"Pedido {oc.numero} aguarda a sua confirmação (prazo de {sla} h vencido). "
                                 "Confirme a data de entrega ou recuse pelo portal.")
        if oc.emitida_por:
            notificacoes.notificar(db, oc.emitida_por, "COMPRAS", f"OC {oc.numero} sem confirmação", texto,
                                   "/compras/ordens", f"cobranca-oc:{oc.id}:{hoje}")
        cobradas += 1
    db.flush()
    return {"cobradas": cobradas}


def propor_data(db: Session, oc: OrdemCompra, data_proposta: date, motivo: str, autor: str,
                origem: str = "PORTAL") -> PropostaDataOC:
    from app.modules.workflow import notificacoes
    if oc.status not in OC_ABERTAS or oc.confirmacao != "CONFIRMADA":
        raise RegraNegocio("Só pedido confirmado e em aberto aceita proposta de nova data (antes, responda a "
                           "confirmação com a data)")
    if len((motivo or "").strip()) < 5:
        raise RegraNegocio("Informe o motivo da nova data")
    if data_proposta < oc.data_emissao:
        raise RegraNegocio("Data proposta anterior à emissão do pedido")
    if data_proposta == oc.data_prometida:
        raise RegraNegocio("A data proposta é igual à já confirmada")
    if db.scalar(select(PropostaDataOC.id).where(PropostaDataOC.ordem_id == oc.id,
                                                 PropostaDataOC.estado == "PENDENTE")):
        raise RegraNegocio("Já há uma proposta de data aguardando o comprador")
    p = PropostaDataOC(ordem_id=oc.id, data_atual=oc.data_prometida, data_proposta=data_proposta,
                       motivo=motivo.strip()[:300], origem=origem, autor=autor[:120], estado="PENDENTE")
    db.add(p)
    texto = (f"Fornecedor propôs nova data {data_proposta:%d/%m/%Y} (confirmada "
             f"{oc.data_prometida:%d/%m/%Y}): {motivo.strip()}" if oc.data_prometida else
             f"Fornecedor propôs a data {data_proposta:%d/%m/%Y}: {motivo.strip()}")
    db.add(FollowUp(ordem_id=oc.id, tipo="PROPOSTA_DATA", ocorrencia=texto[:500], nova_previsao=data_proposta,
                    data_hora=datetime.now()))
    if oc.emitida_por:
        notificacoes.notificar(db, oc.emitida_por, "COMPRAS", f"OC {oc.numero}: fornecedor propôs nova data",
                               texto + ". Aceite ou recuse no acompanhamento da OC.", "/compras/ordens",
                               f"proposta-data-oc:{oc.id}:{data_proposta}")
    db.flush()
    return p


def decidir(db: Session, p: PropostaDataOC, aceitar: bool, parecer: str | None, usuario_id: int) -> PropostaDataOC:
    from types import SimpleNamespace

    from app.modules.compras import execucao
    if p.estado != "PENDENTE":
        raise RegraNegocio(f"Proposta já {p.estado.lower()}")
    oc = db.get(OrdemCompra, p.ordem_id)
    if not aceitar and len((parecer or "").strip()) < 5:
        raise RegraNegocio("Informe o motivo da recusa")
    if aceitar:
        execucao.registrar_followup(db, oc, SimpleNamespace(
            tipo="REPROGRAMACAO", ocorrencia=f"Proposta do fornecedor aceita: {p.motivo}"[:500],
            nova_previsao=p.data_proposta, escalonado_para=None), usuario_id)
    p.estado = "ACEITA" if aceitar else "RECUSADA"
    p.decidido_por_id, p.decidido_em, p.parecer = usuario_id, datetime.now(), (parecer or "").strip()[:300] or None
    _mensagem_portal(db, oc, f"Pedido {oc.numero}: nova data {p.data_proposta:%d/%m/%Y} "
                             + ("aceita." if aceitar else f"recusada — {p.parecer}. A data confirmada continua."))
    db.flush()
    return p


def _saida(p: PropostaDataOC) -> dict:
    return {k: getattr(p, k) for k in ("id", "ordem_id", "data_atual", "data_proposta", "motivo", "origem", "autor",
                                       "estado", "decidido_por_id", "decidido_em", "parecer", "criado_em")}


# ---- rotas ------------------------------------------------------------------------------------------------------

router = APIRouter(prefix="/compras", tags=["Compras — confirmação e proposta de data (V10)"])
portal = APIRouter(prefix="/portal-fornecedor", tags=["Portal de fornecedores"])


class ParametrosIn(BaseModel):
    horas_sla_confirmacao: int = Field(ge=1, le=720)


class PropostaIn(BaseModel):
    data_proposta: date
    motivo: str = Field(min_length=5, max_length=300)


class DecisaoIn(BaseModel):
    aceitar: bool
    parecer: str | None = Field(default=None, max_length=300)


def _oc(db: Session, id: int, ctx: Contexto) -> OrdemCompra:
    o = db.get(OrdemCompra, id)
    if o is None or o.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Ordem de compra não encontrada")
    return o


@router.get("/parametros-confirmacao")
def obter_parametros(ctx: Contexto = Depends(perm(RECURSO, "consultar")), db: Session = Depends(get_db)):
    return {"horas_sla_confirmacao": horas_sla(db, ctx.coligada.id)}


@router.put("/parametros-confirmacao")
def salvar_parametros(dados: ParametrosIn, ctx: Contexto = Depends(perm(RECURSO, "confirmar")),
                      db: Session = Depends(get_db)):
    p = db.scalar(select(ParametroComprasV10).where(ParametroComprasV10.coligada_id == ctx.coligada.id))
    if p is None:
        p = ParametroComprasV10(coligada_id=ctx.coligada.id)
        db.add(p)
    p.horas_sla_confirmacao = dados.horas_sla_confirmacao
    db.commit()
    return {"horas_sla_confirmacao": p.horas_sla_confirmacao}


@router.get("/ordens/{id}/propostas-data")
def listar_propostas(id: int, ctx: Contexto = Depends(perm(RECURSO, "consultar")), db: Session = Depends(get_db)):
    o = _oc(db, id, ctx)
    return [_saida(p) for p in db.scalars(select(PropostaDataOC).where(PropostaDataOC.ordem_id == o.id)
                                          .order_by(PropostaDataOC.id.desc()))]


@router.post("/ordens/{id}/propostas-data/{pid}/decidir")
def decidir_rota(id: int, pid: int, dados: DecisaoIn, ctx: Contexto = Depends(perm(RECURSO, "confirmar")),
                 db: Session = Depends(get_db)):
    o = _oc(db, id, ctx)
    p = db.get(PropostaDataOC, pid)
    if p is None or p.ordem_id != o.id:
        raise HTTPException(404, "Proposta não encontrada")
    decidir(db, p, dados.aceitar, dados.parecer, ctx.usuario.id)
    db.commit()
    return _saida(p)


def _portal_dep():
    from app.modules.portal_fornecedor.router import FOR
    return FOR


@portal.post("/pedidos/{id}/propor-data", status_code=201)
def propor_data_portal(id: int, dados: PropostaIn, ctx=Depends(_portal_dep()), db: Session = Depends(get_db)):
    from app.modules.portal_fornecedor import service
    try:
        o = service.oc_do_fornecedor(db, ctx, id)
    except LookupError as e:
        raise HTTPException(404, str(e)) from e
    p = propor_data(db, o, dados.data_proposta, dados.motivo, f"Portal ({ctx.conta.email})")
    db.commit()
    return _saida(p)
