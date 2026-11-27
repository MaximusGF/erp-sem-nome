from datetime import date, timedelta
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import Money, OrmModel, RegraNegocio
from app.database import get_db
from app.modules.financeiro.models import FORMAS_PAGAMENTO, PAGAR, RECEBER, ContaBancaria, Titulo
from app.modules.financeiro_gestao import service
from app.modules.financeiro_gestao.models import (
    TIPOS_OCORRENCIA, EncontroContas, Emprestimo, OcorrenciaCobranca, SolicitacaoAprovacao, PagamentoRecorrente, PrestacaoContas, ProgramacaoPagamento,
)
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/financeiro", tags=["Financeiro — gestão"])
PROG, COB, REC, EMP, PC, TIT = ("FIN_PROGRAMACAO", "FIN_COBRANCA", "FIN_RECORRENTES", "FIN_EMPRESTIMOS",
                                "FIN_PRESTACAO", "FIN_TITULOS")
Forma = Literal[FORMAS_PAGAMENTO]  # type: ignore[valid-type]


# ---- schemas ------------------------------------------------------------------------

class ProgramacaoIn(BaseModel):
    titulo_id: int
    conta_bancaria_id: int
    data_programada: date
    valor: Money | None = Field(default=None, gt=0, description="Vazio = todo o saldo ainda não programado")
    forma_pagamento: Forma = "TED"
    prioridade: int = Field(default=3, ge=1, le=5, description="1 = paga primeiro")


class ReprogramacaoIn(BaseModel):
    data_programada: date
    conta_bancaria_id: int | None = None
    valor: Money | None = Field(default=None, gt=0)
    motivo: str = Field(min_length=3, max_length=255)


class MotivoIn(BaseModel):
    motivo: str = Field(min_length=3, max_length=255)


class ExecucaoIn(BaseModel):
    data: date = Field(default_factory=date.today)


class ProgramacaoOut(OrmModel):
    id: int
    titulo_id: int
    filial_id: int
    conta_bancaria_id: int
    data_programada: date
    valor: Money
    forma_pagamento: str
    prioridade: int
    estado: str
    versao: int
    substituida_por_id: int | None
    baixa_id: int | None
    motivo: str | None
    documento: str = ""
    parceiro: str = ""
    vencimento: date | None = None


class OcorrenciaIn(BaseModel):
    titulo_id: int
    tipo: Literal[TIPOS_OCORRENCIA]  # type: ignore[valid-type]
    descricao: str = Field(min_length=3, max_length=255)
    data: date = Field(default_factory=date.today)
    contato: str | None = Field(default=None, max_length=120)
    valor_prometido: Money | None = Field(default=None, gt=0)
    data_promessa: date | None = None
    proxima_acao: date | None = None
    acordo_id: int | None = None


class OcorrenciaOut(OrmModel):
    id: int
    titulo_id: int
    data: date
    tipo: str
    descricao: str
    contato: str | None
    valor_prometido: Money | None
    data_promessa: date | None
    proxima_acao: date | None
    acordo_id: int | None
    usuario_id: int | None


class RecorrenteIn(BaseModel):
    filial_id: int
    tipo: Literal["PAGAR", "RECEBER"] = "PAGAR"
    parceiro_id: int
    natureza_id: int | None = None
    centro_custo_id: int | None = None
    descricao: str = Field(min_length=3, max_length=120)
    valor: Money = Field(gt=0)
    dia_vencimento: int = Field(ge=1, le=31)
    periodicidade: Literal["MENSAL", "BIMESTRAL", "TRIMESTRAL", "SEMESTRAL", "ANUAL"] = "MENSAL"
    regra_feriado: Literal["POSTERGAR", "ANTECIPAR", "MANTER"] = "POSTERGAR"
    indexador: str | None = Field(default=None, max_length=20)
    inicio: date
    fim: date | None = None
    ativa: bool = True


class RecorrenteOut(RecorrenteIn, OrmModel):
    id: int
    ultima_competencia: str | None


class GerarIn(BaseModel):
    competencia: str = Field(pattern=r"^\d{4}-\d{2}$")


class SimulacaoIn(BaseModel):
    valor_principal: Money = Field(gt=0)
    taxa_mensal: Decimal = Field(ge=0, le=100, description="% ao mês")
    parcelas: int = Field(ge=1, le=600)
    sistema: Literal["PRICE", "SAC"] = "PRICE"
    primeiro_vencimento: date


class EmprestimoIn(SimulacaoIn):
    filial_id: int
    credor_id: int
    natureza_id: int | None = None
    conta_bancaria_id: int | None = Field(default=None, description="Conta onde o principal entrou")
    contrato: str = Field(min_length=1, max_length=30)
    descricao: str = Field(min_length=3, max_length=120)
    data_contratacao: date = Field(default_factory=date.today)
    indice_correcao: str | None = Field(default=None, max_length=20)
    garantias: str | None = Field(default=None, max_length=255)


class EmprestimoOut(OrmModel):
    id: int
    filial_id: int
    credor_id: int
    natureza_id: int | None
    conta_bancaria_id: int | None
    contrato: str
    descricao: str
    sistema: str
    indice_correcao: str | None
    garantias: str | None
    valor_principal: Money
    taxa_mensal: Decimal
    parcelas: int
    data_contratacao: date
    primeiro_vencimento: date
    estado: str
    motivo_cancelamento: str | None
    saldo_devedor: Money = Decimal(0)
    parcelas_pagas: int = 0


