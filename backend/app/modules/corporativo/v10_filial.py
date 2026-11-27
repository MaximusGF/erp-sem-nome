"""V10 pacote D2 (V10-CAD-04): o que ainda está aberto numa filial antes de inativá-la."""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.core.models import Filial


def pendencias_filial(db: Session, filial_id: int) -> dict:
    """Contagens do que impede inativar a filial sem decisão: contratos, títulos, ordens de compra e saldo em estoque."""
    from app.modules.compras.models import OC_ABERTAS, OrdemCompra
    from app.modules.contratos.models import Contrato
    from app.modules.estoque.models import LocalEstoque, SaldoEstoque
    from app.modules.financeiro.models import ABERTO, PARCIAL, Titulo
    contratos = db.scalar(select(func.count()).select_from(Contrato).where(
        Contrato.filial_id == filial_id, Contrato.estado.in_(("APROVADO", "EM_ASSINATURA", "VIGENTE")))) or 0
    titulos = db.scalar(select(func.count()).select_from(Titulo).where(
        Titulo.filial_id == filial_id, Titulo.status.in_((ABERTO, PARCIAL)))) or 0
    ocs = db.scalar(select(func.count()).select_from(OrdemCompra).where(
        OrdemCompra.filial_id == filial_id, OrdemCompra.status.in_(OC_ABERTAS))) or 0
    estoque = db.scalar(select(func.count()).select_from(SaldoEstoque).join(
        LocalEstoque, LocalEstoque.id == SaldoEstoque.local_id).where(
        LocalEstoque.filial_id == filial_id, SaldoEstoque.quantidade > 0)) or 0
    itens = {"contratos_vigentes": contratos, "titulos_abertos": titulos, "ordens_de_compra_abertas": ocs,
             "itens_com_saldo_em_estoque": estoque}
    return {"filial_id": filial_id, "pendencias": itens, "total": sum(itens.values()), "pode_inativar": not any(itens.values())}


def exigir_sem_pendencias(db: Session, filial: Filial) -> None:
    """Usado pelo cadastro de filiais: quem inativa com pendência precisa abrir a mudança societária com exceção."""
    from app.common import RegraNegocio
    p = pendencias_filial(db, filial.id)
    if not p["pode_inativar"]:
        resumo = ", ".join(f"{v} {k.replace('_', ' ')}" for k, v in p["pendencias"].items() if v)
        raise RegraNegocio(f"A filial tem pendências ({resumo}). Inative por Mudanças organizacionais, "
                           "com a exceção justificada.")


# ---- rota ----------------------------------------------------------------------------------------------

from fastapi import APIRouter, Depends, HTTPException  # noqa: E402

from app.database import get_db  # noqa: E402
from app.modules.seguranca.service import Contexto, perm  # noqa: E402

router = APIRouter(prefix="/corporativo", tags=["Corporativo / V10 D2"])


@router.get("/filiais/{id}/impacto-inativacao")
def impacto_inativacao(id: int, ctx: Contexto = Depends(perm("CFG_FILIAIS", "consultar")), db: Session = Depends(get_db)):
    f = db.get(Filial, id)
    if f is None or f.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Filial não encontrada")
    return pendencias_filial(db, id)
