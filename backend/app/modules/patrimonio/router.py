from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import Money, OrmModel, RegraNegocio
from app.crud import crud_router
from app.database import get_db
from app.modules.core.models import Filial
from app.modules.seguranca.service import get_filial, perm_rotas
from app.modules.patrimonio import service
from app.modules.patrimonio.models import Bem, CalculoDepreciacao, Depreciacao, GrupoPatrimonial
from app.modules.patrimonio.models_gestao import HistoricoValor

router = APIRouter(prefix="/patrimonio", tags=["Patrimônio"], dependencies=[Depends(perm_rotas({
    "/patrimonio/grupos": "PAT_GRUPOS", "/patrimonio/bens": "PAT_BENS", "/patrimonio/calculos": "PAT_DEPRECIACAO",
}))])


class GrupoIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=10)
    descricao: str = Field(min_length=1, max_length=80)
    taxa_anual: Money = Field(gt=0, le=100)
    conta_ativo_id: int | None = None
    conta_depreciacao_acumulada_id: int | None = None
    conta_despesa_id: int | None = None

    @model_validator(mode="after")
    def _contas(self):
        contas = [self.conta_ativo_id, self.conta_depreciacao_acumulada_id, self.conta_despesa_id]
        if any(contas) and not all(contas):
            raise ValueError("Informe as três contas contábeis do grupo ou nenhuma")
        return self


class GrupoOut(GrupoIn, OrmModel):
    id: int


class BemIn(BaseModel):
    plaqueta: str = Field(min_length=1, max_length=20)
    descricao: str = Field(min_length=2, max_length=120)
    grupo_id: int
    data_aquisicao: date
    data_inicio_depreciacao: date | None = None
    valor_aquisicao: Money = Field(gt=0)
    valor_residual: Money = Field(default=Decimal(0), ge=0)
    taxa_anual: Money | None = Field(default=None, gt=0, le=100)
    fornecedor_id: int | None = None
    numero_nota: str | None = None
    centro_custo_id: int | None = None
    localizacao: str | None = None

    @model_validator(mode="after")
    def _validar(self):
        self.data_inicio_depreciacao = self.data_inicio_depreciacao or self.data_aquisicao
        if self.data_inicio_depreciacao < self.data_aquisicao:
            raise ValueError("Início da depreciação anterior à aquisição")
        if self.valor_residual >= self.valor_aquisicao:
            raise ValueError("Valor residual deve ser menor que o valor de aquisição")
        if self.data_aquisicao > date.today():
            raise ValueError("Data de aquisição futura")
        return self


class BemOut(BemIn, OrmModel):
    id: int
    filial_id: int
    status: str
    data_baixa: date | None
    valor_venda: Money | None
    motivo_baixa: str | None
    depreciacao_acumulada: Money = Decimal(0)
    valor_contabil: Money = Decimal(0)


class BaixaBemIn(BaseModel):
    data: date
    valor_venda: Money = Field(default=Decimal(0), ge=0)
    motivo: str = Field(min_length=3, max_length=200)


class CalculoIn(BaseModel):
    ano: int = Field(ge=2000, le=2100)
    mes: int = Field(ge=1, le=12)


router.include_router(crud_router(model=GrupoPatrimonial, schema_in=GrupoIn, schema_out=GrupoOut, prefix="/grupos",
                                  tag="Patrimônio", recurso="PAT_GRUPOS", coligada_exclusiva=True, busca=("codigo", "descricao")))


def _bem_out(db: Session, bem: Bem) -> BemOut:
    out = BemOut.model_validate(bem)
    out.depreciacao_acumulada = service.depreciacao_acumulada(db, bem.id)
    out.valor_contabil = service.valor_contabil(db, bem)  # inclui benfeitorias, reavaliações e perdas
    return out


def _obter(db: Session, id: int, filial: Filial) -> Bem:
    bem = db.get(Bem, id)
    if bem is None or bem.filial_id != filial.id:
        raise HTTPException(404, "Bem não encontrado")
    return bem


@router.get("/bens", response_model=list[BemOut])
def listar_bens(status: str | None = None, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    stmt = select(Bem).where(Bem.filial_id == filial.id).order_by(Bem.plaqueta)
    if status:
        stmt = stmt.where(Bem.status == status)
    return [_bem_out(db, b) for b in db.scalars(stmt)]


@router.post("/bens", response_model=BemOut, status_code=201)
def criar_bem(dados: BemIn, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    bem = Bem(filial_id=filial.id, **dados.model_dump())
    db.add(bem)
    db.commit()
    return _bem_out(db, bem)


@router.put("/bens/{id}", response_model=BemOut)
def atualizar_bem(id: int, dados: BemIn, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    bem = _obter(db, id, filial)
    if bem.status != "ATIVO":
        raise RegraNegocio("Bem baixado não pode ser alterado")
    incorporado = db.scalar(select(HistoricoValor.origem_id).where(
        HistoricoValor.bem_id == bem.id, HistoricoValor.tipo == "AQUISICAO", HistoricoValor.origem == "PAT_AQUISICAO"))
    if incorporado and (dados.valor_aquisicao != bem.valor_aquisicao or dados.data_aquisicao != bem.data_aquisicao):
        raise RegraNegocio("Bem incorporado pela aquisição patrimonial: custo e data mudam por estorno da aquisição "
                           "ou por ajuste")
    if service.depreciacao_acumulada(db, bem.id) > 0:
        for campo in ("valor_aquisicao", "valor_residual", "taxa_anual", "grupo_id", "data_inicio_depreciacao"):
            if getattr(dados, campo) != getattr(bem, campo):
                raise RegraNegocio(f"Bem já depreciado: '{campo}' não pode ser alterado")
    for campo, valor in dados.model_dump().items():
        setattr(bem, campo, valor)
    db.commit()
    return _bem_out(db, bem)


@router.get("/bens/{id}/depreciacoes")
def depreciacoes(id: int, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    _obter(db, id, filial)
    return [{"ano": d.ano, "mes": d.mes, "valor": float(d.valor)} for d in db.scalars(
        select(Depreciacao).where(Depreciacao.bem_id == id).order_by(Depreciacao.ano, Depreciacao.mes))]


@router.post("/bens/{id}/baixar")
def baixar(id: int, dados: BaixaBemIn, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    r = service.baixar(db, _obter(db, id, filial), dados.data, dados.valor_venda, dados.motivo)
    db.commit()
    return r


@router.post("/bens/{id}/estornar-baixa", response_model=BemOut)
def estornar_baixa(id: int, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    bem = _obter(db, id, filial)
    service.estornar_baixa(db, bem)
    db.commit()
    return _bem_out(db, bem)


@router.get("/calculos")
def calculos(filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    return [{"id": c.id, "ano": c.ano, "mes": c.mes, "valor_total": float(c.valor_total)} for c in db.scalars(
        select(CalculoDepreciacao).where(CalculoDepreciacao.filial_id == filial.id)
        .order_by(CalculoDepreciacao.ano.desc(), CalculoDepreciacao.mes.desc()))]


@router.post("/calculos")
def calcular(dados: CalculoIn, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    calc = service.calcular(db, filial.id, dados.ano, dados.mes)
    db.commit()
    return {"id": calc.id, "ano": calc.ano, "mes": calc.mes, "valor_total": float(calc.valor_total)}


@router.post("/calculos/estornar-ultimo", status_code=204)
def estornar_ultimo(filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    service.estornar_calculo(db, filial.id)
    db.commit()
