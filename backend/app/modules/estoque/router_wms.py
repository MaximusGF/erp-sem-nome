"""Rotas de Estoque e WMS (Atlas ERP-0063 a ERP-0079): painel, parâmetros, endereçamento, lotes, séries,
reservas, entrada/armazenagem, requisição de consumo, conferência física, separação, packing/expedição,
transferência entre filiais, inventário, ajuste, qualidade, reposição e valorização."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.cadastros.models import Parceiro, Produto
from app.modules.core.models import Filial
from app.modules.estoque import controle, nucleo, operacoes, wms
from app.modules.estoque import service as estoque
from app.modules.estoque.models import LocalEstoque
from app.modules.estoque.models_wms import (
    AjusteInventario, Conferencia, Endereco, EntradaMaterial, EventoEstoque, EventoSerie, Expedicao, Inspecao,
    Inventario, Lote, NumeroSerie, ParametroReposicao, PlanoInspecao, Posicao, ProdutoWms, Reavaliacao,
    RequisicaoConsumo, Reserva, Separacao, SugestaoReposicao, Transferencia,
)
from app.modules.estoque.schemas_wms import (
    AceiteDivergenciaIn, AjusteIn, AtenderIn, BloqueioIn, ColetasIn, ContagensIn, ContagensInventarioIn,
    DecisaoIn, DecisaoInspecaoIn, DespacharIn, EntradaIn, EntregaIn, EnderecoIn, ExpedicaoIn, FecharExpedicaoIn,
    GerarRequisicaoIn, InspecaoIn, InventarioIn, LoteIn, MotivoIn, MoverIn, OcorrenciaIn, ParametroReposicaoIn,
    ParametrosIn, PlanoInspecaoIn, ProdutoWmsIn, ReavaliacaoIn, RequisicaoIn, ReservaIn, ResultadoInspecaoIn,
    SeparacaoIn, SerieIn, SituacaoLoteIn, SituacaoSerieIn, TransferenciaIn,
)
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/estoque", tags=["Estoque e WMS"])

(PAINEL, PARAM, END, LOTES, SERIES, RES, ENT, REQ, CONF, SEP, EXP, TRF, INV, AJU, QUAL, REP, VAL, CONS) = (
    "EST_PAINEL", "EST_PARAMETROS", "EST_ENDERECOS", "EST_LOTES", "EST_SERIES", "EST_RESERVAS", "EST_ENTRADAS",
    "EST_REQUISICOES", "EST_CONFERENCIAS", "EST_SEPARACAO", "EST_EXPEDICAO", "EST_TRANSFERENCIAS",
    "EST_INVENTARIO", "EST_AJUSTES", "EST_QUALIDADE", "EST_REPOSICAO", "EST_VALORIZACAO", "EST_CONSULTAS")


# ==== apoio ===========================================================================

def _col(o, *rel: str, **extra) -> dict:
    d = {c.key: getattr(o, c.key) for c in o.__table__.columns}
    for r in rel:
        d[r] = [_col(x) for x in getattr(o, r)]
    d.update(extra)
    return d


class _Nomes:
    """Rótulos de produto, local, lote, endereço e parceiro com cache por requisição."""

    def __init__(self, db: Session):
        self.db, self.cache = db, {}

    def _get(self, modelo, id_, rotulo):
        if not id_:
            return None
        chave = (modelo.__name__, id_)
        if chave not in self.cache:
            o = self.db.get(modelo, id_)
            self.cache[chave] = rotulo(o) if o is not None else None
        return self.cache[chave]

    def produto(self, id_):
        return self._get(Produto, id_, lambda p: f"{p.codigo} - {p.descricao}")

    def local(self, id_):
        return self._get(LocalEstoque, id_, lambda l: f"{l.codigo} - {l.descricao}")

    def lote(self, id_):
        return self._get(Lote, id_, lambda l: l.numero)

    def endereco(self, id_):
        return self._get(Endereco, id_, lambda e: e.codigo)

    def parceiro(self, id_):
        return self._get(Parceiro, id_, lambda p: p.nome)


def _da_filial(db: Session, modelo, id: int, ctx: Contexto, nome: str):
    o = db.get(modelo, id)
    if o is None or o.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, f"{nome} não encontrado(a)")
    return o


def _da_coligada(db: Session, modelo, id: int, ctx: Contexto, nome: str):
    o = db.get(modelo, id)
    if o is None or o.coligada_id != ctx.coligada.id:
        raise HTTPException(404, f"{nome} não encontrado(a)")
    return o


def _filial(db: Session, o) -> Filial:
    return db.get(Filial, o.filial_id)


def _eventos(db: Session, tipo: str, id_: int) -> list[dict]:
    return [_col(e) for e in db.scalars(select(EventoEstoque).where(
        EventoEstoque.documento_tipo == tipo, EventoEstoque.documento_id == id_).order_by(EventoEstoque.id))]


# ==== painel e saldos (ERP-0063) =======================================================

@router.get("/painel")
def painel(ctx: Contexto = Depends(perm(PAINEL, "consultar")), db: Session = Depends(get_db)):
    return controle.painel(db, ctx.filiais_ids, ctx.coligada.id)


@router.get("/disponivel-a-prometer")
def disponivel_a_prometer(produto_id: int, local_id: int, data: date | None = None,
                          ctx: Contexto = Depends(perm(CONS, "consultar")), db: Session = Depends(get_db)):
    """ATP: disponível hoje + trânsito para o local + compras abertas com entrega prevista até a data."""
    local = db.get(LocalEstoque, local_id)
    if local is None or local.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Local não encontrado")
    if db.get(Produto, produto_id) is None:
        raise HTTPException(404, "Produto não encontrado")
    return estoque.disponivel_a_prometer(db, produto_id, local_id, data)


@router.get("/posicoes")
def posicoes(produto_id: int, local_id: int, ctx: Contexto = Depends(perm(CONS, "consultar")),
             db: Session = Depends(get_db)):
    local = db.get(LocalEstoque, local_id)
    if local is None or local.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Local não encontrado")
    n = _Nomes(db)
    fisico = estoque.quantidade_fisica(db, produto_id, local_id)
    linhas = [{"id": p.id, "endereco_id": p.endereco_id, "endereco": n.endereco(p.endereco_id), "lote_id": p.lote_id,
               "lote": n.lote(p.lote_id), "quantidade": p.quantidade,
               "bloqueado": nucleo._bloqueada(db, p)} for p in nucleo.posicoes(db, produto_id, local_id)]
    return {"produto": n.produto(produto_id), "local": n.local(local_id), "fisico": fisico,
            "reservado": nucleo.quantidade_reservada(db, produto_id, local_id),
            "bloqueado": nucleo.quantidade_bloqueada(db, produto_id, local_id),
            "disponivel": estoque.quantidade_disponivel(db, produto_id, local_id),
            "nao_enderecado": fisico - nucleo.quantidade_enderecada(db, produto_id, local_id), "posicoes": linhas}


@router.get("/eventos")
def eventos(documento_tipo: str, documento_id: int, ctx: Contexto = Depends(perm(PAINEL, "consultar")),
            db: Session = Depends(get_db)):
    ev = db.scalars(select(EventoEstoque).where(EventoEstoque.documento_tipo == documento_tipo.upper(),
                                                EventoEstoque.documento_id == documento_id)
                    .order_by(EventoEstoque.id)).all()
    return [_col(e) for e in ev if e.filial_id is None or e.filial_id in ctx.filiais_ids]


# ==== parâmetros e controles do produto ===============================================

@router.get("/parametros")
def obter_parametros(ctx: Contexto = Depends(perm(PARAM, "consultar")), db: Session = Depends(get_db)):
    p = nucleo.parametros(db, ctx.coligada.id)
    db.commit()
    return _col(p)


@router.put("/parametros")
def salvar_parametros(dados: ParametrosIn, ctx: Contexto = Depends(perm(PARAM, "alterar")),
                      db: Session = Depends(get_db)):
    p = wms.salvar_parametros(db, ctx.coligada.id, dados)
    db.commit()
    return _col(p)


def _produto_wms_out(db: Session, produto: Produto) -> dict:
    c = nucleo.controles(db, produto.id)
    return {"produto_id": produto.id, "codigo": produto.codigo, "descricao": produto.descricao,
            "unidade": produto.unidade, **{k: getattr(c, k) for k in (
                "controla_lote", "controla_validade", "controla_serie", "exige_inspecao", "plano_inspecao_id",
                "volume_unitario", "dias_garantia")}}


@router.get("/produtos-wms")
def listar_produtos_wms(q: str | None = None, ctx: Contexto = Depends(perm(PARAM, "consultar")),
                        db: Session = Depends(get_db)):
    st = select(Produto).where(Produto.controla_estoque.is_(True), Produto.ativo.is_(True),
                               (Produto.coligada_id.is_(None)) | (Produto.coligada_id == ctx.coligada.id))
    if q:
        st = st.where(Produto.descricao.ilike(f"%{q}%") | Produto.codigo.ilike(f"%{q}%"))
    return [_produto_wms_out(db, p) for p in db.scalars(st.order_by(Produto.codigo).limit(500))]


@router.get("/produtos-wms/{produto_id}")
def obter_produto_wms(produto_id: int, ctx: Contexto = Depends(perm(PARAM, "consultar")),
                      db: Session = Depends(get_db)):
    p = db.get(Produto, produto_id)
    if p is None or p.coligada_id not in (None, ctx.coligada.id):
        raise HTTPException(404, "Produto não encontrado")
    return _produto_wms_out(db, p)


@router.put("/produtos-wms/{produto_id}")
def salvar_produto_wms(produto_id: int, dados: ProdutoWmsIn, ctx: Contexto = Depends(perm(PARAM, "alterar")),
                       db: Session = Depends(get_db)):
    if db.get(Produto, produto_id) is None:
        raise HTTPException(404, "Produto não encontrado")
    wms.salvar_produto_wms(db, ctx.coligada.id, produto_id, dados)
    db.commit()
    return _produto_wms_out(db, db.get(Produto, produto_id))


# ==== endereçamento (ERP-0070) ========================================================

def _endereco(db: Session, id: int, ctx: Contexto) -> Endereco:
    e = db.get(Endereco, id)
    if e is None or db.get(LocalEstoque, e.local_id).filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Endereço não encontrado")
    return e


def _endereco_out(db: Session, e: Endereco, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    ocup = nucleo.ocupacao(db, e)
    d = _col(e, local=n.local(e.local_id), produto_fixo=n.produto(e.produto_fixo_id), peso_ocupado=ocup["peso"],
             volume_ocupado=ocup["volume"],
             ocupacao_percentual=(round(float(ocup["volume"] / e.capacidade_volume * 100), 1)
                                  if e.capacidade_volume else None))
    if detalhe:
        d["ocupacao"] = wms.ocupacao_endereco(db, e)
        d["eventos"] = _eventos(db, "ENDERECO", e.id)
    return d


@router.get("/enderecos")
def listar_enderecos(local_id: int | None = None, zona: str | None = None, tipo: str | None = None,
                     ctx: Contexto = Depends(perm(END, "consultar")), db: Session = Depends(get_db)):
    st = select(Endereco).join(LocalEstoque, LocalEstoque.id == Endereco.local_id).where(
        LocalEstoque.filial_id.in_(ctx.filiais_ids))
    if local_id:
        st = st.where(Endereco.local_id == local_id)
    if zona:
        st = st.where(Endereco.zona == zona.upper())
    if tipo:
        st = st.where(Endereco.tipo == tipo.upper())
    return [_endereco_out(db, e) for e in db.scalars(st.order_by(Endereco.codigo).limit(2000))]


@router.get("/enderecos/sugestao")
def sugerir_endereco(local_id: int, produto_id: int, quantidade: float = 1, quarentena: bool = False,
                     ctx: Contexto = Depends(perm(END, "consultar")), db: Session = Depends(get_db)):
    from decimal import Decimal
    local = db.get(LocalEstoque, local_id)
    if local is None or local.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Local não encontrado")
    e = nucleo.sugerir_endereco(db, local_id, produto_id, Decimal(str(quantidade)), quarentena)
    return {"endereco_id": e.id if e else None, "codigo": e.codigo if e else None}


@router.get("/enderecos/{id}")
def obter_endereco(id: int, ctx: Contexto = Depends(perm(END, "consultar")), db: Session = Depends(get_db)):
    return _endereco_out(db, _endereco(db, id, ctx), True)


@router.post("/enderecos", status_code=201)
def criar_endereco(dados: EnderecoIn, ctx: Contexto = Depends(perm(END, "incluir")), db: Session = Depends(get_db)):
    e = wms.salvar_endereco(db, ctx.filiais_ids, ctx.coligada.id, dados)
    db.commit()
    return _endereco_out(db, e, True)


@router.put("/enderecos/{id}")
def alterar_endereco(id: int, dados: EnderecoIn, ctx: Contexto = Depends(perm(END, "alterar")),
                     db: Session = Depends(get_db)):
    e = wms.salvar_endereco(db, ctx.filiais_ids, ctx.coligada.id, dados, _endereco(db, id, ctx))
    db.commit()
    return _endereco_out(db, e, True)


@router.delete("/enderecos/{id}", status_code=204)
def excluir_endereco(id: int, ctx: Contexto = Depends(perm(END, "excluir")), db: Session = Depends(get_db)):
    wms.excluir_endereco(db, _endereco(db, id, ctx))
    db.commit()


@router.post("/enderecos/{id}/bloqueio")
def bloquear_endereco(id: int, dados: BloqueioIn, ctx: Contexto = Depends(perm(END, "bloquear")),
                      db: Session = Depends(get_db)):
    e = wms.bloquear_endereco(db, _endereco(db, id, ctx), dados.bloquear, dados.motivo)
    db.commit()
    return _endereco_out(db, e, True)


@router.post("/enderecos/{id}/mover")
def mover_endereco(id: int, dados: MoverIn, ctx: Contexto = Depends(perm(END, "movimentar")),
                   db: Session = Depends(get_db)):
    e = _endereco(db, id, ctx)
    wms.mover_no_endereco(db, e, dados, ctx.usuario.id)
    db.commit()
    return _endereco_out(db, e, True)


# ==== lotes e rastreabilidade (ERP-0075) ===============================================

def _lote_out(db: Session, l: Lote, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    local = wms.localizacao_lote(db, l)
    d = _col(l, produto=n.produto(l.produto_id), fornecedor=n.parceiro(l.fornecedor_id),
             quantidade=sum((x["quantidade"] for x in local), 0),
             bloqueio=nucleo.lote_bloqueado(l), localizacao_atual=local)
    if detalhe:
        d["rastreio"] = wms.rastrear_lote(db, l)
        d["eventos"] = _eventos(db, "LOTE", l.id)
    return d


@router.get("/lotes")
def listar_lotes(produto_id: int | None = None, status: str | None = None, vencendo_em_dias: int | None = None,
                 q: str | None = None, ctx: Contexto = Depends(perm(LOTES, "consultar")),
                 db: Session = Depends(get_db)):
    st = select(Lote).where(Lote.coligada_id == ctx.coligada.id)
    if produto_id:
        st = st.where(Lote.produto_id == produto_id)
    if status:
        st = st.where(Lote.status.in_(status.upper().split(",")))
    if vencendo_em_dias is not None:
        from datetime import timedelta
        st = st.where(Lote.data_validade.is_not(None),
                      Lote.data_validade <= date.today() + timedelta(days=vencendo_em_dias))
    if q:
        st = st.where(Lote.numero.ilike(f"%{q}%"))
    return [_lote_out(db, l) for l in db.scalars(st.order_by(Lote.data_validade, Lote.id).limit(1000))]


@router.get("/lotes/{id}")
def obter_lote(id: int, ctx: Contexto = Depends(perm(LOTES, "consultar")), db: Session = Depends(get_db)):
    return _lote_out(db, _da_coligada(db, Lote, id, ctx, "Lote"), True)


@router.post("/lotes", status_code=201)
def criar_lote(dados: LoteIn, ctx: Contexto = Depends(perm(LOTES, "incluir")), db: Session = Depends(get_db)):
    l = wms.salvar_lote(db, ctx.coligada.id, dados)
    db.commit()
    return _lote_out(db, l, True)


@router.put("/lotes/{id}")
def alterar_lote(id: int, dados: LoteIn, ctx: Contexto = Depends(perm(LOTES, "alterar")),
                 db: Session = Depends(get_db)):
    l = wms.salvar_lote(db, ctx.coligada.id, dados, _da_coligada(db, Lote, id, ctx, "Lote"))
    db.commit()
    return _lote_out(db, l, True)


@router.post("/lotes/{id}/situacao")
def situacao_lote(id: int, dados: SituacaoLoteIn, ctx: Contexto = Depends(perm(LOTES, "bloquear")),
                  db: Session = Depends(get_db)):
    l = wms.situacao_lote(db, _da_coligada(db, Lote, id, ctx, "Lote"), dados.status, dados.motivo, ctx.usuario.id)
    db.commit()
    return _lote_out(db, l, True)


@router.get("/rastreabilidade")
def rastreabilidade(parceiro_id: int | None = None, documento_tipo: str | None = None,
                    documento_id: int | None = None, serie: str | None = None,
                    ctx: Contexto = Depends(perm(LOTES, "consultar")), db: Session = Depends(get_db)):
    return wms.rastreio_reverso(db, ctx.coligada.id, parceiro_id=parceiro_id, serie=serie,
                                documento_tipo=documento_tipo.upper() if documento_tipo else None,
                                documento_id=documento_id)


# ==== números de série (ERP-0076) ======================================================

def _serie_out(db: Session, s: NumeroSerie, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    d = _col(s, produto=n.produto(s.produto_id), lote=n.lote(s.lote_id), fornecedor=n.parceiro(s.fornecedor_id),
             cliente=n.parceiro(s.cliente_id), local=n.local(s.local_id), endereco=n.endereco(s.endereco_id),
             em_garantia=bool(s.garantia_fim and s.garantia_fim >= date.today()))
    if detalhe:
        d["eventos"] = [{**_col(e), "local": n.local(e.local_id)} for e in db.scalars(
            select(EventoSerie).where(EventoSerie.serie_id == s.id).order_by(EventoSerie.id))]
    return d


@router.get("/series")
def listar_series(produto_id: int | None = None, situacao: str | None = None, q: str | None = None,
                  ctx: Contexto = Depends(perm(SERIES, "consultar")), db: Session = Depends(get_db)):
    st = select(NumeroSerie).where(NumeroSerie.coligada_id == ctx.coligada.id)
    if produto_id:
        st = st.where(NumeroSerie.produto_id == produto_id)
    if situacao:
        st = st.where(NumeroSerie.situacao.in_(situacao.upper().split(",")))
    if q:
        st = st.where(NumeroSerie.numero.ilike(f"%{q}%"))
    return [_serie_out(db, s) for s in db.scalars(st.order_by(NumeroSerie.id.desc()).limit(1000))]


@router.get("/series/{id}")
def obter_serie(id: int, ctx: Contexto = Depends(perm(SERIES, "consultar")), db: Session = Depends(get_db)):
    return _serie_out(db, _da_coligada(db, NumeroSerie, id, ctx, "Número de série"), True)


@router.post("/series", status_code=201)
def criar_serie(dados: SerieIn, ctx: Contexto = Depends(perm(SERIES, "incluir")), db: Session = Depends(get_db)):
    s = wms.salvar_serie(db, ctx.coligada.id, dados)
    db.commit()
    return _serie_out(db, s, True)


@router.put("/series/{id}")
def alterar_serie(id: int, dados: SerieIn, ctx: Contexto = Depends(perm(SERIES, "alterar")),
                  db: Session = Depends(get_db)):
    s = wms.salvar_serie(db, ctx.coligada.id, dados, _da_coligada(db, NumeroSerie, id, ctx, "Número de série"))
    db.commit()
    return _serie_out(db, s, True)


@router.post("/series/{id}/situacao")
def situacao_serie(id: int, dados: SituacaoSerieIn, ctx: Contexto = Depends(perm(SERIES, "bloquear")),
                   db: Session = Depends(get_db)):
    s = wms.situacao_serie(db, _da_coligada(db, NumeroSerie, id, ctx, "Número de série"), dados.situacao,
                           dados.motivo, ctx.usuario.id)
    db.commit()
    return _serie_out(db, s, True)


# ==== reservas (ERP-0068) =============================================================

def _reserva_out(db: Session, r: Reserva, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    itens = [{**_col(i), "produto": n.produto(i.produto_id), "lote": n.lote(i.lote_id), "saldo": i.saldo}
             for i in r.itens]
    d = _col(r, local=n.local(r.local_id), parceiro=n.parceiro(r.parceiro_id), itens=itens,
             quantidade_total=sum((i.quantidade for i in r.itens), 0),
             saldo_reservado=sum((i.saldo for i in r.itens if i.status == "ATIVA"), 0))
    if detalhe:
        d["eventos"] = _eventos(db, "RESERVA", r.id)
    return d


@router.get("/reservas")
def listar_reservas(status: str | None = None, produto_id: int | None = None, movimento_id: int | None = None,
                    ctx: Contexto = Depends(perm(RES, "consultar")), db: Session = Depends(get_db)):
    st = select(Reserva).where(Reserva.filial_id.in_(ctx.filiais_ids))
    if status:
        st = st.where(Reserva.status.in_(status.upper().split(",")))
    if movimento_id:
        st = st.where(Reserva.movimento_id == movimento_id)
    lista = db.scalars(st.order_by(Reserva.prioridade, Reserva.id.desc()).limit(500)).all()
    if produto_id:
        lista = [r for r in lista if any(i.produto_id == produto_id for i in r.itens)]
    return [_reserva_out(db, r) for r in lista]


@router.post("/reservas/expirar")
def expirar_reservas(ctx: Contexto = Depends(perm(RES, "liberar")), db: Session = Depends(get_db)):
    total = nucleo.expirar_reservas(db)
    db.commit()
    return {"itens_expirados": total}


@router.get("/reservas/{id}")
def obter_reserva(id: int, ctx: Contexto = Depends(perm(RES, "consultar")), db: Session = Depends(get_db)):
    return _reserva_out(db, _da_filial(db, Reserva, id, ctx, "Reserva"), True)


@router.post("/reservas", status_code=201)
def criar_reserva(dados: ReservaIn, ctx: Contexto = Depends(perm(RES, "incluir")), db: Session = Depends(get_db)):
    r = wms.criar_reserva(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _reserva_out(db, r, True)


@router.put("/reservas/{id}")
def alterar_reserva(id: int, dados: ReservaIn, ctx: Contexto = Depends(perm(RES, "alterar")),
                    db: Session = Depends(get_db)):
    r = wms.alterar_reserva(db, _da_filial(db, Reserva, id, ctx, "Reserva"), dados, ctx.usuario.id)
    db.commit()
    return _reserva_out(db, r, True)


@router.post("/reservas/{id}/liberar")
def liberar_reserva(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(RES, "liberar")),
                    db: Session = Depends(get_db)):
    r = wms.liberar_reserva(db, _da_filial(db, Reserva, id, ctx, "Reserva"), dados.motivo, ctx.usuario.id)
    db.commit()
    return _reserva_out(db, r, True)


# ==== entrada de materiais (ERP-0065) ==================================================

def _entrada_out(db: Session, e: EntradaMaterial, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    linhas = [{**_col(l), "produto": n.produto(l.produto_id), "endereco": n.endereco(l.endereco_id),
               "valor": round(float(l.quantidade * l.custo_unitario), 2)} for l in e.linhas]
    d = _col(e, local=n.local(e.local_id), fornecedor=n.parceiro(e.fornecedor_id), linhas=linhas,
             custo_aquisicao=round(sum(x["valor"] for x in linhas), 2))
    if detalhe:
        d["eventos"] = _eventos(db, "ENTRADA", e.id)
        d["inspecoes"] = [_col(i) for i in db.scalars(select(Inspecao).where(Inspecao.entrada_id == e.id))]
    return d


@router.get("/entradas")
def listar_entradas(status: str | None = None, tipo_entrada: str | None = None,
                    ctx: Contexto = Depends(perm(ENT, "consultar")), db: Session = Depends(get_db)):
    st = select(EntradaMaterial).where(EntradaMaterial.filial_id.in_(ctx.filiais_ids))
    if status:
        st = st.where(EntradaMaterial.status.in_(status.upper().split(",")))
    if tipo_entrada:
        st = st.where(EntradaMaterial.tipo_entrada == tipo_entrada.upper())
    return [_entrada_out(db, e) for e in db.scalars(st.order_by(EntradaMaterial.id.desc()).limit(500))]


@router.get("/entradas/pendentes")
def entradas_pendentes(ctx: Contexto = Depends(perm(ENT, "consultar")), db: Session = Depends(get_db)):
    n = _Nomes(db)
    return [{**r, "local": n.local(r["local_id"]), "fornecedor": n.parceiro(r["fornecedor_id"])}
            for r in operacoes.recebimentos_pendentes(db, ctx.filiais_ids)]


@router.get("/entradas/{id}")
def obter_entrada(id: int, ctx: Contexto = Depends(perm(ENT, "consultar")), db: Session = Depends(get_db)):
    return _entrada_out(db, _da_filial(db, EntradaMaterial, id, ctx, "Entrada"), True)


@router.post("/entradas", status_code=201)
def criar_entrada(dados: EntradaIn, ctx: Contexto = Depends(perm(ENT, "incluir")), db: Session = Depends(get_db)):
    e = operacoes.salvar_entrada(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _entrada_out(db, e, True)


@router.put("/entradas/{id}")
def alterar_entrada(id: int, dados: EntradaIn, ctx: Contexto = Depends(perm(ENT, "alterar")),
                    db: Session = Depends(get_db)):
    e = _da_filial(db, EntradaMaterial, id, ctx, "Entrada")
    operacoes.salvar_entrada(db, _filial(db, e), dados, ctx.usuario.id, e)
    db.commit()
    return _entrada_out(db, e, True)


@router.post("/entradas/{id}/conferir")
def conferir_entrada(id: int, ctx: Contexto = Depends(perm(ENT, "conferir")), db: Session = Depends(get_db)):
    e = operacoes.conferir_entrada(db, _da_filial(db, EntradaMaterial, id, ctx, "Entrada"), ctx.usuario.id)
    db.commit()
    return _entrada_out(db, e, True)


@router.post("/entradas/{id}/armazenar")
def armazenar_entrada(id: int, ctx: Contexto = Depends(perm(ENT, "armazenar")), db: Session = Depends(get_db)):
    e = operacoes.armazenar(db, _da_filial(db, EntradaMaterial, id, ctx, "Entrada"), ctx.usuario.id)
    db.commit()
    return _entrada_out(db, e, True)


@router.post("/entradas/{id}/cancelar")
def cancelar_entrada(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(ENT, "cancelar")),
                     db: Session = Depends(get_db)):
    e = operacoes.cancelar_entrada(db, _da_filial(db, EntradaMaterial, id, ctx, "Entrada"), dados.motivo,
                                   ctx.usuario.id)
    db.commit()
    return _entrada_out(db, e, True)


@router.post("/entradas/{id}/estornar")
def estornar_entrada(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(ENT, "estornar")),
                     db: Session = Depends(get_db)):
    e = operacoes.estornar_entrada(db, _da_filial(db, EntradaMaterial, id, ctx, "Entrada"), dados.motivo,
                                   ctx.usuario.id)
    db.commit()
    return _entrada_out(db, e, True)


# ==== requisição de consumo (ERP-0066) =================================================

def _requisicao_out(db: Session, r: RequisicaoConsumo, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    d = _col(r, local=n.local(r.local_id), linhas=[{**_col(l), "produto": n.produto(l.produto_id),
                                                     "lote": n.lote(l.lote_id)} for l in r.linhas])
    if detalhe:
        d["eventos"] = _eventos(db, "REQ_CONSUMO", r.id)
        res = db.get(Reserva, r.reserva_id) if r.reserva_id else None
        d["reserva"] = {"id": res.id, "numero": res.numero, "status": res.status} if res else None
    return d


@router.get("/requisicoes")
def listar_requisicoes(status: str | None = None, ctx: Contexto = Depends(perm(REQ, "consultar")),
                       db: Session = Depends(get_db)):
    st = select(RequisicaoConsumo).where(RequisicaoConsumo.filial_id.in_(ctx.filiais_ids))
    if status:
        st = st.where(RequisicaoConsumo.status.in_(status.upper().split(",")))
    return [_requisicao_out(db, r) for r in db.scalars(st.order_by(RequisicaoConsumo.id.desc()).limit(500))]


@router.get("/requisicoes/{id}")
def obter_requisicao(id: int, ctx: Contexto = Depends(perm(REQ, "consultar")), db: Session = Depends(get_db)):
    return _requisicao_out(db, _da_filial(db, RequisicaoConsumo, id, ctx, "Requisição"), True)


@router.post("/requisicoes", status_code=201)
def criar_requisicao(dados: RequisicaoIn, ctx: Contexto = Depends(perm(REQ, "incluir")),
                     db: Session = Depends(get_db)):
    r = operacoes.salvar_requisicao(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _requisicao_out(db, r, True)


@router.put("/requisicoes/{id}")
def alterar_requisicao(id: int, dados: RequisicaoIn, ctx: Contexto = Depends(perm(REQ, "alterar")),
                       db: Session = Depends(get_db)):
    r = _da_filial(db, RequisicaoConsumo, id, ctx, "Requisição")
    operacoes.salvar_requisicao(db, _filial(db, r), dados, ctx.usuario.id, r)
    db.commit()
    return _requisicao_out(db, r, True)


@router.post("/requisicoes/{id}/aprovar")
def aprovar_requisicao(id: int, ctx: Contexto = Depends(perm(REQ, "aprovar")), db: Session = Depends(get_db)):
    r = operacoes.aprovar_requisicao(db, _da_filial(db, RequisicaoConsumo, id, ctx, "Requisição"), ctx.usuario.id)
    db.commit()
    return _requisicao_out(db, r, True)


@router.post("/requisicoes/{id}/atender")
def atender_requisicao(id: int, dados: AtenderIn, ctx: Contexto = Depends(perm(REQ, "atender")),
                       db: Session = Depends(get_db)):
    r = operacoes.atender_requisicao(db, _da_filial(db, RequisicaoConsumo, id, ctx, "Requisição"),
                                     dados.responsavel_retirada, ctx.usuario.id)
    db.commit()
    return _requisicao_out(db, r, True)


@router.post("/requisicoes/{id}/cancelar")
def cancelar_requisicao(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(REQ, "cancelar")),
                        db: Session = Depends(get_db)):
    r = operacoes.cancelar_requisicao(db, _da_filial(db, RequisicaoConsumo, id, ctx, "Requisição"), dados.motivo,
                                      ctx.usuario.id)
    db.commit()
    return _requisicao_out(db, r, True)


@router.post("/requisicoes/{id}/estornar")
def estornar_requisicao(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(REQ, "estornar")),
                        db: Session = Depends(get_db)):
    r = operacoes.estornar_requisicao(db, _da_filial(db, RequisicaoConsumo, id, ctx, "Requisição"), dados.motivo,
                                      ctx.usuario.id)
    db.commit()
    return _requisicao_out(db, r, True)


# ==== conferência física cega (ERP-0069) ===============================================

class ConferenciaNovaIn(BaseModel):
    documento_tipo: str = Field(pattern="^ENTRADA$")
    documento_id: int


class ConferenciaAltIn(BaseModel):
    comprovante: str | None = Field(default=None, max_length=255)


def _conferencia_out(db: Session, c: Conferencia, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    cega = c.status == "EM_CONFERENCIA"
    itens = []
    for i in c.itens:
        d = _col(i, "contagens", produto=n.produto(i.produto_id), numero_contagens=len(i.contagens))
        if cega:  # contagem cega: o conferente não vê a quantidade do documento nem as contagens anteriores
            d.update(qtd_documental=None, qtd_contada=None, contagens=[], diferenca=None)
        else:
            d["diferenca"] = (i.qtd_contada - i.qtd_documental) if i.qtd_contada is not None else None
        itens.append(d)
    d = _col(c, itens=itens, cega=cega)
    if detalhe:
        d["eventos"] = _eventos(db, "CONFERENCIA", c.id)
    return d


@router.get("/conferencias")
def listar_conferencias(status: str | None = None, documento_tipo: str | None = None,
                        ctx: Contexto = Depends(perm(CONF, "consultar")), db: Session = Depends(get_db)):
    st = select(Conferencia).where(Conferencia.filial_id.in_(ctx.filiais_ids))
    if status:
        st = st.where(Conferencia.status.in_(status.upper().split(",")))
    if documento_tipo:
        st = st.where(Conferencia.documento_tipo == documento_tipo.upper())
    return [_conferencia_out(db, c) for c in db.scalars(st.order_by(Conferencia.id.desc()).limit(500))]


@router.get("/conferencias/{id}")
def obter_conferencia(id: int, ctx: Contexto = Depends(perm(CONF, "consultar")), db: Session = Depends(get_db)):
    return _conferencia_out(db, _da_filial(db, Conferencia, id, ctx, "Conferência"), True)


@router.post("/conferencias", status_code=201)
def criar_conferencia(dados: ConferenciaNovaIn, ctx: Contexto = Depends(perm(CONF, "incluir")),
                      db: Session = Depends(get_db)):
    e = _da_filial(db, EntradaMaterial, dados.documento_id, ctx, "Entrada")
    if e.tipo_entrada == "RECEBIMENTO_COMPRA":
        raise RegraNegocio("Entrada de compras já foi conferida no recebimento de Compras")
    operacoes.conferir_entrada(db, e, ctx.usuario.id)
    db.commit()
    return _conferencia_out(db, db.get(Conferencia, e.conferencia_id), True)


@router.put("/conferencias/{id}")
def alterar_conferencia(id: int, dados: ConferenciaAltIn, ctx: Contexto = Depends(perm(CONF, "contar")),
                        db: Session = Depends(get_db)):
    c = _da_filial(db, Conferencia, id, ctx, "Conferência")
    if c.status in ("CANCELADA",):
        raise RegraNegocio("Conferência cancelada")
    c.comprovante = dados.comprovante
    db.commit()
    return _conferencia_out(db, c, True)


@router.post("/conferencias/{id}/contagens")
def contar_conferencia(id: int, dados: ContagensIn, ctx: Contexto = Depends(perm(CONF, "contar")),
                       db: Session = Depends(get_db)):
    c = operacoes.registrar_contagens(db, _da_filial(db, Conferencia, id, ctx, "Conferência"), dados,
                                      ctx.usuario.id)
    db.commit()
    return _conferencia_out(db, c, True)


@router.post("/conferencias/{id}/finalizar")
def finalizar_conferencia(id: int, ctx: Contexto = Depends(perm(CONF, "finalizar")), db: Session = Depends(get_db)):
    c = operacoes.finalizar_conferencia(db, _da_filial(db, Conferencia, id, ctx, "Conferência"), ctx.usuario.id)
    db.commit()
    return _conferencia_out(db, c, True)


@router.post("/conferencias/{id}/aceitar")
def aceitar_conferencia(id: int, dados: AceiteDivergenciaIn, ctx: Contexto = Depends(perm(CONF, "aceitar")),
                        db: Session = Depends(get_db)):
    c = operacoes.aceitar_divergencia(db, _da_filial(db, Conferencia, id, ctx, "Conferência"), dados.justificativa,
                                      dados.comprovante, ctx.usuario.id)
    db.commit()
    return _conferencia_out(db, c, True)


# ==== separação / picking (ERP-0071) ===================================================

class SeparacaoAltIn(BaseModel):
    prioridade: int = Field(ge=1, le=5)
    operador_id: int | None = None


def _separacao_out(db: Session, s: Separacao, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    linhas = []
    for l in s.linhas:
        lote = db.get(Lote, l.lote_id) if l.lote_id else None
        linhas.append({**_col(l), "produto": n.produto(l.produto_id), "posicao": n.endereco(l.endereco_id),
                       "lote": lote.numero if lote else None, "validade": lote.data_validade if lote else None,
                       "lote_coletado": n.lote(l.lote_coletado_id),
                       "posicao_coletada": n.endereco(l.endereco_coletado_id)})
    d = _col(s, local=n.local(s.local_id), parceiro=n.parceiro(s.parceiro_id), linhas=linhas,
             tempo_coleta=operacoes.tempo_coleta(s),
             quantidade_alvo=sum((l.quantidade_solicitada for l in s.linhas), 0),
             quantidade_coletada=sum((l.quantidade_separada for l in s.linhas), 0))
    if detalhe:
        d["eventos"] = _eventos(db, "SEPARACAO", s.id)
    return d


@router.get("/separacoes")
def listar_separacoes(status: str | None = None, ctx: Contexto = Depends(perm(SEP, "consultar")),
                      db: Session = Depends(get_db)):
    st = select(Separacao).where(Separacao.filial_id.in_(ctx.filiais_ids))
    if status:
        st = st.where(Separacao.status.in_(status.upper().split(",")))
    return [_separacao_out(db, s) for s in db.scalars(st.order_by(Separacao.prioridade, Separacao.id.desc())
                                                       .limit(500))]


@router.get("/separacoes/{id}")
def obter_separacao(id: int, ctx: Contexto = Depends(perm(SEP, "consultar")), db: Session = Depends(get_db)):
    return _separacao_out(db, _da_filial(db, Separacao, id, ctx, "Separação"), True)


@router.post("/separacoes", status_code=201)
def criar_separacao(dados: SeparacaoIn, ctx: Contexto = Depends(perm(SEP, "incluir")),
                    db: Session = Depends(get_db)):
    s = operacoes.criar_separacao(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _separacao_out(db, s, True)


@router.put("/separacoes/{id}")
def alterar_separacao(id: int, dados: SeparacaoAltIn, ctx: Contexto = Depends(perm(SEP, "alterar")),
                      db: Session = Depends(get_db)):
    s = _da_filial(db, Separacao, id, ctx, "Separação")
    if s.status not in ("ABERTA", "EM_SEPARACAO"):
        raise RegraNegocio(f"Separação {s.status.lower()} não pode ser alterada")
    s.prioridade, s.operador_id = dados.prioridade, dados.operador_id or s.operador_id
    db.commit()
    return _separacao_out(db, s, True)


@router.post("/separacoes/{id}/iniciar")
def iniciar_separacao(id: int, ctx: Contexto = Depends(perm(SEP, "separar")), db: Session = Depends(get_db)):
    s = operacoes.iniciar_separacao(db, _da_filial(db, Separacao, id, ctx, "Separação"), ctx.usuario.id)
    db.commit()
    return _separacao_out(db, s, True)


@router.post("/separacoes/{id}/coletas")
def coletar(id: int, dados: ColetasIn, ctx: Contexto = Depends(perm(SEP, "separar")), db: Session = Depends(get_db)):
    s = operacoes.registrar_coletas(db, _da_filial(db, Separacao, id, ctx, "Separação"), dados, ctx.usuario.id)
    db.commit()
    return _separacao_out(db, s, True)


@router.post("/separacoes/{id}/concluir")
def concluir_separacao(id: int, ctx: Contexto = Depends(perm(SEP, "separar")), db: Session = Depends(get_db)):
    s = operacoes.concluir_separacao(db, _da_filial(db, Separacao, id, ctx, "Separação"), ctx.usuario.id)
    db.commit()
    return _separacao_out(db, s, True)


@router.post("/separacoes/{id}/cancelar")
def cancelar_separacao(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(SEP, "cancelar")),
                       db: Session = Depends(get_db)):
    s = operacoes.cancelar_separacao(db, _da_filial(db, Separacao, id, ctx, "Separação"), dados.motivo,
                                     ctx.usuario.id)
    db.commit()
    return _separacao_out(db, s, True)


# ==== packing e expedição (ERP-0072) ===================================================

def _expedicao_out(db: Session, e: Expedicao, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    volumes = [{**_col(v), "dimensoes": f"{v.altura} × {v.largura} × {v.comprimento} cm",
                "itens": [{**_col(i), "produto": n.produto(i.produto_id)} for i in v.itens]} for v in e.volumes]
    sep = db.get(Separacao, e.separacao_id)
    d = _col(e, "ocorrencias", volumes=volumes, transportadora=n.parceiro(e.transportadora_id),
             separacao_numero=sep.numero if sep else None, pedido_origem=sep.documento_ref if sep else None,
             cliente=n.parceiro(sep.parceiro_id) if sep else None)
    if detalhe:
        d["eventos"] = _eventos(db, "EXPEDICAO", e.id)
        d["separacao"] = _separacao_out(db, sep) if sep else None
    return d


@router.get("/expedicoes")
def listar_expedicoes(status: str | None = None, ctx: Contexto = Depends(perm(EXP, "consultar")),
                      db: Session = Depends(get_db)):
    st = select(Expedicao).where(Expedicao.filial_id.in_(ctx.filiais_ids))
    if status:
        st = st.where(Expedicao.status.in_(status.upper().split(",")))
    return [_expedicao_out(db, e) for e in db.scalars(st.order_by(Expedicao.id.desc()).limit(500))]


@router.get("/expedicoes/{id}")
def obter_expedicao(id: int, ctx: Contexto = Depends(perm(EXP, "consultar")), db: Session = Depends(get_db)):
    return _expedicao_out(db, _da_filial(db, Expedicao, id, ctx, "Expedição"), True)


@router.post("/expedicoes", status_code=201)
def criar_expedicao(dados: ExpedicaoIn, ctx: Contexto = Depends(perm(EXP, "incluir")),
                    db: Session = Depends(get_db)):
    e = operacoes.criar_expedicao(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _expedicao_out(db, e, True)


@router.put("/expedicoes/{id}")
def alterar_expedicao(id: int, dados: ExpedicaoIn, ctx: Contexto = Depends(perm(EXP, "alterar")),
                      db: Session = Depends(get_db)):
    e = operacoes.alterar_expedicao(db, _da_filial(db, Expedicao, id, ctx, "Expedição"), dados, ctx.usuario.id)
    db.commit()
    return _expedicao_out(db, e, True)


@router.post("/expedicoes/{id}/fechar")
def fechar_expedicao(id: int, dados: FecharExpedicaoIn, ctx: Contexto = Depends(perm(EXP, "fechar")),
                     db: Session = Depends(get_db)):
    e = operacoes.fechar_expedicao(db, _da_filial(db, Expedicao, id, ctx, "Expedição"),
                                   dados.comprovante_conferencia, ctx.usuario.id)
    db.commit()
    return _expedicao_out(db, e, True)


@router.post("/expedicoes/{id}/despachar")
def despachar_expedicao(id: int, dados: DespacharIn, ctx: Contexto = Depends(perm(EXP, "expedir")),
                        db: Session = Depends(get_db)):
    e = operacoes.despachar(db, _da_filial(db, Expedicao, id, ctx, "Expedição"), dados.transportadora_id,
                            dados.codigo_rastreio, ctx.usuario.id)
    db.commit()
    return _expedicao_out(db, e, True)


@router.post("/expedicoes/{id}/ocorrencias")
def ocorrencia_expedicao(id: int, dados: OcorrenciaIn, ctx: Contexto = Depends(perm(EXP, "expedir")),
                         db: Session = Depends(get_db)):
    e = operacoes.registrar_ocorrencia(db, _da_filial(db, Expedicao, id, ctx, "Expedição"), dados.tipo,
                                       dados.descricao, ctx.usuario.id)
    db.commit()
    return _expedicao_out(db, e, True)


@router.post("/expedicoes/{id}/entrega")
def entrega_expedicao(id: int, dados: EntregaIn, ctx: Contexto = Depends(perm(EXP, "expedir")),
                      db: Session = Depends(get_db)):
    e = operacoes.confirmar_entrega(db, _da_filial(db, Expedicao, id, ctx, "Expedição"), dados.recebedor,
                                    dados.comprovante_entrega, ctx.usuario.id)
    db.commit()
    return _expedicao_out(db, e, True)


@router.post("/expedicoes/{id}/cancelar")
def cancelar_expedicao(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(EXP, "cancelar")),
                       db: Session = Depends(get_db)):
    e = operacoes.cancelar_expedicao(db, _da_filial(db, Expedicao, id, ctx, "Expedição"), dados.motivo,
                                     ctx.usuario.id)
    db.commit()
    return _expedicao_out(db, e, True)


# ==== transferência entre filiais ======================================================

def _transferencia(db: Session, id: int, ctx: Contexto) -> Transferencia:
    t = db.get(Transferencia, id)
    if t is None or t.coligada_id != ctx.coligada.id or not (
            t.filial_origem_id in ctx.filiais_ids or t.filial_destino_id in ctx.filiais_ids):
        raise HTTPException(404, "Transferência não encontrada")
    return t


def _exigir_lado(t: Transferencia, ctx: Contexto, destino: bool) -> None:
    filial = t.filial_destino_id if destino else t.filial_origem_id
    if filial not in ctx.filiais_ids:
        raise RegraNegocio(f"Selecione a filial de {'destino' if destino else 'origem'} para esta ação")


def _transferencia_out(db: Session, t: Transferencia, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    d = _col(t, local_origem=n.local(t.local_origem_id), local_destino=n.local(t.local_destino_id),
             transportadora=n.parceiro(t.transportadora_id),
             itens=[{**_col(i), "produto": n.produto(i.produto_id), "lote": n.lote(i.lote_id)} for i in t.itens])
    if detalhe:
        d["eventos"] = _eventos(db, "TRANSFERENCIA", t.id)
        c = db.get(Conferencia, t.conferencia_id) if t.conferencia_id else None
        d["conferencia"] = {"id": c.id, "numero": c.numero, "status": c.status} if c else None
    return d


@router.get("/transferencias")
def listar_transferencias(status: str | None = None, ctx: Contexto = Depends(perm(TRF, "consultar")),
                          db: Session = Depends(get_db)):
    st = select(Transferencia).where(Transferencia.coligada_id == ctx.coligada.id,
                                     Transferencia.filial_origem_id.in_(ctx.filiais_ids)
                                     | Transferencia.filial_destino_id.in_(ctx.filiais_ids))
    if status:
        st = st.where(Transferencia.status.in_(status.upper().split(",")))
    return [_transferencia_out(db, t) for t in db.scalars(st.order_by(Transferencia.id.desc()).limit(500))]


@router.get("/transferencias/{id}")
def obter_transferencia(id: int, ctx: Contexto = Depends(perm(TRF, "consultar")), db: Session = Depends(get_db)):
    return _transferencia_out(db, _transferencia(db, id, ctx), True)


@router.post("/transferencias", status_code=201)
def criar_transferencia(dados: TransferenciaIn, ctx: Contexto = Depends(perm(TRF, "incluir")),
                        db: Session = Depends(get_db)):
    t = operacoes.salvar_transferencia(db, ctx.coligada.id, ctx.filiais_ids, dados, ctx.usuario.id)
    db.commit()
    return _transferencia_out(db, t, True)


@router.put("/transferencias/{id}")
def alterar_transferencia(id: int, dados: TransferenciaIn, ctx: Contexto = Depends(perm(TRF, "alterar")),
                          db: Session = Depends(get_db)):
    t = _transferencia(db, id, ctx)
    operacoes.salvar_transferencia(db, ctx.coligada.id, ctx.filiais_ids, dados, ctx.usuario.id, t)
    db.commit()
    return _transferencia_out(db, t, True)


@router.post("/transferencias/{id}/autorizar")
def autorizar_transferencia(id: int, ctx: Contexto = Depends(perm(TRF, "autorizar")), db: Session = Depends(get_db)):
    t = _transferencia(db, id, ctx)
    _exigir_lado(t, ctx, destino=False)
    operacoes.autorizar_transferencia(db, t, ctx.usuario.id)
    db.commit()
    return _transferencia_out(db, t, True)


@router.post("/transferencias/{id}/expedir")
def expedir_transferencia(id: int, ctx: Contexto = Depends(perm(TRF, "expedir")), db: Session = Depends(get_db)):
    t = _transferencia(db, id, ctx)
    _exigir_lado(t, ctx, destino=False)
    operacoes.expedir_transferencia(db, t, ctx.usuario.id)
    db.commit()
    return _transferencia_out(db, t, True)


@router.post("/transferencias/{id}/receber")
def receber_transferencia(id: int, ctx: Contexto = Depends(perm(TRF, "receber")), db: Session = Depends(get_db)):
    t = _transferencia(db, id, ctx)
    _exigir_lado(t, ctx, destino=True)
    operacoes.receber_transferencia(db, t, ctx.usuario.id)
    db.commit()
    return _transferencia_out(db, t, True)


@router.post("/transferencias/{id}/cancelar")
def cancelar_transferencia(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(TRF, "cancelar")),
                           db: Session = Depends(get_db)):
    t = operacoes.cancelar_transferencia(db, _transferencia(db, id, ctx), dados.motivo, ctx.usuario.id)
    db.commit()
    return _transferencia_out(db, t, True)


# ==== inventário (ERP-0073) ============================================================

class GerarAjusteIn(BaseModel):
    motivo: str | None = Field(default=None, max_length=255)


def _inventario_out(db: Session, inv: Inventario, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    cega = inv.status in ("EM_CONTAGEM", "EM_RECONTAGEM")
    itens = []
    for i in inv.itens:
        d = {**_col(i), "produto": n.produto(i.produto_id), "endereco": n.endereco(i.endereco_id),
             "lote": n.lote(i.lote_id)}
        if cega:  # contagem cega
            d.update(qtd_sistema=None, contagem_1=None if inv.status == "EM_RECONTAGEM" else d["contagem_1"],
                     diferenca=None, divergencia_percentual=None)
        else:
            final = i.qtd_final if i.qtd_final is not None else i.contagem_1
            d["diferenca"] = (final - i.qtd_sistema) if final is not None else None
            d["divergencia_percentual"] = controle.divergencia_percentual(i, final) if final is not None else None
        itens.append(d)
    d = _col(inv, local=n.local(inv.local_id), itens=itens, cega=cega,
             itens_recontagem=sum(1 for i in inv.itens if i.requer_recontagem))
    if detalhe:
        d["eventos"] = _eventos(db, "INVENTARIO", inv.id)
    return d


@router.get("/inventarios")
def listar_inventarios(status: str | None = None, ctx: Contexto = Depends(perm(INV, "consultar")),
                       db: Session = Depends(get_db)):
    st = select(Inventario).where(Inventario.filial_id.in_(ctx.filiais_ids))
    if status:
        st = st.where(Inventario.status.in_(status.upper().split(",")))
    return [_inventario_out(db, i) for i in db.scalars(st.order_by(Inventario.id.desc()).limit(300))]


@router.get("/inventarios/{id}")
def obter_inventario(id: int, ctx: Contexto = Depends(perm(INV, "consultar")), db: Session = Depends(get_db)):
    return _inventario_out(db, _da_filial(db, Inventario, id, ctx, "Inventário"), True)


@router.post("/inventarios", status_code=201)
def criar_inventario(dados: InventarioIn, ctx: Contexto = Depends(perm(INV, "incluir")),
                     db: Session = Depends(get_db)):
    i = controle.salvar_inventario(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _inventario_out(db, i, True)


@router.put("/inventarios/{id}")
def alterar_inventario(id: int, dados: InventarioIn, ctx: Contexto = Depends(perm(INV, "alterar")),
                       db: Session = Depends(get_db)):
    i = _da_filial(db, Inventario, id, ctx, "Inventário")
    controle.salvar_inventario(db, _filial(db, i), dados, ctx.usuario.id, i)
    db.commit()
    return _inventario_out(db, i, True)


@router.post("/inventarios/{id}/iniciar")
def iniciar_inventario(id: int, ctx: Contexto = Depends(perm(INV, "contar")), db: Session = Depends(get_db)):
    i = controle.iniciar_inventario(db, _da_filial(db, Inventario, id, ctx, "Inventário"), ctx.usuario.id)
    db.commit()
    return _inventario_out(db, i, True)


@router.post("/inventarios/{id}/contagens")
def contar_inventario(id: int, dados: ContagensInventarioIn, ctx: Contexto = Depends(perm(INV, "contar")),
                      db: Session = Depends(get_db)):
    i = controle.contar_inventario(db, _da_filial(db, Inventario, id, ctx, "Inventário"), dados, ctx.usuario.id)
    db.commit()
    return _inventario_out(db, i, True)


@router.post("/inventarios/{id}/encerrar-contagem")
def encerrar_inventario(id: int, ctx: Contexto = Depends(perm(INV, "encerrar")), db: Session = Depends(get_db)):
    i = controle.encerrar_contagem(db, _da_filial(db, Inventario, id, ctx, "Inventário"), ctx.usuario.id)
    db.commit()
    return _inventario_out(db, i, True)


@router.post("/inventarios/{id}/ajuste")
def gerar_ajuste(id: int, dados: GerarAjusteIn, ctx: Contexto = Depends(perm(INV, "encerrar")),
                 db: Session = Depends(get_db)):
    i = _da_filial(db, Inventario, id, ctx, "Inventário")
    aj = controle.gerar_ajuste(db, i, dados.motivo, ctx.usuario.id)
    db.commit()
    return {"inventario": _inventario_out(db, i, True), "ajuste": _ajuste_out(db, aj) if aj else None}


@router.post("/inventarios/{id}/cancelar")
def cancelar_inventario(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(INV, "cancelar")),
                        db: Session = Depends(get_db)):
    i = controle.cancelar_inventario(db, _da_filial(db, Inventario, id, ctx, "Inventário"), dados.motivo,
                                     ctx.usuario.id)
    db.commit()
    return _inventario_out(db, i, True)


# ==== ajuste de inventário (ERP-0074) ==================================================

def _ajuste_out(db: Session, a: AjusteInventario, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    inv = db.get(Inventario, a.inventario_id) if a.inventario_id else None
    d = _col(a, local=n.local(a.local_id), contagem_origem=f"Inventário {inv.numero}" if inv else None,
             itens=[{**_col(i), "produto": n.produto(i.produto_id), "lote": n.lote(i.lote_id),
                     "endereco": n.endereco(i.endereco_id)} for i in a.itens])
    if detalhe:
        d["eventos"] = _eventos(db, "AJUSTE", a.id)
    return d


@router.get("/ajustes")
def listar_ajustes(status: str | None = None, ctx: Contexto = Depends(perm(AJU, "consultar")),
                   db: Session = Depends(get_db)):
    st = select(AjusteInventario).where(AjusteInventario.filial_id.in_(ctx.filiais_ids))
    if status:
        st = st.where(AjusteInventario.status.in_(status.upper().split(",")))
    return [_ajuste_out(db, a) for a in db.scalars(st.order_by(AjusteInventario.id.desc()).limit(500))]


@router.get("/ajustes/{id}")
def obter_ajuste(id: int, ctx: Contexto = Depends(perm(AJU, "consultar")), db: Session = Depends(get_db)):
    return _ajuste_out(db, _da_filial(db, AjusteInventario, id, ctx, "Ajuste"), True)


@router.post("/ajustes", status_code=201)
def criar_ajuste(dados: AjusteIn, ctx: Contexto = Depends(perm(AJU, "incluir")), db: Session = Depends(get_db)):
    a = controle.salvar_ajuste(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _ajuste_out(db, a, True)


@router.put("/ajustes/{id}")
def alterar_ajuste(id: int, dados: AjusteIn, ctx: Contexto = Depends(perm(AJU, "alterar")),
                   db: Session = Depends(get_db)):
    a = _da_filial(db, AjusteInventario, id, ctx, "Ajuste")
    controle.salvar_ajuste(db, _filial(db, a), dados, ctx.usuario.id, a)
    db.commit()
    return _ajuste_out(db, a, True)


@router.post("/ajustes/{id}/submeter")
def submeter_ajuste(id: int, ctx: Contexto = Depends(perm(AJU, "incluir")), db: Session = Depends(get_db)):
    a = controle.submeter_ajuste(db, _da_filial(db, AjusteInventario, id, ctx, "Ajuste"), ctx.usuario.id)
    db.commit()
    return _ajuste_out(db, a, True)


@router.post("/ajustes/{id}/decidir")
def decidir_ajuste(id: int, dados: DecisaoIn, ctx: Contexto = Depends(perm(AJU, "aprovar")),
                   db: Session = Depends(get_db)):
    a = controle.decidir_ajuste(db, _da_filial(db, AjusteInventario, id, ctx, "Ajuste"), dados.aprovar,
                                dados.parecer, ctx.usuario.id)
    db.commit()
    return _ajuste_out(db, a, True)


# ==== qualidade de recebimento (ERP-0077) ==============================================

class InspecaoAltIn(BaseModel):
    amostra: float = Field(gt=0)
    responsavel_id: int | None = None


@router.get("/planos-inspecao")
def listar_planos(ctx: Contexto = Depends(perm(QUAL, "consultar")), db: Session = Depends(get_db)):
    return [_col(p, "criterios") for p in db.scalars(select(PlanoInspecao).where(
        PlanoInspecao.coligada_id == ctx.coligada.id).order_by(PlanoInspecao.codigo))]


@router.get("/planos-inspecao/{id}")
def obter_plano(id: int, ctx: Contexto = Depends(perm(QUAL, "consultar")), db: Session = Depends(get_db)):
    return _col(_da_coligada(db, PlanoInspecao, id, ctx, "Plano de inspeção"), "criterios")


@router.post("/planos-inspecao", status_code=201)
def criar_plano(dados: PlanoInspecaoIn, ctx: Contexto = Depends(perm(QUAL, "incluir")),
                db: Session = Depends(get_db)):
    p = controle.salvar_plano(db, ctx.coligada.id, dados)
    db.commit()
    return _col(p, "criterios")


@router.put("/planos-inspecao/{id}")
def alterar_plano(id: int, dados: PlanoInspecaoIn, ctx: Contexto = Depends(perm(QUAL, "alterar")),
                  db: Session = Depends(get_db)):
    p = controle.salvar_plano(db, ctx.coligada.id, dados, _da_coligada(db, PlanoInspecao, id, ctx, "Plano"))
    db.commit()
    return _col(p, "criterios")


def _inspecao_out(db: Session, i: Inspecao, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    lote = db.get(Lote, i.lote_id)
    plano = db.get(PlanoInspecao, i.plano_id) if i.plano_id else None
    d = _col(i, "ensaios", lote=lote.numero, lote_status=lote.status, produto=n.produto(lote.produto_id),
             plano=f"{plano.codigo} - {plano.descricao}" if plano else None)
    if detalhe:
        d["eventos"] = _eventos(db, "INSPECAO", i.id)
    return d


@router.get("/inspecoes")
def listar_inspecoes(status: str | None = None, ctx: Contexto = Depends(perm(QUAL, "consultar")),
                     db: Session = Depends(get_db)):
    st = select(Inspecao).where(Inspecao.filial_id.in_(ctx.filiais_ids))
    if status:
        st = st.where(Inspecao.status.in_(status.upper().split(",")))
    return [_inspecao_out(db, i) for i in db.scalars(st.order_by(Inspecao.id.desc()).limit(500))]


@router.get("/inspecoes/{id}")
def obter_inspecao(id: int, ctx: Contexto = Depends(perm(QUAL, "consultar")), db: Session = Depends(get_db)):
    return _inspecao_out(db, _da_filial(db, Inspecao, id, ctx, "Inspeção"), True)


@router.post("/inspecoes", status_code=201)
def criar_inspecao(dados: InspecaoIn, ctx: Contexto = Depends(perm(QUAL, "incluir")), db: Session = Depends(get_db)):
    i = controle.criar_inspecao(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _inspecao_out(db, i, True)


@router.put("/inspecoes/{id}")
def alterar_inspecao(id: int, dados: InspecaoAltIn, ctx: Contexto = Depends(perm(QUAL, "alterar")),
                     db: Session = Depends(get_db)):
    from decimal import Decimal
    i = _da_filial(db, Inspecao, id, ctx, "Inspeção")
    if i.status not in ("PENDENTE", "EM_ANALISE"):
        raise RegraNegocio(f"Inspeção {i.status.lower()} não pode ser alterada")
    amostra = Decimal(str(dados.amostra))
    if i.quantidade_lote and amostra > i.quantidade_lote:
        raise RegraNegocio("Amostra maior que a quantidade do lote")
    i.amostra, i.responsavel_id = amostra, dados.responsavel_id or i.responsavel_id
    db.commit()
    return _inspecao_out(db, i, True)


@router.post("/inspecoes/{id}/resultado")
def resultado_inspecao(id: int, dados: ResultadoInspecaoIn, ctx: Contexto = Depends(perm(QUAL, "inspecionar")),
                       db: Session = Depends(get_db)):
    i = controle.registrar_resultado(db, _da_filial(db, Inspecao, id, ctx, "Inspeção"), dados, ctx.usuario.id)
    db.commit()
    return _inspecao_out(db, i, True)


@router.post("/inspecoes/{id}/decidir")
def decidir_inspecao(id: int, dados: DecisaoInspecaoIn, ctx: Contexto = Depends(perm(QUAL, "decidir")),
                     db: Session = Depends(get_db)):
    i = controle.decidir_inspecao(db, _da_filial(db, Inspecao, id, ctx, "Inspeção"), dados.decisao,
                                  dados.justificativa, ctx.usuario.id)
    db.commit()
    return _inspecao_out(db, i, True)


# ==== reposição e MRP (ERP-0078) =======================================================

def _parametro_rep_out(db: Session, p: ParametroReposicao) -> dict:
    n = _Nomes(db)
    disponivel = estoque.quantidade_disponivel(db, p.produto_id, p.local_id)
    pendente = controle.pendente_compra(db, p.filial_id, p.produto_id)
    demanda = controle._consumo_diario(db, p.produto_id, p.local_id) * p.lead_time_dias
    ponto = p.ponto_pedido if p.ponto_pedido is not None else max(p.estoque_minimo, p.estoque_seguranca + demanda)
    return _col(p, produto=n.produto(p.produto_id), local=n.local(p.local_id), disponivel=disponivel,
                pedido_pendente=pendente, demanda_prevista=round(float(demanda), 4), ponto_efetivo=ponto,
                sugestao_compra=max(0, p.estoque_maximo - disponivel - pendente)
                if disponivel + pendente <= ponto else 0)


@router.get("/reposicao/parametros")
def listar_parametros_rep(ctx: Contexto = Depends(perm(REP, "consultar")), db: Session = Depends(get_db)):
    return [_parametro_rep_out(db, p) for p in db.scalars(select(ParametroReposicao).where(
        ParametroReposicao.filial_id.in_(ctx.filiais_ids)).order_by(ParametroReposicao.id))]


@router.get("/reposicao/parametros/{id}")
def obter_parametro_rep(id: int, ctx: Contexto = Depends(perm(REP, "consultar")), db: Session = Depends(get_db)):
    return _parametro_rep_out(db, _da_filial(db, ParametroReposicao, id, ctx, "Política de reposição"))


@router.post("/reposicao/parametros", status_code=201)
def criar_parametro_rep(dados: ParametroReposicaoIn, ctx: Contexto = Depends(perm(REP, "incluir")),
                        db: Session = Depends(get_db)):
    p = controle.salvar_parametro_reposicao(db, ctx.exigir_filial(), dados)
    db.commit()
    return _parametro_rep_out(db, p)


@router.put("/reposicao/parametros/{id}")
def alterar_parametro_rep(id: int, dados: ParametroReposicaoIn, ctx: Contexto = Depends(perm(REP, "alterar")),
                          db: Session = Depends(get_db)):
    p = _da_filial(db, ParametroReposicao, id, ctx, "Política de reposição")
    controle.salvar_parametro_reposicao(db, _filial(db, p), dados, p)
    db.commit()
    return _parametro_rep_out(db, p)


@router.post("/reposicao/calcular")
def calcular_reposicao(ctx: Contexto = Depends(perm(REP, "calcular")), db: Session = Depends(get_db)):
    controle.calcular_reposicao(db, ctx.exigir_filial(), ctx.usuario.id)
    db.commit()
    return listar_sugestoes("PENDENTE", ctx, db)


def _sugestao_out(n: _Nomes, s: SugestaoReposicao) -> dict:
    return _col(s, produto=n.produto(s.produto_id), local=n.local(s.local_id))


@router.get("/reposicao/sugestoes")
def listar_sugestoes(status: str | None = None, ctx: Contexto = Depends(perm(REP, "consultar")),
                     db: Session = Depends(get_db)):
    st = select(SugestaoReposicao).where(SugestaoReposicao.filial_id.in_(ctx.filiais_ids))
    if status:
        st = st.where(SugestaoReposicao.status.in_(status.upper().split(",")))
    n = _Nomes(db)
    return [_sugestao_out(n, s) for s in db.scalars(st.order_by(SugestaoReposicao.id.desc()).limit(500))]


@router.post("/reposicao/requisicao", status_code=201)
def gerar_requisicao(dados: GerarRequisicaoIn, ctx: Contexto = Depends(perm(REP, "requisitar")),
                     db: Session = Depends(get_db)):
    req = controle.gerar_requisicao_compra(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return {"requisicao_id": req.id, "numero": req.numero, "status": req.status,
            "valor_estimado": req.valor_estimado}


@router.post("/reposicao/sugestoes/{id}/descartar")
def descartar_sugestao(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(REP, "requisitar")),
                       db: Session = Depends(get_db)):
    s = _da_filial(db, SugestaoReposicao, id, ctx, "Sugestão")
    if s.status != "PENDENTE":
        raise RegraNegocio(f"Sugestão {s.status.lower()} não pode ser descartada")
    s.status, s.motivo = "DESCARTADA", dados.motivo
    db.commit()
    return _sugestao_out(_Nomes(db), s)


# ==== valorização e reavaliação (ERP-0079) =============================================

@router.get("/valorizacao")
def valorizacao(produto_id: int, local_id: int, ctx: Contexto = Depends(perm(VAL, "consultar")),
                db: Session = Depends(get_db)):
    local = db.get(LocalEstoque, local_id)
    if local is None or local.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Local não encontrado")
    n = _Nomes(db)
    d = controle.valorizacao(db, produto_id, local_id)
    d["produto"], d["local"] = n.produto(produto_id), n.local(local_id)
    d["reavaliacoes"] = [_col(r) for r in db.scalars(select(Reavaliacao).where(
        Reavaliacao.produto_id == produto_id, Reavaliacao.local_id == local_id).order_by(Reavaliacao.id.desc()))]
    return d


def _reavaliacao_out(db: Session, r: Reavaliacao, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    d = _col(r, produto=n.produto(r.produto_id), local=n.local(r.local_id))
    if detalhe:
        d["eventos"] = _eventos(db, "REAVALIACAO", r.id)
    return d


@router.get("/reavaliacoes")
def listar_reavaliacoes(status: str | None = None, ctx: Contexto = Depends(perm(VAL, "consultar")),
                        db: Session = Depends(get_db)):
    st = select(Reavaliacao).where(Reavaliacao.filial_id.in_(ctx.filiais_ids))
    if status:
        st = st.where(Reavaliacao.status.in_(status.upper().split(",")))
    return [_reavaliacao_out(db, r) for r in db.scalars(st.order_by(Reavaliacao.id.desc()).limit(500))]


@router.get("/reavaliacoes/{id}")
def obter_reavaliacao(id: int, ctx: Contexto = Depends(perm(VAL, "consultar")), db: Session = Depends(get_db)):
    return _reavaliacao_out(db, _da_filial(db, Reavaliacao, id, ctx, "Reavaliação"), True)


@router.post("/reavaliacoes", status_code=201)
def criar_reavaliacao(dados: ReavaliacaoIn, ctx: Contexto = Depends(perm(VAL, "incluir")),
                      db: Session = Depends(get_db)):
    r = controle.criar_reavaliacao(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _reavaliacao_out(db, r, True)


@router.put("/reavaliacoes/{id}")
def alterar_reavaliacao(id: int, dados: ReavaliacaoIn, ctx: Contexto = Depends(perm(VAL, "alterar")),
                        db: Session = Depends(get_db)):
    r = _da_filial(db, Reavaliacao, id, ctx, "Reavaliação")
    if r.status != "EM_APROVACAO":
        raise RegraNegocio(f"Reavaliação {r.status.lower()} não pode ser alterada")
    if r.solicitante_id != ctx.usuario.id:
        raise RegraNegocio("Só o solicitante altera a reavaliação em aprovação")
    if (dados.produto_id, dados.local_id) != (r.produto_id, r.local_id):
        raise RegraNegocio("Produto e local da reavaliação não podem ser trocados")
    from app.common import q
    r.custo_recalculado = q(dados.custo_recalculado, 4)
    r.valor_diferenca = q(r.quantidade * (r.custo_recalculado - r.custo_medio_anterior))
    r.conta_contrapartida_id = wms.validar_conta(db, dados.conta_contrapartida_id, ctx.coligada.id, "reavaliação")
    r.competencia, r.motivo = dados.competencia or r.competencia, dados.motivo
    db.commit()
    return _reavaliacao_out(db, r, True)


@router.post("/reavaliacoes/{id}/decidir")
def decidir_reavaliacao(id: int, dados: DecisaoIn, ctx: Contexto = Depends(perm(VAL, "aprovar")),
                        db: Session = Depends(get_db)):
    r = controle.decidir_reavaliacao(db, _da_filial(db, Reavaliacao, id, ctx, "Reavaliação"), dados.aprovar,
                                     dados.parecer, ctx.usuario.id)
    db.commit()
    return _reavaliacao_out(db, r, True)


# ==== rotina agendada: expiração de reservas ============================================

def _rotina_expirar_reservas(db: Session) -> str:
    return f"{nucleo.expirar_reservas(db)} item(ns) de reserva expirado(s)"


def _registrar_rotina() -> None:
    from app import agendador
    agendador.ROTINAS.setdefault("expirar_reservas_estoque",
                                 ("Liberar reservas de estoque vencidas", _rotina_expirar_reservas))


_registrar_rotina()
_ = (ProdutoWms, Posicao, Query)  # tabelas importadas para o create_all
