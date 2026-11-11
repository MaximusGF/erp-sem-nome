"""Reações internas da Inteligência aos eventos do outbox (V10 pacote A).

- `supplier_eta_changed` (F13, AUT-009): a OC reprogramada recalcula, em modo proposta, as promessas de entrega do
  mesmo produto e local e avisa o dono de cada uma. A data já prometida ao cliente (`data_prometida`) nunca muda
  sozinha: o recálculo só atualiza a estimativa; quando ela passa da data prometida, o aviso pede a reprogramação.
"""
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.integracoes.reacoes import IgnorarReacao, reage


@reage("supplier_eta_changed", "inteligencia_recalcular_promessas_eta")
def recalcular_promessas(db: Session, evento: dict) -> str | None:
    from app.modules.compras.models import OrdemCompra
    from app.modules.inteligencia import promessa as prm
    from app.modules.inteligencia.models import PromessaEntrega
    from app.modules.workflow import notificacoes

    oc = db.get(OrdemCompra, evento.get("aggregate_id"))
    if oc is None or oc.local_id is None:
        raise IgnorarReacao("OC sem local de entrega: não há promessa ligada")
    produtos = {i.produto_id for i in oc.itens if i.produto_id and i.saldo_pendente > 0}
    if not produtos:
        raise IgnorarReacao("OC sem saldo pendente de produto")
    hoje, n, atrasadas = date.today(), 0, 0
    for p in db.scalars(select(PromessaEntrega).where(PromessaEntrega.produto_id.in_(produtos),
                                                      PromessaEntrega.local_id == oc.local_id)):
        if p.data_prometida is not None and p.data_prometida < hoje:
            continue  # promessa já vencida: fora do recálculo
        prometida = p.data_prometida
        prm.calcular(db, p)  # só a estimativa; a data prometida fica como está
        p.data_prometida = prometida
        n += 1
        atraso = prometida is not None and p.data_estimada is not None and p.data_estimada > prometida
        atrasadas += atraso
        nova = f"{p.data_estimada:%d/%m/%Y}" if p.data_estimada else "sem data firme"
        msg = (f"OC {oc.numero} reprogramada para {oc.data_prometida:%d/%m/%Y}" if oc.data_prometida else
               f"OC {oc.numero} reprogramada") + f". Nova estimativa da promessa {p.id}: {nova}."
        if atraso:
            msg += f" Passa da data prometida ao cliente ({prometida:%d/%m/%Y}): aprove uma nova promessa."
        else:
            msg += " A data prometida ao cliente não muda sozinha."
        notificacoes.notificar(db, p.criado_por_id, "PROMESSA", f"Prazo do fornecedor mudou: promessa {p.id}",
                               msg, "/inteligencia",
                               f"eta-oc:{oc.id}:v{evento.get('aggregate_version')}:promessa:{p.id}")
    if not n:
        raise IgnorarReacao("Nenhuma promessa aberta do produto/local da OC")
    return f"{n} promessa(s) recalculada(s) em proposta, {atrasadas} passa(m) da data prometida"
