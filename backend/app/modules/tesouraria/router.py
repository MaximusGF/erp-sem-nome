import json
from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.financeiro.models import ContaBancaria, Titulo
from app.modules.seguranca.service import Contexto, coligadas_permitidas, perm
from app.modules.tesouraria import calculos as calc
from app.modules.tesouraria import service
from app.modules.tesouraria.models import (
    AjusteCambial, Aplicacao, ConfigReajuste, ContratoCambio, CorrecaoEmprestimo, EtapaRegua, ExecucaoPooling,
    FechamentoDiario, FechamentoFinanceiro, Garantia, IndiceEconomico, ItemOperacaoRecebiveis, MovimentoAplicacao,
    OperacaoRecebiveis, PagamentoIntercompany, ReajusteRecorrente, ReguaCobranca, RegraPooling, TituloMoeda,
)

router = APIRouter(prefix="/tesouraria", tags=["Tesouraria"])
IND, APL, CAM, ICO, REC, GAR, FEC, POS, REG = ("TES_INDICES", "TES_APLICACOES", "TES_CAMBIO", "TES_INTERCOMPANY",
                                               "TES_RECEBIVEIS", "TES_GARANTIAS", "TES_FECHAMENTO", "TES_POSICAO",
                                               "TES_REGUA")
COMP = r"^\d{4}-\d{2}$"


def _linha(obj, *excluir) -> dict:
    return {c.key: getattr(obj, c.key) for c in obj.__mapper__.column_attrs if c.key not in excluir}


def _conta(db: Session, id: int, ctx: Contexto, qualquer_coligada: bool = False) -> ContaBancaria:
    c = db.get(ContaBancaria, id)
    permitidas = {x.id for x in coligadas_permitidas(db, ctx.usuario)} if qualquer_coligada else {ctx.coligada.id}
    if c is None or c.coligada_id not in permitidas:
        raise HTTPException(404, "Conta não encontrada")
    return c


def _titulo(db: Session, id: int, ctx: Contexto, qualquer_coligada: bool = False) -> Titulo:
    from app.modules.core.models import Filial
    t = db.get(Titulo, id)
    if t is None:
        raise HTTPException(404, "Título não encontrado")
    col = db.get(Filial, t.filial_id).coligada_id
    permitidas = {x.id for x in coligadas_permitidas(db, ctx.usuario)} if qualquer_coligada else {ctx.coligada.id}
    if col not in permitidas:
        raise HTTPException(404, "Título não encontrado")
    return t


# ---- índices -------------------------------------------------------------------------------------

class IndiceIn(BaseModel):
    codigo: str = Field(min_length=2, max_length=10)
    competencia: str = Field(pattern=COMP)
    percentual: Decimal = Field(ge=-50, le=50)


@router.get("/indices")
def listar_indices(codigo: str | None = None, ctx: Contexto = Depends(perm(IND, "consultar")), db: Session = Depends(get_db)):
    st = select(IndiceEconomico)
    if codigo:
        st = st.where(IndiceEconomico.codigo == codigo.upper())
    return [_linha(i) for i in db.scalars(st.order_by(IndiceEconomico.codigo, IndiceEconomico.competencia.desc()).limit(600))]


@router.post("/indices", status_code=201)
def registrar_indice(dados: IndiceIn, ctx: Contexto = Depends(perm(IND, "incluir")), db: Session = Depends(get_db)):
    i = service.registrar_indice(db, dados.codigo, dados.competencia, dados.percentual)
    db.commit()
    return _linha(i)


@router.post("/indices/importar")
async def importar_indices(codigo: str = Form(..., min_length=2, max_length=10), arquivo: UploadFile = File(...),
                           ctx: Contexto = Depends(perm(IND, "incluir")), db: Session = Depends(get_db)):
    r = service.importar_indices(db, codigo, (await arquivo.read()).decode("utf-8", errors="replace"))
    db.commit()
    return r


@router.post("/indices/{codigo}/bcb")
def buscar_bcb(codigo: str, de: date, ate: date, ctx: Contexto = Depends(perm(IND, "incluir")), db: Session = Depends(get_db)):
    r = service.buscar_bcb(db, codigo, de, ate)
    db.commit()
    return r


@router.get("/indices/acumulado")
def acumulado(codigo: str, de: str = Query(pattern=COMP), ate: str = Query(pattern=COMP),
              ctx: Contexto = Depends(perm(IND, "consultar")), db: Session = Depends(get_db)):
    return {"codigo": codigo.upper(), "de": de, "ate": ate, "acumulado": service.acumulado(db, codigo, de, ate)}


# ---- empréstimo pós-fixado e reajuste de recorrente --------------------------------------------------

class PosFixadoIn(BaseModel):
    indice: str = Field(min_length=2, max_length=10)
    percentual_indice: Decimal = Field(default=Decimal(100), gt=0, le=500)


class ReajusteIn(BaseModel):
    indice: str = Field(min_length=2, max_length=10)
    mes_reajuste: int = Field(ge=1, le=12)
    percentual_adicional: Decimal = Field(default=Decimal(0), ge=-50, le=50)
    piso_zero: bool = True


