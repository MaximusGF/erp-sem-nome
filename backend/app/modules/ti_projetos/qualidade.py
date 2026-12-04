"""Engenharia e qualidade: requisitos, casos e execuções de teste, revisão de código e a matriz de rastreabilidade."""
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.core.service import proximo_numero_coligada
from app.modules.ti_projetos import agil
from app.modules.ti_projetos import models as m
from app.modules.ti_projetos import regras as r
from app.modules.ti_projetos.models import (CasoTesteTI, DemandaTI, ExecucaoTeste, ItemRequisito, ItemTI, ProjetoTI,
                                            RequisitoTI, RevisaoCodigo)

TIPOS_REQ = ("FUNCIONAL", "NAO_FUNCIONAL", "REGRA_NEGOCIO", "PERMISSAO", "SEGURANCA")
TIPOS_TESTE = ("UNITARIO", "INTEGRACAO", "REGRESSAO", "SEGURANCA", "ACEITE", "DESEMPENHO")


def requisito(db: Session, ctx, id: int) -> RequisitoTI:
    q = db.get(RequisitoTI, id)
    if q is None or not agil.da_empresa(db, ctx, q.projeto_id):
        raise r.nao_encontrado("Requisito")
    return q


def caso(db: Session, ctx, id: int) -> CasoTesteTI:
    c = db.get(CasoTesteTI, id)
    if c is None or not agil.da_empresa(db, ctx, c.projeto_id):
        raise r.nao_encontrado("Caso de teste")
    return c


def salvar_requisito(db: Session, ctx, prj: ProjetoTI, dados: dict, q: RequisitoTI | None = None) -> RequisitoTI:
    if dados.get("tipo") and dados["tipo"] not in TIPOS_REQ:
        raise RegraNegocio("Tipo de requisito inválido")
    if dados.get("demanda_id"):
        d = db.get(DemandaTI, dados["demanda_id"])
        if d is None or d.coligada_id != ctx.coligada.id:
            raise RegraNegocio("Demanda não encontrada")
    if q is None:
        n = proximo_numero_coligada(db, prj.coligada_id, f"TI_REQ_{prj.id}")
        q = RequisitoTI(projeto_id=prj.id, codigo=f"REQ-{n:03d}", **dados)
        db.add(q)
    else:
        if q.status in ("VALIDADO", "DESCARTADO"):
            raise RegraNegocio("Requisito fechado não muda")
        if q.status == "APROVADO" and any(k in dados for k in ("descricao", "titulo")):
            q.status, q.aprovado_por_id = "RASCUNHO", None  # mudou o texto: volta a precisar de aprovação
        for k, v in dados.items():
            setattr(q, k, v)
    db.flush()
    return q


def mudar_requisito(db: Session, ctx, q: RequisitoTI, status: str) -> RequisitoTI:
    if status not in ("APROVADO", "IMPLEMENTADO", "VALIDADO", "DESCARTADO", "RASCUNHO"):
        raise RegraNegocio("Situação inválida")
    if status == "VALIDADO":
        casos = list(db.scalars(select(CasoTesteTI).where(CasoTesteTI.requisito_id == q.id, CasoTesteTI.ativo.is_(True))))
        if not casos or any(agil.ultimo_resultado(db, c.id) != "PASSOU" for c in casos):
            raise RegraNegocio("Validar exige casos de teste ligados, todos com a última execução aprovada")
    if status == "APROVADO":
        q.aprovado_por_id = ctx.usuario.id
    r.historico(db, ctx.coligada.id, "REQUISITO", q.id, q.status, status, ctx.usuario.id)
    q.status = status
    return q


def ligar_requisito(db: Session, ctx, i: ItemTI, requisito_id: int) -> None:
    q = requisito(db, ctx, requisito_id)
    if q.projeto_id != i.projeto_id:
        raise RegraNegocio("Requisito de outro projeto")
    if not db.scalar(select(ItemRequisito.id).where(ItemRequisito.item_id == i.id, ItemRequisito.requisito_id == q.id)):
        db.add(ItemRequisito(item_id=i.id, requisito_id=q.id))


