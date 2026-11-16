"""Não conformidades sob minha responsabilidade na caixa única."""
from sqlalchemy import select

from app.modules.qualidade.models import NaoConformidade
from app.modules.workflow.caixa import item


def pendencias_da_caixa(db, ctx) -> list[dict]:
    return [item("NC", f"nc:{n.id}", f"NC {n.numero} ({n.severidade.lower()}): {n.descricao[:60]}",
                 "/qualidade/nao-conformidades")
            for n in db.scalars(select(NaoConformidade).where(
                NaoConformidade.responsavel_id == ctx.usuario.id, NaoConformidade.filial_id.in_(ctx.filiais_ids),
                NaoConformidade.status.in_(("ABERTA", "EM_ANALISE", "EM_TRATAMENTO"))))]
