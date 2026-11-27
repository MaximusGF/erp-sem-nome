from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.crud import crud_router
from app.database import get_db
from app.paginacao import Pagina, pagina
from app.modules.contabil import ecd, gestao, service
from app.modules.contabil.models import (
    CentroCusto, CompetenciaLancada, EliminacaoConsolidacao, EventoContabil, HistoricoPadrao, Lancamento,
    LoteContabil, OrcamentoContabil, ParametroContabil, Partida, PeriodoContabil, PlanoConta, ProgramacaoCompetencia,
    ReaberturaPeriodo,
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
                       pag: Pagina = Depends(pagina), ctx: Contexto = Depends(LANC),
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
    return pag.aplicar(db, stmt.order_by(Lancamento.data.desc(), Lancamento.numero.desc()))


@router.post("/lancamentos", response_model=LancamentoOut, status_code=201)
def criar_lancamento(dados: LancamentoIn, ctx: Contexto = Depends(LANC), db: Session = Depends(get_db)):
    from app.modules.plataforma import service as plataforma  # motor de regras no lançamento manual
    codigos = [c.codigo for c in db.scalars(select(PlanoConta).where(PlanoConta.id.in_([p.conta_id for p in dados.partidas])))]
    plataforma.aplicar(db, ctx.coligada.id, "LANCAMENTO_MANUAL", {
        "valor": sum((p.valor for p in dados.partidas if p.tipo == "D"), 0), "contas": codigos, "historico": dados.historico,
        "data": dados.data.isoformat(), "filial": ctx.filial.codigo if ctx.filial else None}, ctx.usuario.id)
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
    from datetime import date as _date
    if not dados.fechado and service.periodo_fechado(db, ctx.coligada.id, _date(dados.ano, dados.mes, 1)):
        # v5 11-04: período encerrado não volta a ser editável sem a reabertura formal (motivo e trilha)
        raise RegraNegocio("Período fechado: use a reabertura (Contábil → Períodos → Reabrir), que registra o motivo")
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


# ---- gestão contábil: lotes, competência, conciliação, reabertura, demonstrações, ECD -------------

class PartidaLoteIn(BaseModel):
    conta_id: int
    tipo: Literal["D", "C"]
    valor: Decimal = Field(gt=0)
    centro_custo_id: int | None = None
    historico: str | None = Field(default=None, max_length=250)


class ItemLoteIn(BaseModel):
    data: date
    historico: str = Field(min_length=3, max_length=250)
    filial_id: int | None = None
    partidas: list[PartidaLoteIn] = Field(min_length=2)


class LoteIn(BaseModel):
    descricao: str = Field(min_length=3, max_length=120)
    itens: list[ItemLoteIn] = Field(min_length=1, max_length=5000)


class ProgramacaoIn(BaseModel):
    tipo: Literal["PROVISAO", "APROPRIACAO"]
    descricao: str = Field(min_length=3, max_length=120)
    conta_debito_id: int
    conta_credito_id: int
    centro_custo_id: int | None = None
    filial_id: int | None = None
    valor_total: Decimal = Field(gt=0)
    parcelas: int = Field(ge=1, le=360)
    competencia_inicial: str = Field(pattern=r"^\d{4}-\d{2}$")
    ativa: bool = True


class CompetenciaIn(BaseModel):
    competencia: str = Field(pattern=r"^\d{4}-\d{2}$")


class JustificativaIn(BaseModel):
    conta_id: int
    data_base: date
    justificativa: str = Field(min_length=10, max_length=500)


class ReaberturaIn(BaseModel):
    ano: int
    mes: int = Field(ge=1, le=12)
    motivo: str = Field(min_length=10, max_length=500)


class FechamentoIn(BaseModel):
    ano: int
    mes: int = Field(ge=1, le=12)
    forcar: bool = False
    motivo: str | None = Field(default=None, max_length=500)


class ConsolidacaoIn(BaseModel):
    coligadas: list[int] = Field(min_length=2)
    data_base: date
    grupo: str = Field(default="PADRAO", max_length=30)


class EliminacaoIn(BaseModel):
    grupo: str = Field(default="PADRAO", max_length=30)
    data_base: date
    codigo_conta: str = Field(min_length=1, max_length=30)
    valor: Decimal
    historico: str = Field(min_length=5, max_length=200)


class SignatarioIn(BaseModel):
    nome: str = Field(min_length=3, max_length=100)
    cpf: str = Field(pattern=r"^\d{11}$")
    crc: str | None = None
    uf_crc: str | None = Field(default=None, max_length=2)
    email: str | None = None
    telefone: str | None = None
    qualificacao: str | None = None
    codigo: str | None = Field(default=None, max_length=3)


class EcdIn(BaseModel):
    ano: int = Field(ge=2000, le=2100)
    cod_ver: str = Field(default="9.00", max_length=5)
    nire: str = Field(default="", max_length=11)
    municipio: str = Field(default="", max_length=60)
    plano_referencial: str = Field(default="1", max_length=2)
    numero_livro: int = Field(default=1, ge=1)
    contador: SignatarioIn
    responsavel: SignatarioIn


def _lote(db: Session, id: int, ctx: Contexto) -> LoteContabil:
    lote = db.get(LoteContabil, id)
    if lote is None or lote.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Lote não encontrado")
    return lote


def _lote_out(lote: LoteContabil) -> dict:
    import json
    return {"id": lote.id, "numero": lote.numero, "descricao": lote.descricao, "estado": lote.estado,
            "origem": lote.origem, "criado_por": lote.criado_por, "conferido_por": lote.conferido_por,
            "efetivado_em": lote.efetivado_em, "quantidade": len(lote.itens),
            "total": float(sum((Decimal(str(p["valor"])) for i in lote.itens for p in json.loads(i.partidas)
                                if p["tipo"] == "D"), Decimal(0))),
            "itens": [{"id": i.id, "data": i.data, "historico": i.historico, "partidas": json.loads(i.partidas),
                       "lancamento_id": i.lancamento_id} for i in lote.itens]}


@router.get("/lotes")
def listar_lotes(estado: str | None = None, ctx: Contexto = Depends(perm("CTB_LANCAMENTOS", "consultar")),
                 db: Session = Depends(get_db)):
    st = select(LoteContabil).where(LoteContabil.coligada_id == ctx.coligada.id)
    if estado:
        st = st.where(LoteContabil.estado == estado)
    return [_lote_out(l) for l in db.scalars(st.order_by(LoteContabil.numero.desc()).limit(200))]


@router.post("/lotes", status_code=201)
def criar_lote(dados: LoteIn, ctx: Contexto = Depends(perm("CTB_LANCAMENTOS", "incluir")),
               db: Session = Depends(get_db)):
    lote = gestao.criar_lote(db, ctx.coligada.id, dados.descricao,
                             [i.model_dump(mode="json") | {"data": i.data} for i in dados.itens], ctx.usuario.id)
    db.commit()
    return _lote_out(lote)


@router.post("/lotes/{id}/conferir")
def conferir_lote(id: int, ctx: Contexto = Depends(perm("CTB_LANCAMENTOS", "incluir")), db: Session = Depends(get_db)):
    r = gestao.conferir_lote(db, _lote(db, id, ctx), ctx.usuario.id)
    db.commit()
    return r


@router.post("/lotes/{id}/efetivar")
def efetivar_lote(id: int, ctx: Contexto = Depends(perm("CTB_LANCAMENTOS", "incluir")), db: Session = Depends(get_db)):
    lote = gestao.efetivar_lote(db, _lote(db, id, ctx), ctx.usuario.id)
    db.commit()
    return _lote_out(lote)


@router.post("/lotes/{id}/cancelar")
def cancelar_lote(id: int, ctx: Contexto = Depends(perm("CTB_LANCAMENTOS", "incluir")), db: Session = Depends(get_db)):
    lote = gestao.cancelar_lote(_lote(db, id, ctx))
    db.commit()
    return _lote_out(lote)


@router.post("/lotes/{id}/estornar")
def estornar_lote(id: int, data: date | None = None, ctx: Contexto = Depends(perm("CTB_LANCAMENTOS", "estornar")),
                  db: Session = Depends(get_db)):
    lote = gestao.estornar_lote(db, _lote(db, id, ctx), data or date.today())
    db.commit()
    return _lote_out(lote)


@router.get("/competencia")
def listar_programacoes(ctx: Contexto = Depends(perm("CTB_LANCAMENTOS", "consultar")), db: Session = Depends(get_db)):
    progs = db.scalars(select(ProgramacaoCompetencia).where(ProgramacaoCompetencia.coligada_id == ctx.coligada.id)
                       .order_by(ProgramacaoCompetencia.id)).all()
    saida = []
    for p in progs:
        lancadas = db.scalars(select(CompetenciaLancada).where(CompetenciaLancada.programacao_id == p.id)
                              .order_by(CompetenciaLancada.parcela)).all()
        saida.append({"id": p.id, "tipo": p.tipo, "descricao": p.descricao, "conta_debito_id": p.conta_debito_id,
                      "conta_credito_id": p.conta_credito_id, "valor_total": float(p.valor_total), "parcelas": p.parcelas,
                      "competencia_inicial": p.competencia_inicial, "ativa": p.ativa,
                      "lancadas": len(lancadas), "valor_lancado": float(sum((l.valor for l in lancadas), Decimal(0)))})
    return saida


@router.post("/competencia", status_code=201)
def criar_programacao(dados: ProgramacaoIn, ctx: Contexto = Depends(perm("CTB_LANCAMENTOS", "incluir")),
                      db: Session = Depends(get_db)):
    for conta_id in (dados.conta_debito_id, dados.conta_credito_id):
        conta = _conta(db, conta_id, ctx)
        if conta.tipo != "ANALITICA":
            raise RegraNegocio(f"Conta {conta.codigo} é sintética")
    p = ProgramacaoCompetencia(**dados.model_dump(), coligada_id=ctx.coligada.id)
    db.add(p)
    db.commit()
    return {"id": p.id}


@router.post("/competencia/gerar")
def gerar_competencia(dados: CompetenciaIn, ctx: Contexto = Depends(perm("CTB_LANCAMENTOS", "incluir")),
                      db: Session = Depends(get_db)):
    feitos = gestao.gerar_competencia(db, ctx.coligada.id, dados.competencia)
    db.commit()
    return {"competencia": dados.competencia, "lancamentos": len(feitos),
            "valor": float(sum((f.valor for f in feitos), Decimal(0)))}


@router.get("/conciliacao")
def conciliacao(data_base: date, ctx: Contexto = Depends(perm("CTB_RELATORIOS", "consultar")),
                db: Session = Depends(get_db)):
    return gestao.conciliacao(db, ctx.coligada.id, data_base)


@router.post("/conciliacao/justificar")
def justificar(dados: JustificativaIn, ctx: Contexto = Depends(perm("CTB_PERIODOS", "alterar")),
               db: Session = Depends(get_db)):
    r = gestao.justificar(db, ctx.coligada.id, dados.conta_id, dados.data_base, dados.justificativa, ctx.usuario.id)
    db.commit()
    return {"conta_id": r.conta_id, "situacao": r.situacao, "diferenca": float(r.diferenca)}


@router.post("/periodos/reabrir")
def reabrir_periodo(dados: ReaberturaIn, ctx: Contexto = Depends(perm("CTB_PERIODOS", "alterar")),
                    db: Session = Depends(get_db)):
    r = gestao.reabrir(db, ctx.coligada.id, dados.ano, dados.mes, dados.motivo, ctx.usuario.id)
    db.commit()
    return {"id": r.id, "reaberto_em": r.reaberto_em}


@router.get("/periodos/reaberturas")
def listar_reaberturas(ctx: Contexto = Depends(perm("CTB_PERIODOS", "consultar")), db: Session = Depends(get_db)):
    return [{"id": r.id, "competencia": f"{r.mes:02d}/{r.ano}", "motivo": r.motivo, "usuario_id": r.usuario_id,
             "reaberto_em": r.reaberto_em, "refechado_em": r.refechado_em,
             "lancamentos": [int(i) for i in (r.lancamentos or "").split(",") if i]}
            for r in db.scalars(select(ReaberturaPeriodo).where(ReaberturaPeriodo.coligada_id == ctx.coligada.id)
                                .order_by(ReaberturaPeriodo.id.desc()))]


@router.get("/fechamento")
def checklist_fechamento(ano: int, mes: int = Query(ge=1, le=12),
                         ctx: Contexto = Depends(perm("CTB_PERIODOS", "consultar")), db: Session = Depends(get_db)):
    return gestao.checklist_fechamento(db, ctx.coligada.id, ano, mes)


@router.post("/fechamento")
def fechar_assistido(dados: FechamentoIn, ctx: Contexto = Depends(perm("CTB_PERIODOS", "alterar")),
                     db: Session = Depends(get_db)):
    r = gestao.fechar_assistido(db, ctx.coligada.id, dados.ano, dados.mes, dados.forcar, dados.motivo)
    db.commit()
    return r


@router.get("/dfc")
def dfc(de: date, ate: date, ctx: Contexto = Depends(perm("CTB_RELATORIOS", "consultar")), db: Session = Depends(get_db)):
    return gestao.dfc(db, ctx.coligada.id, de, ate)


@router.get("/dmpl")
def dmpl(de: date, ate: date, ctx: Contexto = Depends(perm("CTB_RELATORIOS", "consultar")),
         db: Session = Depends(get_db)):
    return gestao.dmpl(db, ctx.coligada.id, de, ate)


@router.get("/diario")
def diario(de: date, ate: date, ctx: Contexto = Depends(perm("CTB_RELATORIOS", "consultar")),
           db: Session = Depends(get_db)):
    return ecd.diario(db, ctx.coligada.id, de, ate)


@router.post("/ecd")
def gerar_ecd(dados: EcdIn, conferir: bool = False, ctx: Contexto = Depends(perm("CTB_RELATORIOS", "consultar")),
              db: Session = Depends(get_db)):
    from fastapi import Response
    from app.modules.fiscal import sped
    conteudo = ecd.gerar(db, ctx.coligada.id, dados.ano, cod_ver=dados.cod_ver, nire=dados.nire,
                         municipio=dados.municipio, plano_referencial=dados.plano_referencial,
                         contador=dados.contador.model_dump(), responsavel=dados.responsavel.model_dump(),
                         numero_livro=dados.numero_livro)
    if conferir:
        return sped.conferir(conteudo)
    return Response(conteudo.encode("latin-1", "replace"), media_type="text/plain; charset=latin-1",
                    headers={"Content-Disposition": f'attachment; filename="ECD-{ctx.coligada.cnpj}-{dados.ano}.txt"'})


@router.post("/consolidacao")
def consolidar(dados: ConsolidacaoIn, ctx: Contexto = Depends(perm("CTB_RELATORIOS", "consultar")),
               db: Session = Depends(get_db)):
    from app.modules.seguranca.service import coligadas_permitidas
    permitidas = {c.id for c in coligadas_permitidas(db, ctx.usuario)}
    if not set(dados.coligadas) <= permitidas:
        raise HTTPException(403, "Sem acesso a todas as coligadas informadas")
    return gestao.consolidar(db, dados.coligadas, dados.data_base, dados.grupo)


@router.post("/consolidacao/eliminacoes", status_code=201)
def criar_eliminacao(dados: EliminacaoIn, ctx: Contexto = Depends(perm("CTB_PERIODOS", "alterar")),
                     db: Session = Depends(get_db)):
    e = EliminacaoConsolidacao(**dados.model_dump(), usuario_id=ctx.usuario.id)
    db.add(e)
    db.commit()
    return {"id": e.id}


@router.get("/painel")
def painel_contabil(ano: int, mes: int = Query(ge=1, le=12), ctx: Contexto = Depends(perm("CTB_RELATORIOS", "consultar")),
                    db: Session = Depends(get_db)):
    return gestao.painel(db, ctx.coligada.id, ano, mes)


# claude-2 — V10-CONT-03: calendário de fechamento (tarefas manuais com dono, prazo, dependência e evidência)
class TarefaFechamentoIn(BaseModel):
    competencia: str = Field(pattern=r"^\d{4}-\d{2}$")
    tarefa: str = Field(min_length=3, max_length=160)
    responsavel_id: int
    prazo: date
    depende_de_id: int | None = None
    obrigatoria: bool = True


class TarefaConclusaoIn(BaseModel):
    evidencia: str = Field(min_length=1, max_length=500)


@router.get("/fechamento/tarefas")
def listar_tarefas_fechamento(competencia: str | None = None, estado: str | None = None,
                              ctx: Contexto = Depends(perm("CTB_PERIODOS", "consultar")), db: Session = Depends(get_db)):
    from app.modules.contabil import tarefas_fechamento
    return tarefas_fechamento.listar(db, ctx.coligada.id, competencia, estado)


@router.get("/fechamento/painel-tarefas")
def painel_tarefas_fechamento(competencia: str = Query(pattern=r"^\d{4}-\d{2}$"),
                              ctx: Contexto = Depends(perm("CTB_PERIODOS", "consultar")), db: Session = Depends(get_db)):
    from app.modules.contabil import tarefas_fechamento
    return tarefas_fechamento.painel(db, ctx.coligada.id, competencia)


@router.post("/fechamento/tarefas", status_code=201)
def criar_tarefa_fechamento(dados: TarefaFechamentoIn, ctx: Contexto = Depends(perm("CTB_PERIODOS", "alterar")),
                            db: Session = Depends(get_db)):
    from app.modules.contabil import tarefas_fechamento
    t = tarefas_fechamento.criar(db, ctx.coligada.id, dados.competencia, dados.tarefa, dados.responsavel_id,
                                 dados.prazo, dados.depende_de_id, dados.obrigatoria)
    db.commit()
    return tarefas_fechamento._out(t, date.today())


@router.post("/fechamento/tarefas/{id}/concluir")
def concluir_tarefa_fechamento(id: int, dados: TarefaConclusaoIn, ctx: Contexto = Depends(perm("CTB_PERIODOS", "alterar")),
                               db: Session = Depends(get_db)):
    from app.modules.contabil import tarefas_fechamento
    from app.modules.contabil.models import TarefaFechamento
    t = db.get(TarefaFechamento, id)
    if t is None or t.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Tarefa não encontrada")
    tarefas_fechamento.concluir(db, t, dados.evidencia, ctx.usuario.id)
    db.commit()
    return tarefas_fechamento._out(t, date.today())


# claude-2 — V10 AUT-055: decomposição da variação entre períodos (hipótese para revisão)
@router.get("/variacao")
def decompor_variacao(a_de: date, a_ate: date, b_de: date, b_ate: date, top: int = Query(3, ge=1, le=20),
                      conta_id: int | None = None, ctx: Contexto = Depends(ORC), db: Session = Depends(get_db)):
    from app.modules.contabil import variacao
    return variacao.decompor(db, ctx.coligada.id, ctx.filiais_ids, a_de, a_ate, b_de, b_ate, top, conta_id)
