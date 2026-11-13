"""Reações do Compras aos eventos do outbox (V10, claude-2)."""
from __future__ import annotations

from datetime import date, datetime
from types import SimpleNamespace

from sqlalchemy.orm import Session

from app.modules.compras import execucao
from app.modules.compras.models import OC_ABERTAS, OrdemCompra
from app.modules.integracoes.reacoes import IgnorarReacao, reage


@reage("container_eta_changed", "compras_propagar_eta_container",
       "V10-LOG-01: ETA do container mudou -> data prometida das OCs do container, com fonte da ETA")
def propagar_eta_container(db: Session, ev: dict) -> str | None:
    d = ev["data"]
    nova = date.fromisoformat(d["nova"])
    fonte = d.get("fonte")
    ids = d.get("ordens_compra") or []
    if not ids:
        raise IgnorarReacao("container sem carga de pedido de compra")
    feitas = []
    for oc_id in ids:
        oc = db.get(OrdemCompra, oc_id)
        if oc is None or oc.status not in OC_ABERTAS or nova < oc.data_emissao:
            continue
        if oc.data_prometida == nova and oc.eta_fonte == fonte:  # idempotente
            continue
        if oc.data_prometida != nova:
            execucao.registrar_followup(db, oc, SimpleNamespace(
                tipo="REPROGRAMACAO", nova_previsao=nova, escalonado_para=None,
                ocorrencia=(f"ETA do container {d['container']} mudou de {d['anterior']} para {d['nova']} "
                            f"(fonte: {fonte or 'sem fonte'}{', estimada' if d.get('estimada') else ''})")[:500]), None)
            oc.data_prometida = nova
        oc.eta_fonte, oc.eta_atualizada_em = fonte, datetime.now()
        feitas.append(oc.numero)
    return f"OCs reprogramadas: {feitas}" if feitas else None

