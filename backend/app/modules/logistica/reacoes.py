"""Reações da Logística aos eventos do outbox (V10, claude-2)."""
from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.integracoes.reacoes import IgnorarReacao, reage


@reage("container_eta_changed", "logistica_avisar_eta_container",
       "V10-LOG-01: ETA do container mudou -> aviso (sino) a Compras e ao Comercial, apontando a promessa afetada")
def avisar_eta_container(db: Session, ev: dict) -> str | None:
    from app.modules.compras.models import OrdemCompra
    from app.modules.engenharia.regras import usuarios_com
    from app.modules.inteligencia.models import PromessaEntrega
    from app.modules.logistica.models import Container
    from app.modules.workflow.notificacoes import notificar

    d = ev["data"]
    c = db.get(Container, ev["aggregate_id"])
    if c is None:
        raise IgnorarReacao("container não existe mais")
    nova = date.fromisoformat(d["nova"])
    incerta = " (ETA estimada, sem confirmação)" if d.get("estimada") else ""
    destinatarios: dict[int, str] = {}
    for oc_id in d.get("ordens_compra") or []:
        oc = db.get(OrdemCompra, oc_id)
        if oc is not None and oc.emitida_por:
            destinatarios[oc.emitida_por] = "/compras/acompanhamento"
    for u in usuarios_com(db, ev["company_id"], "INT_PROMESSAS", "consultar"):
        destinatarios.setdefault(u.id, "/inteligencia/promessas")
    produtos = {x.produto_id for x in c.cargas}
    promessas = [p.id for p in db.scalars(select(PromessaEntrega).where(
        PromessaEntrega.coligada_id == ev["company_id"], PromessaEntrega.produto_id.in_(produtos or {0}),
        PromessaEntrega.data_prometida.is_not(None), PromessaEntrega.data_prometida < nova))]
    texto = (f"Container {c.codigo}: ETA de {d['anterior']} para {d['nova']}{incerta}. "
             + (f"Promessas a rever: {promessas}." if promessas else "Nenhuma promessa ficou antes da nova ETA."))
    n = 0
    for uid, link in destinatarios.items():
        if notificar(db, uid, "LOGISTICA", "ETA de container mudou", texto, link=link,
                     chave=f"eta-container:{c.id}:{d['nova']}:{uid}"):
            n += 1
    return f"{n} aviso(s); promessas afetadas: {promessas}"
