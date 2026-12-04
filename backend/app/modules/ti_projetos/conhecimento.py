"""Base de conhecimento e incidentes agrupados em problema."""

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.core.service import proximo_numero_coligada
from app.modules.ti_projetos import models as m
from app.modules.ti_projetos import regras as r
from app.modules.ti_projetos.models import ArtigoConhecimento, DemandaTI

# ---- base de conhecimento ----------------------------------------------------------------------------------------


def artigo(db: Session, ctx, id: int, editar: bool = False) -> ArtigoConhecimento:
    a = db.get(ArtigoConhecimento, id)
    if a is None or a.coligada_id != ctx.coligada.id:
        raise r.nao_encontrado("Artigo")
    interno = ctx.usuario.admin or ctx.pode("TIP_CONHECIMENTO", "alterar")
    if not interno and not (a.publico and a.status == "PUBLICADO"):
        raise r.nao_encontrado("Artigo")
    if editar and not interno:
        raise HTTPException(403, "Sem permissão para editar artigos")
    return a


def salvar_artigo(db: Session, ctx, dados: dict, a: ArtigoConhecimento | None = None) -> ArtigoConhecimento:
    if dados.get("problema_id"):
        from app.modules.administracao.models import Problema
        if db.get(Problema, dados["problema_id"]) is None:
            raise RegraNegocio("Problema não encontrado")
    if dados.get("demanda_id"):
        d = db.get(DemandaTI, dados["demanda_id"])
        if d is None or d.coligada_id != ctx.coligada.id:
            raise RegraNegocio("Demanda não encontrada")
    if a is None:
        n = proximo_numero_coligada(db, ctx.coligada.id, "TI_KB")
        a = ArtigoConhecimento(coligada_id=ctx.coligada.id, codigo=f"KB-{n:04d}", autor_id=ctx.usuario.id, **dados)
        db.add(a)
    else:
        for k, v in dados.items():
            setattr(a, k, v)
    db.flush()
    return a


def publicar_artigo(db: Session, ctx, a: ArtigoConhecimento, status: str) -> ArtigoConhecimento:
    if status not in ("PUBLICADO", "ARQUIVADO", "RASCUNHO"):
        raise RegraNegocio("Situação inválida")
    if status == "PUBLICADO" and len((a.solucao or "").strip()) < 20:
        raise RegraNegocio("Escreva a solução antes de publicar")
    a.status = status
    return a


def buscar_artigos(db: Session, ctx, q: str | None) -> list[ArtigoConhecimento]:
    st = select(ArtigoConhecimento).where(ArtigoConhecimento.coligada_id == ctx.coligada.id)
    if not (ctx.usuario.admin or ctx.pode("TIP_CONHECIMENTO", "alterar")):
        st = st.where(ArtigoConhecimento.publico.is_(True), ArtigoConhecimento.status == "PUBLICADO")
    artigos = list(db.scalars(st.order_by(ArtigoConhecimento.id.desc()).limit(500)))
    if not q:
        return artigos
    tk = r._tokens(q)
    pont = [(len(tk & r._tokens(f"{a.titulo} {a.sintomas or ''} {a.causa or ''} {a.solucao} {a.tags or ''}")), a)
            for a in artigos]
    return [a for s, a in sorted(pont, key=lambda x: -x[0]) if s]


# ---- incidentes e problemas (ITSM da administração) ----------------------------------------------------------------

def incidentes(db: Session, ctx) -> list[dict]:
    """Incidentes abertos pelo portal desta empresa (ficam no ITSM da administração), com o problema de cada um."""
    from app.modules.administracao.models import IncidenteTI, Problema
    ligadas = {d.incidente_id: d for d in db.scalars(select(DemandaTI).where(
        DemandaTI.coligada_id == ctx.coligada.id, DemandaTI.incidente_id.is_not(None)))}
    saida = []
    for inc in db.scalars(select(IncidenteTI).where(IncidenteTI.id.in_(list(ligadas) or [0])).order_by(IncidenteTI.id.desc())):
        prb = db.get(Problema, inc.problema_id) if inc.problema_id else None
        d = ligadas[inc.id]
        saida.append({"id": inc.id, "numero": inc.numero, "titulo": inc.titulo, "prioridade": inc.prioridade,
                      "status": inc.status, "prazo": inc.prazo, "demanda_id": d.id, "demanda": d.numero,
                      "problema": {"id": prb.id, "numero": prb.numero, "status": prb.status} if prb else None})
    return saida


def agrupar_em_problema(db: Session, ctx, titulo: str, incidente_ids: list[int], causa_raiz: str | None,
                        solucao_contorno: str | None) -> dict:
    """Vários incidentes com a mesma causa viram um problema (incidente ≠ problema)."""
    from app.modules.administracao import service as adm
    from app.modules.administracao.models import IncidenteTI, Problema
    permitidos = {x["id"] for x in incidentes(db, ctx)}
    if len(set(incidente_ids)) < 1 or not set(incidente_ids) <= permitidos:
        raise RegraNegocio("Escolha incidentes desta empresa")
    prb = Problema(numero=adm.novo_numero(db, "PRB"), titulo=titulo[:150], causa_raiz=causa_raiz,
                   solucao_contorno=solucao_contorno, responsavel_id=ctx.usuario.id,
                   status="ERRO_CONHECIDO" if solucao_contorno else "EM_ANALISE")
    db.add(prb)
    db.flush()
    for k in set(incidente_ids):
        db.get(IncidenteTI, k).problema_id = prb.id
    return {"problema_id": prb.id, "numero": prb.numero, "incidentes": len(set(incidente_ids))}


__all__ = ["m"]
