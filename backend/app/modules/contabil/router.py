from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.crud import crud_router
from app.database import get_db
from app.modules.contabil import service
from app.modules.contabil.models import (
    CentroCusto, EventoContabil, HistoricoPadrao, Lancamento, OrcamentoContabil, ParametroContabil, Partida,
    PeriodoContabil, PlanoConta,
)
from app.modules.contabil.schemas import (
    ApuracaoIn, CentroCustoIn, CentroCustoOut, EventoIn, EventoOut, HistoricoIn, HistoricoOut, LancamentoIn,
    LancamentoOut, OrcamentoIn, OrcamentoOut, ParametroIn, ParametroOut, PeriodoIn, PeriodoOut, PlanoContaIn,
    PlanoContaOut,
)
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/contabil", tags=["Contábil"])
PLANO, LANC, REL, PER, PAR, ORC = (perm("CTB_PLANO"), perm("CTB_LANCAMENTOS"), perm("CTB_RELATORIOS"),
                                   perm("CTB_PERIODOS"), perm("CTB_PARAMETROS"), perm("CTB_ORCAMENTO"))


def _conta(db: Session, id: int, ctx: Contexto) -> PlanoConta:
    conta = db.get(PlanoConta, id)
    if conta is None or conta.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Conta não encontrada")
    return conta


def _filiais(ctx: Contexto) -> list[int] | None:
    return [ctx.filial.id] if ctx.filial else None


# ---- Plano de contas --------------------------------------------------------

@router.get("/contas", response_model=list[PlanoContaOut])
def listar_contas(q: str | None = None, analiticas: bool | None = None, ctx: Contexto = Depends(PLANO),
                  db: Session = Depends(get_db)):
    stmt = select(PlanoConta).where(PlanoConta.coligada_id == ctx.coligada.id).order_by(PlanoConta.codigo)
    if q:
        stmt = stmt.where(PlanoConta.codigo.startswith(q) | PlanoConta.descricao.ilike(f"%{q}%"))
    if analiticas is not None:
        stmt = stmt.where(PlanoConta.tipo == ("ANALITICA" if analiticas else "SINTETICA"))
    return db.scalars(stmt).all()


@router.post("/contas", response_model=PlanoContaOut, status_code=201)
def criar_conta(dados: PlanoContaIn, ctx: Contexto = Depends(PLANO), db: Session = Depends(get_db)):
    conta = PlanoConta(coligada_id=ctx.coligada.id, **dados.model_dump())
    service.validar_conta(db, conta, nova=True)
    db.add(conta)
    db.commit()
    return conta


@router.put("/contas/{id}", response_model=PlanoContaOut)
def atualizar_conta(id: int, dados: PlanoContaIn, ctx: Contexto = Depends(PLANO), db: Session = Depends(get_db)):
    conta = _conta(db, id, ctx)
    if dados.codigo != conta.codigo:
        raise RegraNegocio("O código da conta não pode ser alterado")
    with db.no_autoflush:
        for campo, valor in dados.model_dump().items():
            setattr(conta, campo, valor)
        service.validar_conta(db, conta, nova=False)
    db.commit()
    return conta


@router.delete("/contas/{id}", status_code=204)
def excluir_conta(id: int, ctx: Contexto = Depends(PLANO), db: Session = Depends(get_db)):
    conta = _conta(db, id, ctx)
    if db.scalar(select(func.count()).select_from(PlanoConta).where(
            PlanoConta.coligada_id == ctx.coligada.id, PlanoConta.codigo.like(conta.codigo + ".%"))):
        raise RegraNegocio("Conta possui subcontas")
    if db.scalar(select(func.count()).select_from(Partida).where(Partida.conta_id == id)):
        raise RegraNegocio("Conta possui lançamentos; inative-a em vez de excluir")
    db.delete(conta)
    db.commit()


