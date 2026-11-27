"""Fábrica de rotas CRUD para cadastros simples, com permissão por recurso e escopo de coligada.

Atenção: não usar `from __future__ import annotations` aqui — o FastAPI
precisa resolver `schema_in` no momento em que as funções são definidas.
"""
from typing import Callable

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.paginacao import Pagina, pagina
from app.modules.seguranca.service import Contexto, perm


def crud_router(*, model, schema_in, schema_out, prefix: str, tag: str, recurso: str,
                busca: tuple[str, ...] = (), filtros_bool: tuple[str, ...] = (), ordem=None,
                escopo_coligada: bool = False, coligada_exclusiva: bool = False, grupo: bool = False,
                validar: Callable | None = None, escopo_registro: tuple[str, Callable] | None = None) -> APIRouter:
    """escopo_coligada: `coligada_id` opcional — vazio = compartilhado entre coligadas.
    coligada_exclusiva: `coligada_id` obrigatório — só a coligada atual enxerga e grava.
    grupo: regra de `app/grupo.py` (27/11/2026) — vazio = do grupo (todos veem, só o administrador altera/exclui);
    o cadastro novo é da empresa atual (o administrador pode escolher outra ou o grupo).
    escopo_registro: (recurso do catálogo de `seguranca.escopo`, função que devolve o mapa campo → coluna/cláusula):
    a lista é filtrada e o registro fora do escopo responde 404 no detalhe, na alteração e na exclusão."""
    from app.modules.seguranca import escopo
    router = APIRouter(prefix=prefix, tags=[tag])
    acesso = perm(recurso)

    def _visivel(obj, ctx: Contexto) -> bool:
        if coligada_exclusiva:
            return obj.coligada_id == ctx.coligada.id
        return not (escopo_coligada or grupo) or obj.coligada_id in (None, ctx.coligada.id)

    def _obter(db: Session, id: int, ctx: Contexto, alterar: bool = False):
        obj = db.get(model, id)
        if obj is None or not _visivel(obj, ctx):
            raise HTTPException(404, "Registro não encontrado")
        if grupo and alterar:
            from app.grupo import exigir_alteravel
            exigir_alteravel(obj, ctx)
        if escopo_registro:
            escopo.exigir(db, ctx, escopo_registro[0], model, obj.id, escopo_registro[1]())
        return obj

    def _aplicar(db: Session, obj, dados, ctx: Contexto):
        valores = dados.model_dump()
        if coligada_exclusiva:
            valores["coligada_id"] = ctx.coligada.id
        elif grupo:
            from app.grupo import coligada_do_novo
            if obj.id is None:
                valores["coligada_id"] = coligada_do_novo(ctx, dados)
            elif ctx.usuario.admin and "coligada_id" in dados.model_fields_set:
                valores["coligada_id"] = coligada_do_novo(ctx, dados)  # o administrador redistribui
            else:
                valores["coligada_id"] = obj.coligada_id  # alteração comum não muda o dono
        elif escopo_coligada and valores.get("coligada_id") not in (None, ctx.coligada.id):
            raise RegraNegocio("Registro só pode ser exclusivo da coligada atual ou compartilhado")
        for campo, valor in valores.items():
            setattr(obj, campo, valor)
        if validar:
            validar(db, ctx, obj)

    @router.get("", response_model=list[schema_out])
    def listar(request: Request, q: str | None = None, pag: Pagina = Depends(pagina),
               ctx: Contexto = Depends(acesso), db: Session = Depends(get_db)):
        stmt = select(model)
        if coligada_exclusiva:
            stmt = stmt.where(model.coligada_id == ctx.coligada.id)
        elif escopo_coligada or grupo:
            stmt = stmt.where(or_(model.coligada_id.is_(None), model.coligada_id == ctx.coligada.id))
        if escopo_registro:
            clausula = escopo.condicao(db, ctx, escopo_registro[0], escopo_registro[1]())
            if clausula is not None:
                stmt = stmt.where(clausula)
        if q and busca:
            stmt = stmt.where(or_(*(getattr(model, c).ilike(f"%{q}%") for c in busca)))
        for campo in filtros_bool:
            valor = request.query_params.get(campo)
            if valor is not None:
                stmt = stmt.where(getattr(model, campo) == (valor.lower() == "true"))
        # paginação no servidor: teto de 1000 por página e total em X-Total-Count (claude-1 — produção)
        return pag.aplicar(db, stmt.order_by(ordem if ordem is not None else model.id))

    @router.get("/{id}", response_model=schema_out)
    def obter(id: int, ctx: Contexto = Depends(acesso), db: Session = Depends(get_db)):
        return _obter(db, id, ctx)

    @router.post("", response_model=schema_out, status_code=201)
    def criar(dados: schema_in, ctx: Contexto = Depends(acesso), db: Session = Depends(get_db)):
        obj = model()
        with db.no_autoflush:
            _aplicar(db, obj, dados, ctx)
        db.add(obj)
        db.commit()
        db.refresh(obj)
        return obj

    @router.put("/{id}", response_model=schema_out)
    def atualizar(id: int, dados: schema_in, ctx: Contexto = Depends(acesso), db: Session = Depends(get_db)):
        obj = _obter(db, id, ctx, alterar=True)
        with db.no_autoflush:
            _aplicar(db, obj, dados, ctx)
        db.commit()
        db.refresh(obj)
        return obj

    @router.delete("/{id}", status_code=204)
    def excluir(id: int, ctx: Contexto = Depends(acesso), db: Session = Depends(get_db)):
        db.delete(_obter(db, id, ctx, alterar=True))
        db.commit()

    return router
