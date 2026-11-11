"""Chamados internos na caixa única: os que aguardam a minha resposta e os que estão na minha fila de atendimento."""
from sqlalchemy import select

from app.modules.portal.servicos import ChamadoInterno
from app.modules.workflow.caixa import item


def pendencias_da_caixa(db, ctx) -> list[dict]:
    saida = []
    for c in db.scalars(select(ChamadoInterno).where(
            ChamadoInterno.coligada_id == ctx.coligada.id,
            ChamadoInterno.estado.in_(("TRIAGEM", "ATENDIMENTO", "AGUARDANDO_SOLICITANTE")))):
        if c.estado == "AGUARDANDO_SOLICITANTE" and c.solicitante_id == ctx.usuario.id:
            saida.append(item("CHAMADO", f"chamado:{c.id}", f"Chamado {c.numero}: responda ao atendente",
                              "/portal/servicos", c.prazo, str(c.versao)))
        elif c.estado in ("TRIAGEM", "ATENDIMENTO") and c.executor_id == ctx.usuario.id:
            saida.append(item("CHAMADO", f"chamado:{c.id}", f"Chamado {c.numero}: {c.titulo}", "/portal/servicos",
                              c.prazo, str(c.versao)))
    return saida
