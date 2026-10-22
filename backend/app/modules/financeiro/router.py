from datetime import date, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.common import RegraNegocio
from app.crud import crud_router
from app.database import get_db
from app.modules.financeiro import consultas, service
from app.modules.financeiro.models import (
    Acordo, Baixa, ContaBancaria, MovimentoBancario, TipoDocumento, Titulo,
)
from app.modules.financeiro.schemas import (
    AcordoIn, BaixaIn, BaixaLoteIn, BaixaOut, CancelamentoIn, CompensacaoIn, ContaBancariaIn, ContaBancariaOut,
    EstornoIn, FechamentoContaIn, FluxoCaixa, MovimentoIn, MovimentoOut, ParametroFinanceiroIn, TipoDocumentoIn,
    TipoDocumentoOut, TituloDetalhe, TituloIn, TituloOut, TransferenciaIn,
)
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/financeiro", tags=["Financeiro"])
TIT, CONTAS, EXT, FLUXO, PARAM = "FIN_TITULOS", "FIN_CONTAS", "FIN_EXTRATO", "FIN_FLUXO", "FIN_PARAMETROS"

router.include_router(crud_router(model=TipoDocumento, schema_in=TipoDocumentoIn, schema_out=TipoDocumentoOut,
                                  prefix="/tipos-documento", tag="Financeiro", recurso=PARAM,
                                  busca=("codigo", "descricao"), filtros_bool=("ativo",)))


def _titulo(db: Session, id: int, ctx: Contexto) -> Titulo:
    t = db.get(Titulo, id)
    if t is None or t.filial_id not in [f.id for f in ctx.filiais_permitidas]:
        raise HTTPException(404, "Título não encontrado nas filiais permitidas")
    return t


def exigir_sem_aprovacao(db: Session, ctx: Contexto, chave: str, operacao: str) -> None:
    """Com o parâmetro ligado, a operação só sai por solicitação aprovada (Financeiro → Aprovações)."""
    if getattr(service.parametros(db, ctx.coligada.id), chave):
        raise RegraNegocio(f"{operacao} exige aprovação nesta coligada: use a solicitação de aprovação financeira")


def _conta_ctx(db: Session, id: int, ctx: Contexto) -> ContaBancaria:
    c = db.get(ContaBancaria, id)
    if c is None or c.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Conta/caixa não encontrada")
    return c


# ---- Parâmetros ---------------------------------------------------------------

@router.get("/parametros", response_model=ParametroFinanceiroIn)
def obter_parametros(ctx: Contexto = Depends(perm(PARAM)), db: Session = Depends(get_db)):
    p = service.parametros(db, ctx.coligada.id)
    db.commit()
    return ParametroFinanceiroIn.model_validate(p, from_attributes=True)


@router.put("/parametros", response_model=ParametroFinanceiroIn)
def salvar_parametros(dados: ParametroFinanceiroIn, ctx: Contexto = Depends(perm(PARAM)),
                      db: Session = Depends(get_db)):
    p = service.parametros(db, ctx.coligada.id)
    for campo, valor in dados.model_dump().items():
        setattr(p, campo, valor)
    db.commit()
    return dados


# ---- Contas/caixas --------------------------------------------------------------

def _conta_out(conta: ContaBancaria, saldos: dict) -> ContaBancariaOut:
    out = ContaBancariaOut.model_validate(conta)
    s = saldos.get(conta.id, {"saldo": conta.saldo_inicial, "nao_compensado": Decimal(0)})
    out.saldo, out.saldo_nao_compensado = s["saldo"], s["nao_compensado"]
    return out


def _validar_conta(db: Session, ctx: Contexto, dados: ContaBancariaIn) -> None:
    if dados.filial_id and dados.filial_id not in [f.id for f in ctx.filiais_permitidas]:
        raise RegraNegocio("Filial inválida")
    if dados.conta_contabil_id:
        from app.modules.contabil.service import conta_da_coligada
        conta_da_coligada(db, dados.conta_contabil_id, ctx.coligada.id, "conta/caixa")