router.include_router(crud_router(model=CentroCusto, schema_in=CentroCustoIn, schema_out=CentroCustoOut,
                                  prefix="/centros-custo", tag="Contábil", recurso="CTB_PLANO",
                                  busca=("codigo", "descricao"), coligada_exclusiva=True))
router.include_router(crud_router(model=HistoricoPadrao, schema_in=HistoricoIn, schema_out=HistoricoOut,
                                  prefix="/historicos", tag="Contábil", recurso="CTB_PLANO",
                                  busca=("codigo", "texto"), coligada_exclusiva=True))


def _validar_evento(db: Session, ctx: Contexto, ev: EventoContabil) -> None:
    for conta_id in (ev.conta_debito_id, ev.conta_credito_id):
        if conta_id:
            conta = db.get(PlanoConta, conta_id)
            if conta is None or conta.coligada_id != ctx.coligada.id or conta.tipo != "ANALITICA":
                raise RegraNegocio("Conta do evento deve ser analítica e da coligada atual")


router.include_router(crud_router(model=EventoContabil, schema_in=EventoIn, schema_out=EventoOut, prefix="/eventos",
                                  tag="Contábil", recurso="CTB_PARAMETROS", coligada_exclusiva=True,
                                  validar=_validar_evento))


# ---- Parâmetros -------------------------------------------------------------

@router.get("/parametros", response_model=list[ParametroOut])
def listar_parametros(ctx: Contexto = Depends(PAR), db: Session = Depends(get_db)):
    return db.scalars(select(ParametroContabil).where(ParametroContabil.coligada_id == ctx.coligada.id)
                      .order_by(ParametroContabil.chave)).all()


@router.put("/parametros", response_model=ParametroOut)
def salvar_parametro(dados: ParametroIn, ctx: Contexto = Depends(PAR), db: Session = Depends(get_db)):
    conta = _conta(db, dados.conta_id, ctx)
    if conta.tipo != "ANALITICA":
        raise RegraNegocio("Parâmetro deve apontar para uma conta analítica")
    param = db.get(ParametroContabil, (ctx.coligada.id, dados.chave))
    if param is None:
        param = ParametroContabil(coligada_id=ctx.coligada.id, chave=dados.chave)
        db.add(param)
    param.conta_id = dados.conta_id
    db.commit()
    return param


# ---- Lançamentos ------------------------------------------------------------

@router.get("/lancamentos", response_model=list[LancamentoOut])
def listar_lancamentos(de: date | None = None, ate: date | None = None, origem: str | None = None,
                       limit: int = Query(500, le=5000), ctx: Contexto = Depends(LANC),
                       db: Session = Depends(get_db)):
    stmt = select(Lancamento).where(Lancamento.coligada_id == ctx.coligada.id)
    if ctx.filial:
        stmt = stmt.where((Lancamento.filial_id == ctx.filial.id) | Lancamento.filial_id.is_(None))
    if de:
        stmt = stmt.where(Lancamento.data >= de)
    if ate:
        stmt = stmt.where(Lancamento.data <= ate)
    if origem:
        stmt = stmt.where(Lancamento.origem == origem)
    return db.scalars(stmt.order_by(Lancamento.data.desc(), Lancamento.numero.desc()).limit(limit)).all()


@router.post("/lancamentos", response_model=LancamentoOut, status_code=201)
def criar_lancamento(dados: LancamentoIn, ctx: Contexto = Depends(LANC), db: Session = Depends(get_db)):
    lanc = service.lancar(db, coligada_id=ctx.coligada.id, filial_id=ctx.filial.id if ctx.filial else None,
                          data=dados.data, historico=dados.historico,
                          partidas=[service.PartidaDados(**p.model_dump()) for p in dados.partidas])
    db.commit()
    return lanc


@router.post("/lancamentos/{id}/estornar", response_model=LancamentoOut)
def estornar_lancamento(id: int, data: date | None = None, ctx: Contexto = Depends(LANC),
                        db: Session = Depends(get_db)):
    lanc = db.get(Lancamento, id)
    if lanc is None or lanc.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Lançamento não encontrado")
    if lanc.origem not in ("MANUAL", "APURACAO"):
        raise RegraNegocio(f"Lançamento gerado por integração ({lanc.origem}); estorne pelo documento de origem")
    inverso = service.estornar(db, lanc, data)
    db.commit()
    return inverso


