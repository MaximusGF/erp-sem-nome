"""Pendências de ponto na caixa única (V10-MEU-01): ajustes e justificativas que o usuário pode decidir."""
from sqlalchemy import select

from app.modules.folha.rh_models import MarcacaoAjuste
from app.modules.folha.portal_ponto import JustificativaPonto
from app.modules.workflow.caixa import item


def pendencias_da_caixa(db, ctx) -> list[dict]:
    if not ctx.pode("RH_PONTO", "aprovar"):
        return []
    saida = []
    for a in db.scalars(select(MarcacaoAjuste).where(MarcacaoAjuste.status == "PENDENTE",
                                                    MarcacaoAjuste.filial_id.in_(ctx.filiais_ids),
                                                    MarcacaoAjuste.solicitante_id != ctx.usuario.id)):
        saida.append(item("PONTO_AJUSTE", f"ajuste:{a.id}", f"Ajuste de ponto de {a.data_hora:%d/%m/%Y %H:%M}",
                          "/folha/ponto", None, a.updated_at.isoformat() if getattr(a, "updated_at", None) else None))
    for j in db.scalars(select(JustificativaPonto).where(JustificativaPonto.estado.in_(("ENVIADA", "EM_ANALISE")),
                                                         JustificativaPonto.filial_id.in_(ctx.filiais_ids))):
        saida.append(item("PONTO_JUSTIFICATIVA", f"justificativa:{j.id}",
                          f"Justificativa de ponto ({j.tipo.lower()}) de {j.data:%d/%m/%Y}", "/folha/ponto"))
    return saida