class PrestacaoIn(BaseModel):
    adiantamento_id: int
    observacao: str | None = Field(default=None, max_length=2000)


class ItemPrestacaoIn(BaseModel):
    data: date
    descricao: str = Field(min_length=3, max_length=200)
    categoria: Literal["TRANSPORTE", "HOSPEDAGEM", "ALIMENTACAO", "COMBUSTIVEL", "MATERIAL", "OUTROS"] = "OUTROS"
    valor: Money = Field(gt=0)
    comprovante: str = Field(min_length=3, max_length=255, description="Número, chave ou referência do comprovante")


class ItemPrestacaoOut(ItemPrestacaoIn, OrmModel):
    id: int


class PrestacaoOut(OrmModel):
    id: int
    filial_id: int
    adiantamento_id: int
    responsavel_id: int
    estado: str
    valor_adiantado: Money
    valor_gasto: Money
    valor_compensado: Money
    saldo_devolver: Money
    saldo_reembolsar: Money
    titulo_despesa_id: int | None
    aprovador_id: int | None
    motivo_reprovacao: str | None
    observacao: str | None
    itens: list[ItemPrestacaoOut] = []


class DevolucaoIn(BaseModel):
    conta_bancaria_id: int
    data: date = Field(default_factory=date.today)


# ---- helpers ------------------------------------------------------------------------

def _titulo(db: Session, id: int, ctx: Contexto, tipo: str | None = None) -> Titulo:
    try:
        titulo = service._titulo(db, id, [f.id for f in ctx.filiais_permitidas])
    except RegraNegocio as e:
        raise HTTPException(404, str(e)) from None
    if tipo and titulo.tipo != tipo:
        raise RegraNegocio(f"Esta operação é só para títulos a {tipo.lower()}")
    return titulo


def _da_filial(obj, ctx: Contexto, nome: str):
    if obj is None or obj.filial_id not in [f.id for f in ctx.filiais_permitidas]:
        raise HTTPException(404, f"{nome} não encontrado(a) nas filiais permitidas")
    return obj


def _filial_permitida(filial_id: int, ctx: Contexto) -> None:
    if filial_id not in [f.id for f in ctx.filiais_permitidas]:
        raise HTTPException(403, "Sem acesso à filial informada")


def _prog_out(db: Session, p: ProgramacaoPagamento) -> ProgramacaoOut:
    t = db.get(Titulo, p.titulo_id)
    return ProgramacaoOut.model_validate(p).model_copy(update={
        "documento": f"{t.prefixo}{t.numero}/{t.parcela}", "parceiro": t.parceiro.nome, "vencimento": t.vencimento})


def _emp_out(db: Session, e: Emprestimo) -> EmprestimoOut:
    parcelas = service.parcelas_emprestimo(db, e)
    return EmprestimoOut.model_validate(e).model_copy(update={
        "saldo_devedor": sum((t.saldo for t in parcelas), Decimal(0)),
        "parcelas_pagas": sum(1 for t in parcelas if t.status == "BAIXADO")})


# ---- Programação de pagamentos ------------------------------------------------------

@router.get("/programacoes", response_model=list[ProgramacaoOut])
def listar_programacoes(estado: str | None = None, de: date | None = None, ate: date | None = None,
                        titulo_id: int | None = None, ctx: Contexto = Depends(perm(PROG)),
                        db: Session = Depends(get_db)):
    st = select(ProgramacaoPagamento).where(ProgramacaoPagamento.filial_id.in_(ctx.filiais_ids))
    if estado:
        st = st.where(ProgramacaoPagamento.estado == estado)
    if de:
        st = st.where(ProgramacaoPagamento.data_programada >= de)
    if ate:
        st = st.where(ProgramacaoPagamento.data_programada <= ate)
    if titulo_id:
        st = st.where(ProgramacaoPagamento.titulo_id == titulo_id)
    progs = db.scalars(st.order_by(ProgramacaoPagamento.data_programada, ProgramacaoPagamento.id)).all()
    return [_prog_out(db, p) for p in progs]


@router.get("/programacoes/agenda")
def agenda_programacoes(de: date | None = None, ate: date | None = None, ctx: Contexto = Depends(perm(PROG)),
                        db: Session = Depends(get_db)):
    de = de or date.today()
    return service.agenda(db, ctx.filiais_ids, de, ate or de + timedelta(days=30))


@router.post("/programacoes", response_model=ProgramacaoOut, status_code=201)
def programar(dados: ProgramacaoIn, ctx: Contexto = Depends(perm(PROG, "incluir")), db: Session = Depends(get_db)):
    titulo = _titulo(db, dados.titulo_id, ctx, PAGAR)
    p = service.programar(db, titulo=titulo, conta_bancaria_id=dados.conta_bancaria_id,
                          data_programada=dados.data_programada, valor=dados.valor,
                          forma_pagamento=dados.forma_pagamento, prioridade=dados.prioridade,
                          usuario_id=ctx.usuario.id)
    db.commit()
    return _prog_out(db, p)


