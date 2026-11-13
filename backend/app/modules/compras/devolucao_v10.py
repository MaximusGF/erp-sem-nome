"""Devolução com reposição na OC: tarefa com prazo e aviso do impacto (V10 pacote A — V10-CPR-05).

Ao autorizar a devolução com tratamento REPOSICAO: registra follow-up com prazo na OC e avisa quem pediu o material
(solicitante da requisição), quem emitiu a OC e o dono de cada promessa de entrega aberta do mesmo produto/local (aviso feito pelo recálculo) —
a estimativa (ATP) das promessas afetadas é recalculada na hora; a data prometida ao cliente não muda sozinha.
"""
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

PRAZO_REPOSICAO_DIAS = 15


def avisar_reposicao(db: Session, dev, oc, itens_oc: dict, itens_rec: dict) -> dict:
    from app.modules.compras.models import Requisicao
    from app.modules.compras.models_p2p import FollowUp
    from app.modules.inteligencia.models import PromessaEntrega
    from app.modules.workflow import notificacoes
    prazo = datetime.now().date() + timedelta(days=PRAZO_REPOSICAO_DIAS)
    produtos = set()
    for di in dev.itens:
        oi = itens_oc.get(itens_rec[di.recebimento_item_id].oc_item_id)
        if oi is not None and oi.produto_id:
            produtos.add(oi.produto_id)
    db.add(FollowUp(ordem_id=oc.id, tipo="CONTATO", nova_previsao=prazo, usuario_id=None, data_hora=datetime.now(),
                    ocorrencia=f"Reposição combinada na devolução {dev.numero} (RMA {dev.autorizacao_fornecedor}): "
                               f"cobrar a reposição até {prazo:%d/%m/%Y}"[:500]))
    destinatarios = {oc.emitida_por}
    req = db.get(Requisicao, oc.requisicao_id) if oc.requisicao_id else None
    if req is not None:
        destinatarios.add(req.solicitante_id)
    promessas = []
    if oc.local_id and produtos:  # recalcula o ATP das promessas afetadas (mesmo recálculo do AUT-009/F13)
        from app.modules.inteligencia.reacoes import recalcular_por_produtos
        promessas, _ = recalcular_por_produtos(
            db, produtos, oc.local_id,
            f"Devolução {dev.numero} da OC {oc.numero} será reposta pelo fornecedor até {prazo:%d/%m/%Y}",
            f"reposicao-dev:{dev.id}")
    for uid in filter(None, destinatarios):
        notificacoes.notificar(
            db, uid, "COMPRAS", f"Reposição na OC {oc.numero}",
            f"A devolução {dev.numero} será reposta pelo fornecedor (prazo {prazo:%d/%m/%Y}). "
            f"{len(promessas)} promessa(s) de entrega ligadas aos itens foram recalculadas: revise-as.",
            "/compras/devolucoes", f"reposicao-dev:{dev.id}")
    db.flush()
    return {"prazo": prazo, "promessas_afetadas": [p.id for p in promessas], "avisados": len(destinatarios)}
