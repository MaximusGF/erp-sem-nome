from datetime import date, timedelta
from decimal import Decimal

from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from app.download_seguro import resposta_arquivo  # claude-2 — pentest PT13
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.common import RegraNegocio
from app.crud import crud_router
from app.database import get_db
from app.paginacao import Pagina, pagina
from app.modules.financeiro import consultas, service
from app.modules.financeiro.models import (
    Acordo, Baixa, ContaBancaria, MovimentoBancario, TipoDocumento, Titulo,
)
from app.modules.financeiro.schemas import (
    AcordoIn, BaixaIn, BaixaLoteIn, BaixaOut, CancelamentoIn, CompensacaoIn, ContaBancariaIn, ContaBancariaOut,
    EstornoIn, FechamentoContaIn, FluxoCaixa, MovimentoIn, MovimentoOut, ParametroFinanceiroIn, TipoDocumentoIn,
    TipoDocumentoOut, TituloDetalhe, TituloIn, TituloOut, TransferenciaIn,
)
from app.modules.seguranca import escopo
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/financeiro", tags=["Financeiro"])
TIT, CONTAS, EXT, FLUXO, PARAM = "FIN_TITULOS", "FIN_CONTAS", "FIN_EXTRATO", "FIN_FLUXO", "FIN_PARAMETROS"

router.include_router(crud_router(model=TipoDocumento, schema_in=TipoDocumentoIn, schema_out=TipoDocumentoOut,
                                  prefix="/tipos-documento", tag="Financeiro", recurso=PARAM,
                                  busca=("codigo", "descricao"), filtros_bool=("ativo",), grupo=True))


ESCOPO_TITULOS = {"centro_custo_id": Titulo.centro_custo_id, "natureza_id": Titulo.natureza_id}


def _titulo(db: Session, id: int, ctx: Contexto) -> Titulo:
    t = db.get(Titulo, id)
    if t is None or t.filial_id not in [f.id for f in ctx.filiais_permitidas]:
        raise HTTPException(404, "Título não encontrado nas filiais permitidas")
    escopo.exigir(db, ctx, "TITULOS", Titulo, t.id, ESCOPO_TITULOS, "Título não encontrado nas filiais permitidas")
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
    adiantamento: bool | None = None, q: str | None = None, pag: Pagina = Depends(pagina),
    ctx: Contexto = Depends(perm(TIT)), db: Session = Depends(get_db),
):
    f = _filtros(tipo, status, parceiro_id, natureza_id, tipo_documento_id, centro_custo_id, emissao_de, emissao_ate,
                 vencimento_de, vencimento_ate, previsao_de, previsao_ate, baixa_de, baixa_ate, valor_min, valor_max,
                 vencidos, adiantamento, q)
    stmt = consultas.filtrar_titulos(db, ctx.filiais_ids, f)
    clausula = escopo.condicao(db, ctx, "TITULOS", ESCOPO_TITULOS)  # escopo por registro
    if clausula is not None:
        stmt = stmt.where(clausula)
    return pag.aplicar(db, stmt.order_by(Titulo.vencimento, Titulo.id))


@router.get("/baixas", response_model=list[BaixaOut])
def listar_baixas(tipo: str | None = Query(None, pattern="^(RECEBER|PAGAR)$"), de: date | None = None,
                  ate: date | None = None, conta_id: int | None = None, estornadas: bool | None = None,
                  pag: Pagina = Depends(pagina), ctx: Contexto = Depends(perm(TIT)), db: Session = Depends(get_db)):
    """Baixas (pagamentos e recebimentos) das filiais do usuário, paginadas (claude-1 — produção)."""
    stmt = select(Baixa).join(Titulo, Titulo.id == Baixa.titulo_id).where(Titulo.filial_id.in_(ctx.filiais_ids))
    clausula = escopo.condicao(db, ctx, "TITULOS", ESCOPO_TITULOS)
    if clausula is not None:
        stmt = stmt.where(clausula)
    if tipo:
        stmt = stmt.where(Titulo.tipo == tipo)
    if de:
        stmt = stmt.where(Baixa.data >= de)
    if ate:
        stmt = stmt.where(Baixa.data <= ate)
    if conta_id:
        stmt = stmt.where(Baixa.conta_bancaria_id == conta_id)
    if estornadas is not None:
        stmt = stmt.where(Baixa.estornada.is_(estornadas))
    return pag.aplicar(db, stmt.order_by(Baixa.data.desc(), Baixa.id.desc()))


