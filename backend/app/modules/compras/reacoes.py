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