@router.post("/programacoes/{id}/reprogramar", response_model=ProgramacaoOut)
def reprogramar(id: int, dados: ReprogramacaoIn, ctx: Contexto = Depends(perm(PROG, "incluir")),
                db: Session = Depends(get_db)):
    p = _da_filial(db.get(ProgramacaoPagamento, id), ctx, "Programação")
    nova = service.reprogramar(db, p, data_programada=dados.data_programada,
                               conta_bancaria_id=dados.conta_bancaria_id, valor=dados.valor, motivo=dados.motivo,
                               usuario_id=ctx.usuario.id)
    db.commit()
    return _prog_out(db, nova)


@router.post("/programacoes/{id}/cancelar", response_model=ProgramacaoOut)
def cancelar_programacao(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(PROG, "cancelar")),
                         db: Session = Depends(get_db)):
    p = service.cancelar_programacao(_da_filial(db.get(ProgramacaoPagamento, id), ctx, "Programação"),
                                     dados.motivo)
    db.commit()
    return _prog_out(db, p)


@router.post("/programacoes/{id}/executar", response_model=ProgramacaoOut)
def executar_programacao(id: int, dados: ExecucaoIn, ctx: Contexto = Depends(perm(PROG, "executar")),
                         db: Session = Depends(get_db)):
    p = _da_filial(db.get(ProgramacaoPagamento, id), ctx, "Programação")
    ctx.exigir(TIT, "baixar")
    service.executar_programacao(db, p, dados.data, ctx.usuario.id)
    db.commit()
    return _prog_out(db, p)


@router.post("/programacoes/executar-do-dia")
def executar_do_dia(dados: ExecucaoIn, ctx: Contexto = Depends(perm(PROG, "executar")),
                    db: Session = Depends(get_db)):
    """Executa tudo o que está programado até a data. Cada programação é independente: uma falha não trava as
    outras e volta na lista de rejeitadas com o motivo."""
    ctx.exigir(TIT, "baixar")
    progs = db.scalars(select(ProgramacaoPagamento).where(
        ProgramacaoPagamento.filial_id.in_(ctx.filiais_ids), ProgramacaoPagamento.estado == "PROGRAMADA",
        ProgramacaoPagamento.data_programada <= dados.data).order_by(ProgramacaoPagamento.id)).all()
    pagas, rejeitadas = [], []
    for p in progs:
        try:
            with db.begin_nested():
                service.executar_programacao(db, p, dados.data, ctx.usuario.id)
            pagas.append(p.id)
        except RegraNegocio as e:
            rejeitadas.append({"programacao_id": p.id, "motivo": str(e)})
    db.commit()
    return {"pagas": pagas, "rejeitadas": rejeitadas}


# ---- Cobrança, inadimplência e aging ------------------------------------------------

@router.get("/cobranca/carteira")
def carteira_cobranca(data_base: date | None = None, minimo_dias: int = Query(1, ge=0),
                      ctx: Contexto = Depends(perm(COB)), db: Session = Depends(get_db)):
    return service.carteira_cobranca(db, ctx.filiais_ids, data_base or date.today(), minimo_dias)


@router.get("/cobranca/ocorrencias", response_model=list[OcorrenciaOut])
def listar_ocorrencias(titulo_id: int | None = None, pendentes_ate: date | None = None,
                       ctx: Contexto = Depends(perm(COB)), db: Session = Depends(get_db)):
    """Por título (histórico de cobrança) ou a agenda: ocorrências com próxima ação até a data."""
    st = (select(OcorrenciaCobranca).join(Titulo, Titulo.id == OcorrenciaCobranca.titulo_id)
          .where(Titulo.filial_id.in_(ctx.filiais_ids)))
    if titulo_id:
        st = st.where(OcorrenciaCobranca.titulo_id == titulo_id)
    if pendentes_ate:
        st = st.where(OcorrenciaCobranca.proxima_acao <= pendentes_ate, Titulo.status.in_(("ABERTO", "PARCIAL")))
    return db.scalars(st.order_by(OcorrenciaCobranca.data.desc(), OcorrenciaCobranca.id.desc())).all()


@router.post("/cobranca/ocorrencias", response_model=OcorrenciaOut, status_code=201)
def registrar_ocorrencia(dados: OcorrenciaIn, ctx: Contexto = Depends(perm(COB, "incluir")),
                         db: Session = Depends(get_db)):
    titulo = _titulo(db, dados.titulo_id, ctx, RECEBER)
    oc = service.registrar_ocorrencia(db, titulo=titulo, usuario_id=ctx.usuario.id,
                                      **dados.model_dump(exclude={"titulo_id"}))
    db.commit()
    return oc


@router.get("/aging")
def aging(tipo: Literal["RECEBER", "PAGAR"] = "RECEBER", data_base: date | None = None,
          pdd: str | None = Query(None, description="% de provisão por faixa, separados por ponto e vírgula"),
          ctx: Contexto = Depends(perm(TIT)), db: Session = Depends(get_db)):
    try:
        percentuais = [Decimal(p.strip().replace(",", ".")) for p in pdd.split(";")] if pdd else None
    except ArithmeticError:
        raise RegraNegocio("Percentuais de provisão inválidos") from None
    return service.aging(db, ctx.filiais_ids, tipo, data_base or date.today(), percentuais)


