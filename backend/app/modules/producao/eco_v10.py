"""V10 F08 — ECO publicada gera a nova versão da ficha técnica e lista as OPs abertas com a versão anterior.

A ficha nova nasce em RASCUNHO (cópia da vigente) com `validade_inicio` = vigência da ECO: o engenheiro ajusta os
itens e a ativa pelo fluxo normal. A versão anterior e as OPs que a usam não são alteradas (invariante da ficha
versionada); a Produção é avisada das OPs abertas na versão antiga.
"""
from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.producao import engenharia
from app.modules.producao.models import FichaTecnica, OP_ABERTAS, OrdemProducao


def aplicar(db: Session, ctx, r, entrada: dict) -> dict:
    produto_id = r.dados.get("produto_id")
    if not produto_id:
        return {}
    ficha = db.scalar(select(FichaTecnica).where(
        FichaTecnica.coligada_id == r.coligada_id, FichaTecnica.produto_id == int(produto_id),
        FichaTecnica.status == "ATIVA").order_by(FichaTecnica.versao.desc()).limit(1))
    if ficha is None:
        return {"ficha_nota": "Produto sem ficha técnica ativa: nada a versionar."}
    if r.dados.get("ficha_nova_id"):  # idempotente
        return {}
    nova = engenharia.nova_versao_ficha(db, ficha)
    vig = entrada.get("vigencia")
    nova.validade_inicio = vig if isinstance(vig, date) else (date.fromisoformat(str(vig)) if vig else date.today())
    nova.observacao = f"Gerada pela ECO {getattr(r, 'numero', '')} (versão {entrada.get('nova_versao')})"[:250]
    ops = [o.numero for o in db.scalars(select(OrdemProducao).where(
        OrdemProducao.ficha_id == ficha.id, OrdemProducao.status.in_(OP_ABERTAS)))]
    if ops:
        from app.modules.engenharia.regras import usuarios_com
        from app.modules.workflow.notificacoes import notificar
        for u in usuarios_com(db, r.coligada_id, "PRD_ORDENS", "consultar"):
            notificar(db, u.id, "PRODUCAO", f"ECO publicada: {len(ops)} OP(s) abertas na ficha v{ficha.versao}"[:150],
                      "OPs: " + ", ".join(map(str, ops[:20])), link="/producao/ordens")
    return {"ficha_nova_id": nova.id, "ficha_nova_versao": nova.versao, "ops_afetadas": ops}