def _emprestimo(db: Session, id: int, ctx: Contexto):
    from app.modules.financeiro_gestao.models import Emprestimo
    e = db.get(Emprestimo, id)
    if e is None or e.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Empréstimo não encontrado")
    return e


def _recorrente(db: Session, id: int, ctx: Contexto):
    from app.modules.financeiro_gestao.models import PagamentoRecorrente
    r = db.get(PagamentoRecorrente, id)
    if r is None or r.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Pagamento recorrente não encontrado")
    return r


def _cron_out(l) -> dict:
    return _linha(l)


@router.put("/emprestimos/{id}/pos-fixado")
def configurar_pos_fixado(id: int, dados: PosFixadoIn, ctx: Contexto = Depends(perm(IND, "alterar")),
                          db: Session = Depends(get_db)):
    linhas = service.configurar_pos_fixado(db, _emprestimo(db, id, ctx), dados.indice, dados.percentual_indice)
    db.commit()
    return [_cron_out(l) for l in linhas]


@router.get("/emprestimos/{id}/cronograma")
def cronograma(id: int, ctx: Contexto = Depends(perm(IND, "consultar")), db: Session = Depends(get_db)):
    _emprestimo(db, id, ctx)
    return {"cronograma": [_cron_out(l) for l in service.cronograma(db, id)],
            "correcoes": [_linha(c) for c in db.scalars(select(CorrecaoEmprestimo).where(
                CorrecaoEmprestimo.emprestimo_id == id).order_by(CorrecaoEmprestimo.competencia))]}


@router.post("/emprestimos/{id}/corrigir")
def corrigir(id: int, competencia: str = Query(pattern=COMP), ctx: Contexto = Depends(perm(IND, "alterar")),
             db: Session = Depends(get_db)):
    c = service.corrigir_emprestimo(db, _emprestimo(db, id, ctx), competencia)
    db.commit()
    return _linha(c)


@router.put("/recorrentes/{id}/reajuste")
def configurar_reajuste(id: int, dados: ReajusteIn, ctx: Contexto = Depends(perm(IND, "alterar")),
                        db: Session = Depends(get_db)):
    rec = _recorrente(db, id, ctx)
    cfg = db.scalar(select(ConfigReajuste).where(ConfigReajuste.recorrente_id == id))
    if cfg is None:
        cfg = ConfigReajuste(recorrente_id=id, indice=dados.indice.upper(), mes_reajuste=dados.mes_reajuste)
        db.add(cfg)
    cfg.indice, cfg.mes_reajuste = dados.indice.upper(), dados.mes_reajuste
    cfg.percentual_adicional, cfg.piso_zero = dados.percentual_adicional, dados.piso_zero
    rec.indexador = dados.indice.upper()
    db.commit()
    return _linha(cfg)


@router.get("/recorrentes/{id}/agenda")
def agenda(id: int, meses: int = Query(12, ge=1, le=60), ctx: Contexto = Depends(perm(IND, "consultar")),
           db: Session = Depends(get_db)):
    rec = _recorrente(db, id, ctx)
    cfg = db.scalar(select(ConfigReajuste).where(ConfigReajuste.recorrente_id == id))
    return {"recorrente_id": id, "valor_atual": rec.valor, "reajuste": _linha(cfg) if cfg else None,
            "agenda": service.agenda_recorrente(db, rec, meses),
            "historico": [_linha(r) for r in db.scalars(select(ReajusteRecorrente).where(
                ReajusteRecorrente.recorrente_id == id).order_by(ReajusteRecorrente.competencia))]}


# ---- aplicações ----------------------------------------------------------------------------------

class AplicacaoIn(BaseModel):
    conta_origem_id: int
    conta_aplicacao_id: int
    instituicao_id: int | None = None
    produto: Literal["CDB", "LCI", "LCA", "FUNDO", "TESOURO", "POUPANCA", "COMPROMISSADA", "DEBENTURE"]
    descricao: str = Field(min_length=3, max_length=120)
    indexador: Literal["CDI", "SELIC", "IPCA", "PRE", "POUPANCA"] = "CDI"
    percentual_indexador: Decimal = Field(default=Decimal(100), ge=0, le=300)
    taxa_pre_anual: Decimal = Field(default=Decimal(0), ge=0, le=100)
    isento_ir: bool = False
    data_aplicacao: date
    vencimento: date | None = None
    liquidez_diaria: bool = True
    valor_aplicado: Decimal = Field(gt=0)


class ResgateIn(BaseModel):
    valor: Decimal | None = Field(default=None, gt=0)
    data: date


def _aplicacao(db: Session, id: int, ctx: Contexto) -> Aplicacao:
    a = db.get(Aplicacao, id)
    if a is None or a.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Aplicação não encontrada")
    return a


@router.get("/aplicacoes")
def listar_aplicacoes(ctx: Contexto = Depends(perm(APL, "consultar")), db: Session = Depends(get_db)):
    saida = []
    for a in db.scalars(select(Aplicacao).where(Aplicacao.coligada_id == ctx.coligada.id).order_by(Aplicacao.data_aplicacao.desc())):
        rendimento = a.saldo_bruto - a.principal_remanescente
        saida.append({**_linha(a), "rendimento_acumulado": rendimento,
                      "simulacao_hoje": service.simular_resgate(a, None, date.today()) if a.estado == "ATIVA" and a.saldo_bruto > 0 else None})
    return saida


