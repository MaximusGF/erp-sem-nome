"""Confirmação por linha e remessas parciais com fonte do ETA (V10 pacote A — V10-CPR-03).

- `cmp_oc_linhas_v10`: quantidade confirmada, data e fonte por linha da OC (antes era uma data para a OC inteira).
- `cmp_oc_remessas_v10`: cada remessa de uma linha (quantidade, ETA, fonte, aviso de embarque opcional). A soma das
  remessas não passa da quantidade confirmada (ou pedida, sem confirmação por linha).
- ETA sem fonte, ou com fonte ESTIMADA, fica "incerto": não vira promessa firme (não move a previsão da linha nem avisa
  Estoque/Comercial). ETA firme (FORNECEDOR, TRANSPORTADORA, ARMADOR, COMPRADOR) atualiza a previsão da linha e
  publica a alteração (F13) para Estoque/Comercial quando difere da anterior.
- A cobrança automática da confirmação vencida já existe (AUT-018, rotina v10a_cobrar_confirmacoes).
"""
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import ForeignKey, Numeric, String, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, Timestamped, get_db
from app.modules.compras.models import OC_ABERTAS, OrdemCompra
from app.modules.compras.models_p2p import OrdemCompraItem
from app.modules.seguranca.service import Contexto, perm

FONTES_FIRMES = ("FORNECEDOR", "TRANSPORTADORA", "ARMADOR", "COMPRADOR")
FONTES = FONTES_FIRMES + ("ESTIMADA",)


class LinhaOC(Timestamped, Base):
    __tablename__ = "cmp_oc_linhas_v10"

    oc_item_id: Mapped[int] = mapped_column(ForeignKey("cmp_oc_itens.id", ondelete="CASCADE"), unique=True)
    quantidade_confirmada: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    data_confirmada: Mapped[date]
    fonte: Mapped[str] = mapped_column(String(14), default="FORNECEDOR")


class RemessaOC(Timestamped, Base):
    __tablename__ = "cmp_oc_remessas_v10"

    oc_item_id: Mapped[int] = mapped_column(ForeignKey("cmp_oc_itens.id", ondelete="CASCADE"), index=True)
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    eta: Mapped[date]
    fonte: Mapped[str] = mapped_column(String(14), default="ESTIMADA")
    firme: Mapped[bool] = mapped_column(default=False)
    aviso_id: Mapped[int | None] = mapped_column(ForeignKey("ptl_avisos_embarque.id"))
    origem: Mapped[str] = mapped_column(String(60), default="Compras")


def _item(oc: OrdemCompra, item_id: int) -> OrdemCompraItem:
    i = next((x for x in oc.itens if x.id == item_id), None)
    if i is None:
        raise RegraNegocio(f"Item {item_id} não pertence à OC {oc.numero}")
    return i


def _exigir_aberta(oc: OrdemCompra) -> None:
    if oc.status not in OC_ABERTAS:
        raise RegraNegocio(f"OC {oc.status.lower()} não recebe confirmação nem remessa")


def confirmar_linhas(db: Session, oc: OrdemCompra, linhas: list) -> list[dict]:
    _exigir_aberta(oc)
    for l in linhas:
        i = _item(oc, l.item_id)
        if l.quantidade > i.quantidade:
            raise RegraNegocio(f"Item {i.item}: quantidade confirmada ({l.quantidade}) maior que a pedida ({i.quantidade})")
        if l.data < oc.data_emissao:
            raise RegraNegocio(f"Item {i.item}: data confirmada anterior à emissão da OC")
        reg = db.scalar(select(LinhaOC).where(LinhaOC.oc_item_id == i.id))
        if reg is None:
            reg = LinhaOC(oc_item_id=i.id, quantidade_confirmada=l.quantidade, data_confirmada=l.data, fonte=l.fonte)
            db.add(reg)
        reg.quantidade_confirmada, reg.data_confirmada, reg.fonte = l.quantidade, l.data, l.fonte
    db.flush()
    return resumo(db, oc)


