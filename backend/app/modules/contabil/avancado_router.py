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
from app.modules.contabil import avancado
from app.modules.contabil.avancado_models import (
    ContratoReceita, DimensaoContabil, EspelhoConsolidacao, EventoBaixa, ObrigacaoDesempenho, ReconhecimentoReceita,
    ValorDimensao,
)
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/contabil", tags=["Contabilidade avançada"])
DIM, RECEITA, PAR, REL = "CTB_DIMENSOES", "CTB_RECEITAS", "CTB_PARAMETROS", "CTB_RELATORIOS"


def _linha(obj, *excluir) -> dict:
    return {c.key: getattr(obj, c.key) for c in obj.__mapper__.column_attrs if c.key not in excluir}


# ---- dimensões ------------------------------------------------------------------------------------

class DimensaoIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=20)
    descricao: str = Field(min_length=2, max_length=80)
    obrigatoria_em: str = Field(default="", max_length=300)
    ativa: bool = True


class ValorDimensaoIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=30)
    descricao: str = Field(min_length=2, max_length=120)
    ativo: bool = True


def _dimensao(db: Session, id: int, ctx: Contexto) -> DimensaoContabil:
    d = db.get(DimensaoContabil, id)
    if d is None or d.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Dimensão não encontrada")
    return d


def _dim_saida(d: DimensaoContabil) -> dict:
    return {**_linha(d), "valores": [_linha(v) for v in d.valores]}


@router.get("/dimensoes")
def listar_dimensoes(ctx: Contexto = Depends(perm(DIM, "consultar")), db: Session = Depends(get_db)):
    return [_dim_saida(d) for d in db.scalars(select(DimensaoContabil).where(
        DimensaoContabil.coligada_id == ctx.coligada.id).order_by(DimensaoContabil.codigo))]


@router.post("/dimensoes", status_code=201)
def criar_dimensao(dados: DimensaoIn, ctx: Contexto = Depends(perm(DIM, "incluir")), db: Session = Depends(get_db)):
    if db.scalar(select(DimensaoContabil.id).where(DimensaoContabil.coligada_id == ctx.coligada.id,
                                                   DimensaoContabil.codigo == dados.codigo.upper())):
        raise RegraNegocio("Já existe dimensão com esse código")
    d = DimensaoContabil(coligada_id=ctx.coligada.id, **{**dados.model_dump(), "codigo": dados.codigo.upper()})
    db.add(d)
    db.commit()
    return _dim_saida(d)


@router.put("/dimensoes/{id}")
def alterar_dimensao(id: int, dados: DimensaoIn, ctx: Contexto = Depends(perm(DIM, "alterar")),
                     db: Session = Depends(get_db)):
    d = _dimensao(db, id, ctx)
    d.descricao, d.obrigatoria_em, d.ativa = dados.descricao, dados.obrigatoria_em, dados.ativa
    db.commit()
    return _dim_saida(d)


@router.post("/dimensoes/{id}/valores", status_code=201)
def criar_valor(id: int, dados: ValorDimensaoIn, ctx: Contexto = Depends(perm(DIM, "incluir")),
                db: Session = Depends(get_db)):
    d = _dimensao(db, id, ctx)
    if any(v.codigo == dados.codigo for v in d.valores):
        raise RegraNegocio("Já existe valor com esse código na dimensão")
    v = ValorDimensao(dimensao_id=d.id, **dados.model_dump())
    db.add(v)
    db.commit()
    return _linha(v)


@router.put("/dimensoes/{id}/valores/{valor_id}")
def alterar_valor(id: int, valor_id: int, dados: ValorDimensaoIn, ctx: Contexto = Depends(perm(DIM, "alterar")),
                  db: Session = Depends(get_db)):
    d = _dimensao(db, id, ctx)
    v = db.get(ValorDimensao, valor_id)
    if v is None or v.dimensao_id != d.id:
        raise HTTPException(404, "Valor não encontrado")
    v.descricao, v.ativo = dados.descricao, dados.ativo
    db.commit()
    return _linha(v)