@router.post("/aplicacoes", status_code=201)
def criar_aplicacao(dados: AplicacaoIn, ctx: Contexto = Depends(perm(APL, "incluir")), db: Session = Depends(get_db)):
    _conta(db, dados.conta_origem_id, ctx)
    _conta(db, dados.conta_aplicacao_id, ctx)
    a = service.aplicar(db, Aplicacao(**dados.model_dump(), coligada_id=ctx.coligada.id, saldo_bruto=0, principal_remanescente=0))
    db.commit()
    return _linha(a)


@router.post("/aplicacoes/{id}/rendimento")
def rendimento(id: int, competencia: str = Query(pattern=COMP), ctx: Contexto = Depends(perm(APL, "alterar")),
               db: Session = Depends(get_db)):
    m = service.apropriar_rendimento(db, _aplicacao(db, id, ctx), competencia)
    db.commit()
    return _linha(m)


@router.get("/aplicacoes/{id}/simular-resgate")
def simular_resgate(id: int, data: date, valor: Decimal | None = None, ctx: Contexto = Depends(perm(APL, "consultar")),
                    db: Session = Depends(get_db)):
    return service.simular_resgate(_aplicacao(db, id, ctx), valor, data)


@router.post("/aplicacoes/{id}/resgatar")
def resgatar(id: int, dados: ResgateIn, ctx: Contexto = Depends(perm(APL, "alterar")), db: Session = Depends(get_db)):
    r = service.resgatar(db, _aplicacao(db, id, ctx), dados.valor, dados.data)
    db.commit()
    return r


@router.get("/aplicacoes/{id}/movimentos")
def movimentos_aplicacao(id: int, ctx: Contexto = Depends(perm(APL, "consultar")), db: Session = Depends(get_db)):
    _aplicacao(db, id, ctx)
    return [_linha(m) for m in db.scalars(select(MovimentoAplicacao).where(MovimentoAplicacao.aplicacao_id == id)
                                          .order_by(MovimentoAplicacao.data, MovimentoAplicacao.id))]


# ---- câmbio --------------------------------------------------------------------------------------

class MoedaTituloIn(BaseModel):
    moeda: str = Field(pattern=r"^[A-Za-z]{3}$")
    valor_moeda: Decimal = Field(gt=0)
    taxa: Decimal = Field(gt=0)


class AjusteMesIn(BaseModel):
    data: date
    tipo_taxa: Literal["PTAX", "COMPRA", "VENDA", "MEDIA", "FISCAL"] = "PTAX"


class ContratoIn(BaseModel):
    numero: str = Field(min_length=1, max_length=30)
    tipo: Literal["IMPORTACAO", "EXPORTACAO", "FINANCEIRO"]
    banco_id: int | None = None
    titulo_id: int | None = None
    conta_bancaria_id: int
    moeda: str = Field(pattern=r"^[A-Za-z]{3}$")
    valor_moeda: Decimal = Field(gt=0)
    taxa: Decimal = Field(gt=0)
    data_contratacao: date
    data_liquidacao_prevista: date
    iof: Decimal = Field(default=Decimal(0), ge=0)
    tarifa: Decimal = Field(default=Decimal(0), ge=0)


class DataIn(BaseModel):
    data: date


@router.post("/titulos/{id}/moeda")
def vincular_moeda(id: int, dados: MoedaTituloIn, ctx: Contexto = Depends(perm(CAM, "alterar")), db: Session = Depends(get_db)):
    tm = service.vincular_moeda(db, _titulo(db, id, ctx), dados.moeda, dados.valor_moeda, dados.taxa)
    db.commit()
    return _linha(tm)


@router.get("/cambio/titulos")
def titulos_em_moeda(ctx: Contexto = Depends(perm(CAM, "consultar")), db: Session = Depends(get_db)):
    from app.modules.financeiro.models import PENDENTES
    saida = []
    for t, tm in db.execute(select(Titulo, TituloMoeda).join(TituloMoeda, TituloMoeda.titulo_id == Titulo.id)
                            .where(Titulo.filial_id.in_(ctx.filiais_ids or [0]), Titulo.status.in_(PENDENTES))):
        ajustes = db.scalars(select(AjusteCambial).where(AjusteCambial.titulo_id == t.id).order_by(AjusteCambial.id)).all()
        saida.append({"titulo_id": t.id, "tipo": t.tipo, "documento": f"{t.prefixo}{t.numero}/{t.parcela}",
                      "parceiro": t.parceiro.nome, "vencimento": t.vencimento, "moeda": tm.moeda,
                      "saldo_moeda": service.saldo_moeda(t, tm), "taxa_emissao": tm.taxa_emissao, "taxa_atual": tm.taxa_atual,
                      "saldo_reais": t.saldo, "variacao_acumulada": sum((a.variacao for a in ajustes), Decimal(0)),
                      "ajustes": [_linha(a) for a in ajustes]})
    return saida