def registrar_remessa(db: Session, oc: OrdemCompra, item_id: int, quantidade: Decimal, eta: date, fonte: str | None,
                      origem: str, aviso_id: int | None = None) -> RemessaOC:
    _exigir_aberta(oc)
    i = _item(oc, item_id)
    if quantidade <= 0:
        raise RegraNegocio("Quantidade da remessa deve ser positiva")
    fonte = (fonte or "").strip().upper() or "ESTIMADA"
    if fonte not in FONTES:
        raise RegraNegocio(f"Fonte do ETA inválida: use {', '.join(FONTES)}")
    conf = db.scalar(select(LinhaOC.quantidade_confirmada).where(LinhaOC.oc_item_id == i.id))
    limite = conf if conf is not None else i.quantidade
    ja = db.scalar(select(func.coalesce(func.sum(RemessaOC.quantidade), 0)).where(RemessaOC.oc_item_id == i.id)) or 0
    if ja + quantidade > limite:
        raise RegraNegocio(f"Item {i.item}: remessas ({ja + quantidade}) passam da quantidade "
                           f"{'confirmada' if conf is not None else 'pedida'} ({limite})")
    firme = fonte in FONTES_FIRMES
    r = RemessaOC(oc_item_id=i.id, quantidade=quantidade, eta=eta, fonte=fonte, firme=firme, aviso_id=aviso_id,
                  origem=origem[:60])
    db.add(r)
    db.flush()
    if firme and i.data_prevista != eta:
        from app.modules.integracoes import fluxos, reacoes
        fluxos.f13_previsao(db, oc, i.data_prevista, eta)
        i.data_prevista = eta
        reacoes.processar_agora(db, "supplier_eta_changed")
    return r


def resumo(db: Session, oc: OrdemCompra) -> list[dict]:
    out = []
    for i in oc.itens:
        conf = db.scalar(select(LinhaOC).where(LinhaOC.oc_item_id == i.id))
        rem = list(db.scalars(select(RemessaOC).where(RemessaOC.oc_item_id == i.id).order_by(RemessaOC.id)))
        out.append({
            "item_id": i.id, "item": i.item, "descricao": i.descricao, "quantidade": i.quantidade,
            "confirmada": conf.quantidade_confirmada if conf else None,
            "data_confirmada": conf.data_confirmada if conf else None, "fonte_confirmacao": conf.fonte if conf else None,
            "em_remessas": sum((r.quantidade for r in rem), Decimal(0)),
            "remessas": [{"id": r.id, "quantidade": r.quantidade, "eta": r.eta, "fonte": r.fonte, "firme": r.firme,
                          "origem": r.origem, "aviso_id": r.aviso_id} for r in rem]})
    return out


router = APIRouter(prefix="/compras/ordens", tags=["Compras — confirmação por linha e remessas (V10)"])
portal = APIRouter(prefix="/portal-fornecedor", tags=["Portal de fornecedores"])


class LinhaIn(BaseModel):
    item_id: int
    quantidade: Decimal = Field(gt=0)
    data: date
    fonte: str = Field(default="FORNECEDOR", pattern="^(FORNECEDOR|TRANSPORTADORA|ARMADOR|COMPRADOR|ESTIMADA)$")


class LinhasIn(BaseModel):
    linhas: list[LinhaIn] = Field(min_length=1)


class RemessaIn(BaseModel):
    item_id: int
    quantidade: Decimal = Field(gt=0)
    eta: date
    fonte: str | None = Field(default=None, max_length=14)


def _oc(db: Session, ctx: Contexto, id: int) -> OrdemCompra:
    o = db.get(OrdemCompra, id)
    if o is None or o.filial_id not in [f.id for f in ctx.filiais_permitidas]:
        raise HTTPException(404, "Ordem de compra não encontrada")
    return o