# ---- Pagamentos recorrentes ---------------------------------------------------------

@router.get("/recorrentes", response_model=list[RecorrenteOut])
def listar_recorrentes(ctx: Contexto = Depends(perm(REC)), db: Session = Depends(get_db)):
    return db.scalars(select(PagamentoRecorrente).where(PagamentoRecorrente.filial_id.in_(ctx.filiais_ids))
                      .order_by(PagamentoRecorrente.descricao)).all()


def _validar_recorrente(dados: RecorrenteIn, ctx: Contexto) -> None:
    _filial_permitida(dados.filial_id, ctx)
    if dados.fim and dados.fim < dados.inicio:
        raise RegraNegocio("Fim da recorrência antes do início")


@router.post("/recorrentes", response_model=RecorrenteOut, status_code=201)
def criar_recorrente(dados: RecorrenteIn, ctx: Contexto = Depends(perm(REC, "incluir")),
                     db: Session = Depends(get_db)):
    _validar_recorrente(dados, ctx)
    r = PagamentoRecorrente(**dados.model_dump())
    db.add(r)
    db.commit()
    return r


@router.put("/recorrentes/{id}", response_model=RecorrenteOut)
def alterar_recorrente(id: int, dados: RecorrenteIn, ctx: Contexto = Depends(perm(REC, "alterar")),
                       db: Session = Depends(get_db)):
    r = _da_filial(db.get(PagamentoRecorrente, id), ctx, "Recorrência")
    _validar_recorrente(dados, ctx)
    if r.ultima_competencia and (dados.parceiro_id != r.parceiro_id or dados.tipo != r.tipo):
        raise RegraNegocio("Já há títulos gerados: crie outra recorrência para trocar parceiro ou tipo")
    for campo, valor in dados.model_dump().items():
        setattr(r, campo, valor)
    db.commit()
    return r


@router.post("/recorrentes/gerar")
def gerar_recorrentes(dados: GerarIn, ctx: Contexto = Depends(perm(REC, "gerar")), db: Session = Depends(get_db)):
    titulos = service.gerar_recorrentes(db, ctx.filiais_ids, dados.competencia)
    db.commit()
    return {"competencia": dados.competencia, "gerados": len(titulos),
            "titulos": [{"id": t.id, "documento": f"{t.prefixo}{t.numero}", "vencimento": t.vencimento,
                         "valor": float(t.valor)} for t in titulos]}


# ---- Empréstimos e financiamentos -------------------------------------------------

@router.post("/emprestimos/simular")
def simular_emprestimo(dados: SimulacaoIn, ctx: Contexto = Depends(perm(EMP))):
    linhas = service.tabela_amortizacao(dados.valor_principal, dados.taxa_mensal, dados.parcelas, dados.sistema,
                                        dados.primeiro_vencimento)
    return {"parcelas": linhas, "total_juros": sum(l["juros"] for l in linhas),
            "total_pago": sum(l["valor"] for l in linhas)}


@router.get("/emprestimos", response_model=list[EmprestimoOut])
def listar_emprestimos(ctx: Contexto = Depends(perm(EMP)), db: Session = Depends(get_db)):
    emps = db.scalars(select(Emprestimo).where(Emprestimo.filial_id.in_(ctx.filiais_ids))
                      .order_by(Emprestimo.data_contratacao.desc())).all()
    for e in emps:
        service.atualizar_estado_emprestimo(db, e)
    db.commit()
    return [_emp_out(db, e) for e in emps]


@router.get("/emprestimos/{id}")
def obter_emprestimo(id: int, ctx: Contexto = Depends(perm(EMP)), db: Session = Depends(get_db)):
    e = _da_filial(db.get(Emprestimo, id), ctx, "Empréstimo")
    return {"emprestimo": _emp_out(db, e),
            "parcelas": [{"titulo_id": t.id, "parcela": t.parcela, "vencimento": t.vencimento,
                          "valor": float(t.valor), "saldo": float(t.saldo), "status": t.status,
                          "historico": t.historico} for t in service.parcelas_emprestimo(db, e)]}


@router.post("/emprestimos", response_model=EmprestimoOut, status_code=201)
def contratar_emprestimo(dados: EmprestimoIn, ctx: Contexto = Depends(perm(EMP, "incluir")),
                         db: Session = Depends(get_db)):
    _filial_permitida(dados.filial_id, ctx)
    e = Emprestimo(**dados.model_dump(), usuario_id=ctx.usuario.id)
    db.add(e)
    db.flush()
    service.contratar_emprestimo(db, e, ctx.coligada.id, ctx.usuario.id)
    db.commit()
    return _emp_out(db, e)


@router.post("/emprestimos/{id}/cancelar", response_model=EmprestimoOut)
def cancelar_emprestimo(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(EMP, "cancelar")),
                        db: Session = Depends(get_db)):
    e = _da_filial(db.get(Emprestimo, id), ctx, "Empréstimo")
    service.cancelar_emprestimo(db, e, dados.motivo, date.today(), ctx.coligada.id, ctx.usuario.id)
    db.commit()
    return _emp_out(db, e)