# ---- Períodos, orçamento e apuração -----------------------------------------

@router.get("/periodos", response_model=list[PeriodoOut])
def listar_periodos(ctx: Contexto = Depends(PER), db: Session = Depends(get_db)):
    return db.scalars(select(PeriodoContabil).where(PeriodoContabil.coligada_id == ctx.coligada.id)
                      .order_by(PeriodoContabil.ano.desc(), PeriodoContabil.mes.desc())).all()


@router.put("/periodos", response_model=PeriodoOut)
def definir_periodo(dados: PeriodoIn, ctx: Contexto = Depends(PER), db: Session = Depends(get_db)):
    return service.definir_periodo(db, ctx.coligada.id, dados.ano, dados.mes, dados.fechado)


@router.get("/orcamentos", response_model=list[OrcamentoOut])
def listar_orcamentos(ano: int, ctx: Contexto = Depends(ORC), db: Session = Depends(get_db)):
    return db.scalars(select(OrcamentoContabil).where(OrcamentoContabil.coligada_id == ctx.coligada.id,
                                                      OrcamentoContabil.ano == ano)).all()


@router.put("/orcamentos", response_model=OrcamentoOut)
def salvar_orcamento(dados: OrcamentoIn, ctx: Contexto = Depends(ORC), db: Session = Depends(get_db)):
    conta = _conta(db, dados.conta_id, ctx)
    if conta.tipo != "ANALITICA":
        raise RegraNegocio("Orçamento deve ser feito em conta analítica")
    cc = (OrcamentoContabil.centro_custo_id.is_(None) if dados.centro_custo_id is None
          else OrcamentoContabil.centro_custo_id == dados.centro_custo_id)
    orc = db.scalar(select(OrcamentoContabil).where(
        OrcamentoContabil.coligada_id == ctx.coligada.id, OrcamentoContabil.conta_id == dados.conta_id, cc,
        OrcamentoContabil.ano == dados.ano, OrcamentoContabil.mes == dados.mes))
    if orc is None:
        orc = OrcamentoContabil(coligada_id=ctx.coligada.id, **dados.model_dump())
        db.add(orc)
    orc.valor = dados.valor
    db.commit()
    return orc


@router.post("/apuracao-resultado", response_model=LancamentoOut)
def apurar(dados: ApuracaoIn, ctx: Contexto = Depends(PER), db: Session = Depends(get_db)):
    return service.apurar_resultado(db, ctx.coligada.id, dados.data)


# ---- Relatórios -------------------------------------------------------------

@router.get("/balancete")
def balancete(inicio: date, fim: date, ctx: Contexto = Depends(REL), db: Session = Depends(get_db)):
    return service.balancete(db, ctx.coligada.id, inicio, fim, _filiais(ctx))


@router.get("/razao")
def razao(conta_id: int, inicio: date, fim: date, ctx: Contexto = Depends(REL), db: Session = Depends(get_db)):
    return service.razao(db, ctx.coligada.id, conta_id, inicio, fim, _filiais(ctx))


@router.get("/dre")
def dre(inicio: date, fim: date, ctx: Contexto = Depends(REL), db: Session = Depends(get_db)):
    return service.dre(db, ctx.coligada.id, inicio, fim, _filiais(ctx))


@router.get("/balanco")
def balanco(data: date, ctx: Contexto = Depends(REL), db: Session = Depends(get_db)):
    return service.balanco(db, ctx.coligada.id, data, _filiais(ctx))


@router.get("/orcado-realizado")
def orcado_realizado(ano: int, ctx: Contexto = Depends(ORC), db: Session = Depends(get_db)):
    return service.orcado_realizado(db, ctx.coligada.id, ano)
