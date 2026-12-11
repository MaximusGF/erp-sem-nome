"""Reações do rastreio (claude-2 — 11/12/2026): o que acontece no Compras, no portal do fornecedor e na logística
atualiza na hora o rastreio da venda e avisa o cliente (a rotina diária continua sendo a garantia)."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.integracoes.reacoes import IgnorarReacao, reage


def _vendas_da_oc(db: Session, ordem_ids) -> list:
    from app.modules.formalizacao.models import DocumentoVinculado, Formalizacao
    ids = [int(i) for i in (ordem_ids or []) if i]
    if not ids:
        return []
    return list(db.scalars(select(Formalizacao).join(DocumentoVinculado, DocumentoVinculado.formalizacao_id == Formalizacao.id)
                           .where(DocumentoVinculado.tipo == "PEDIDO_COMPRA", DocumentoVinculado.sistema_dono == "ERP",
                                  DocumentoVinculado.registro_id.in_(ids)).distinct()))


def _sincronizar(db: Session, vendas: list) -> str:
    from app.modules.rastreio import service as sv
    if not vendas:
        raise IgnorarReacao("Pedido de compra sem venda de cliente ligada")
    for f in vendas:
        sv.sincronizar(db, f)
    return f"rastreio atualizado: vendas {[f.numero for f in vendas]}"


def _dados(ev: dict) -> dict:
    return ev.get("data") or {}


@reage("stock.receipt.accepted", "rastreio_recebimento", "Recebimento da OC: o pedido do cliente chegou em Manaus")
def recebimento(db: Session, ev: dict) -> str:
    return _sincronizar(db, _vendas_da_oc(db, [_dados(ev).get("ordem_id")]))


@reage("supplier_shipment_notice", "rastreio_embarque", "Aviso de embarque: o pedido do cliente está a caminho")
def embarque(db: Session, ev: dict) -> str:
    from app.modules.portal_fornecedor.models import AvisoEmbarque
    aviso = db.get(AvisoEmbarque, _dados(ev).get("aviso_id") or ev.get("aggregate_id"))
    return _sincronizar(db, _vendas_da_oc(db, [aviso.ordem_id] if aviso else []))


@reage("supplier_eta_changed", "rastreio_previsao_fornecedor", "Nova previsão da fábrica: confere a data prometida")
def previsao(db: Session, ev: dict) -> str:
    return _sincronizar(db, _vendas_da_oc(db, [ev.get("aggregate_id")]))


@reage("container_eta_changed", "rastreio_previsao_container", "Nova ETA do contêiner: confere a data prometida")
def container(db: Session, ev: dict) -> str:
    return _sincronizar(db, _vendas_da_oc(db, _dados(ev).get("ordens_compra") or []))


@reage("formalizacao.concluida", "rastreio_venda_concluida", "Venda concluída: avisa o cliente e abre a pesquisa")
def concluida(db: Session, ev: dict) -> str:
    from app.modules.formalizacao.models import Formalizacao
    f = db.get(Formalizacao, ev.get("id") or _dados(ev).get("id") or 0)
    return _sincronizar(db, [f] if f else [])
