from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.integracoes import resolucao, trace
from app.modules.integracoes.resolucao_models import PendenciaCadastral
from app.modules.seguranca.service import Contexto, exigir_alcance_global, perm

router = APIRouter(prefix="/integracoes", tags=["Integrações — resolução cadastral e trace"])
MON = "INT_MONITOR"


def _pendencia(db: Session, id: int, ctx: Contexto) -> PendenciaCadastral:
    p = db.get(PendenciaCadastral, id)
    if p is None or p.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Pendência não encontrada")
    return p


@router.get("/pendencias-cadastrais")
def fila(estado: str = "ABERTA", ctx: Contexto = Depends(perm(MON, "consultar")), db: Session = Depends(get_db)):
    return resolucao.fila(db, ctx.coligada.id, estado.upper())


class ResolverIn(BaseModel):
    registro_id: int


@router.post("/pendencias-cadastrais/{id}/mapear")
def mapear(id: int, dados: ResolverIn, ctx: Contexto = Depends(perm(MON, "reprocessar")), db: Session = Depends(get_db)):
    """Diz qual registro do ERP corresponde ao código da origem; o mapeamento fica e as operações são reprocessadas."""
    r = resolucao.resolver(db, _pendencia(db, id, ctx), dados.registro_id, ctx.usuario.id)
    db.commit()
    return r


class CadastroParceiroIn(BaseModel):
    nome: str = Field(min_length=2, max_length=150)
    uf: str = Field(min_length=2, max_length=2)
    cidade: str | None = None
    email: str | None = None
    telefone: str | None = None


@router.post("/pendencias-cadastrais/{id}/cadastrar")
def cadastrar(id: int, dados: CadastroParceiroIn, ctx: Contexto = Depends(perm(MON, "reprocessar")),
              db: Session = Depends(get_db)):
    r = resolucao.cadastrar_parceiro(db, _pendencia(db, id, ctx), {k: v for k, v in dados.model_dump().items() if v},
                                     ctx.usuario.id)
    db.commit()
    return r


class DescarteIn(BaseModel):
    motivo: str = Field(min_length=5, max_length=300)


@router.post("/pendencias-cadastrais/{id}/descartar")
def descartar(id: int, dados: DescarteIn, ctx: Contexto = Depends(perm(MON, "reprocessar")), db: Session = Depends(get_db)):
    r = resolucao.descartar(db, _pendencia(db, id, ctx), dados.motivo, ctx.usuario.id)
    db.commit()
    return r


# claude-2 — pentest CL02: os spans (int_spans) não têm empresa e trazem external_id, erros e URL de webhook de todas
# as coligadas; como as demais telas técnicas globais (PT08), só administrador ou quem acessa todas as empresas.
@router.get("/traces")
def traces(somente_erros: bool = False, limite: int = Query(100, le=500), ctx: Contexto = Depends(perm(MON, "consultar")),
           db: Session = Depends(get_db)):
    exigir_alcance_global(db, ctx)
    return trace.recentes(db, limite, somente_erros)


@router.get("/traces/{trace_id}")
def ver_trace(trace_id: str, ctx: Contexto = Depends(perm(MON, "consultar")), db: Session = Depends(get_db)):
    exigir_alcance_global(db, ctx)
    return trace.arvore(db, trace_id.lower())