def salvar_caso(db: Session, ctx, prj: ProjetoTI, dados: dict, c: CasoTesteTI | None = None) -> CasoTesteTI:
    if dados.get("tipo") and dados["tipo"] not in TIPOS_TESTE:
        raise RegraNegocio("Tipo de teste inválido")
    if dados.get("requisito_id") and requisito(db, ctx, dados["requisito_id"]).projeto_id != prj.id:
        raise RegraNegocio("Requisito de outro projeto")
    if dados.get("item_id") and agil.item(db, ctx, dados["item_id"]).projeto_id != prj.id:
        raise RegraNegocio("Item de outro projeto")
    if c is None:
        n = proximo_numero_coligada(db, prj.coligada_id, f"TI_CT_{prj.id}")
        c = CasoTesteTI(projeto_id=prj.id, codigo=f"CT-{n:03d}", **dados)
        db.add(c)
    else:
        for k, v in dados.items():
            setattr(c, k, v)
    db.flush()
    return c


def executar(db: Session, ctx, c: CasoTesteTI, dados: dict) -> ExecucaoTeste:
    """Registra a execução. Falhou e pediu defeito: abre o defeito ligado ao item (origem: teste)."""
    if dados["resultado"] not in ("PASSOU", "FALHOU", "BLOQUEADO"):
        raise RegraNegocio("Resultado inválido")
    i = agil.item(db, ctx, dados["item_id"]) if dados.get("item_id") else None
    if dados["resultado"] != "PASSOU" and len((dados.get("observacao") or "").strip()) < 5:
        raise RegraNegocio("Descreva o que aconteceu")
    e = ExecucaoTeste(caso_id=c.id, item_id=i.id if i else None, versao=dados.get("versao"), resultado=dados["resultado"],
                      observacao=dados.get("observacao"), evidencia=dados.get("evidencia"),
                      executado_por_id=ctx.usuario.id, executado_em=r.agora())
    db.add(e)
    db.flush()
    if dados["resultado"] == "FALHOU" and dados.get("abrir_defeito"):
        prj = db.get(ProjetoTI, c.projeto_id)
        d = agil.criar_item(db, ctx, prj, {
            "tipo": "DEFEITO", "origem_defeito": "TESTE", "titulo": f"Falha em {c.codigo}: {c.titulo}"[:150],
            "descricao": f"{dados.get('observacao')}\n\nEsperado: {c.resultado_esperado}",
            "pai_id": i.id if i else None, "demanda_id": i.demanda_id if i else None,
            "prioridade": i.prioridade if i else "ALTO", "responsavel_id": i.responsavel_id if i else None})
        e.defeito_id = d.id
    return e


def solicitar_revisao(db: Session, ctx, i: ItemTI, dados: dict) -> RevisaoCodigo:
    if i.status not in (m.EM_DESENVOLVIMENTO, m.EM_REVISAO):
        raise RegraNegocio("Revisão de código é pedida durante o desenvolvimento")
    if not (dados.get("pull_request") or dados.get("commit") or dados.get("branch")):
        raise RegraNegocio("Informe o pull request, a branch ou o commit")
    if dados.get("revisor_id") == ctx.usuario.id:
        raise RegraNegocio("O revisor precisa ser outra pessoa")
    rv = RevisaoCodigo(item_id=i.id, autor_id=ctx.usuario.id, solicitada_em=r.agora(), **dados)
    db.add(rv)
    db.flush()
    if rv.revisor_id:
        r.avisar(db, rv.revisor_id, f"Revisar código: {i.titulo}", rv.pull_request or rv.branch or rv.commit or "",
                 f"/ti/projetos/{i.projeto_id}", "TI_ITEM", i.id)
    return rv


