"""Reações internas de Compras aos eventos do outbox (V10 pacote A).

- `supplier_eta_changed` (F13): avisa o solicitante da requisição de origem da OC reprogramada (Comercial,
  Projetos, Obra…) com a nova previsão — a data prometida ao cliente não muda sozinha.
"""
from sqlalchemy.orm import Session

from app.modules.integracoes.reacoes import IgnorarReacao, reage


@reage("supplier_eta_changed", "compras_avisar_solicitante_eta")
def avisar_solicitante(db: Session, evento: dict) -> str | None:
    from app.modules.compras.models import OrdemCompra, Requisicao
    from app.modules.workflow import notificacoes

    oc = db.get(OrdemCompra, evento.get("aggregate_id"))
    req = db.get(Requisicao, oc.requisicao_id) if oc is not None else None
    if req is None:
        raise IgnorarReacao("OC sem requisição de origem")
    dados = evento.get("data") or {}
    msg = (f"A OC {oc.numero} da sua requisição {req.numero} ({req.titulo}) mudou a previsão de entrega de "
           f"{dados.get('anterior') or 'sem data'} para {dados.get('nova')}. Prazos prometidos a clientes não mudam "
           "sozinhos: revise e aprove a nova promessa, se houver.")
    n = notificacoes.notificar(db, req.solicitante_id, "COMPRAS", f"Previsão da OC {oc.numero} mudou", msg,
                               "/compras/ordens", f"eta-oc:{oc.id}:v{evento.get('aggregate_version')}")
    return f"solicitante {req.solicitante_id} avisado" if n else "aviso já pendente"


def publicar_aceite(db: Session, rec, oc) -> None:
    """F21: publica `stock.receipt.accepted` (um por recebimento) e avisa o solicitante já nesta requisição."""
    from app.modules.integracoes import fluxos, reacoes
    from app.modules.core.models import Filial
    col = db.get(Filial, oc.filial_id).coligada_id
    fluxos._publicar(db, "stock.receipt.accepted", "goods_receipt", rec.id, 1, col, oc.filial_id,
                     dados={"recebimento": rec.numero, "oc": oc.numero, "ordem_id": oc.id,
                            "itens": [{"oc_item_id": i.oc_item_id, "aceita": str(i.quantidade_aceita),
                                       "rejeitada": str(i.quantidade_rejeitada)} for i in rec.itens]})
    reacoes.processar_agora(db, "stock.receipt.accepted")


@reage("stock.receipt.accepted", "compras_avisar_solicitante_recebimento")
def avisar_recebimento(db: Session, evento: dict) -> str | None:
    from app.modules.compras.models import OrdemCompra, Requisicao
    from app.modules.workflow import notificacoes

    oc = db.get(OrdemCompra, (evento.get("data") or {}).get("ordem_id"))
    req = db.get(Requisicao, oc.requisicao_id) if oc is not None and oc.requisicao_id else None
    if req is None:
        raise IgnorarReacao("OC sem requisição de origem")
    dados = evento.get("data") or {}
    n = notificacoes.notificar(
        db, req.solicitante_id, "COMPRAS", f"Material da OC {oc.numero} recebido",
        f"O recebimento {dados.get('recebimento')} da OC {oc.numero} (requisição {req.numero} - {req.titulo}) foi "
        "aceito e o estoque foi lançado.", "/compras/recebimentos", f"receb:{evento.get('aggregate_id')}")
    return f"solicitante {req.solicitante_id} avisado" if n else "aviso já pendente"


@reage("supplier_shipment_notice", "compras_remessa_do_aviso")
def remessa_do_aviso(db: Session, evento: dict) -> str | None:
    """V10-CPR-03: o aviso de embarque do fornecedor cria a remessa da OC (ETA firme da transportadora)."""
    from app.modules.compras.remessas_v10 import remessas_do_aviso
    n = remessas_do_aviso(db, (evento.get("data") or {}).get("aviso_id"))
    if not n:
        raise IgnorarReacao("Aviso sem saldo a remeter, ou remessa já criada")
    return f"{n} remessa(s) criada(s) pelo aviso"
