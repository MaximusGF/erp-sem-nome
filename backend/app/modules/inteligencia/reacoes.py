"""Reações do dossiê inteligente aos eventos do outbox (V10 AUT-035).

Compromisso cuja ``origem`` aponta uma OC ({"tipo": "ORDEM_COMPRA", "id": <oc>}) acompanha a reprogramação do fornecedor:
o prazo vigente passa para a nova previsão (o prazo original/baseline fica intacto, então o deslize aparece como
``deslize_sobre_baseline``) e o histórico registra a origem do ajuste.
"""
from datetime import datetime, time

from sqlalchemy import select

from app.modules.inteligencia.models import Compromisso
from app.modules.integracoes.reacoes import IgnorarReacao, reage

ABERTOS = ("PLANEJADO", "PENDENTE", "BLOQUEADO", "EM_EXECUCAO")


@reage("supplier_eta_changed", "inteligencia_reprogramar_compromisso_por_oc", "OC reprogramada move o compromisso do dossiê")
def oc_reprogramada(db, evento: dict) -> str | None:
    dados = evento.get("data") or {}
    oc_id = evento.get("aggregate_id")
    nova = datetime.combine(datetime.fromisoformat(str(dados.get("nova"))[:10]).date(), time(23, 59))
    comps = [c for c in db.scalars(select(Compromisso).where(
        Compromisso.coligada_id == evento.get("company_id"), Compromisso.status.in_(ABERTOS)))
        if (c.origem or {}).get("tipo") == "ORDEM_COMPRA" and (c.origem or {}).get("id") == oc_id]
    if not comps:
        raise IgnorarReacao("nenhum compromisso vinculado a esta OC")
    movidos = 0
    for c in comps:
        if c.prazo_vigente is not None and c.prazo_vigente >= nova:
            continue  # idempotente
        anterior = c.prazo_vigente
        c.prazo_vigente = nova
        if not c.baselinado:
            c.prazo_original = nova
        c.historico = [*c.historico, {"acao": "reprogramar", "usuario": "sistema", "em": datetime.now().isoformat(timespec="seconds"),
                                      "detalhe": f"{anterior} → {nova}: OC {dados.get('oc')} reprogramada pelo fornecedor"}]
        movidos += 1
    return f"{movidos} compromisso(s) reprogramado(s)"
