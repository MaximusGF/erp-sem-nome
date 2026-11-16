"""Políticas pendentes de ciência na caixa única."""
from app.modules.corporativo import service
from app.modules.workflow.caixa import item


def pendencias_da_caixa(db, ctx) -> list[dict]:
    return [item("POLITICA", f"politica:{x['politica_id']}", f"Ler e dar ciência: {x['titulo']}", "/portal/politicas",
                 None, str(x["revisao"])) for x in service.pendentes_do_usuario(db, ctx.usuario.id)]
