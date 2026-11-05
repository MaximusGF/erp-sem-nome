"""Retenção da auditoria (claude-1 — produção): política, pendências, arquivos gerados e execução manual."""
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.seguranca import retencao
from app.modules.seguranca.identidades_models import ArquivoAuditoria
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/seguranca/auditoria-retencao", tags=["Segurança"])
REC = "SEG_RETENCAO"


def _arquivo(a: ArquivoAuditoria) -> dict:
    return {"id": a.id, "tabela": a.tabela, "arquivo": a.arquivo, "sha256": a.sha256, "tamanho": a.tamanho,
            "linhas": a.linhas, "id_inicial": a.id_inicial, "id_final": a.id_final, "data_inicial": a.data_inicial,
            "data_final": a.data_final, "corte": a.corte, "gerado_em": a.gerado_em}


@router.get("")
def situacao(ctx: Contexto = Depends(perm(REC, "consultar")), db: Session = Depends(get_db)):
    return {"politica": retencao.politica(), "cortes": {t: retencao.corte(t) for t in retencao.TABELAS},
            "pendentes": retencao.pendentes(db),
            "arquivos": [_arquivo(a) for a in db.scalars(select(ArquivoAuditoria).order_by(
                ArquivoAuditoria.id.desc()).limit(200))]}


@router.post("/executar")
def executar(ctx: Contexto = Depends(perm(REC, "executar")), db: Session = Depends(get_db)):
    r = retencao.arquivar(db)
    db.commit()
    return r