@router.get("/titulos/resumo")
def resumo_titulos(agrupar: str = "status", tipo: str | None = None, status: str | None = None,
                   vencimento_de: date | None = None, vencimento_ate: date | None = None,
                   baixa_de: date | None = None, baixa_ate: date | None = None, emissao_de: date | None = None,
                   emissao_ate: date | None = None, ctx: Contexto = Depends(perm(TIT)),
                   db: Session = Depends(get_db)):
    f = _filtros(tipo=tipo, status=status, vencimento_de=vencimento_de, vencimento_ate=vencimento_ate,
                 baixa_de=baixa_de, baixa_ate=baixa_ate, emissao_de=emissao_de, emissao_ate=emissao_ate)
    return consultas.resumo(db, ctx.filiais_ids, f, agrupar,
                            escopo.condicao(db, ctx, "TITULOS", ESCOPO_TITULOS))  # claude-2 — pentest PT05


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


@router.get("/titulos/duplicidades")
def duplicidades(ctx: Contexto = Depends(perm(TIT)), db: Session = Depends(get_db)):
    from app.modules.financeiro import ficha
    return ficha.duplicidades_pendentes(db, ctx.filiais_ids)


@router.get("/titulos/{id}", response_model=TituloDetalhe)
def obter_titulo(id: int, ctx: Contexto = Depends(perm(TIT)), db: Session = Depends(get_db)):
    _titulo(db, id, ctx)
    return db.scalar(select(Titulo).options(selectinload(Titulo.baixas)).where(Titulo.id == id))


@router.put("/titulos/{id}", response_model=TituloOut)
def atualizar_titulo(id: int, dados: TituloIn, motivo: str | None = Query(None, max_length=250),
                     ctx: Contexto = Depends(perm(TIT)), db: Session = Depends(get_db)):
    db.info["motivo_alteracao"] = motivo
    titulo = service.atualizar_titulo(db, _titulo(db, id, ctx), dados)
    db.commit()
    return titulo


@router.patch("/titulos/{id}/datas", response_model=TituloOut)
def alterar_datas(id: int, vencimento: date | None = None, previsao_baixa: date | None = None,
                  motivo: str | None = Query(None, max_length=250),
                  ctx: Contexto = Depends(perm(TIT, "alterar")), db: Session = Depends(get_db)):
    db.info["motivo_alteracao"] = motivo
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
    from app.modules.financeiro import ficha
    titulo = _titulo(db, id, ctx)
    if titulo.tipo == "PAGAR":
        ficha.exigir_sem_remessa(db, titulo, "Baixa manual")  # evita pagar duas vezes o que já foi ao banco
    baixa = service.baixar(db, titulo, dados, ctx.usuario.id)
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
                      pag: Pagina = Depends(pagina), ctx: Contexto = Depends(perm(EXT)),
                      db: Session = Depends(get_db)):
    contas = select(ContaBancaria.id).where(ContaBancaria.coligada_id == ctx.coligada.id)
    stmt = select(MovimentoBancario).where(MovimentoBancario.conta_bancaria_id.in_(contas))
    if conta_id:
        stmt = stmt.where(MovimentoBancario.conta_bancaria_id == conta_id)
    if de:
        stmt = stmt.where(MovimentoBancario.data >= de)
    if ate:
        stmt = stmt.where(MovimentoBancario.data <= ate)
    return pag.aplicar(db, stmt.order_by(MovimentoBancario.data, MovimentoBancario.id))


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
    if not conciliado:
        from app.modules.bancario.models import LinhaExtrato
        for linha in db.scalars(select(LinhaExtrato).where(LinhaExtrato.conta_bancaria_id == mov.conta_bancaria_id,
                                                           LinhaExtrato.movimentos.is_not(None))):
            if str(mov.id) in linha.movimentos.split(","):
                raise RegraNegocio("Movimento conciliado com o extrato do banco: desconcilie a linha em "
                                   "Bancário → Conciliação bancária (OFX)")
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