@router.get("/dimensoes/{id}/saldos")
def saldos_dimensao(id: int, inicio: date, fim: date, conta: str | None = None,
                    ctx: Contexto = Depends(perm(REL, "consultar")), db: Session = Depends(get_db)):
    return avancado.saldos_por_dimensao(db, ctx.coligada.id, _dimensao(db, id, ctx).id, inicio, fim, conta)


# ---- eventos de baixa -----------------------------------------------------------------------------

class EventoBaixaIn(BaseModel):
    tipo_titulo: Literal["RECEBER", "PAGAR"]
    natureza_id: int | None = None
    forma_pagamento: str | None = Field(default=None, max_length=18)
    campo: Literal["PRINCIPAL", "JUROS", "MULTA", "DESCONTO"]
    conta_id: int
    centro_custo_id: int | None = None
    historico: str | None = Field(default=None, max_length=200)
    ativo: bool = True


@router.get("/eventos-baixa")
def listar_eventos_baixa(ctx: Contexto = Depends(perm(PAR, "consultar")), db: Session = Depends(get_db)):
    return [_linha(e) for e in db.scalars(select(EventoBaixa).where(EventoBaixa.coligada_id == ctx.coligada.id)
                                          .order_by(EventoBaixa.tipo_titulo, EventoBaixa.campo, EventoBaixa.id))]


@router.post("/eventos-baixa", status_code=201)
def criar_evento_baixa(dados: EventoBaixaIn, ctx: Contexto = Depends(perm(PAR, "incluir")), db: Session = Depends(get_db)):
    avancado.validar_evento_baixa(db, ctx.coligada.id, dados.model_dump())
    e = EventoBaixa(coligada_id=ctx.coligada.id, **dados.model_dump())
    db.add(e)
    db.commit()
    return _linha(e)


@router.put("/eventos-baixa/{id}")
def alterar_evento_baixa(id: int, dados: EventoBaixaIn, ctx: Contexto = Depends(perm(PAR, "alterar")),
                         db: Session = Depends(get_db)):
    e = db.get(EventoBaixa, id)
    if e is None or e.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Evento não encontrado")
    if dados.ativo:
        avancado.validar_evento_baixa(db, ctx.coligada.id, {**dados.model_dump(), "id": id})
    for k, v in dados.model_dump().items():
        setattr(e, k, v)
    db.commit()
    return _linha(e)


@router.delete("/eventos-baixa/{id}")
def excluir_evento_baixa(id: int, ctx: Contexto = Depends(perm(PAR, "excluir")), db: Session = Depends(get_db)):
    e = db.get(EventoBaixa, id)
    if e is None or e.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Evento não encontrado")
    db.delete(e)
    db.commit()
    return {"ok": True}


# ---- reconhecimento de receita --------------------------------------------------------------------

class ObrigacaoIn(BaseModel):
    descricao: str = Field(min_length=2, max_length=160)
    preco_individual: Decimal = Field(gt=0)
    metodo: Literal["LINEAR", "PERCENTUAL", "PONTO"]
    inicio: date | None = None
    fim: date | None = None


class ContratoIn(BaseModel):
    parceiro_id: int
    numero: str = Field(min_length=1, max_length=30)
    descricao: str = Field(min_length=2, max_length=160)
    valor_total: Decimal = Field(gt=0)
    data_contrato: date
    conta_receita_id: int
    conta_diferida_id: int
    conta_ativo_contrato_id: int | None = None
    centro_custo_id: int | None = None
    obrigacoes: list[ObrigacaoIn] = Field(min_length=1, max_length=50)


def _contrato(db: Session, id: int, ctx: Contexto) -> ContratoReceita:
    c = db.get(ContratoReceita, id)
    if c is None or c.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Contrato não encontrado")
    return c


def _contrato_saida(db: Session, c: ContratoReceita) -> dict:
    from app.modules.cadastros.models import Parceiro
    movimentos = db.scalars(select(ReconhecimentoReceita).where(ReconhecimentoReceita.contrato_id == c.id)
                            .order_by(ReconhecimentoReceita.data, ReconhecimentoReceita.id))
    parceiro = db.get(Parceiro, c.parceiro_id)
    return {**_linha(c), "parceiro": parceiro.nome if parceiro else None, **avancado.resumo_contrato(c),
            "obrigacoes": [_linha(o) for o in c.obrigacoes], "movimentos": [_linha(m) for m in movimentos]}