# ---- Prestação de contas ------------------------------------------------------------

@router.get("/prestacoes", response_model=list[PrestacaoOut])
def listar_prestacoes(estado: str | None = None, minhas: bool = False, ctx: Contexto = Depends(perm(PC)),
                      db: Session = Depends(get_db)):
    st = select(PrestacaoContas).where(PrestacaoContas.filial_id.in_(ctx.filiais_ids))
    if estado:
        st = st.where(PrestacaoContas.estado == estado)
    if minhas:
        st = st.where(PrestacaoContas.responsavel_id == ctx.usuario.id)
    return db.scalars(st.order_by(PrestacaoContas.id.desc())).all()


@router.get("/prestacoes/{id}", response_model=PrestacaoOut)
def obter_prestacao(id: int, ctx: Contexto = Depends(perm(PC)), db: Session = Depends(get_db)):
    return _da_filial(db.get(PrestacaoContas, id), ctx, "Prestação de contas")


@router.post("/prestacoes", response_model=PrestacaoOut, status_code=201)
def abrir_prestacao(dados: PrestacaoIn, ctx: Contexto = Depends(perm(PC, "incluir")), db: Session = Depends(get_db)):
    adiantamento = _titulo(db, dados.adiantamento_id, ctx, PAGAR)
    p = service.abrir_prestacao(db, adiantamento, ctx.usuario.id, dados.observacao)
    db.commit()
    return p


def _minha(p: PrestacaoContas, ctx: Contexto) -> None:
    if p.responsavel_id != ctx.usuario.id and not ctx.usuario.admin:
        raise HTTPException(403, "Só o responsável altera a própria prestação de contas")


@router.post("/prestacoes/{id}/itens", response_model=PrestacaoOut)
def incluir_item(id: int, dados: ItemPrestacaoIn, ctx: Contexto = Depends(perm(PC, "incluir")),
                 db: Session = Depends(get_db)):
    p = _da_filial(db.get(PrestacaoContas, id), ctx, "Prestação de contas")
    _minha(p, ctx)
    service.incluir_item(db, p, **dados.model_dump())
    db.commit()
    return p


@router.delete("/prestacoes/{id}/itens/{item_id}", response_model=PrestacaoOut)
def remover_item(id: int, item_id: int, ctx: Contexto = Depends(perm(PC, "incluir")),
                 db: Session = Depends(get_db)):
    p = _da_filial(db.get(PrestacaoContas, id), ctx, "Prestação de contas")
    _minha(p, ctx)
    service.remover_item(db, p, item_id)
    db.commit()
    return p


@router.post("/prestacoes/{id}/enviar", response_model=PrestacaoOut)
def enviar_prestacao(id: int, ctx: Contexto = Depends(perm(PC, "incluir")), db: Session = Depends(get_db)):
    p = _da_filial(db.get(PrestacaoContas, id), ctx, "Prestação de contas")
    _minha(p, ctx)
    service.enviar_prestacao(p)
    db.commit()
    return p


@router.post("/prestacoes/{id}/aprovar", response_model=PrestacaoOut)
def aprovar_prestacao(id: int, dados: ExecucaoIn, ctx: Contexto = Depends(perm(PC, "aprovar")),
                      db: Session = Depends(get_db)):
    p = _da_filial(db.get(PrestacaoContas, id), ctx, "Prestação de contas")
    service.aprovar_prestacao(db, p, ctx.usuario.id, dados.data)
    db.commit()
    return p


@router.post("/prestacoes/{id}/reprovar", response_model=PrestacaoOut)
def reprovar_prestacao(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(PC, "aprovar")),
                       db: Session = Depends(get_db)):
    p = _da_filial(db.get(PrestacaoContas, id), ctx, "Prestação de contas")
    service.reprovar_prestacao(p, ctx.usuario.id, dados.motivo)
    db.commit()
    return p


@router.post("/prestacoes/{id}/devolucao", response_model=PrestacaoOut)
def registrar_devolucao(id: int, dados: DevolucaoIn, ctx: Contexto = Depends(perm(PC, "aprovar")),
                        db: Session = Depends(get_db)):
    p = _da_filial(db.get(PrestacaoContas, id), ctx, "Prestação de contas")
    service.registrar_devolucao(db, p, dados.conta_bancaria_id, dados.data, ctx.coligada.id, ctx.usuario.id)
    db.commit()
    return p


# ---- Encontro de contas -------------------------------------------------------------

class EncontroIn(BaseModel):
    receber_id: int
    pagar_id: int
    valor: Money | None = Field(default=None, gt=0, description="Vazio = o menor dos dois saldos")
    data: date = Field(default_factory=date.today)


class EstornoEncontroIn(BaseModel):
    data: date = Field(default_factory=date.today)
    motivo: str = Field(min_length=5, max_length=255)


class EncontroOut(OrmModel):
    id: int
    filial_id: int
    parceiro_id: int
    receber_id: int
    pagar_id: int
    data: date
    valor: Money
    estado: str
    motivo_estorno: str | None


@router.get("/encontros/sugeridos")
def encontros_sugeridos(ctx: Contexto = Depends(perm(TIT)), db: Session = Depends(get_db)):
    return service.encontros_sugeridos(db, ctx.filiais_ids)


