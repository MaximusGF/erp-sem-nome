import json
from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.controladoria import service
from app.modules.controladoria.models import (
    ExecucaoRateio, Indicador, ItemProposta, LinhaOrcamento, MetaIndicador, ProjetoCapex, PropostaOrcamentaria,
    RegraRateio, Remanejamento, VersaoOrcamento,
)
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/controladoria", tags=["Controladoria"])
ORC, CAP, RAT, IND = "CTL_ORCAMENTO", "CTL_CAPEX", "CTL_RATEIOS", "CTL_INDICADORES"


# ---- schemas ------------------------------------------------------------------------

class VersaoIn(BaseModel):
    ano: int = Field(ge=2000, le=2100)
    codigo: str = Field(min_length=1, max_length=20)
    descricao: str = Field(min_length=3, max_length=120)
    tipo: Literal["ORCAMENTO", "FORECAST"] = "ORCAMENTO"
    cenario: Literal["BASE", "OTIMISTA", "PESSIMISTA"] = "BASE"
    premissas: str | None = None
    data_revisao: date | None = None


class CopiaIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=20)
    descricao: str = Field(min_length=3, max_length=120)
    tipo: Literal["ORCAMENTO", "FORECAST"] = "ORCAMENTO"
    cenario: Literal["BASE", "OTIMISTA", "PESSIMISTA"] = "BASE"
    ajuste_percentual: Decimal = Field(default=Decimal(0), ge=-90, le=500)


class LinhaIn(BaseModel):
    natureza_id: int
    centro_custo_id: int | None = None
    mes: int = Field(ge=1, le=12)
    valor: Decimal = Field(ge=0)
    tipo: Literal["RECEITA", "DESPESA", "INVESTIMENTO"] = "DESPESA"


class ItemPropostaIn(BaseModel):
    natureza_id: int
    mes: int = Field(ge=1, le=12)
    quantidade: Decimal = Field(default=Decimal(1), gt=0)
    valor_unitario: Decimal = Field(gt=0)
    tipo: Literal["RECEITA", "DESPESA", "INVESTIMENTO"] = "DESPESA"
    descricao: str | None = Field(default=None, max_length=200)


class PropostaIn(BaseModel):
    versao_id: int
    centro_custo_id: int
    titulo: str = Field(min_length=3, max_length=120)
    justificativa: str = Field(min_length=10)
    prioridade: Literal["ALTA", "MEDIA", "BAIXA"] = "MEDIA"
    itens: list[ItemPropostaIn] = Field(min_length=1)


class DecisaoIn(BaseModel):
    aprovar: bool
    parecer: str | None = Field(default=None, max_length=500)
    percentual_aprovado: Decimal = Field(default=Decimal(100), gt=0, le=100)


class RemanejamentoIn(BaseModel):
    natureza_origem_id: int
    centro_origem_id: int | None = None
    mes_origem: int = Field(ge=1, le=12)
    natureza_destino_id: int
    centro_destino_id: int | None = None
    mes_destino: int = Field(ge=1, le=12)
    valor: Decimal = Field(gt=0)
    motivo: str = Field(min_length=10, max_length=500)


class FluxoCapexIn(BaseModel):
    periodo: str = Field(pattern=r"^\d{4}-\d{2}$")
    desembolso: Decimal = Field(default=Decimal(0), ge=0)
    retorno: Decimal = Field(default=Decimal(0), ge=0)


class CapexIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=20)
    nome: str = Field(min_length=3, max_length=120)
    descricao: str | None = None
    centro_custo_id: int | None = None
    natureza_id: int | None = None
    taxa_desconto_anual: Decimal = Field(default=Decimal(12), ge=0, le=100)
    responsavel: str | None = Field(default=None, max_length=120)
    fluxos: list[FluxoCapexIn] = []


class DestinoRateioIn(BaseModel):
    centro_custo_id: int
    percentual: Decimal = Field(gt=0, le=100)


class RegraRateioIn(BaseModel):
    descricao: str = Field(min_length=3, max_length=120)
    centro_origem_id: int
    criterio: str = Field(min_length=3, max_length=60)
    destinos: list[DestinoRateioIn] = Field(min_length=1)
    ativo: bool = True


class IndicadorIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=20)
    nome: str = Field(min_length=3, max_length=120)
    fonte: Literal["RECEITA", "DESPESA", "RESULTADO", "MARGEM", "INADIMPLENCIA", "MANUAL"]
    sentido: Literal["MAIOR", "MENOR"] = "MAIOR"
    tolerancia_percentual: Decimal = Field(default=Decimal(5), ge=0, le=100)
    responsavel: str | None = Field(default=None, max_length=120)
    ativo: bool = True


