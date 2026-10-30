"""Gestão das regras de escopo por registro (`/api/seguranca/escopos`)."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.seguranca import escopo
from app.modules.seguranca.escopo import EscopoRegistro
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/seguranca/escopos", tags=["Segurança"])
ESC = "SEG_ESCOPOS"


class EscopoIn(BaseModel):
    recurso: str = Field(max_length=20)
    campo: str = Field(max_length=30)
    perfil_id: int | None = None
    usuario_id: int | None = None
    valores: list[int] = Field(default_factory=list, max_length=100)
    proprio_usuario: bool = False
    descricao: str | None = Field(default=None, max_length=200)
    ativo: bool = True


def _aplicar(db: Session, e: EscopoRegistro, dados: EscopoIn) -> None:
    e.recurso, e.campo, e.perfil_id, e.usuario_id = dados.recurso, dados.campo, dados.perfil_id, dados.usuario_id
    e.valores = ",".join(str(v) for v in dados.valores) or None
    e.proprio_usuario, e.descricao, e.ativo = dados.proprio_usuario, dados.descricao, dados.ativo
    escopo.validar(db, e)


def _escopo(db: Session, id: int, ctx: Contexto) -> EscopoRegistro:
    e = db.get(EscopoRegistro, id)
    if e is None or e.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Regra de escopo não encontrada")
    return e


@router.get("/catalogo")
def catalogo(_: Contexto = Depends(perm(ESC, "consultar"))):
    """Recursos e campos que aceitam escopo, e quais têm vínculo com o usuário ("próprio usuário")."""
    return [{"recurso": r, "descricao": d, "campos": [{"campo": c, "descricao": rot, "proprio_usuario": bool(p)}
                                                      for c, (rot, p) in campos.items()]}
            for r, (d, campos) in escopo.CATALOGO.items()]


@router.get("")
def listar(recurso: str | None = None, ctx: Contexto = Depends(perm(ESC, "consultar")), db: Session = Depends(get_db)):
    st = select(EscopoRegistro).where(EscopoRegistro.coligada_id == ctx.coligada.id)
    if recurso:
        st = st.where(EscopoRegistro.recurso == recurso)
    return [escopo.visao(db, e) for e in db.scalars(st.order_by(EscopoRegistro.recurso, EscopoRegistro.id))]


@router.post("", status_code=201)
def incluir(dados: EscopoIn, ctx: Contexto = Depends(perm(ESC, "incluir")), db: Session = Depends(get_db)):
    e = EscopoRegistro(coligada_id=ctx.coligada.id)
    _aplicar(db, e, dados)
    db.add(e)
    db.commit()
    return escopo.visao(db, e)


@router.put("/{id}")
def alterar(id: int, dados: EscopoIn, ctx: Contexto = Depends(perm(ESC, "alterar")), db: Session = Depends(get_db)):
    e = _escopo(db, id, ctx)
    _aplicar(db, e, dados)
    db.commit()
    return escopo.visao(db, e)


@router.delete("/{id}", status_code=204)
def excluir(id: int, ctx: Contexto = Depends(perm(ESC, "excluir")), db: Session = Depends(get_db)):
    db.delete(_escopo(db, id, ctx))
    db.commit()