# ---- ficha completa do título (ERP-0093) -----------------------------------------------------------

class ComplementoIn(BaseModel):
    codigo_barras: str | None = Field(default=None, pattern=r"^\d{44}$")
    linha_digitavel: str | None = Field(default=None, max_length=60)  # com ou sem pontuação
    pix_copia_cola: str | None = Field(default=None, max_length=500)
    pix_e2e_id: str | None = Field(default=None, max_length=40)
    instrucao_bancaria: str | None = Field(default=None, max_length=30)
    autenticacao_bancaria: str | None = Field(default=None, max_length=60)
    codigo_retorno_bancario: str | None = Field(default=None, max_length=10)
    remessa_externa: str | None = Field(default=None, max_length=40)
    classificacao_fiscal: str | None = Field(default=None, max_length=40)
    natureza_receita: str | None = Field(default=None, max_length=10)
    classificacao_pagamento: str | None = Field(default=None, max_length=40)
    funcionario_id: int | None = None
    tomador: str | None = Field(default=None, max_length=120)
    cei_obra: str | None = Field(default=None, max_length=14)
    contrato: str | None = Field(default=None, max_length=40)
    tipo_contabil: str | None = Field(default=None, max_length=30)
    reembolsavel: bool = False
    vendedor_id: int | None = None
    departamento: str | None = Field(default=None, max_length=60)
    competencia: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}$")
    moeda: str = Field(default="BRL", min_length=3, max_length=3)
    indexador: str | None = Field(default=None, max_length=10)
    data_opcional: date | None = None
    alfa_opcional: str | None = Field(default=None, max_length=60)
    tabela_opcional: str | None = Field(default=None, max_length=30)
    data_baixa_externa: date | None = None
    lcdpr_classificacao: str | None = Field(default=None, max_length=3)
    lcdpr_participante: str | None = Field(default=None, pattern=r"^\d{11}$|^\d{14}$")
    lcdpr_tipo_lancamento: Literal["1", "2", "3"] | None = None
    lcdpr_modalidade: str | None = Field(default=None, max_length=2)


class DuplicarIn(BaseModel):
    numero: str | None = Field(default=None, max_length=20)
    vencimento: date
    emissao: date | None = None
    valor: Decimal | None = Field(default=None, gt=0)


class ParcelaIn(BaseModel):
    vencimento: date
    valor: Decimal = Field(gt=0)


class DesmembrarIn(BaseModel):
    parcelas: list[ParcelaIn] = Field(min_length=2, max_length=120)


class AgruparIn(BaseModel):
    titulos: list[int] = Field(min_length=2)
    numero: str = Field(min_length=1, max_length=20)
    vencimento: date


class MotivoIn(BaseModel):
    motivo: str = Field(min_length=3, max_length=200)


@router.post("/titulos/duplicidades/{id}/resolver")
def resolver_duplicidade(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(TIT, "alterar")),
                         db: Session = Depends(get_db)):
    from app.modules.financeiro import ficha
    from app.modules.financeiro.models import AlertaDuplicidade
    a = db.get(AlertaDuplicidade, id)
    if a is None:
        raise HTTPException(404, "Alerta não encontrado")
    _titulo(db, a.titulo_id, ctx)
    ficha.resolver_alerta(db, a, dados.motivo)
    db.commit()
    return {"id": a.id, "resolvido": True}


@router.post("/titulos/agrupar", response_model=TituloOut, status_code=201)
def agrupar(dados: AgruparIn, ctx: Contexto = Depends(perm(TIT, "incluir")), db: Session = Depends(get_db)):
    from app.modules.financeiro import ficha
    novo = ficha.agrupar(db, [_titulo(db, i, ctx) for i in dict.fromkeys(dados.titulos)], dados.numero, dados.vencimento)
    db.commit()
    return novo


@router.get("/titulos/{id}/ficha")
def ficha_titulo(id: int, ctx: Contexto = Depends(perm(TIT)), db: Session = Depends(get_db)):
    from app.modules.financeiro import ficha
    return ficha.ficha(db, _titulo(db, id, ctx))