@router.get("/{id}/linhas")
def obter(id: int, ctx: Contexto = Depends(perm("CMP_ORDENS", "consultar")), db: Session = Depends(get_db)):
    return resumo(db, _oc(db, ctx, id))


@router.post("/{id}/confirmacao-linhas")
def confirmar_rota(id: int, dados: LinhasIn, ctx: Contexto = Depends(perm("CMP_ORDENS", "consultar")),
                   db: Session = Depends(get_db)):
    r = confirmar_linhas(db, _oc(db, ctx, id), dados.linhas)
    db.commit()
    return r


@router.post("/{id}/remessas", status_code=201)
def remessa_rota(id: int, dados: RemessaIn, ctx: Contexto = Depends(perm("CMP_ORDENS", "consultar")),
                 db: Session = Depends(get_db)):
    oc = _oc(db, ctx, id)
    registrar_remessa(db, oc, dados.item_id, dados.quantidade, dados.eta, dados.fonte, "Compras")
    db.commit()
    return resumo(db, oc)


def _portal_dep():
    from app.modules.portal_fornecedor.router import FOR
    return FOR


@portal.post("/pedidos/{id}/remessas", status_code=201)
def remessa_portal(id: int, dados: RemessaIn, ctx=Depends(_portal_dep()), db: Session = Depends(get_db)):
    from app.modules.portal_fornecedor import service
    try:
        oc = service.oc_do_fornecedor(db, ctx, id)
    except LookupError as e:
        raise HTTPException(404, str(e)) from e
    registrar_remessa(db, oc, dados.item_id, dados.quantidade, dados.eta, dados.fonte or "FORNECEDOR",
                      f"Portal ({ctx.conta.email})")
    db.commit()
    return resumo(db, oc)


# ---- aviso de embarque (ASN) cria a remessa sozinho (V10-CPR-03) --------------------------------

def publicar_aviso(db: Session, oc: OrdemCompra, aviso) -> None:
    """Publica `supplier_shipment_notice`; a reação `compras_remessa_do_aviso` cria as remessas (idempotente)."""
    from app.modules.core.models import Filial
    from app.modules.integracoes import fluxos, reacoes
    col = db.get(Filial, oc.filial_id).coligada_id
    fluxos._publicar(db, "supplier_shipment_notice", "shipment_notice", aviso.id, 1, col, oc.filial_id,
                     dados={"oc": oc.numero, "ordem_id": oc.id, "aviso_id": aviso.id,
                            "previsao": aviso.previsao_chegada.isoformat()})
    reacoes.processar_agora(db, "supplier_shipment_notice")


def remessas_do_aviso(db: Session, aviso_id: int) -> int:
    """Uma remessa por linha com saldo ainda não coberto por remessas; nada é criado se o aviso já gerou remessa."""
    from app.modules.portal_fornecedor.models import AvisoEmbarque
    a = db.get(AvisoEmbarque, aviso_id)
    oc = db.get(OrdemCompra, a.ordem_id) if a else None
    if a is None or oc is None or a.status != "ENVIADO":
        return 0
    if db.scalar(select(RemessaOC.id).where(RemessaOC.aviso_id == a.id)):
        return 0
    n = 0
    for i in oc.itens:
        conf = db.scalar(select(LinhaOC.quantidade_confirmada).where(LinhaOC.oc_item_id == i.id))
        limite = min(conf if conf is not None else i.quantidade, i.saldo_pendente)
        ja = db.scalar(select(func.coalesce(func.sum(RemessaOC.quantidade), 0)).where(RemessaOC.oc_item_id == i.id)) or 0
        resta = limite - ja
        if resta > 0:
            registrar_remessa(db, oc, i.id, resta, a.previsao_chegada, "TRANSPORTADORA",
                              f"Aviso de embarque {a.id} ({a.transportadora})", aviso_id=a.id)
            n += 1
    return n