@router.post("/cambio/ajuste-mensal")
def ajuste_mensal(dados: AjusteMesIn, ctx: Contexto = Depends(perm(CAM, "alterar")), db: Session = Depends(get_db)):
    r = service.ajustar_mes(db, ctx.coligada.id, dados.data, dados.tipo_taxa)
    db.commit()
    return r


@router.get("/cambio/contratos")
def listar_contratos(ctx: Contexto = Depends(perm(CAM, "consultar")), db: Session = Depends(get_db)):
    return [{**_linha(c), "valor_reais": round(c.valor_moeda * c.taxa, 2)} for c in db.scalars(
        select(ContratoCambio).where(ContratoCambio.coligada_id == ctx.coligada.id).order_by(ContratoCambio.id.desc()))]


@router.post("/cambio/contratos", status_code=201)
def criar_contrato(dados: ContratoIn, ctx: Contexto = Depends(perm(CAM, "incluir")), db: Session = Depends(get_db)):
    _conta(db, dados.conta_bancaria_id, ctx)
    if dados.tipo != "FINANCEIRO" and not dados.titulo_id:
        raise RegraNegocio("Contrato de importação ou exportação liquida um título")
    if dados.titulo_id:
        t = _titulo(db, dados.titulo_id, ctx)
        esperado = "PAGAR" if dados.tipo == "IMPORTACAO" else "RECEBER"
        if dados.tipo != "FINANCEIRO" and t.tipo != esperado:
            raise RegraNegocio(f"Contrato de {dados.tipo.lower()} liquida título a {esperado.lower()}")
    if dados.data_liquidacao_prevista < dados.data_contratacao:
        raise RegraNegocio("Liquidação antes da contratação")
    c = ContratoCambio(**{**dados.model_dump(), "moeda": dados.moeda.upper()}, coligada_id=ctx.coligada.id)
    db.add(c)
    db.commit()
    return _linha(c)


@router.post("/cambio/contratos/{id}/liquidar")
def liquidar_contrato(id: int, dados: DataIn, ctx: Contexto = Depends(perm(CAM, "alterar")), db: Session = Depends(get_db)):
    c = db.get(ContratoCambio, id)
    if c is None or c.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Contrato não encontrado")
    service.liquidar_cambio(db, c, dados.data)
    db.commit()
    return _linha(c)


@router.post("/cambio/contratos/{id}/cancelar")
def cancelar_contrato(id: int, ctx: Contexto = Depends(perm(CAM, "alterar")), db: Session = Depends(get_db)):
    c = db.get(ContratoCambio, id)
    if c is None or c.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Contrato não encontrado")
    if c.estado != "ABERTO":
        raise RegraNegocio(f"Contrato {c.estado.lower()}")
    c.estado = "CANCELADO"
    db.commit()
    return _linha(c)


# ---- intercompany e pooling -------------------------------------------------------------------------

class IntercompanyIn(BaseModel):
    conta_bancaria_id: int
    titulo_id: int
    valor: Decimal | None = Field(default=None, gt=0)
    data: date


class ParticipanteIn(BaseModel):
    conta_id: int
    saldo_alvo: Decimal = Field(default=Decimal(0), ge=0)


class PoolingIn(BaseModel):
    descricao: str = Field(min_length=3, max_length=120)
    conta_master_id: int
    participantes: list[ParticipanteIn] = Field(min_length=1)
    ativa: bool = True


@router.post("/intercompany/pagar", status_code=201)
def pagar_intercompany(dados: IntercompanyIn, ctx: Contexto = Depends(perm(ICO, "incluir")), db: Session = Depends(get_db)):
    op = service.pagar_por_outra_coligada(db, ctx.coligada.id, _conta(db, dados.conta_bancaria_id, ctx),
                                          _titulo(db, dados.titulo_id, ctx, qualquer_coligada=True), dados.valor, dados.data)
    db.commit()
    return _linha(op)


@router.get("/intercompany")
def listar_intercompany(ctx: Contexto = Depends(perm(ICO, "consultar")), db: Session = Depends(get_db)):
    return [_linha(o) for o in db.scalars(select(PagamentoIntercompany).where(
        PagamentoIntercompany.coligada_pagadora_id == ctx.coligada.id).order_by(PagamentoIntercompany.id.desc()))]


@router.get("/pooling")
def listar_pooling(ctx: Contexto = Depends(perm(ICO, "consultar")), db: Session = Depends(get_db)):
    saida = []
    for r in db.scalars(select(RegraPooling).order_by(RegraPooling.id)):
        master = db.get(ContaBancaria, r.conta_master_id)
        if master.coligada_id not in {c.id for c in coligadas_permitidas(db, ctx.usuario)}:
            continue
        execs = db.scalars(select(ExecucaoPooling).where(ExecucaoPooling.regra_id == r.id)
                           .order_by(ExecucaoPooling.data.desc()).limit(10)).all()
        saida.append({**_linha(r), "participantes": json.loads(r.participantes),
                      "execucoes": [{**_linha(e), "transferencias": json.loads(e.transferencias)} for e in execs]})
    return saida