@router.put("/titulos/{id}/complemento")
def salvar_complemento(id: int, dados: ComplementoIn, ctx: Contexto = Depends(perm(TIT, "alterar")),
                       db: Session = Depends(get_db)):
    from app.modules.financeiro.models import TituloComplemento
    titulo = _titulo(db, id, ctx)
    c = db.scalar(select(TituloComplemento).where(TituloComplemento.titulo_id == id))
    if c is None:
        c = TituloComplemento(titulo_id=titulo.id)
        db.add(c)
    valores = dados.model_dump()
    if valores["linha_digitavel"]:
        digitos = "".join(ch for ch in valores["linha_digitavel"] if ch.isdigit())
        if len(digitos) not in (47, 48):
            raise RegraNegocio("Linha digitável com 47 (boleto) ou 48 (concessionária) dígitos")
        valores["linha_digitavel"] = digitos
    for campo, valor in valores.items():
        setattr(c, campo, valor.upper() if campo == "moeda" else valor)
    db.commit()
    return {k.key: getattr(c, k.key) for k in c.__mapper__.column_attrs}


@router.post("/titulos/{id}/duplicar", response_model=TituloOut, status_code=201)
def duplicar(id: int, dados: DuplicarIn, ctx: Contexto = Depends(perm(TIT, "incluir")), db: Session = Depends(get_db)):
    from app.modules.financeiro import ficha
    novo = ficha.duplicar(db, _titulo(db, id, ctx), dados.numero, dados.vencimento, dados.emissao, dados.valor)
    db.commit()
    return novo


@router.post("/titulos/{id}/desmembrar", response_model=list[TituloOut], status_code=201)
def desmembrar(id: int, dados: DesmembrarIn, ctx: Contexto = Depends(perm(TIT, "incluir")),
               db: Session = Depends(get_db)):
    from app.modules.financeiro import ficha
    novos = ficha.desmembrar(db, _titulo(db, id, ctx), [p.model_dump() for p in dados.parcelas])
    db.commit()
    return novos


@router.post("/titulos/{id}/aprovar", response_model=TituloOut)
def aprovar_titulo(id: int, ctx: Contexto = Depends(perm(TIT, "aprovar")), db: Session = Depends(get_db)):
    from app.modules.financeiro import ficha
    t = ficha.aprovar_titulo(db, _titulo(db, id, ctx), ctx.usuario.id)
    db.commit()
    return t


@router.post("/titulos/{id}/reprovar", response_model=TituloOut)
def reprovar_titulo(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(TIT, "aprovar")),
                    db: Session = Depends(get_db)):
    from app.modules.financeiro import ficha
    t = ficha.reprovar_titulo(db, _titulo(db, id, ctx), ctx.usuario.id, dados.motivo)
    db.commit()
    return t


@router.post("/titulos/{id}/anexos", status_code=201)
async def anexar(id: int, arquivo: UploadFile = File(...), tipo: str = Form("OUTRO", max_length=20),
                 ctx: Contexto = Depends(perm(TIT, "alterar")), db: Session = Depends(get_db)):
    from app.modules.financeiro import ficha
    a = ficha.anexar(db, _titulo(db, id, ctx), arquivo.filename or "anexo", tipo.upper(), arquivo.content_type,
                     await arquivo.read())
    db.commit()
    return {"id": a.id, "nome": a.nome, "hash_sha256": a.hash_sha256, "tamanho": a.tamanho}


@router.get("/titulos/anexos/{id}")
def baixar_anexo(id: int, ctx: Contexto = Depends(perm(TIT)), db: Session = Depends(get_db)):
    from app.modules.financeiro.models import TituloAnexo
    a = db.get(TituloAnexo, id)
    if a is None:
        raise HTTPException(404, "Anexo não encontrado")
    _titulo(db, a.titulo_id, ctx)
    return resposta_arquivo(a.conteudo, a.nome, a.conteudo_tipo) # claude-2 — pentest PT13


@router.delete("/titulos/anexos/{id}", status_code=204)
def excluir_anexo(id: int, ctx: Contexto = Depends(perm(TIT, "alterar")), db: Session = Depends(get_db)):
    from app.modules.financeiro.models import TituloAnexo
    a = db.get(TituloAnexo, id)
    if a is None:
        raise HTTPException(404, "Anexo não encontrado")
    _titulo(db, a.titulo_id, ctx)
    db.delete(a)
    db.commit()