@router.get("/encontros", response_model=list[EncontroOut])
def listar_encontros(parceiro_id: int | None = None, ctx: Contexto = Depends(perm(TIT)),
                     db: Session = Depends(get_db)):
    st = select(EncontroContas).where(EncontroContas.filial_id.in_(ctx.filiais_ids))
    if parceiro_id:
        st = st.where(EncontroContas.parceiro_id == parceiro_id)
    return db.scalars(st.order_by(EncontroContas.id.desc())).all()


@router.post("/encontros", response_model=EncontroOut, status_code=201)
def encontrar_contas(dados: EncontroIn, ctx: Contexto = Depends(perm(TIT, "baixar")), db: Session = Depends(get_db)):
    enc = service.encontrar_contas(db, _titulo(db, dados.receber_id, ctx, RECEBER),
                                   _titulo(db, dados.pagar_id, ctx, PAGAR), dados.valor, dados.data,
                                   ctx.usuario.id)
    db.commit()
    return enc


@router.post("/encontros/{id}/estornar", response_model=EncontroOut)
def estornar_encontro(id: int, dados: EstornoEncontroIn, ctx: Contexto = Depends(perm(TIT, "estornar")),
                      db: Session = Depends(get_db)):
    enc = _da_filial(db.get(EncontroContas, id), ctx, "Encontro de contas")
    service.estornar_encontro(db, enc, dados.data, dados.motivo)
    db.commit()
    return enc


# ---- Recebimento alocado em vários títulos -------------------------------------------

class AlocacaoIn(BaseModel):
    titulos: list[int] = Field(min_length=1, max_length=200)
    valor: Money = Field(gt=0, description="Valor efetivamente recebido ou pago")
    data: date = Field(default_factory=date.today)
    conta_bancaria_id: int | None = None
    forma_pagamento: Forma = "OUTROS"
    numero_documento: str | None = Field(default=None, max_length=30)


@router.post("/alocacoes/simular")
def simular_alocacao(dados: AlocacaoIn, ctx: Contexto = Depends(perm(TIT)), db: Session = Depends(get_db)):
    return service.sugerir_alocacao([_titulo(db, i, ctx) for i in dados.titulos], dados.valor, dados.data)


@router.post("/alocacoes")
def alocar(dados: AlocacaoIn, ctx: Contexto = Depends(perm(TIT, "baixar")), db: Session = Depends(get_db)):
    """Baixa os títulos pela alocação sugerida, com um único lançamento no extrato (o valor que entrou)."""
    from app.modules.financeiro import service as financeiro
    from app.modules.financeiro.schemas import BaixaLoteIn, ItemLoteIn
    if not dados.conta_bancaria_id:
        raise RegraNegocio("Informe a conta em que o valor entrou ou saiu")
    sugestao = service.sugerir_alocacao([_titulo(db, i, ctx) for i in dados.titulos], dados.valor, dados.data)
    if sugestao["sobra"] > 0:
        raise RegraNegocio(f"Sobram {sugestao['sobra']} sem título: registre a sobra como adiantamento antes")
    lote = financeiro.baixar_lote(db, ctx.coligada.id, ctx.filiais_ids, BaixaLoteIn(
        conta_bancaria_id=dados.conta_bancaria_id, data=dados.data, forma_pagamento=dados.forma_pagamento,
        numero_documento=dados.numero_documento, agrupar_extrato=True,
        itens=[ItemLoteIn(titulo_id=i["titulo_id"], valor=i["valor"], juros=i["juros"], multa=i["multa"],
                          desconto=i["desconto"]) for i in sugestao["itens"]]), ctx.usuario.id)
    db.commit()
    return {"lote_id": lote.id, "valor_total": float(lote.valor_total), "itens": sugestao["itens"]}


# ---- Adiantamentos -------------------------------------------------------------------

class DevolucaoAdiantamentoIn(BaseModel):
    valor: Money = Field(gt=0)
    conta_bancaria_id: int
    data: date = Field(default_factory=date.today)


@router.get("/adiantamentos")
def adiantamentos_em_aberto(tipo: Literal["RECEBER", "PAGAR"] | None = None, ctx: Contexto = Depends(perm(TIT)),
                            db: Session = Depends(get_db)):
    """Adiantamentos pagos/recebidos com saldo ainda não alocado a títulos."""
    return service.adiantamentos_em_aberto(db, ctx.filiais_ids, tipo)


@router.post("/adiantamentos/{id}/devolucao")
def devolver_adiantamento(id: int, dados: DevolucaoAdiantamentoIn, ctx: Contexto = Depends(perm(TIT, "baixar")),
                          db: Session = Depends(get_db)):
    espelho = service.devolver_adiantamento(db, _titulo(db, id, ctx), dados.valor, dados.conta_bancaria_id,
                                            dados.data, ctx.coligada.id, ctx.usuario.id)
    db.commit()
    return {"titulo_devolucao_id": espelho.id, "valor": float(espelho.valor)}


# ---- Renegociação --------------------------------------------------------------------