@router.get("/contas", response_model=list[ContaBancariaOut])
def listar_contas(ctx: Contexto = Depends(perm(CONTAS)), db: Session = Depends(get_db)):
    saldos = service.saldos_contas(db)
    stmt = select(ContaBancaria).where(ContaBancaria.coligada_id == ctx.coligada.id,
                                       ContaBancaria.filial_id.is_(None) | ContaBancaria.filial_id.in_(ctx.filiais_ids))
    return [_conta_out(c, saldos) for c in db.scalars(stmt.order_by(ContaBancaria.descricao))]


@router.post("/contas", response_model=ContaBancariaOut, status_code=201)
def criar_conta(dados: ContaBancariaIn, ctx: Contexto = Depends(perm(CONTAS)), db: Session = Depends(get_db)):
    _validar_conta(db, ctx, dados)
    conta = ContaBancaria(coligada_id=ctx.coligada.id, **dados.model_dump())
    db.add(conta)
    db.commit()
    return _conta_out(conta, service.saldos_contas(db))


@router.put("/contas/{id}", response_model=ContaBancariaOut)
def atualizar_conta(id: int, dados: ContaBancariaIn, ctx: Contexto = Depends(perm(CONTAS)),
                    db: Session = Depends(get_db)):
    conta = _conta_ctx(db, id, ctx)
    _validar_conta(db, ctx, dados)
    tem_mov = db.scalar(select(MovimentoBancario.id).where(MovimentoBancario.conta_bancaria_id == id).limit(1))
    if tem_mov and dados.saldo_inicial != conta.saldo_inicial:
        raise RegraNegocio("Conta com movimentação: o saldo inicial não pode ser alterado")
    for campo, valor in dados.model_dump().items():
        setattr(conta, campo, valor)
    db.commit()
    return _conta_out(conta, service.saldos_contas(db))


@router.put("/contas/{id}/fechamento", response_model=ContaBancariaOut)
def fechar_conta(id: int, dados: FechamentoContaIn, ctx: Contexto = Depends(perm(CONTAS, "fechar")),
                 db: Session = Depends(get_db)):
    """Trava de caixa: impede lançamentos, baixas e estornos até a data informada."""
    conta = _conta_ctx(db, id, ctx)
    if dados.data_fechamento and dados.data_fechamento > date.today():
        raise RegraNegocio("Não é possível fechar o caixa em data futura")
    conta.data_fechamento = dados.data_fechamento
    db.commit()
    return _conta_out(conta, service.saldos_contas(db))


@router.delete("/contas/{id}", status_code=204)
def excluir_conta(id: int, ctx: Contexto = Depends(perm(CONTAS)), db: Session = Depends(get_db)):
    db.delete(_conta_ctx(db, id, ctx))
    db.commit()


# ---- Títulos ----------------------------------------------------------------------

def _filtros(tipo=None, status=None, parceiro_id=None, natureza_id=None, tipo_documento_id=None,
             centro_custo_id=None, emissao_de=None, emissao_ate=None, vencimento_de=None, vencimento_ate=None,
             previsao_de=None, previsao_ate=None, baixa_de=None, baixa_ate=None, valor_min=None, valor_max=None,
             vencidos=False, adiantamento=None, q=None):
    return {k: v for k, v in locals().items()}


@router.get("/titulos", response_model=list[TituloOut])
def listar_titulos(
    tipo: str | None = Query(None, pattern="^(RECEBER|PAGAR)$"),
    status: str | None = Query(None, description="Vírgulas: ABERTO,PARCIAL,BAIXADO,CANCELADO,ACORDO ou PENDENTE"),
    parceiro_id: int | None = None, natureza_id: int | None = None, tipo_documento_id: int | None = None,
    centro_custo_id: int | None = None, emissao_de: date | None = None, emissao_ate: date | None = None,
    vencimento_de: date | None = None, vencimento_ate: date | None = None, previsao_de: date | None = None,
    previsao_ate: date | None = None, baixa_de: date | None = None, baixa_ate: date | None = None,
    valor_min: Decimal | None = None, valor_max: Decimal | None = None, vencidos: bool = False,
    adiantamento: bool | None = None, q: str | None = None, limit: int = Query(2000, le=20000),
    ctx: Contexto = Depends(perm(TIT)), db: Session = Depends(get_db),
):
    f = _filtros(tipo, status, parceiro_id, natureza_id, tipo_documento_id, centro_custo_id, emissao_de, emissao_ate,
                 vencimento_de, vencimento_ate, previsao_de, previsao_ate, baixa_de, baixa_ate, valor_min, valor_max,
                 vencidos, adiantamento, q)
    stmt = consultas.filtrar_titulos(db, ctx.filiais_ids, f)
    return db.scalars(stmt.order_by(Titulo.vencimento, Titulo.id).limit(limit)).unique().all()


