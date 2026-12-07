from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.crud import crud_router
from app.database import get_db
from app.modules.core.models import Coligada, Filial
from app.modules.core.schemas import ColigadaIn, ColigadaOut, FilialIn, FilialOut
from app.modules.seguranca.service import Contexto, perm
from app.security import require_admin

router = APIRouter(tags=["Core"])


@router.get("/coligadas", response_model=list[ColigadaOut])
def listar_coligadas(_: Contexto = Depends(perm("CFG_COLIGADAS")), db: Session = Depends(get_db)):
    return db.scalars(select(Coligada).order_by(Coligada.codigo)).all()


@router.post("/coligadas", response_model=ColigadaOut, status_code=201, dependencies=[Depends(require_admin)])
def criar_coligada(dados: ColigadaIn, db: Session = Depends(get_db)):
    coligada = Coligada(**dados.model_dump())
    db.add(coligada)
    db.flush()
    # empresa nova já nasce com os padrões de cada empresa (escala de proficiência, catálogos da engenharia),
    # sem esperar o servidor reiniciar
    from app.modules.desenvolvimento.padroes import garantir_padroes as padroes_desenvolvimento
    from app.modules.engenharia.regras import garantir_padroes as padroes_engenharia
    padroes_engenharia(db)
    padroes_desenvolvimento(db)
    from app.modules.ti_projetos.regras import garantir_empresa as padroes_ti  # claude-2 — Engenharia de Sistemas
    padroes_ti(db, coligada.id)
    from app.modules.entregas.service import garantir_empresa as padroes_entregas  # claude-2 — entregas por módulo
    padroes_entregas(db, coligada.id)
    db.commit()
    db.refresh(coligada)
    return coligada


@router.put("/coligadas/{id}", response_model=ColigadaOut, dependencies=[Depends(require_admin)])
def atualizar_coligada(id: int, dados: ColigadaIn, db: Session = Depends(get_db)):
    coligada = db.get(Coligada, id)
    if coligada is None:
        raise HTTPException(404, "Coligada não encontrada")
    if dados.cnpj != coligada.cnpj and db.scalar(select(func.count()).select_from(Filial).where(
            Filial.coligada_id == id)):
        raise RegraNegocio("CNPJ da coligada com filiais não pode ser alterado")
    for campo, valor in dados.model_dump().items():
        setattr(coligada, campo, valor)
    db.commit()
    return coligada


def _validar_filial(db: Session, ctx: Contexto, filial: Filial) -> None:
    coligada = db.get(Coligada, filial.coligada_id)
    if coligada is None:
        raise RegraNegocio("Coligada inválida")
    if not ctx.usuario.admin and filial.coligada_id != ctx.coligada.id:
        raise RegraNegocio("Filial deve pertencer à coligada atual")
    if filial.cnpj[:8] != coligada.cnpj[:8]:
        raise RegraNegocio("CNPJ da filial deve ter a mesma raiz (8 primeiros caracteres) da coligada")
    # claude-2 — V10 D2 (V10-CAD-04): inativar filial com contrato/título/OC/estoque em aberto exige a mudança societária
    from sqlalchemy import inspect as _inspect
    if filial.id and not filial.ativa and True in _inspect(filial).attrs.ativa.history.deleted:
        from app.modules.corporativo.v10_filial import exigir_sem_pendencias
        exigir_sem_pendencias(db, filial)


@router.post("/coligadas/{id}/filiais", response_model=FilialOut, status_code=201,
             dependencies=[Depends(require_admin)])
def criar_filial_na_coligada(id: int, dados: FilialIn, db: Session = Depends(get_db)):
    """Cadastra filial em qualquer coligada — inclusive a primeira, quando ainda não há filial para dar contexto."""
    coligada = db.get(Coligada, id)
    if coligada is None:
        raise HTTPException(404, "Coligada não encontrada")
    filial = Filial(**{**dados.model_dump(), "coligada_id": id})
    if filial.cnpj[:8] != coligada.cnpj[:8]:
        raise RegraNegocio("CNPJ da filial deve ter a mesma raiz (8 primeiros caracteres) da coligada")
    db.add(filial)
    db.commit()
    db.refresh(filial)
    return filial


router.include_router(crud_router(
    model=Filial, schema_in=FilialIn, schema_out=FilialOut, prefix="/filiais", tag="Core", recurso="CFG_FILIAIS",
    busca=("razao_social", "nome_fantasia", "cnpj", "codigo"), filtros_bool=("ativa",), ordem=Filial.codigo,
    coligada_exclusiva=True, validar=_validar_filial))