class MetaIn(BaseModel):
    competencia: str = Field(pattern=r"^\d{4}-\d{2}$")
    meta: Decimal
    realizado_informado: Decimal | None = None
    justificativa: str | None = Field(default=None, max_length=500)


# ---- helpers ------------------------------------------------------------------------

def _versao(db: Session, id: int, ctx: Contexto) -> VersaoOrcamento:
    v = db.get(VersaoOrcamento, id)
    if v is None or v.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Versão não encontrada")
    return v


def _versao_out(v: VersaoOrcamento, db: Session) -> dict:
    total = sum((l.valor for l in db.scalars(select(LinhaOrcamento).where(LinhaOrcamento.versao_id == v.id))), Decimal(0))
    return {"id": v.id, "ano": v.ano, "codigo": v.codigo, "descricao": v.descricao, "tipo": v.tipo, "cenario": v.cenario,
            "estado": v.estado, "premissas": v.premissas, "data_revisao": v.data_revisao, "base_versao_id": v.base_versao_id,
            "aprovado_em": v.aprovado_em, "total": float(total)}


def _proposta_out(p: PropostaOrcamentaria) -> dict:
    return {"id": p.id, "versao_id": p.versao_id, "centro_custo_id": p.centro_custo_id, "titulo": p.titulo,
            "justificativa": p.justificativa, "prioridade": p.prioridade, "estado": p.estado,
            "valor_pleiteado": float(p.valor_pleiteado), "valor_aprovado": float(p.valor_aprovado) if p.valor_aprovado is not None else None,
            "solicitante_id": p.solicitante_id, "decisor_id": p.decisor_id, "parecer": p.parecer,
            "itens": [{"id": i.id, "natureza_id": i.natureza_id, "mes": i.mes, "quantidade": float(i.quantidade),
                       "valor_unitario": float(i.valor_unitario), "tipo": i.tipo, "descricao": i.descricao} for i in p.itens]}


# ---- orçamento: versões e linhas (ERP-0170) -----------------------------------------

@router.get("/versoes")
def listar_versoes(ano: int | None = None, ctx: Contexto = Depends(perm(ORC, "consultar")), db: Session = Depends(get_db)):
    st = select(VersaoOrcamento).where(VersaoOrcamento.coligada_id == ctx.coligada.id)
    if ano:
        st = st.where(VersaoOrcamento.ano == ano)
    return [_versao_out(v, db) for v in db.scalars(st.order_by(VersaoOrcamento.ano.desc(), VersaoOrcamento.codigo))]


@router.post("/versoes", status_code=201)
def criar_versao(dados: VersaoIn, ctx: Contexto = Depends(perm(ORC, "incluir")), db: Session = Depends(get_db)):
    v = VersaoOrcamento(**dados.model_dump(), coligada_id=ctx.coligada.id)
    db.add(v)
    db.commit()
    return _versao_out(v, db)


@router.post("/versoes/{id}/copiar", status_code=201)
def copiar_versao(id: int, dados: CopiaIn, ctx: Contexto = Depends(perm(ORC, "incluir")), db: Session = Depends(get_db)):
    v = service.copiar_versao(db, _versao(db, id, ctx), dados.codigo, dados.descricao, dados.tipo, dados.cenario,
                              dados.ajuste_percentual)
    db.commit()
    return _versao_out(v, db)


@router.get("/versoes/{id}/linhas")
def listar_linhas(id: int, ctx: Contexto = Depends(perm(ORC, "consultar")), db: Session = Depends(get_db)):
    _versao(db, id, ctx)
    return [{"id": l.id, "natureza_id": l.natureza_id, "centro_custo_id": l.centro_custo_id, "mes": l.mes,
             "valor": float(l.valor), "tipo": l.tipo}
            for l in db.scalars(select(LinhaOrcamento).where(LinhaOrcamento.versao_id == id)
                                .order_by(LinhaOrcamento.natureza_id, LinhaOrcamento.centro_custo_id, LinhaOrcamento.mes))]


@router.put("/versoes/{id}/linhas")
def salvar_linhas(id: int, linhas: list[LinhaIn], ctx: Contexto = Depends(perm(ORC, "alterar")),
                  db: Session = Depends(get_db)):
    n = service.salvar_linhas(db, _versao(db, id, ctx), [l.model_dump() for l in linhas])
    db.commit()
    return {"linhas": n}


