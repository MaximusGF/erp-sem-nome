"""Reações internas da Inteligência aos eventos do outbox (V10 pacote A).

- `supplier_eta_changed` (F13, AUT-009): a OC reprogramada recalcula, em modo proposta, as promessas de entrega do
  mesmo produto e local e avisa o dono de cada uma. A data já prometida ao cliente (`data_prometida`) nunca muda
  sozinha: o recálculo só atualiza a estimativa; quando ela passa da data prometida, o aviso pede a reprogramação.
"""
from datetime import date, datetime, time

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.inteligencia.models import Compromisso
from app.modules.integracoes.reacoes import IgnorarReacao, reage


def recalcular_por_produtos(db: Session, produtos: set, local_id: int, assunto: str, chave: str) -> tuple[list, int]:
    """Recalcula (só a estimativa/ATP) as promessas abertas dos produtos no local e avisa o dono de cada uma.

    Compartilhado entre a reprogramação da OC (F13, AUT-009) e a devolução com reposição (V10-CPR-05). Devolve
    (promessas recalculadas, quantas passam da data prometida). A data prometida nunca muda sozinha.
    """
    from app.modules.inteligencia import promessa as prm
    from app.modules.inteligencia.models import PromessaEntrega
    from app.modules.workflow import notificacoes

    hoje, feitas, atrasadas = date.today(), [], 0
    for p in db.scalars(select(PromessaEntrega).where(PromessaEntrega.produto_id.in_(produtos),
                                                      PromessaEntrega.local_id == local_id)):
        if p.data_prometida is not None and p.data_prometida < hoje:
            continue  # promessa já vencida: fora do recálculo
        prometida = p.data_prometida
        prm.calcular(db, p)  # só a estimativa; a data prometida fica como está
        p.data_prometida = prometida
        feitas.append(p)
        atraso = prometida is not None and p.data_estimada is not None and p.data_estimada > prometida
        atrasadas += atraso
        nova = f"{p.data_estimada:%d/%m/%Y}" if p.data_estimada else "sem data firme"
        msg = f"{assunto}. Nova estimativa da promessa {p.id}: {nova}."
        if atraso:
            msg += f" Passa da data prometida ao cliente ({prometida:%d/%m/%Y}): aprove uma nova promessa."
        else:
            msg += " A data prometida ao cliente não muda sozinha."
        notificacoes.notificar(db, p.criado_por_id, "PROMESSA", f"Prazo do fornecedor mudou: promessa {p.id}", msg, "/inteligencia",
                               f"{chave}:promessa:{p.id}")
    return feitas, atrasadas


@reage("supplier_eta_changed", "inteligencia_recalcular_promessas_eta")
def recalcular_promessas(db: Session, evento: dict) -> str | None:
    from app.modules.compras.models import OrdemCompra

    oc = db.get(OrdemCompra, evento.get("aggregate_id"))
    if oc is None or oc.local_id is None:
        raise IgnorarReacao("OC sem local de entrega: não há promessa ligada")
    produtos = {i.produto_id for i in oc.itens if i.produto_id and i.saldo_pendente > 0}
    if not produtos:
        raise IgnorarReacao("OC sem saldo pendente de produto")
    assunto = (f"OC {oc.numero} reprogramada para {oc.data_prometida:%d/%m/%Y}" if oc.data_prometida
               else f"OC {oc.numero} reprogramada")
    feitas, atrasadas = recalcular_por_produtos(db, produtos, oc.local_id, assunto,
                                                f"eta-oc:{oc.id}:v{evento.get('aggregate_version')}")
    if not feitas:
        raise IgnorarReacao("Nenhuma promessa aberta do produto/local da OC")
    return f"{len(feitas)} promessa(s) recalculada(s) em proposta, {atrasadas} passa(m) da data prometida"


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