class SimulacaoRenegociacaoIn(BaseModel):
    titulos: list[int] = Field(min_length=1)
    data: date = Field(default_factory=date.today)
    juros_mes: Decimal = Field(default=Decimal(0), ge=0, le=20, description="% a.m. do parcelamento")
    desconto: Money = Field(default=Decimal(0), ge=0)
    parcelas: int = Field(default=1, ge=1, le=120)
    primeiro_vencimento: date
    cobrar_encargos: bool = Field(default=True, description="Inclui juros e multa do atraso na base")


@router.post("/renegociacoes/simular")
def simular_renegociacao(dados: SimulacaoRenegociacaoIn, ctx: Contexto = Depends(perm(TIT, "acordo")),
                         db: Session = Depends(get_db)):
    return service.simular_renegociacao([_titulo(db, i, ctx) for i in dados.titulos], dados.data,
                                        dados.juros_mes, dados.desconto, dados.parcelas, dados.primeiro_vencimento,
                                        dados.cobrar_encargos)


# ---- Caixa ---------------------------------------------------------------------------

class OperacaoCaixaIn(BaseModel):
    operacao: Literal["SUPRIMENTO", "SANGRIA"]
    caixa_id: int
    conta_id: int = Field(description="Conta de onde vem o suprimento ou para onde vai a sangria")
    valor: Money = Field(gt=0)
    data: date = Field(default_factory=date.today)
    historico: str | None = Field(default=None, max_length=200)


def _conta_ctx(db: Session, id: int, ctx: Contexto) -> ContaBancaria:
    c = db.get(ContaBancaria, id)
    if c is None or c.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Conta/caixa não encontrada")
    return c


@router.post("/caixa/operacoes", status_code=201)
def operar_caixa(dados: OperacaoCaixaIn, ctx: Contexto = Depends(perm("FIN_EXTRATO", "transferir")),
                 db: Session = Depends(get_db)):
    movs = service.suprimento_ou_sangria(db, dados.operacao, _conta_ctx(db, dados.caixa_id, ctx), dados.conta_id,
                                         dados.valor, dados.data, dados.historico, ctx.coligada.id,
                                         ctx.filial.id if ctx.filial else None, ctx.usuario.id)
    db.commit()
    return {"movimentos": [m.id for m in movs]}


@router.get("/caixa/{id}/fechamento")
def fechamento_caixa(id: int, data: date | None = None, ctx: Contexto = Depends(perm("FIN_EXTRATO")),
                     db: Session = Depends(get_db)):
    return service.fechamento_operadores(db, _conta_ctx(db, id, ctx), data or date.today())


# ---- Painel --------------------------------------------------------------------------

@router.get("/painel")
def painel_financeiro(ctx: Contexto = Depends(perm(TIT)), db: Session = Depends(get_db)):
    return service.painel(db, ctx.coligada.id, ctx.filiais_ids, date.today())


# ---- Solicitações de aprovação financeira -------------------------------------------

class SolicitacaoIn(BaseModel):
    tipo: Literal["ESTORNO", "ACORDO", "BAIXA_LOTE"]
    dados: dict = Field(description="ESTORNO: {baixa_id, data, motivo}; ACORDO: corpo do acordo; "
                                    "BAIXA_LOTE: corpo da baixa em lote")
    justificativa: str = Field(min_length=5, max_length=255)


class SolicitacaoOut(OrmModel):
    id: int
    filial_id: int
    tipo: str
    descricao: str
    valor: Money
    dados: str
    justificativa: str
    estado: str
    solicitante_id: int
    decisor_id: int | None
    motivo_decisao: str | None
    resultado: str | None


ACAO_TIPO = {"ESTORNO": "estornar", "ACORDO": "acordo", "BAIXA_LOTE": "baixar"}


@router.get("/aprovacoes", response_model=list[SolicitacaoOut])
def listar_solicitacoes(estado: str | None = None, ctx: Contexto = Depends(perm(TIT)), db: Session = Depends(get_db)):
    st = select(SolicitacaoAprovacao).where(SolicitacaoAprovacao.coligada_id == ctx.coligada.id,
                                            SolicitacaoAprovacao.filial_id.in_(ctx.filiais_ids))
    if estado:
        st = st.where(SolicitacaoAprovacao.estado == estado)
    return db.scalars(st.order_by(SolicitacaoAprovacao.id.desc())).all()


@router.post("/aprovacoes", response_model=SolicitacaoOut, status_code=201)
def solicitar_aprovacao(dados: SolicitacaoIn, ctx: Contexto = Depends(perm(TIT)), db: Session = Depends(get_db)):
    ctx.exigir(TIT, ACAO_TIPO[dados.tipo])
    if dados.tipo == "ESTORNO":
        faltando = {"baixa_id", "data", "motivo"} - set(dados.dados)
        if faltando:
            raise RegraNegocio(f"Estorno exige {', '.join(sorted(faltando))}")
        if len(str(dados.dados["motivo"]).strip()) < 5:
            raise RegraNegocio("Motivo do estorno com ao menos 5 caracteres")
    sol = service.solicitar_aprovacao(db, tipo=dados.tipo, dados=dados.dados, justificativa=dados.justificativa,
                                      coligada_id=ctx.coligada.id, filiais=ctx.filiais_ids, usuario_id=ctx.usuario.id)
    db.commit()
    return sol