@router.post("/versoes/{id}/aprovar")
def aprovar_versao(id: int, ctx: Contexto = Depends(perm(ORC, "aprovar")), db: Session = Depends(get_db)):
    v = service.aprovar_versao(db, _versao(db, id, ctx), ctx.usuario.id)
    db.commit()
    return _versao_out(v, db)


@router.get("/versoes/{id}/acompanhamento")
def acompanhamento(id: int, ctx: Contexto = Depends(perm(ORC, "consultar")), db: Session = Depends(get_db)):
    return service.acompanhamento(db, _versao(db, id, ctx))


@router.get("/versoes/{id}/forecast")
def forecast(id: int, mes_corte: int = Query(ge=0, le=12), ajuste_percentual: Decimal = Decimal(0),
             ctx: Contexto = Depends(perm(ORC, "consultar")), db: Session = Depends(get_db)):
    return service.forecast(db, _versao(db, id, ctx), mes_corte, ajuste_percentual)


# ---- propostas e aprovação (ERP-0171, 0172) -----------------------------------------

@router.get("/propostas")
def listar_propostas(versao_id: int | None = None, estado: str | None = None,
                     ctx: Contexto = Depends(perm(ORC, "consultar")), db: Session = Depends(get_db)):
    versoes = [v.id for v in db.scalars(select(VersaoOrcamento).where(VersaoOrcamento.coligada_id == ctx.coligada.id))]
    st = select(PropostaOrcamentaria).where(PropostaOrcamentaria.versao_id.in_(versoes or [0]))
    if versao_id:
        st = st.where(PropostaOrcamentaria.versao_id == versao_id)
    if estado:
        st = st.where(PropostaOrcamentaria.estado == estado)
    return [_proposta_out(p) for p in db.scalars(st.order_by(PropostaOrcamentaria.id.desc()))]


def _proposta(db: Session, id: int, ctx: Contexto) -> PropostaOrcamentaria:
    p = db.get(PropostaOrcamentaria, id)
    if p is None:
        raise HTTPException(404, "Proposta não encontrada")
    _versao(db, p.versao_id, ctx)
    return p


@router.post("/propostas", status_code=201)
def criar_proposta(dados: PropostaIn, ctx: Contexto = Depends(perm(ORC, "incluir")), db: Session = Depends(get_db)):
    if _versao(db, dados.versao_id, ctx).estado != "RASCUNHO":
        raise RegraNegocio("Propostas só para versão em elaboração")
    p = PropostaOrcamentaria(**dados.model_dump(exclude={"itens"}), solicitante_id=ctx.usuario.id,
                             itens=[ItemProposta(**i.model_dump()) for i in dados.itens])
    db.add(p)
    db.commit()
    return _proposta_out(p)


@router.post("/propostas/{id}/enviar")
def enviar_proposta(id: int, ctx: Contexto = Depends(perm(ORC, "incluir")), db: Session = Depends(get_db)):
    p = service.enviar_proposta(_proposta(db, id, ctx))
    db.commit()
    return _proposta_out(p)


@router.post("/propostas/{id}/decidir")
def decidir_proposta(id: int, dados: DecisaoIn, ctx: Contexto = Depends(perm(ORC, "aprovar")),
                     db: Session = Depends(get_db)):
    p = service.decidir_proposta(db, _proposta(db, id, ctx), dados.aprovar, ctx.usuario.id, dados.parecer,
                                 dados.percentual_aprovado)
    db.commit()
    return _proposta_out(p)


# ---- remanejamento (ERP-0173) ---------------------------------------------------------

@router.get("/versoes/{id}/remanejamentos")
def listar_remanejamentos(id: int, ctx: Contexto = Depends(perm(ORC, "consultar")), db: Session = Depends(get_db)):
    _versao(db, id, ctx)
    return [{"id": r.id, "natureza_origem_id": r.natureza_origem_id, "centro_origem_id": r.centro_origem_id,
             "mes_origem": r.mes_origem, "natureza_destino_id": r.natureza_destino_id,
             "centro_destino_id": r.centro_destino_id, "mes_destino": r.mes_destino, "valor": float(r.valor),
             "motivo": r.motivo, "estado": r.estado, "solicitante_id": r.solicitante_id}
            for r in db.scalars(select(Remanejamento).where(Remanejamento.versao_id == id).order_by(Remanejamento.id.desc()))]


@router.post("/versoes/{id}/remanejamentos", status_code=201)
def solicitar_remanejamento(id: int, dados: RemanejamentoIn, ctx: Contexto = Depends(perm(ORC, "incluir")),
                            db: Session = Depends(get_db)):
    r = service.solicitar_remanejamento(db, _versao(db, id, ctx), dados.model_dump(), ctx.usuario.id)
    db.commit()
    return {"id": r.id, "estado": r.estado}


