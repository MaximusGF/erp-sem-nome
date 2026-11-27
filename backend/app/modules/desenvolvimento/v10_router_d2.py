"""Rotas do pacote V10 D2 em desenvolvimento (sugestão de curso/trilha para a lacuna)."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.desenvolvimento import v10_d2
from app.modules.desenvolvimento.models import Competencia
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/desenvolvimento", tags=["RH — V10 D2"])


@router.get("/pdi-sugestoes")
def sugestoes_para_pdi(competencia_id: int, nivel: int | None = None,
                       ctx: Contexto = Depends(perm("RH_PDI", "consultar")), db: Session = Depends(get_db)):
    """Cursos e trilhas publicados da mesma competência (a rota fica fora de /pdis/{id}, que é numérica)."""
    c = db.get(Competencia, competencia_id)
    if c is None or c.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Competência não encontrada")
    return v10_d2.sugestoes(db, ctx.coligada.id, competencia_id, nivel)


@router.get("/lacunas-sugestoes")
def lacunas_sugestoes(ctx: Contexto = Depends(perm("RH_PDI", "ver_todos")), db: Session = Depends(get_db)):
    """Lacunas do RH com sugestões e o corpo pré-preenchido do PDI (o PDI nasce em rascunho pelo POST /pdis)."""
    return v10_d2.lacunas_com_sugestoes(db, ctx)