@router.get("/receitas")
def listar_contratos(estado: str | None = None, ctx: Contexto = Depends(perm(RECEITA, "consultar")),
                     db: Session = Depends(get_db)):
    stmt = select(ContratoReceita).where(ContratoReceita.coligada_id == ctx.coligada.id).order_by(ContratoReceita.id.desc())
    if estado:
        stmt = stmt.where(ContratoReceita.estado == estado.upper())
    return [_contrato_saida(db, c) for c in db.scalars(stmt)]


@router.post("/receitas", status_code=201)
def criar_contrato(dados: ContratoIn, ctx: Contexto = Depends(perm(RECEITA, "incluir")), db: Session = Depends(get_db)):
    c = avancado.criar_contrato(db, ctx.coligada.id, ctx.exigir_filial().id,
                                {**dados.model_dump(), "obrigacoes": [o.model_dump() for o in dados.obrigacoes]})
    db.commit()
    return _contrato_saida(db, c)


@router.get("/receitas/{id}")
def ver_contrato(id: int, ctx: Contexto = Depends(perm(RECEITA, "consultar")), db: Session = Depends(get_db)):
    return _contrato_saida(db, _contrato(db, id, ctx))


class FaturarIn(BaseModel):
    valor: Decimal = Field(gt=0)
    data: date
    vencimento: date
    natureza_id: int | None = None


@router.post("/receitas/{id}/faturar")
def faturar_contrato(id: int, dados: FaturarIn, ctx: Contexto = Depends(perm(RECEITA, "alterar")),
                     db: Session = Depends(get_db)):
    if dados.vencimento < dados.data:
        raise RegraNegocio("Vencimento anterior à data do faturamento")
    c = _contrato(db, id, ctx)
    avancado.faturar(db, c, dados.valor, dados.data, dados.vencimento, dados.natureza_id)
    db.commit()
    return _contrato_saida(db, c)


class ReconhecerIn(BaseModel):
    ate: date


@router.post("/receitas/{id}/reconhecer")
def reconhecer_contrato(id: int, dados: ReconhecerIn, ctx: Contexto = Depends(perm(RECEITA, "alterar")),
                        db: Session = Depends(get_db)):
    c = _contrato(db, id, ctx)
    avancado.reconhecer(db, c, dados.ate)
    db.commit()
    return _contrato_saida(db, c)


class CompetenciaIn(BaseModel):
    competencia: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")


@router.post("/receitas/reconhecer-competencia")
def reconhecer_competencia(dados: CompetenciaIn, ctx: Contexto = Depends(perm(RECEITA, "alterar")),
                           db: Session = Depends(get_db)):
    r = avancado.reconhecer_competencia(db, ctx.coligada.id, dados.competencia)
    db.commit()
    return r


class ObrigacaoProgressoIn(BaseModel):
    percentual_concluido: Decimal | None = Field(default=None, ge=0, le=100)
    concluida_em: date | None = None


@router.post("/receitas/{id}/obrigacoes/{obrigacao_id}")
def progresso_obrigacao(id: int, obrigacao_id: int, dados: ObrigacaoProgressoIn,
                        ctx: Contexto = Depends(perm(RECEITA, "alterar")), db: Session = Depends(get_db)):
    c = _contrato(db, id, ctx)
    o = db.get(ObrigacaoDesempenho, obrigacao_id)
    if o is None or o.contrato_id != c.id:
        raise HTTPException(404, "Obrigação não encontrada")
    avancado.atualizar_obrigacao(db, o, dados.percentual_concluido, dados.concluida_em)
    db.commit()
    return _contrato_saida(db, c)


@router.post("/receitas/{id}/cancelar")
def cancelar_contrato(id: int, ctx: Contexto = Depends(perm(RECEITA, "excluir")), db: Session = Depends(get_db)):
    c = avancado.cancelar_contrato(_contrato(db, id, ctx))
    db.commit()
    return _contrato_saida(db, c)


# ---- espelhos de consolidação ---------------------------------------------------------------------

class EspelhosIn(BaseModel):
    coligadas: list[int] = Field(min_length=2)
    data_base: date
    grupo: str = Field(default="PADRAO", max_length=30)