@router.post("/pooling", status_code=201)
def criar_pooling(dados: PoolingIn, ctx: Contexto = Depends(perm(ICO, "incluir")), db: Session = Depends(get_db)):
    _conta(db, dados.conta_master_id, ctx, qualquer_coligada=True)
    ids = [p.conta_id for p in dados.participantes]
    if dados.conta_master_id in ids or len(set(ids)) != len(ids):
        raise RegraNegocio("A master não participa e cada conta entra uma vez")
    for p in dados.participantes:
        _conta(db, p.conta_id, ctx, qualquer_coligada=True)
    r = RegraPooling(descricao=dados.descricao, conta_master_id=dados.conta_master_id, ativa=dados.ativa,
                     participantes=json.dumps([p.model_dump(mode="json") for p in dados.participantes]))
    db.add(r)
    db.commit()
    return {"id": r.id}


@router.post("/pooling/{id}/executar")
def executar_pooling(id: int, data: date, ctx: Contexto = Depends(perm(ICO, "incluir")), db: Session = Depends(get_db)):
    r = db.get(RegraPooling, id)
    if r is None:
        raise HTTPException(404, "Regra não encontrada")
    _conta(db, r.conta_master_id, ctx, qualquer_coligada=True)
    ex = service.executar_pooling(db, r, data)
    db.commit()
    return {**_linha(ex), "transferencias": json.loads(ex.transferencias)}


# ---- cessão e antecipação --------------------------------------------------------------------------

class OperacaoIn(BaseModel):
    tipo: Literal["CESSAO", "ANTECIPACAO"]
    contraparte_id: int
    conta_bancaria_id: int
    data: date
    taxa_mensal: Decimal = Field(ge=0, le=20)
    tarifas: Decimal = Field(default=Decimal(0), ge=0)
    coobrigacao: bool = False
    titulos: list[int] = Field(min_length=1)


@router.post("/recebiveis/simular")
def simular_operacao(dados: OperacaoIn, ctx: Contexto = Depends(perm(REC, "consultar")), db: Session = Depends(get_db)):
    itens, face, des = [], Decimal(0), Decimal(0)
    for i in dados.titulos:
        t = _titulo(db, i, ctx)
        dias = max((t.vencimento - dados.data).days, 0)
        d = calc.desagio(t.saldo, dados.taxa_mensal, dias)
        itens.append({"titulo_id": t.id, "documento": f"{t.prefixo}{t.numero}/{t.parcela}", "vencimento": t.vencimento,
                      "face": t.saldo, "dias": dias, "desagio": d})
        face, des = face + t.saldo, des + d
    return {"itens": itens, "valor_face": face, "desagio": des, "tarifas": dados.tarifas,
            "valor_liquido": face - des - dados.tarifas,
            "custo_efetivo_mensal": float((des + dados.tarifas) * 100 / face) if face else None}


@router.post("/recebiveis", status_code=201)
def operar(dados: OperacaoIn, ctx: Contexto = Depends(perm(REC, "incluir")), db: Session = Depends(get_db)):
    op = service.operar_recebiveis(db, coligada_id=ctx.coligada.id, tipo=dados.tipo, contraparte_id=dados.contraparte_id,
                                   conta=_conta(db, dados.conta_bancaria_id, ctx), data=dados.data,
                                   taxa_mensal=dados.taxa_mensal, tarifas=dados.tarifas, coobrigacao=dados.coobrigacao,
                                   titulos=[_titulo(db, i, ctx) for i in dict.fromkeys(dados.titulos)])
    db.commit()
    return _linha(op)


@router.get("/recebiveis")
def listar_operacoes(ctx: Contexto = Depends(perm(REC, "consultar")), db: Session = Depends(get_db)):
    saida = []
    for op in db.scalars(select(OperacaoRecebiveis).where(OperacaoRecebiveis.coligada_id == ctx.coligada.id)
                         .order_by(OperacaoRecebiveis.id.desc())):
        itens = db.scalars(select(ItemOperacaoRecebiveis).where(ItemOperacaoRecebiveis.operacao_id == op.id)).all()
        saida.append({**_linha(op), "itens": [{**_linha(i), "documento": (lambda t: f"{t.prefixo}{t.numero}/{t.parcela}")(
            db.get(Titulo, i.titulo_id))} for i in itens]})
    return saida


def _item(db: Session, id: int, ctx: Contexto) -> tuple[OperacaoRecebiveis, ItemOperacaoRecebiveis]:
    i = db.get(ItemOperacaoRecebiveis, id)
    op = db.get(OperacaoRecebiveis, i.operacao_id) if i else None
    if op is None or op.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Item não encontrado")
    return op, i


@router.post("/recebiveis/itens/{id}/liquidar")
def liquidar_item(id: int, dados: DataIn, ctx: Contexto = Depends(perm(REC, "alterar")), db: Session = Depends(get_db)):
    op, i = _item(db, id, ctx)
    service.liquidar_item_antecipado(db, op, i, dados.data)
    db.commit()
    return _linha(i)


@router.post("/recebiveis/itens/{id}/recomprar")
def recomprar(id: int, dados: DataIn, ctx: Contexto = Depends(perm(REC, "alterar")), db: Session = Depends(get_db)):
    op, i = _item(db, id, ctx)
    divida = service.recomprar_item(db, op, i, dados.data)
    db.commit()
    return {"item": _linha(i), "titulo_pagar_id": divida.id}


