"""V10 pacote C3 — consultas novas do módulo de expansão (/api/expansao/...): medição da melhoria, vitrine da peça,
funil da campanha, QR, agenda do consultor. Incluído no router principal antes das rotas genéricas."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.expansao import c3, motor
from app.modules.expansao.motor import RegistroExpansao
from app.modules.seguranca.service import Contexto, get_ctx

router = APIRouter()


def _reg(db: Session, ctx: Contexto, tipo: str, id: int, acao: str = "consultar") -> RegistroExpansao:
    e = motor.entidade(tipo)
    ctx.exigir(e.dominio, acao)
    r = db.get(RegistroExpansao, id)
    if r is None or r.tipo != tipo or r.coligada_id != ctx.coligada.id or (e.por_filial and r.filial_id not in ctx.filiais_ids):
        raise HTTPException(404, "Registro não encontrado")
    return r


@router.get("/melhoria/{id}/medicao")
def medicao_melhoria(id: int, data_avaliacao: str | None = None, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    """V10-BI-04: baseline observado (30 dias antes da implantação) e valor observado depois, lidos do indicador do BI."""
    return c3.medicao_melhoria(db, ctx, _reg(db, ctx, "melhoria", id), data_avaliacao)