@router.get("/titulos/resumo")
def resumo_titulos(agrupar: str = "status", tipo: str | None = None, status: str | None = None,
                   vencimento_de: date | None = None, vencimento_ate: date | None = None,
                   baixa_de: date | None = None, baixa_ate: date | None = None, emissao_de: date | None = None,
                   emissao_ate: date | None = None, ctx: Contexto = Depends(perm(TIT)),
                   db: Session = Depends(get_db)):
    f = _filtros(tipo=tipo, status=status, vencimento_de=vencimento_de, vencimento_ate=vencimento_ate,
                 baixa_de=baixa_de, baixa_ate=baixa_ate, emissao_de=emissao_de, emissao_ate=emissao_ate)
    return consultas.resumo(db, ctx.filiais_ids, f, agrupar)


@router.post("/titulos/importar")
async def importar_titulos(arquivo: UploadFile = File(...), gravar: bool = Form(False),
                           ctx: Contexto = Depends(perm(TIT, "importar")), db: Session = Depends(get_db)):
    conteudo = await arquivo.read()
    if len(conteudo) > 10 * 1024 * 1024:
        raise HTTPException(413, "Arquivo maior que 10 MB")
    resultado = consultas.importar(db, ctx.exigir_filial().id, arquivo.filename or "", conteudo, gravar)
    if gravar and not resultado["erros"]:
        db.commit()
    else:
        db.rollback()
    return resultado


@router.post("/titulos", response_model=TituloOut, status_code=201)
def criar_titulo(dados: TituloIn, ctx: Contexto = Depends(perm(TIT)), db: Session = Depends(get_db)):
    titulo = service.criar_titulo(db, ctx.exigir_filial().id, dados)
    db.commit()
    return titulo


@router.get("/titulos/{id}", response_model=TituloDetalhe)
def obter_titulo(id: int, ctx: Contexto = Depends(perm(TIT)), db: Session = Depends(get_db)):
    _titulo(db, id, ctx)
    return db.scalar(select(Titulo).options(selectinload(Titulo.baixas)).where(Titulo.id == id))


@router.put("/titulos/{id}", response_model=TituloOut)
def atualizar_titulo(id: int, dados: TituloIn, ctx: Contexto = Depends(perm(TIT)), db: Session = Depends(get_db)):
    titulo = service.atualizar_titulo(db, _titulo(db, id, ctx), dados)
    db.commit()
    return titulo


@router.patch("/titulos/{id}/datas", response_model=TituloOut)
def alterar_datas(id: int, vencimento: date | None = None, previsao_baixa: date | None = None,
                  ctx: Contexto = Depends(perm(TIT, "alterar")), db: Session = Depends(get_db)):
    titulo = service.alterar_datas(db, _titulo(db, id, ctx), vencimento, previsao_baixa)
    db.commit()
    return titulo


@router.post("/titulos/{id}/cancelar", response_model=TituloOut)
def cancelar_titulo(id: int, dados: CancelamentoIn, ctx: Contexto = Depends(perm(TIT)),
                    db: Session = Depends(get_db)):
    titulo = service.cancelar_titulo(db, _titulo(db, id, ctx), dados.motivo, dados.data)
    db.commit()
    return titulo


@router.get("/titulos/{id}/simular-baixa")
def simular_baixa(id: int, data: date | None = None, valor: Decimal | None = None,
                  ctx: Contexto = Depends(perm(TIT)), db: Session = Depends(get_db)):
    titulo = _titulo(db, id, ctx)
    return service.encargos(titulo, data or date.today(), valor)