# ---- garantias ---------------------------------------------------------------------------------------

class GarantiaIn(BaseModel):
    sentido: Literal["PRESTADA", "RECEBIDA"] = "PRESTADA"
    tipo: Literal["FIANCA", "AVAL", "ALIENACAO", "HIPOTECA", "CAUCAO", "SEGURO_GARANTIA", "CDB_VINCULADO",
                  "CARTA_FIANCA", "PENHOR"]
    descricao: str = Field(min_length=3, max_length=200)
    valor: Decimal = Field(gt=0)
    parceiro_id: int | None = None
    emprestimo_id: int | None = None
    aplicacao_id: int | None = None
    contrato: str | None = Field(default=None, max_length=60)
    inicio: date
    vencimento: date | None = None
    custo_anual: Decimal | None = Field(default=None, ge=0, le=100)
    estado: Literal["ATIVA", "LIBERADA", "EXECUTADA"] = "ATIVA"
    observacao: str | None = None


def _validar_garantia(db: Session, dados: GarantiaIn, ctx: Contexto) -> None:
    if dados.vencimento and dados.vencimento < dados.inicio:
        raise RegraNegocio("Vencimento antes do início")
    if dados.aplicacao_id:
        a = _aplicacao(db, dados.aplicacao_id, ctx)
        if dados.estado == "ATIVA" and dados.valor > a.saldo_bruto:
            raise RegraNegocio(f"Garantia maior que o saldo da aplicação ({a.saldo_bruto})")
    if dados.emprestimo_id:
        _emprestimo(db, dados.emprestimo_id, ctx)


@router.get("/garantias")
def listar_garantias(ctx: Contexto = Depends(perm(GAR, "consultar")), db: Session = Depends(get_db)):
    return [_linha(g) for g in db.scalars(select(Garantia).where(Garantia.coligada_id == ctx.coligada.id)
                                          .order_by(Garantia.estado, Garantia.vencimento))]


@router.get("/garantias/vencendo")
def garantias_vencendo(dias: int = 30, ctx: Contexto = Depends(perm(GAR, "consultar")), db: Session = Depends(get_db)):
    return [_linha(g) for g in service.garantias_vencendo(db, ctx.coligada.id, dias)]


@router.post("/garantias", status_code=201)
def criar_garantia(dados: GarantiaIn, ctx: Contexto = Depends(perm(GAR, "incluir")), db: Session = Depends(get_db)):
    _validar_garantia(db, dados, ctx)
    g = Garantia(**dados.model_dump(), coligada_id=ctx.coligada.id)
    db.add(g)
    db.commit()
    return _linha(g)


@router.put("/garantias/{id}")
def alterar_garantia(id: int, dados: GarantiaIn, ctx: Contexto = Depends(perm(GAR, "alterar")), db: Session = Depends(get_db)):
    g = db.get(Garantia, id)
    if g is None or g.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Garantia não encontrada")
    _validar_garantia(db, dados, ctx)
    for campo, valor in dados.model_dump().items():
        setattr(g, campo, valor)
    db.commit()
    return _linha(g)


# ---- fechamentos ----------------------------------------------------------------------------------

class FechamentoIn(BaseModel):
    data_ate: date
    justificativa: str | None = Field(default=None, max_length=500)


class ReaberturaIn(BaseModel):
    motivo: str = Field(min_length=10, max_length=500)


class FechamentoDiaIn(BaseModel):
    data: date
    saldo_informado: Decimal | None = None
    justificativa: str | None = Field(default=None, max_length=500)


@router.get("/fechamento/checklist")
def checklist(data_ate: date, ctx: Contexto = Depends(perm(FEC, "consultar")), db: Session = Depends(get_db)):
    return service.checklist_periodo(db, ctx.coligada.id, data_ate)


@router.get("/fechamentos")
def listar_fechamentos(ctx: Contexto = Depends(perm(FEC, "consultar")), db: Session = Depends(get_db)):
    return [{**_linha(f), "pendencias": json.loads(f.pendencias)} for f in db.scalars(
        select(FechamentoFinanceiro).where(FechamentoFinanceiro.coligada_id == ctx.coligada.id)
        .order_by(FechamentoFinanceiro.data_ate.desc()))]


@router.post("/fechamentos", status_code=201)
def fechar(dados: FechamentoIn, ctx: Contexto = Depends(perm(FEC, "incluir")), db: Session = Depends(get_db)):
    f = service.fechar_periodo(db, ctx.coligada.id, dados.data_ate, dados.justificativa, ctx.usuario.id)
    db.commit()
    return _linha(f)


@router.post("/fechamentos/{id}/reabrir")
def reabrir(id: int, dados: ReaberturaIn, ctx: Contexto = Depends(perm(FEC, "reabrir")), db: Session = Depends(get_db)):
    f = db.get(FechamentoFinanceiro, id)
    if f is None or f.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Fechamento não encontrado")
    service.reabrir_periodo(db, f, dados.motivo, ctx.usuario.id)
    db.commit()
    return _linha(f)


@router.get("/fechamento-diario/{conta_id}/pendencias")
def pendencias_dia(conta_id: int, data: date, ctx: Contexto = Depends(perm(FEC, "consultar")), db: Session = Depends(get_db)):
    return service.pendencias_dia(db, _conta(db, conta_id, ctx), data)