def _solicitacao(db: Session, id: int, ctx: Contexto) -> SolicitacaoAprovacao:
    sol = db.get(SolicitacaoAprovacao, id)
    if sol is None or sol.coligada_id != ctx.coligada.id or sol.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Solicitação não encontrada")
    return sol


@router.post("/aprovacoes/{id}/executar", response_model=SolicitacaoOut)
def executar_solicitacao(id: int, ctx: Contexto = Depends(perm("FIN_APROVACOES", "aprovar")),
                         db: Session = Depends(get_db)):
    sol = service.executar_solicitacao(db, _solicitacao(db, id, ctx), ctx.usuario.id, ctx.coligada.id,
                                       ctx.filiais_ids)
    db.commit()
    return sol


@router.post("/aprovacoes/{id}/reprovar", response_model=SolicitacaoOut)
def reprovar_solicitacao(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm("FIN_APROVACOES", "aprovar")),
                         db: Session = Depends(get_db)):
    sol = service.reprovar_solicitacao(db, _solicitacao(db, id, ctx), ctx.usuario.id, dados.motivo)
    db.commit()
    return sol


@router.post("/aprovacoes/{id}/cancelar", response_model=SolicitacaoOut)
def cancelar_solicitacao(id: int, ctx: Contexto = Depends(perm(TIT)), db: Session = Depends(get_db)):
    sol = service.cancelar_solicitacao(db, _solicitacao(db, id, ctx), ctx.usuario.id)
    db.commit()
    return sol


# claude-2 — V10 AUT-047: comprovante enviado pelo celular com sugestão de vínculo (sem OCR; humano decide)
from fastapi import File, Form, UploadFile  # noqa: E402
from app.modules.financeiro_gestao import comprovantes as _comprovantes  # noqa: E402


class VinculoComprovanteIn(BaseModel):
    prestacao_id: int
    categoria: Literal["TRANSPORTE", "HOSPEDAGEM", "ALIMENTACAO", "COMBUSTIVEL", "MATERIAL", "OUTROS"] = "OUTROS"
    descricao: str | None = Field(default=None, max_length=200)


def _comprovante_meu(db: Session, id: int, ctx: Contexto):
    c = db.get(_comprovantes.ComprovanteRecebido, id)
    if c is None or (c.usuario_id != ctx.usuario.id and not ctx.usuario.admin):
        raise HTTPException(404, "Comprovante não encontrado")
    return c


@router.post("/comprovantes", status_code=201)
async def enviar_comprovante(arquivo: UploadFile = File(...), valor: Decimal = Form(...), data: date = Form(...),
                             cnpj: str | None = Form(None), descricao: str | None = Form(None),
                             ctx: Contexto = Depends(perm(PC, "incluir")), db: Session = Depends(get_db)):
    conteudo = await arquivo.read()
    c = _comprovantes.receber(db, ctx.exigir_filial().id, ctx.usuario.id, arquivo.filename or "comprovante",
                              arquivo.content_type or "", conteudo, cnpj, valor, data, descricao)
    db.commit()
    return {**_comprovantes.saida(c), "sugestoes": _comprovantes.sugestoes(db, c, ctx.filiais_ids)}


@router.get("/comprovantes")
def listar_comprovantes(estado: str | None = None, ctx: Contexto = Depends(perm(PC)), db: Session = Depends(get_db)):
    st = select(_comprovantes.ComprovanteRecebido).where(_comprovantes.ComprovanteRecebido.filial_id.in_(ctx.filiais_ids))
    if not ctx.usuario.admin:
        st = st.where(_comprovantes.ComprovanteRecebido.usuario_id == ctx.usuario.id)
    if estado:
        st = st.where(_comprovantes.ComprovanteRecebido.estado == estado.upper())
    return [_comprovantes.saida(c) for c in db.scalars(st.order_by(_comprovantes.ComprovanteRecebido.id.desc()).limit(200))]


@router.get("/comprovantes/{id}/sugestoes")
def sugestoes_comprovante(id: int, ctx: Contexto = Depends(perm(PC)), db: Session = Depends(get_db)):
    return _comprovantes.sugestoes(db, _comprovante_meu(db, id, ctx), ctx.filiais_ids)


@router.post("/comprovantes/{id}/vincular")
def vincular_comprovante(id: int, dados: VinculoComprovanteIn, ctx: Contexto = Depends(perm(PC, "incluir")),
                         db: Session = Depends(get_db)):
    c = _comprovante_meu(db, id, ctx)
    p = _da_filial(db.get(PrestacaoContas, dados.prestacao_id), ctx, "Prestação de contas")
    _minha(p, ctx)
    _comprovantes.vincular_prestacao(db, c, p, dados.categoria, dados.descricao)
    db.commit()
    return _comprovantes.saida(c)


@router.post("/comprovantes/{id}/descartar")
def descartar_comprovante(id: int, ctx: Contexto = Depends(perm(PC, "incluir")), db: Session = Depends(get_db)):
    c = _comprovante_meu(db, id, ctx)
    if c.estado != "RECEBIDO":
        raise RegraNegocio(f"Comprovante {c.estado.lower()}")
    c.estado = "DESCARTADO"
    db.commit()
    return _comprovantes.saida(c)