@router.post("/titulos/{id}/baixas", response_model=BaixaOut, status_code=201)
def baixar_titulo(id: int, dados: BaixaIn, ctx: Contexto = Depends(perm(TIT)), db: Session = Depends(get_db)):
    baixa = service.baixar(db, _titulo(db, id, ctx), dados, ctx.usuario.id)
    db.commit()
    return baixa


@router.post("/baixas-lote")
def baixar_lote(dados: BaixaLoteIn, ctx: Contexto = Depends(perm(TIT)), db: Session = Depends(get_db)):
    exigir_sem_aprovacao(db, ctx, "aprova_baixa_lote", "Baixa em lote")
    lote = service.baixar_lote(db, ctx.coligada.id, ctx.filiais_ids, dados, ctx.usuario.id)
    db.commit()
    return {"lote_id": lote.id, "quantidade": lote.quantidade, "valor_total": float(lote.valor_total)}


@router.post("/baixas/{id}/estornar", response_model=BaixaOut)
def estornar_baixa(id: int, dados: EstornoIn, ctx: Contexto = Depends(perm(TIT)), db: Session = Depends(get_db)):
    baixa = db.get(Baixa, id)
    if baixa is None:
        raise HTTPException(404, "Baixa não encontrada")
    _titulo(db, baixa.titulo_id, ctx)
    exigir_sem_aprovacao(db, ctx, "aprova_estorno", "Estorno de baixa")
    if baixa.tipo == "ADIANTAMENTO":
        service.estornar_compensacao_adiantamento(db, baixa, dados.data)
    else:
        service.estornar_baixa(db, baixa, dados.data, dados.motivo)
    db.commit()
    return baixa


@router.get("/titulos/{id}/adiantamentos")
def adiantamentos_disponiveis(id: int, ctx: Contexto = Depends(perm(TIT)), db: Session = Depends(get_db)):
    t = _titulo(db, id, ctx)
    candidatos = db.scalars(select(Titulo).where(Titulo.parceiro_id == t.parceiro_id, Titulo.tipo == t.tipo,
                                                 Titulo.adiantamento, Titulo.filial_id.in_(ctx.filiais_ids)))
    return [{"id": a.id, "numero": f"{a.prefixo}{a.numero}/{a.parcela}", "disponivel": float(d)}
            for a in candidatos if (d := service.adiantamento_disponivel(db, a)) > 0]


@router.post("/titulos/{id}/compensar-adiantamento", response_model=BaixaOut, status_code=201)
def compensar_adiantamento(id: int, adiantamento_id: int, valor: Decimal, data: date | None = None,
                           ctx: Contexto = Depends(perm(TIT, "baixar")), db: Session = Depends(get_db)):
    b = service.compensar_adiantamento(db, _titulo(db, id, ctx), _titulo(db, adiantamento_id, ctx), valor,
                                       data or date.today())
    db.commit()
    return b


# ---- Acordos ------------------------------------------------------------------------

@router.get("/acordos")
def listar_acordos(ctx: Contexto = Depends(perm(TIT)), db: Session = Depends(get_db)):
    return [{"id": a.id, "data": a.data, "tipo": a.tipo, "parceiro_id": a.parceiro_id, "status": a.status,
             "valor_original": float(a.valor_original), "juros": float(a.juros), "desconto": float(a.desconto),
             "valor_total": float(a.valor_total)}
            for a in db.scalars(select(Acordo).where(Acordo.filial_id.in_(ctx.filiais_ids)).order_by(Acordo.id.desc()))]


@router.post("/acordos", status_code=201)
def criar_acordo(dados: AcordoIn, ctx: Contexto = Depends(perm(TIT)), db: Session = Depends(get_db)):
    exigir_sem_aprovacao(db, ctx, "aprova_acordo", "Renegociação (acordo)")
    acordo = service.criar_acordo(db, ctx.exigir_filial().id, dados)
    db.commit()
    return {"id": acordo.id, "valor_total": float(acordo.valor_total)}


@router.post("/acordos/{id}/cancelar")
def cancelar_acordo(id: int, data: date | None = None, ctx: Contexto = Depends(perm(TIT, "acordo")),
                    db: Session = Depends(get_db)):
    acordo = db.get(Acordo, id)
    if acordo is None or acordo.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Acordo não encontrado")
    service.cancelar_acordo(db, acordo, data or date.today())
    db.commit()
    return {"id": id, "status": acordo.status}