def _coligadas_permitidas(db: Session, ctx: Contexto, coligadas: list[int]) -> None:
    from app.modules.seguranca.service import coligadas_permitidas
    if not set(coligadas) <= {c.id for c in coligadas_permitidas(db, ctx.usuario)}:
        raise HTTPException(403, "Sem acesso a todas as coligadas informadas")


def _espelho_saida(e: EspelhoConsolidacao) -> dict:
    return {**_linha(e, "detalhes"), "titulos": json.loads(e.detalhes or "[]")}


@router.post("/consolidacao/espelhos")
def gerar_espelhos(dados: EspelhosIn, ctx: Contexto = Depends(perm("CTB_PERIODOS", "alterar")),
                   db: Session = Depends(get_db)):
    _coligadas_permitidas(db, ctx, dados.coligadas)
    espelhos = avancado.gerar_espelhos(db, dados.grupo, dados.coligadas, dados.data_base)
    db.commit()
    return [_espelho_saida(e) for e in espelhos]


@router.get("/consolidacao/espelhos")
def listar_espelhos(data_base: date, grupo: str = "PADRAO", ctx: Contexto = Depends(perm(REL, "consultar")),
                    db: Session = Depends(get_db)):
    # claude-2 — pentest PT19: só os espelhos em que uma das pontas é empresa do usuário
    from app.modules.seguranca.service import coligadas_permitidas as _colig
    minhas = {c.id for c in _colig(db, ctx.usuario)}
    return [_espelho_saida(e) for e in db.scalars(select(EspelhoConsolidacao).where(
        EspelhoConsolidacao.grupo == grupo, EspelhoConsolidacao.data_base == data_base).order_by(EspelhoConsolidacao.id))
        if e.coligada_credora_id in minhas or e.coligada_devedora_id in minhas]


class JustificativaIn(BaseModel):
    justificativa: str = Field(min_length=5, max_length=300)


@router.post("/consolidacao/espelhos/{id}/justificar")
def justificar_espelho(id: int, dados: JustificativaIn, ctx: Contexto = Depends(perm("CTB_PERIODOS", "alterar")),
                       db: Session = Depends(get_db)):
    e = db.get(EspelhoConsolidacao, id)
    if e is None:
        raise HTTPException(404, "Espelho não encontrado")
    _coligadas_permitidas(db, ctx, [e.coligada_credora_id, e.coligada_devedora_id])
    if e.situacao != "DIVERGENTE":
        raise RegraNegocio("Só se justifica espelho divergente")
    e.justificativa = dados.justificativa
    db.commit()
    return _espelho_saida(e)


# ---- drill-down -----------------------------------------------------------------------------------

@router.get("/drill")
def drill_conta(conta_id: int, inicio: date, fim: date, ctx: Contexto = Depends(perm(REL, "consultar")),
                db: Session = Depends(get_db)):
    if fim < inicio:
        raise RegraNegocio("Data final anterior à inicial")
    filiais = [ctx.filial.id] if ctx.filial else None
    return avancado.drill(db, ctx.coligada.id, conta_id, inicio, fim, filiais)


@router.get("/lancamentos/{id}/origem")
def origem_lancamento(id: int, ctx: Contexto = Depends(perm(REL, "consultar")), db: Session = Depends(get_db)):
    from app.modules.contabil.models import Lancamento
    lanc = db.get(Lancamento, id)
    if lanc is None or lanc.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Lançamento não encontrado")
    dims = avancado.dimensoes_das_partidas(db, [p.id for p in lanc.partidas])
    return {"lancamento_id": lanc.id, "numero": lanc.numero, "data": lanc.data, "historico": lanc.historico,
            "origem": lanc.origem, "origem_id": lanc.origem_id, "documento": avancado.documento_origem(db, lanc.origem, lanc.origem_id),
            "partidas": [{"conta": f"{p.conta.codigo} - {p.conta.descricao}", "tipo": p.tipo, "valor": p.valor,
                          "centro_custo_id": p.centro_custo_id, "historico": p.historico, "dimensoes": dims.get(p.id, [])}
                         for p in lanc.partidas]}