@router.post("/fechamento-diario/{conta_id}", status_code=201)
def fechar_dia(conta_id: int, dados: FechamentoDiaIn, ctx: Contexto = Depends(perm(FEC, "incluir")),
               db: Session = Depends(get_db)):
    f = service.fechar_dia(db, _conta(db, conta_id, ctx), dados.data, dados.saldo_informado, dados.justificativa,
                           ctx.usuario.id)
    db.commit()
    return _linha(f)


@router.get("/fechamento-diario/{conta_id}")
def historico_dia(conta_id: int, ctx: Contexto = Depends(perm(FEC, "consultar")), db: Session = Depends(get_db)):
    _conta(db, conta_id, ctx)
    return [{**_linha(f), "pendencias": json.loads(f.pendencias)} for f in db.scalars(
        select(FechamentoDiario).where(FechamentoDiario.conta_bancaria_id == conta_id)
        .order_by(FechamentoDiario.data.desc()).limit(60))]


# ---- posição ------------------------------------------------------------------------------------------

@router.get("/intradia")
def intradia(data: date | None = None, defasagem_dias_uteis: int = Query(3, ge=0, le=30),  # claude-2 — V10-FIN-05
             ctx: Contexto = Depends(perm(POS, "consultar")), db: Session = Depends(get_db)):
    from app.modules.tesouraria import cobrador
    data = data or date.today()
    return cobrador.anexar_fontes_posicao(db, ctx.coligada.id, service.posicao_intradia(
        db, ctx.coligada.id, ctx.filiais_ids, data), data, defasagem_dias_uteis)


@router.get("/fluxo-projetado")
def fluxo(de: date, ate: date, pedidos: bool = True, recorrentes: bool = True,
          defasagem_dias_uteis: int = Query(3, ge=0, le=30),  # claude-2 — V10-FIN-05
          ctx: Contexto = Depends(perm(POS, "consultar")), db: Session = Depends(get_db)):
    if (ate - de).days > 400:
        raise RegraNegocio("Período de até 400 dias")
    from app.modules.tesouraria import cobrador
    return cobrador.anexar_fontes_fluxo(db, ctx.coligada.id, service.fluxo_projetado(
        db, ctx.coligada.id, ctx.filiais_ids, de, ate, pedidos, recorrentes), defasagem_dias_uteis)


# ---- régua de cobrança ----------------------------------------------------------------------------

class EtapaIn(BaseModel):
    dias: int = Field(ge=-60, le=365)
    acao: Literal["LEMBRETE", "EMAIL", "SMS", "WHATSAPP", "LIGACAO", "CARTA", "BLOQUEIO_CREDITO", "NEGATIVACAO", "PROTESTO"]
    mensagem: str = Field(min_length=5, max_length=2000)


class ReguaIn(BaseModel):
    descricao: str = Field(min_length=3, max_length=120)
    ativa: bool = True
    valor_minimo: Decimal = Field(default=Decimal(0), ge=0)
    grupo_parceiro_id: int | None = None
    etapas: list[EtapaIn] = Field(min_length=1)


def _salvar_regua(db: Session, r: ReguaCobranca, dados: ReguaIn) -> dict:
    if len({e.dias for e in dados.etapas}) != len(dados.etapas):
        raise RegraNegocio("Duas etapas no mesmo dia: junte-as ou mude o dia")
    for e in dados.etapas:
        if e.acao in ("NEGATIVACAO", "PROTESTO", "BLOQUEIO_CREDITO") and e.dias <= 0:
            raise RegraNegocio(f"{e.acao.capitalize()} só depois do vencimento")
    r.descricao, r.ativa, r.valor_minimo, r.grupo_parceiro_id = dados.descricao, dados.ativa, dados.valor_minimo, dados.grupo_parceiro_id
    if r.id is None:
        db.add(r)
        db.flush()
    atuais = {e.dias: e for e in db.scalars(select(EtapaRegua).where(EtapaRegua.regua_id == r.id))}
    for e in dados.etapas:
        if e.dias in atuais:
            atuais[e.dias].acao, atuais[e.dias].mensagem = e.acao, e.mensagem
        else:
            db.add(EtapaRegua(regua_id=r.id, **e.model_dump()))
    for dias, etapa in atuais.items():
        if dias not in {e.dias for e in dados.etapas}:
            db.delete(etapa)
    db.commit()
    return {"id": r.id}


@router.get("/reguas")
def listar_reguas(ctx: Contexto = Depends(perm(REG, "consultar")), db: Session = Depends(get_db)):
    return [{**_linha(r), "etapas": [_linha(e) for e in db.scalars(select(EtapaRegua).where(EtapaRegua.regua_id == r.id)
                                                                   .order_by(EtapaRegua.dias))]}
            for r in db.scalars(select(ReguaCobranca).order_by(ReguaCobranca.id))]


@router.post("/reguas", status_code=201)
def criar_regua(dados: ReguaIn, ctx: Contexto = Depends(perm(REG, "incluir")), db: Session = Depends(get_db)):
    return _salvar_regua(db, ReguaCobranca(), dados)