@router.post("/remanejamentos/{id}/decidir")
def decidir_remanejamento(id: int, dados: DecisaoIn, ctx: Contexto = Depends(perm(ORC, "aprovar")),
                          db: Session = Depends(get_db)):
    r = db.get(Remanejamento, id)
    if r is None:
        raise HTTPException(404, "Remanejamento não encontrado")
    _versao(db, r.versao_id, ctx)
    service.decidir_remanejamento(db, r, dados.aprovar, ctx.usuario.id)
    db.commit()
    return {"id": r.id, "estado": r.estado}


# ---- rentabilidade (ERP-0176) ---------------------------------------------------------

@router.get("/rentabilidade")
def rentabilidade(de: date, ate: date, ctx: Contexto = Depends(perm(ORC, "consultar")), db: Session = Depends(get_db)):
    return service.rentabilidade(db, ctx.coligada.id, de, ate)


# ---- CAPEX (ERP-0177) ----------------------------------------------------------------

def _capex_out(db: Session, p: ProjetoCapex) -> dict:
    return {"id": p.id, "codigo": p.codigo, "nome": p.nome, "descricao": p.descricao, "fase": p.fase,
            "centro_custo_id": p.centro_custo_id, "natureza_id": p.natureza_id,
            "taxa_desconto_anual": float(p.taxa_desconto_anual), "responsavel": p.responsavel,
            "aprovado_em": p.aprovado_em, "fluxos": json.loads(p.fluxos or "[]"),
            "avaliacao": service.avaliar_capex(p), "realizado": service.realizado_capex(db, p)}


def _capex(db: Session, id: int, ctx: Contexto) -> ProjetoCapex:
    p = db.get(ProjetoCapex, id)
    if p is None or p.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Projeto não encontrado")
    return p


@router.get("/capex")
def listar_capex(ctx: Contexto = Depends(perm(CAP, "consultar")), db: Session = Depends(get_db)):
    return [_capex_out(db, p) for p in db.scalars(select(ProjetoCapex).where(ProjetoCapex.coligada_id == ctx.coligada.id)
                                                  .order_by(ProjetoCapex.codigo))]


@router.post("/capex", status_code=201)
def criar_capex(dados: CapexIn, ctx: Contexto = Depends(perm(CAP, "incluir")), db: Session = Depends(get_db)):
    p = ProjetoCapex(**dados.model_dump(exclude={"fluxos"}), coligada_id=ctx.coligada.id,
                     fluxos=json.dumps([f.model_dump(mode="json") for f in dados.fluxos]))
    db.add(p)
    db.commit()
    return _capex_out(db, p)


@router.put("/capex/{id}")
def alterar_capex(id: int, dados: CapexIn, ctx: Contexto = Depends(perm(CAP, "alterar")), db: Session = Depends(get_db)):
    p = _capex(db, id, ctx)
    if p.fase not in ("ESTUDO",):
        raise RegraNegocio("Projeto aprovado não muda o plano: registre a revisão como novo projeto")
    for campo, valor in dados.model_dump(exclude={"fluxos"}).items():
        setattr(p, campo, valor)
    p.fluxos = json.dumps([f.model_dump(mode="json") for f in dados.fluxos])
    db.commit()
    return _capex_out(db, p)


@router.post("/capex/{id}/fase")
def mudar_fase(id: int, fase: Literal["APROVADO", "EM_EXECUCAO", "CONCLUIDO", "CANCELADO"],
               ctx: Contexto = Depends(perm(CAP, "aprovar")), db: Session = Depends(get_db)):
    from datetime import datetime
    p = _capex(db, id, ctx)
    ordem = {"ESTUDO": 0, "APROVADO": 1, "EM_EXECUCAO": 2, "CONCLUIDO": 3}
    if p.fase in ("CONCLUIDO", "CANCELADO"):
        raise RegraNegocio(f"Projeto {p.fase.lower()}")
    if fase != "CANCELADO" and ordem[fase] != ordem[p.fase] + 1:
        raise RegraNegocio(f"De {p.fase} o projeto vai para a fase seguinte")
    if fase == "APROVADO":
        if not json.loads(p.fluxos or "[]"):
            raise RegraNegocio("Projeto sem cronograma de desembolso")
        p.aprovador_id, p.aprovado_em = ctx.usuario.id, datetime.now()
    p.fase = fase
    db.commit()
    return _capex_out(db, p)