def revisar(db: Session, ctx, rv: RevisaoCodigo, aprovada: bool, comentario: str | None) -> RevisaoCodigo:
    if rv.status != "PENDENTE":
        raise RegraNegocio("Revisão já respondida")
    i = db.get(ItemTI, rv.item_id)
    if ctx.usuario.id in (rv.autor_id, i.responsavel_id):
        raise HTTPException(403, "Quem escreveu o código não revisa o próprio código")
    if rv.revisor_id and rv.revisor_id != ctx.usuario.id and not ctx.usuario.admin:
        raise HTTPException(403, "A revisão foi pedida a outra pessoa")
    if not aprovada and len((comentario or "").strip()) < 10:
        raise RegraNegocio("Diga o que precisa mudar (pelo menos 10 caracteres)")
    rv.status = "APROVADA" if aprovada else "ALTERACOES_SOLICITADAS"
    rv.revisor_id, rv.revisada_em, rv.comentario = ctx.usuario.id, r.agora(), comentario
    r.historico(db, ctx.coligada.id, "ITEM", i.id, i.status, i.status, ctx.usuario.id,
                f"Revisão de código {'aprovada' if aprovada else 'pediu alterações'}: {comentario or ''}")
    r.avisar(db, rv.autor_id, f"Revisão de código: {'aprovada' if aprovada else 'alterações pedidas'}",
             comentario or i.titulo, f"/ti/projetos/{i.projeto_id}", "TI_ITEM", i.id)
    return rv


def rastreabilidade(db: Session, ctx, prj: ProjetoTI) -> list[dict]:
    """Matriz: demanda → requisito → item → testes (última execução) → release."""
    from app.modules.administracao.models import Release
    reqs = list(db.scalars(select(RequisitoTI).where(RequisitoTI.projeto_id == prj.id).order_by(RequisitoTI.id)))
    itens = {i.id: i for i in db.scalars(select(ItemTI).where(ItemTI.projeto_id == prj.id))}
    ligacoes = list(db.scalars(select(ItemRequisito).where(ItemRequisito.item_id.in_(list(itens) or [0]))))
    casos = list(db.scalars(select(CasoTesteTI).where(CasoTesteTI.projeto_id == prj.id, CasoTesteTI.ativo.is_(True))))
    demandas = {d.id: d.numero for d in db.scalars(select(DemandaTI).where(DemandaTI.projeto_id == prj.id))}
    linhas = []

    def _item(i: ItemTI) -> dict:
        rel = db.get(Release, i.release_id) if i.release_id else None
        return {"id": i.id, "titulo": i.titulo, "status": i.status, "release": rel.release if rel else None}

    def _casos(filtro) -> list[dict]:
        return [{"codigo": c.codigo, "titulo": c.titulo, "ultimo": agil.ultimo_resultado(db, c.id)} for c in casos if filtro(c)]

    for q in reqs:
        ids = [x.item_id for x in ligacoes if x.requisito_id == q.id]
        linhas.append({"demanda": demandas.get(q.demanda_id), "requisito": {"id": q.id, "codigo": q.codigo, "titulo": q.titulo,
                                                                            "status": q.status},
                       "itens": [_item(itens[k]) for k in ids if k in itens],
                       "testes": _casos(lambda c, q=q, ids=ids: c.requisito_id == q.id or c.item_id in ids),
                       "lacuna": not ids and "sem item" or None})
    com_req = {x.item_id for x in ligacoes}
    for i in itens.values():  # itens sem requisito: aparecem para ninguém esquecer de rastrear
        if i.id not in com_req and i.tipo not in ("SUBTAREFA",) and i.status != m.ITEM_CANCELADO:
            linhas.append({"demanda": demandas.get(i.demanda_id), "requisito": None, "itens": [_item(i)],
                           "testes": _casos(lambda c, i=i: c.item_id == i.id), "lacuna": "sem requisito"})
    return linhas