# ---- Extrato de caixa -------------------------------------------------------------------

@router.get("/extrato")
def extrato(conta_id: int, de: date, ate: date, somente: str | None = Query(None, pattern="^(COMPENSADOS|NAO_COMPENSADOS)$"),
            ctx: Contexto = Depends(perm(EXT)), db: Session = Depends(get_db)):
    if ate < de:
        raise RegraNegocio("Data final anterior à inicial")
    return service.extrato(db, _conta_ctx(db, conta_id, ctx), de, ate, somente)


@router.get("/movimentos", response_model=list[MovimentoOut])
def listar_movimentos(conta_id: int | None = None, de: date | None = None, ate: date | None = None,
                      limit: int = Query(2000, le=20000), ctx: Contexto = Depends(perm(EXT)),
                      db: Session = Depends(get_db)):
    contas = select(ContaBancaria.id).where(ContaBancaria.coligada_id == ctx.coligada.id)
    stmt = select(MovimentoBancario).where(MovimentoBancario.conta_bancaria_id.in_(contas))
    if conta_id:
        stmt = stmt.where(MovimentoBancario.conta_bancaria_id == conta_id)
    if de:
        stmt = stmt.where(MovimentoBancario.data >= de)
    if ate:
        stmt = stmt.where(MovimentoBancario.data <= ate)
    return db.scalars(stmt.order_by(MovimentoBancario.data, MovimentoBancario.id).limit(limit)).all()


def _mov(db: Session, id: int, ctx: Contexto) -> MovimentoBancario:
    m = db.get(MovimentoBancario, id)
    if m is None:
        raise HTTPException(404, "Lançamento não encontrado")
    _conta_ctx(db, m.conta_bancaria_id, ctx)
    return m


@router.post("/movimentos", response_model=MovimentoOut, status_code=201)
def lancar_movimento(dados: MovimentoIn, ctx: Contexto = Depends(perm(EXT)), db: Session = Depends(get_db)):
    mov = service.lancar_movimento(db, dados, ctx.coligada.id, ctx.filial.id if ctx.filial else None, ctx.usuario.id)
    db.commit()
    return mov


@router.post("/movimentos/{id}/estornar", response_model=MovimentoOut)
def estornar_movimento(id: int, dados: EstornoIn, ctx: Contexto = Depends(perm(EXT)), db: Session = Depends(get_db)):
    mov = service.estornar_movimento(db, _mov(db, id, ctx), dados.data, dados.motivo)
    db.commit()
    return mov


@router.post("/movimentos/{id}/compensar", response_model=MovimentoOut)
def compensar_movimento(id: int, dados: CompensacaoIn, ctx: Contexto = Depends(perm(EXT, "conciliar")),
                        db: Session = Depends(get_db)):
    mov = service.compensar_movimento(db, _mov(db, id, ctx), dados.compensado, dados.data_compensacao)
    db.commit()
    return mov


@router.post("/movimentos/{id}/conciliar", response_model=MovimentoOut)
def conciliar(id: int, conciliado: bool = True, ctx: Contexto = Depends(perm(EXT)), db: Session = Depends(get_db)):
    mov = _mov(db, id, ctx)
    if conciliado and not mov.compensado:
        raise RegraNegocio("Somente lançamentos compensados podem ser conciliados")
    mov.conciliado = conciliado
    db.commit()
    return mov


@router.post("/transferencias", response_model=list[MovimentoOut], status_code=201)
def transferir(dados: TransferenciaIn, ctx: Contexto = Depends(perm(EXT)), db: Session = Depends(get_db)):
    movs = service.transferir(db, dados, ctx.coligada.id, ctx.filial.id if ctx.filial else None, ctx.usuario.id)
    db.commit()
    return movs


@router.get("/fluxo-caixa", response_model=FluxoCaixa)
def fluxo_caixa(inicio: date | None = None, fim: date | None = None, ctx: Contexto = Depends(perm(FLUXO)),
                db: Session = Depends(get_db)):
    inicio = inicio or date.today()
    return service.fluxo_caixa(db, ctx.coligada.id, ctx.filiais_ids, inicio, fim or inicio + timedelta(days=30))