# ---- custos e rateios (ERP-0178) -----------------------------------------------------------

@router.get("/rateios")
def listar_rateios(ctx: Contexto = Depends(perm(RAT, "consultar")), db: Session = Depends(get_db)):
    saida = []
    for r in db.scalars(select(RegraRateio).where(RegraRateio.coligada_id == ctx.coligada.id).order_by(RegraRateio.id)):
        execs = db.scalars(select(ExecucaoRateio).where(ExecucaoRateio.regra_id == r.id)
                           .order_by(ExecucaoRateio.competencia.desc())).all()
        saida.append({"id": r.id, "descricao": r.descricao, "centro_origem_id": r.centro_origem_id, "criterio": r.criterio,
                      "destinos": json.loads(r.destinos), "ativo": r.ativo,
                      "execucoes": [{"id": e.id, "competencia": e.competencia, "valor": float(e.valor_rateado),
                                     "lancamento_id": e.lancamento_id} for e in execs]})
    return saida


@router.post("/rateios", status_code=201)
def criar_rateio(dados: RegraRateioIn, ctx: Contexto = Depends(perm(RAT, "incluir")), db: Session = Depends(get_db)):
    if abs(sum(d.percentual for d in dados.destinos) - 100) > Decimal("0.01"):
        raise RegraNegocio("Percentuais dos destinos devem somar 100%")
    if any(d.centro_custo_id == dados.centro_origem_id for d in dados.destinos):
        raise RegraNegocio("O centro de origem não pode ser destino")
    r = RegraRateio(coligada_id=ctx.coligada.id, descricao=dados.descricao, centro_origem_id=dados.centro_origem_id,
                    criterio=dados.criterio, ativo=dados.ativo,
                    destinos=json.dumps([d.model_dump(mode="json") for d in dados.destinos]))
    db.add(r)
    db.commit()
    return {"id": r.id}


@router.post("/rateios/{id}/executar")
def executar_rateio(id: int, competencia: str = Query(pattern=r"^\d{4}-\d{2}$"),
                    ctx: Contexto = Depends(perm(RAT, "incluir")), db: Session = Depends(get_db)):
    r = db.get(RegraRateio, id)
    if r is None or r.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Regra não encontrada")
    ex = service.executar_rateio(db, r, competencia)
    db.commit()
    return {"id": ex.id, "competencia": ex.competencia, "valor": float(ex.valor_rateado), "lancamento_id": ex.lancamento_id}


@router.delete("/rateios/execucoes/{id}", status_code=204)
def estornar_rateio(id: int, ctx: Contexto = Depends(perm(RAT, "excluir")), db: Session = Depends(get_db)):
    ex = db.get(ExecucaoRateio, id)
    if ex is None or db.get(RegraRateio, ex.regra_id).coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Execução não encontrada")
    service.estornar_rateio(db, ex)
    db.commit()


# ---- metas e indicadores (ERP-0179) --------------------------------------------------------

@router.get("/indicadores")
def painel_indicadores(competencia: str = Query(pattern=r"^\d{4}-\d{2}$"), ctx: Contexto = Depends(perm(IND, "consultar")),
                       db: Session = Depends(get_db)):
    return service.painel_indicadores(db, ctx.coligada.id, competencia)


@router.post("/indicadores", status_code=201)
def criar_indicador(dados: IndicadorIn, ctx: Contexto = Depends(perm(IND, "incluir")), db: Session = Depends(get_db)):
    i = Indicador(**dados.model_dump(), coligada_id=ctx.coligada.id)
    db.add(i)
    db.commit()
    return {"id": i.id}


@router.put("/indicadores/{id}/metas")
def definir_meta(id: int, dados: MetaIn, ctx: Contexto = Depends(perm(IND, "alterar")), db: Session = Depends(get_db)):
    ind = db.get(Indicador, id)
    if ind is None or ind.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Indicador não encontrado")
    if ind.fonte != "MANUAL" and dados.realizado_informado is not None:
        raise RegraNegocio("Realizado informado só para indicador MANUAL; os demais são calculados")
    m = db.scalar(select(MetaIndicador).where(MetaIndicador.indicador_id == id, MetaIndicador.competencia == dados.competencia))
    if m is None:
        m = MetaIndicador(indicador_id=id, competencia=dados.competencia, meta=dados.meta)
        db.add(m)
    m.meta, m.realizado_informado, m.justificativa = dados.meta, dados.realizado_informado, dados.justificativa
    db.commit()
    return {"id": m.id}