@router.put("/reguas/{id}")
def alterar_regua(id: int, dados: ReguaIn, ctx: Contexto = Depends(perm(REG, "alterar")), db: Session = Depends(get_db)):
    r = db.get(ReguaCobranca, id)
    if r is None:
        raise HTTPException(404, "Régua não encontrada")
    return _salvar_regua(db, r, dados)


@router.post("/reguas/executar")
def executar_reguas(data: date | None = None, ctx: Contexto = Depends(perm(REG, "incluir")), db: Session = Depends(get_db)):
    r = service.executar_reguas(db, data or date.today())
    db.commit()
    return r


def _execucoes_da_filial(db: Session, ctx: Contexto, ids) -> set[int]:
    """claude-2 — pentest PT19: a fila de cobrança listava títulos (cliente, documento, valor) de todas as empresas."""
    from app.modules.tesouraria.models import ExecucaoRegua
    ids = list(ids)
    if not ids:
        return set()
    return set(db.scalars(select(ExecucaoRegua.id).join(Titulo, Titulo.id == ExecucaoRegua.titulo_id).where(
        ExecucaoRegua.id.in_(ids), Titulo.filial_id.in_(ctx.filiais_ids))))


def _exigir_execucao_da_filial(db: Session, ctx: Contexto, execucao_id: int) -> None:
    if execucao_id not in _execucoes_da_filial(db, ctx, [execucao_id]):
        raise HTTPException(404, "Ação da fila não encontrada")


@router.get("/reguas/fila-manual")
def fila_manual(ctx: Contexto = Depends(perm(REG, "consultar")), db: Session = Depends(get_db)):
    itens = service.fila_manual(db)
    minhas = _execucoes_da_filial(db, ctx, [i["execucao_id"] for i in itens])
    return [i for i in itens if i["execucao_id"] in minhas]


# claude-2 — V10 pacote E (V10-FIN-04): disputa de título
class DisputaIn(BaseModel):
    motivo: str = Field(min_length=3, max_length=255)
    responsavel_id: int


class DecisaoDisputaIn(BaseModel):
    decisao: str
    observacao: str = Field(min_length=3, max_length=200)


@router.post("/titulos/{id}/disputa", status_code=201)
def abrir_disputa(id: int, dados: DisputaIn, ctx: Contexto = Depends(perm(REG, "alterar")),
                  db: Session = Depends(get_db)):
    from app.modules.tesouraria import disputa
    t = disputa.abrir(db, _titulo(db, id, ctx), dados.motivo, dados.responsavel_id, ctx.usuario.id)
    db.commit()
    return {"id": t.id, "em_disputa": t.em_disputa, "desde": t.disputa_desde}


@router.post("/titulos/{id}/disputa/decidir")
def decidir_disputa(id: int, dados: DecisaoDisputaIn, ctx: Contexto = Depends(perm(REG, "alterar")),
                    db: Session = Depends(get_db)):
    from app.modules.tesouraria import disputa
    t = disputa.decidir(db, _titulo(db, id, ctx), dados.decisao, dados.observacao, ctx.usuario.id)
    db.commit()
    return {"id": t.id, "em_disputa": t.em_disputa}
# claude-2 — V10 pacote E2 (AUT-048): fila manual atribuída ao cobrador, com prazo
class AtribuirAcaoIn(BaseModel):
    responsavel_id: int
    prazo: date


class ConcluirAcaoIn(BaseModel):
    resultado: str = Field(min_length=3, max_length=120)


@router.get("/reguas/fila-atribuida")
def fila_atribuida(responsavel_id: int | None = None, incluir_concluidas: bool = False,
                   ctx: Contexto = Depends(perm(REG, "consultar")), db: Session = Depends(get_db)):
    from app.modules.tesouraria import cobrador
    itens = cobrador.fila_atribuida(db, responsavel_id, incluir_concluidas)
    minhas = _execucoes_da_filial(db, ctx, [i["execucao_id"] for i in itens])
    return [i for i in itens if i["execucao_id"] in minhas]


@router.post("/reguas/fila-manual/{execucao_id}/atribuir")
def atribuir_acao(execucao_id: int, dados: AtribuirAcaoIn, ctx: Contexto = Depends(perm(REG, "alterar")),
                  db: Session = Depends(get_db)):
    from app.modules.tesouraria import cobrador
    _exigir_execucao_da_filial(db, ctx, execucao_id)
    a = cobrador.atribuir(db, execucao_id, dados.responsavel_id, dados.prazo, ctx.usuario.id)
    db.commit()
    return {"execucao_id": a.execucao_id, "responsavel_id": a.responsavel_id, "prazo": a.prazo}


@router.post("/reguas/fila-manual/{execucao_id}/concluir")
def concluir_acao(execucao_id: int, dados: ConcluirAcaoIn, ctx: Contexto = Depends(perm(REG, "alterar")),
                  db: Session = Depends(get_db)):
    from app.modules.tesouraria import cobrador
    _exigir_execucao_da_filial(db, ctx, execucao_id)
    a = cobrador.concluir(db, execucao_id, dados.resultado)
    db.commit()
    return {"execucao_id": a.execucao_id, "concluida_em": a.concluida_em}
