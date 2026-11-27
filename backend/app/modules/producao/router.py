"""Rotas de Produção e MRP (Atlas ERP-0244 a ERP-0257), em `/api/producao/...`."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.cadastros.models import Produto
from app.modules.core.models import Filial, Usuario
from app.modules.estoque.models import LocalEstoque
from app.modules.producao import custeio, engenharia, execucao, planejamento
from app.modules.producao import service as svc
from app.modules.producao.models import (
    Apontamento, CentroTrabalho, CustoAdicional, CustoPadrao, EncerramentoOrdem, EntradaProducao, EventoProducao,
    ExecucaoMrp, FichaTecnica, InspecaoProcesso, OrdemProducao, Parada, PlanoMestre, RequisicaoMaterial, Retrabalho,
    Roteiro,
)
from app.modules.producao.schemas import (
    ApontamentoAlterarIn, ApontamentoIn, CentroIn, ConcluirRetrabalhoIn, ConverterIn, CustoAdicionalAlterarIn,
    CustoAdicionalIn, CustoPadraoIn, DecisaoIn, EncerramentoIn, EncerrarParadaIn, EntradaIn, EtapasResultadoIn, FichaIn,
    InspecaoIn, LiberarIn, MotivoIn, MrpIn, OrdemIn, ParadaIn, ParametrosIn, PlanejamentoIn, PlanoMestreIn, RateioIn,
    RegistrarInspecaoIn, RequisicaoIn, RetrabalhoIn, RoteiroIn, TratarParadaIn,
)
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/producao", tags=["Produção e MRP"])

(PAINEL, PARAM, CENTROS, FICHAS, ROTEIROS, CUSTEIO, MRP, MPS, ORDENS, REQ, APT, PAR, INSP, ENT, RET, ENC) = (
    "PRD_PAINEL", "PRD_PARAMETROS", "PRD_CENTROS", "PRD_FICHAS", "PRD_ROTEIROS", "PRD_CUSTEIO", "PRD_MRP", "PRD_MPS",
    "PRD_ORDENS", "PRD_REQUISICOES", "PRD_APONTAMENTOS", "PRD_PARADAS", "PRD_INSPECOES", "PRD_ENTRADAS",
    "PRD_RETRABALHO", "PRD_ENCERRAMENTO")


# ==== apoio ===============================================================================================

def _col(o, *rel: str, **extra) -> dict:
    d = {c.key: getattr(o, c.key) for c in o.__table__.columns}
    for r in rel:
        d[r] = [_col(x) for x in getattr(o, r)]
    d.update(extra)
    return d


class _Nomes:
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
        return self._get(LocalEstoque, id_, lambda x: f"{x.codigo} - {x.descricao}")

    def centro(self, id_):
        return self._get(CentroTrabalho, id_, lambda c: f"{c.codigo} - {c.descricao}")

    def ordem(self, id_):
        return self._get(OrdemProducao, id_, lambda o: o.numero)

    def usuario(self, id_):
        return self._get(Usuario, id_, lambda u: u.nome)


def _eventos(db: Session, tipo: str, id_: int) -> list[dict]:
    return [_col(e) for e in db.scalars(select(EventoProducao).where(
        EventoProducao.documento_tipo == tipo, EventoProducao.documento_id == id_).order_by(EventoProducao.id))]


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


def _lista(db: Session, modelo, ctx: Contexto, *, status: str | None = None, ordem_id: int | None = None,
           campo_status: str = "status", ordem=None):
    st = select(modelo).where(modelo.filial_id.in_(ctx.filiais_ids))
    if status:
        st = st.where(getattr(modelo, campo_status).in_(status.upper().split(",")))
    if ordem_id:
        st = st.where(modelo.ordem_id == ordem_id)
    return db.scalars(st.order_by(ordem if ordem is not None else modelo.id.desc()).limit(500))


# ==== painel e parâmetros (ERP-0244) ======================================================================

@router.get("/painel")
def painel(inicio: date | None = None, fim: date | None = None, ctx: Contexto = Depends(perm(PAINEL, "consultar")),
           db: Session = Depends(get_db)):
    hoje = date.today()
    inicio = inicio or hoje.replace(day=1)
    fim = fim or hoje
    if fim < inicio:
        raise HTTPException(422, "Fim do período anterior ao início")
    return custeio.painel(db, ctx.filiais_ids, ctx.coligada.id, inicio, fim)


@router.get("/parametros")
def ver_parametros(ctx: Contexto = Depends(perm(PARAM, "consultar")), db: Session = Depends(get_db)):
    p = svc.parametros(db, ctx.coligada.id)
    db.commit()
    return _col(p)


@router.put("/parametros")
def salvar_parametros(dados: ParametrosIn, ctx: Contexto = Depends(perm(PARAM, "alterar")),
                      db: Session = Depends(get_db)):
    p = svc.salvar_parametros(db, ctx.coligada.id, dados)
    db.commit()
    return _col(p)


# ==== centros de trabalho ================================================================================

def _centro_out(c: CentroTrabalho) -> dict:
    return _col(c, capacidade_diaria=engenharia.capacidade_diaria(c))


@router.get("/centros")
def listar_centros(ativo: bool | None = None, ctx: Contexto = Depends(perm(CENTROS, "consultar")),
                   db: Session = Depends(get_db)):
    st = select(CentroTrabalho).where(CentroTrabalho.filial_id.in_(ctx.filiais_ids))
    if ativo is not None:
        st = st.where(CentroTrabalho.ativo == ativo)
    return [_centro_out(c) for c in db.scalars(st.order_by(CentroTrabalho.codigo))]


@router.get("/centros/{id}")
def obter_centro(id: int, ctx: Contexto = Depends(perm(CENTROS, "consultar")), db: Session = Depends(get_db)):
    return _centro_out(_da_filial(db, CentroTrabalho, id, ctx, "Centro de trabalho"))


@router.post("/centros", status_code=201)
def criar_centro(dados: CentroIn, ctx: Contexto = Depends(perm(CENTROS, "incluir")), db: Session = Depends(get_db)):
    c = engenharia.salvar_centro(db, ctx.exigir_filial().id, dados)
    db.commit()
    return _centro_out(c)


@router.put("/centros/{id}")
def alterar_centro(id: int, dados: CentroIn, ctx: Contexto = Depends(perm(CENTROS, "alterar")),
                   db: Session = Depends(get_db)):
    c = _da_filial(db, CentroTrabalho, id, ctx, "Centro de trabalho")
    c = engenharia.salvar_centro(db, c.filial_id, dados, c)
    db.commit()
    return _centro_out(c)


# ==== ficha técnica (ERP-0245) ===========================================================================

def _ficha_out(db: Session, f: FichaTecnica, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    d = _col(f, produto=n.produto(f.produto_id),
             itens=[_col(i, componente=n.produto(i.componente_id), substituto=n.produto(i.substituto_id)) for i in f.itens])
    if detalhe:
        d["explosao"] = engenharia.explodir(db, f.coligada_id, f, f.quantidade_base, f.validade_inicio)
        d["versoes"] = [{"id": v.id, "versao": v.versao, "status": v.status} for v in db.scalars(
            select(FichaTecnica).where(FichaTecnica.coligada_id == f.coligada_id,
                                       FichaTecnica.produto_id == f.produto_id).order_by(FichaTecnica.versao))]
        d["eventos"] = _eventos(db, "FICHA", f.id)
    return d


@router.get("/fichas")
def listar_fichas(produto_id: int | None = None, status: str | None = None,
                  ctx: Contexto = Depends(perm(FICHAS, "consultar")), db: Session = Depends(get_db)):
    st = select(FichaTecnica).where(FichaTecnica.coligada_id == ctx.coligada.id)
    if produto_id:
        st = st.where(FichaTecnica.produto_id == produto_id)
    if status:
        st = st.where(FichaTecnica.status.in_(status.upper().split(",")))
    return [_ficha_out(db, f) for f in db.scalars(st.order_by(FichaTecnica.produto_id, FichaTecnica.versao))]


@router.get("/fichas/{id}")
def obter_ficha(id: int, ctx: Contexto = Depends(perm(FICHAS, "consultar")), db: Session = Depends(get_db)):
    return _ficha_out(db, _da_coligada(db, FichaTecnica, id, ctx, "Ficha técnica"), True)


@router.post("/fichas", status_code=201)
def criar_ficha(dados: FichaIn, ctx: Contexto = Depends(perm(FICHAS, "incluir")), db: Session = Depends(get_db)):
    f = engenharia.salvar_ficha(db, ctx.coligada.id, dados)
    db.commit()
    return _ficha_out(db, f, True)


@router.put("/fichas/{id}")
def alterar_ficha(id: int, dados: FichaIn, ctx: Contexto = Depends(perm(FICHAS, "alterar")),
                  db: Session = Depends(get_db)):
    f = engenharia.salvar_ficha(db, ctx.coligada.id, dados, _da_coligada(db, FichaTecnica, id, ctx, "Ficha técnica"))
    db.commit()
    return _ficha_out(db, f, True)


@router.delete("/fichas/{id}", status_code=204)
def excluir_ficha(id: int, ctx: Contexto = Depends(perm(FICHAS, "excluir")), db: Session = Depends(get_db)):
    engenharia.excluir_ficha(db, _da_coligada(db, FichaTecnica, id, ctx, "Ficha técnica"))
    db.commit()
    return Response(status_code=204)


@router.post("/fichas/{id}/ativar")
def ativar_ficha(id: int, ctx: Contexto = Depends(perm(FICHAS, "ativar")), db: Session = Depends(get_db)):
    f = engenharia.ativar_ficha(db, _da_coligada(db, FichaTecnica, id, ctx, "Ficha técnica"))
    db.commit()
    return _ficha_out(db, f, True)


@router.post("/fichas/{id}/obsoletar")
def obsoletar_ficha(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(FICHAS, "ativar")),
                    db: Session = Depends(get_db)):
    f = engenharia.obsoletar_ficha(db, _da_coligada(db, FichaTecnica, id, ctx, "Ficha técnica"), dados.motivo)
    db.commit()
    return _ficha_out(db, f, True)


@router.post("/fichas/{id}/nova-versao", status_code=201)
def nova_versao_ficha(id: int, ctx: Contexto = Depends(perm(FICHAS, "incluir")), db: Session = Depends(get_db)):
    f = engenharia.nova_versao_ficha(db, _da_coligada(db, FichaTecnica, id, ctx, "Ficha técnica"))
    db.commit()
    return _ficha_out(db, f, True)


# ==== roteiro de fabricação (ERP-0246) ===================================================================

def _roteiro_out(db: Session, r: Roteiro, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    d = _col(r, produto=n.produto(r.produto_id),
             operacoes=[_col(o, centro_trabalho=n.centro(o.centro_trabalho_id),
                             custo_hora=engenharia.custo_hora_operacao(db, o)) for o in r.operacoes])
    if detalhe:
        d["versoes"] = [{"id": v.id, "versao": v.versao, "status": v.status} for v in db.scalars(
            select(Roteiro).where(Roteiro.coligada_id == r.coligada_id,
                                  Roteiro.produto_id == r.produto_id).order_by(Roteiro.versao))]
        d["eventos"] = _eventos(db, "ROTEIRO", r.id)
    return d


@router.get("/roteiros")
def listar_roteiros(produto_id: int | None = None, status: str | None = None,
                    ctx: Contexto = Depends(perm(ROTEIROS, "consultar")), db: Session = Depends(get_db)):
    st = select(Roteiro).where(Roteiro.coligada_id == ctx.coligada.id)
    if produto_id:
        st = st.where(Roteiro.produto_id == produto_id)
    if status:
        st = st.where(Roteiro.status.in_(status.upper().split(",")))
    return [_roteiro_out(db, r) for r in db.scalars(st.order_by(Roteiro.produto_id, Roteiro.versao))]


@router.get("/roteiros/{id}")
def obter_roteiro(id: int, ctx: Contexto = Depends(perm(ROTEIROS, "consultar")), db: Session = Depends(get_db)):
    return _roteiro_out(db, _da_coligada(db, Roteiro, id, ctx, "Roteiro"), True)


@router.post("/roteiros", status_code=201)
def criar_roteiro(dados: RoteiroIn, ctx: Contexto = Depends(perm(ROTEIROS, "incluir")), db: Session = Depends(get_db)):
    r = engenharia.salvar_roteiro(db, ctx.coligada.id, dados)
    db.commit()
    return _roteiro_out(db, r, True)


@router.put("/roteiros/{id}")
def alterar_roteiro(id: int, dados: RoteiroIn, ctx: Contexto = Depends(perm(ROTEIROS, "alterar")),
                    db: Session = Depends(get_db)):
    r = engenharia.salvar_roteiro(db, ctx.coligada.id, dados, _da_coligada(db, Roteiro, id, ctx, "Roteiro"))
    db.commit()
    return _roteiro_out(db, r, True)


@router.delete("/roteiros/{id}", status_code=204)
def excluir_roteiro(id: int, ctx: Contexto = Depends(perm(ROTEIROS, "excluir")), db: Session = Depends(get_db)):
    engenharia.excluir_roteiro(db, _da_coligada(db, Roteiro, id, ctx, "Roteiro"))
    db.commit()
    return Response(status_code=204)


@router.post("/roteiros/{id}/ativar")
def ativar_roteiro(id: int, ctx: Contexto = Depends(perm(ROTEIROS, "ativar")), db: Session = Depends(get_db)):
    r = engenharia.ativar_roteiro(db, _da_coligada(db, Roteiro, id, ctx, "Roteiro"))
    db.commit()
    return _roteiro_out(db, r, True)


@router.post("/roteiros/{id}/obsoletar")
def obsoletar_roteiro(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(ROTEIROS, "ativar")),
                      db: Session = Depends(get_db)):
    r = engenharia.obsoletar_roteiro(db, _da_coligada(db, Roteiro, id, ctx, "Roteiro"), dados.motivo)
    db.commit()
    return _roteiro_out(db, r, True)


@router.post("/roteiros/{id}/nova-versao", status_code=201)
def nova_versao_roteiro(id: int, ctx: Contexto = Depends(perm(ROTEIROS, "incluir")), db: Session = Depends(get_db)):
    r = engenharia.nova_versao_roteiro(db, _da_coligada(db, Roteiro, id, ctx, "Roteiro"))
    db.commit()
    return _roteiro_out(db, r, True)


# ==== custo padrão e custeio industrial (ERP-0255) ========================================================

def _custo_padrao_out(db: Session, cp: CustoPadrao, detalhe: bool = False) -> dict:
    import json
    n = _Nomes(db)
    d = _col(cp, produto=n.produto(cp.produto_id), aprovado_por_nome=n.usuario(cp.aprovado_por))
    d["detalhes"] = json.loads(cp.detalhes) if cp.detalhes else None
    if detalhe:
        d["eventos"] = _eventos(db, "CUSTO_PADRAO", cp.id)
    return d


@router.get("/rollup")
def simular_rollup(produto_id: int, local_id: int | None = None, ctx: Contexto = Depends(perm(CUSTEIO, "consultar")),
                   db: Session = Depends(get_db)):
    svc.produto_valido(db, produto_id, ctx.coligada.id)
    return engenharia.rollup(db, ctx.coligada.id, produto_id, local_id)


@router.get("/custos-padrao")
def listar_custos_padrao(produto_id: int | None = None, status: str | None = None,
                         ctx: Contexto = Depends(perm(CUSTEIO, "consultar")), db: Session = Depends(get_db)):
    st = select(CustoPadrao).where(CustoPadrao.coligada_id == ctx.coligada.id)
    if produto_id:
        st = st.where(CustoPadrao.produto_id == produto_id)
    if status:
        st = st.where(CustoPadrao.status.in_(status.upper().split(",")))
    return [_custo_padrao_out(db, c) for c in db.scalars(st.order_by(CustoPadrao.id.desc()).limit(500))]


@router.get("/custos-padrao/{id}")
def obter_custo_padrao(id: int, ctx: Contexto = Depends(perm(CUSTEIO, "consultar")), db: Session = Depends(get_db)):
    return _custo_padrao_out(db, _da_coligada(db, CustoPadrao, id, ctx, "Custo padrão"), True)


@router.post("/custos-padrao", status_code=201)
def calcular_custo_padrao(dados: CustoPadraoIn, ctx: Contexto = Depends(perm(CUSTEIO, "incluir")),
                          db: Session = Depends(get_db)):
    cp = engenharia.calcular_custo_padrao(db, ctx.coligada.id, dados)
    db.commit()
    return _custo_padrao_out(db, cp, True)


@router.put("/custos-padrao/{id}")
def recalcular_custo_padrao(id: int, dados: CustoPadraoIn, ctx: Contexto = Depends(perm(CUSTEIO, "alterar")),
                            db: Session = Depends(get_db)):
    cp = engenharia.calcular_custo_padrao(db, ctx.coligada.id, dados,
                                          _da_coligada(db, CustoPadrao, id, ctx, "Custo padrão"))
    db.commit()
    return _custo_padrao_out(db, cp, True)


@router.post("/custos-padrao/{id}/aprovar")
def aprovar_custo_padrao(id: int, ctx: Contexto = Depends(perm(CUSTEIO, "aprovar")), db: Session = Depends(get_db)):
    cp = engenharia.aprovar_custo_padrao(db, _da_coligada(db, CustoPadrao, id, ctx, "Custo padrão"), ctx.usuario.id)
    db.commit()
    return _custo_padrao_out(db, cp, True)


def _custo_out(db: Session, c: CustoAdicional, detalhe: bool = False) -> dict:
    d = _col(c, ordem_numero=_Nomes(db).ordem(c.ordem_id))
    if detalhe:
        d["eventos"] = _eventos(db, "CUSTO", c.id)
    return d


@router.get("/custos")
def listar_custos(ordem_id: int | None = None, status: str | None = None,
                  ctx: Contexto = Depends(perm(CUSTEIO, "consultar")), db: Session = Depends(get_db)):
    return [_custo_out(db, c) for c in _lista(db, CustoAdicional, ctx, status=status, ordem_id=ordem_id)]


@router.get("/custos/{id}")
def obter_custo(id: int, ctx: Contexto = Depends(perm(CUSTEIO, "consultar")), db: Session = Depends(get_db)):
    return _custo_out(db, _da_filial(db, CustoAdicional, id, ctx, "Custo adicional"), True)


@router.post("/custos", status_code=201)
def lancar_custo(dados: CustoAdicionalIn, ctx: Contexto = Depends(perm(CUSTEIO, "incluir")),
                 db: Session = Depends(get_db)):
    c = custeio.lancar_custo_adicional(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _custo_out(db, c, True)


@router.post("/custos/rateio", status_code=201)
def ratear_custo(dados: RateioIn, ctx: Contexto = Depends(perm(CUSTEIO, "incluir")), db: Session = Depends(get_db)):
    linhas = custeio.ratear_custo(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return [_custo_out(db, c) for c in linhas]


@router.put("/custos/{id}")
def alterar_custo(id: int, dados: CustoAdicionalAlterarIn, ctx: Contexto = Depends(perm(CUSTEIO, "alterar")),
                  db: Session = Depends(get_db)):
    c = custeio.alterar_custo_adicional(db, _da_filial(db, CustoAdicional, id, ctx, "Custo adicional"), dados,
                                        ctx.usuario.id)
    db.commit()
    return _custo_out(db, c, True)


@router.post("/custos/{id}/estornar")
def estornar_custo(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(CUSTEIO, "estornar")),
                   db: Session = Depends(get_db)):
    c = custeio.estornar_custo_adicional(db, _da_filial(db, CustoAdicional, id, ctx, "Custo adicional"), dados.motivo,
                                         ctx.usuario.id)
    db.commit()
    return _custo_out(db, c, True)


# ==== planejamento: parâmetros, MPS (ERP-0248) e MRP (ERP-0247) ==========================================

@router.get("/planejamento/{produto_id}")
def ver_planejamento(produto_id: int, ctx: Contexto = Depends(perm(MRP, "consultar")), db: Session = Depends(get_db)):
    svc.produto_valido(db, produto_id, ctx.coligada.id)
    p = planejamento.parametro_planejamento(db, ctx.coligada.id, produto_id)
    db.commit()
    return _col(p, produto=_Nomes(db).produto(produto_id))


@router.put("/planejamento/{produto_id}")
def salvar_planejamento(produto_id: int, dados: PlanejamentoIn, ctx: Contexto = Depends(perm(MRP, "alterar")),
                        db: Session = Depends(get_db)):
    svc.produto_valido(db, produto_id, ctx.coligada.id)
    p = planejamento.salvar_planejamento(db, ctx.coligada.id, produto_id, dados)
    db.commit()
    return _col(p, produto=_Nomes(db).produto(produto_id))


def _mps_out(db: Session, m: PlanoMestre, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    d = _col(m, "semanas", produto=n.produto(m.produto_id), local=n.local(m.local_id),
             centro_gargalo=n.centro(m.centro_gargalo_id))
    if detalhe:
        d["realizado"] = {str(s.semana): planejamento.realizado_semana(db, m, s.semana) for s in m.semanas}
        d["eventos"] = _eventos(db, "MPS", m.id)
    return d


@router.get("/mps")
def listar_mps(status: str | None = None, ctx: Contexto = Depends(perm(MPS, "consultar")), db: Session = Depends(get_db)):
    return [_mps_out(db, m) for m in _lista(db, PlanoMestre, ctx, status=status)]


@router.get("/mps/{id}")
def obter_mps(id: int, ctx: Contexto = Depends(perm(MPS, "consultar")), db: Session = Depends(get_db)):
    return _mps_out(db, _da_filial(db, PlanoMestre, id, ctx, "Plano mestre"), True)


@router.post("/mps", status_code=201)
def criar_mps(dados: PlanoMestreIn, ctx: Contexto = Depends(perm(MPS, "incluir")), db: Session = Depends(get_db)):
    m = planejamento.salvar_mps(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _mps_out(db, m, True)


@router.put("/mps/{id}")
def alterar_mps(id: int, dados: PlanoMestreIn, ctx: Contexto = Depends(perm(MPS, "alterar")),
                db: Session = Depends(get_db)):
    m = _da_filial(db, PlanoMestre, id, ctx, "Plano mestre")
    m = planejamento.salvar_mps(db, _filial(db, m), dados, ctx.usuario.id, m)
    db.commit()
    return _mps_out(db, m, True)


@router.post("/mps/{id}/firmar")
def firmar_mps(id: int, ctx: Contexto = Depends(perm(MPS, "firmar")), db: Session = Depends(get_db)):
    m = planejamento.firmar_mps(db, _da_filial(db, PlanoMestre, id, ctx, "Plano mestre"), ctx.usuario.id)
    db.commit()
    return _mps_out(db, m, True)


@router.post("/mps/{id}/encerrar")
def encerrar_mps(id: int, ctx: Contexto = Depends(perm(MPS, "encerrar")), db: Session = Depends(get_db)):
    m = planejamento.encerrar_mps(db, _da_filial(db, PlanoMestre, id, ctx, "Plano mestre"), ctx.usuario.id)
    db.commit()
    return _mps_out(db, m, True)


@router.post("/mps/{id}/cancelar")
def cancelar_mps(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(MPS, "cancelar")),
                 db: Session = Depends(get_db)):
    m = planejamento.cancelar_mps(db, _da_filial(db, PlanoMestre, id, ctx, "Plano mestre"), dados.motivo,
                                  ctx.usuario.id)
    db.commit()
    return _mps_out(db, m, True)


def _mrp_out(db: Session, m: ExecucaoMrp, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    d = _col(m, local=n.local(m.local_id), usuario=n.usuario(m.usuario_id),
             sugeridas=sum(1 for r in m.recomendacoes if r.status == "SUGERIDA"),
             atrasadas=sum(1 for r in m.recomendacoes if r.atrasada and r.status == "SUGERIDA"))
    if detalhe:
        d["demandas"] = [_col(x, produto=n.produto(x.produto_id)) for x in m.demandas]
        d["recomendacoes"] = [_col(r, produto=n.produto(r.produto_id), ordem_numero=n.ordem(r.ordem_id))
                              for r in m.recomendacoes]
        d["eventos"] = _eventos(db, "MRP", m.id)
    return d


@router.get("/mrp")
def listar_mrp(status: str | None = None, ctx: Contexto = Depends(perm(MRP, "consultar")), db: Session = Depends(get_db)):
    return [_mrp_out(db, m) for m in _lista(db, ExecucaoMrp, ctx, status=status)]


@router.get("/mrp/{id}")
def obter_mrp(id: int, ctx: Contexto = Depends(perm(MRP, "consultar")), db: Session = Depends(get_db)):
    return _mrp_out(db, _da_filial(db, ExecucaoMrp, id, ctx, "Execução do MRP"), True)


@router.post("/mrp", status_code=201)
def calcular_mrp(dados: MrpIn, ctx: Contexto = Depends(perm(MRP, "calcular")), db: Session = Depends(get_db)):
    m = planejamento.calcular_mrp(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _mrp_out(db, m, True)


@router.put("/mrp/{id}")
def recalcular_mrp(id: int, dados: MrpIn, ctx: Contexto = Depends(perm(MRP, "calcular")), db: Session = Depends(get_db)):
    m = _da_filial(db, ExecucaoMrp, id, ctx, "Execução do MRP")
    m = planejamento.calcular_mrp(db, _filial(db, m), dados, ctx.usuario.id, m)
    db.commit()
    return _mrp_out(db, m, True)


@router.post("/mrp/{id}/converter")
def converter_mrp(id: int, dados: ConverterIn, ctx: Contexto = Depends(perm(MRP, "converter")),
                  db: Session = Depends(get_db)):
    m = _da_filial(db, ExecucaoMrp, id, ctx, "Execução do MRP")
    m = planejamento.converter_mrp(db, _filial(db, m), m, dados, ctx.usuario.id)
    db.commit()
    return _mrp_out(db, m, True)


@router.post("/mrp/{id}/recomendacoes/{rec_id}/descartar")
def descartar_recomendacao(id: int, rec_id: int, ctx: Contexto = Depends(perm(MRP, "converter")),
                           db: Session = Depends(get_db)):
    m = planejamento.descartar_recomendacao(db, _da_filial(db, ExecucaoMrp, id, ctx, "Execução do MRP"), rec_id,
                                            ctx.usuario.id)
    db.commit()
    return _mrp_out(db, m, True)


@router.post("/mrp/{id}/cancelar")
def cancelar_mrp(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(MRP, "cancelar")),
                 db: Session = Depends(get_db)):
    m = planejamento.cancelar_mrp(db, _da_filial(db, ExecucaoMrp, id, ctx, "Execução do MRP"), dados.motivo,
                                  ctx.usuario.id)
    db.commit()
    return _mrp_out(db, m, True)


# ==== ordem de produção (ERP-0249) =========================================================================

def _ordem_out(db: Session, op: OrdemProducao, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    d = _col(op, produto=n.produto(op.produto_id), local_origem=n.local(op.local_origem_id),
             local_destino=n.local(op.local_destino_id),
             atrasada=op.status in ("PLANEJADA", "FIRME", "LIBERADA", "EM_PROCESSO") and op.data_fim_prevista < date.today())
    if detalhe:
        d["componentes"] = [_col(c, produto=n.produto(c.produto_id)) for c in op.componentes]
        d["operacoes"] = [_col(o, centro_trabalho=n.centro(o.centro_trabalho_id),
                               inspecao_aprovada=execucao.inspecao_aprovada(db, o.id) if o.inspecao else None)
                          for o in op.operacoes]
        d["reservado"] = {str(k): v for k, v in execucao.saldo_reservado(db, op).items()}
        d["eventos"] = _eventos(db, "ORDEM", op.id)
    return d


@router.get("/ordens")
def listar_ordens(status: str | None = None, produto_id: int | None = None,
                  ctx: Contexto = Depends(perm(ORDENS, "consultar")), db: Session = Depends(get_db)):
    st = select(OrdemProducao).where(OrdemProducao.filial_id.in_(ctx.filiais_ids))
    if status:
        st = st.where(OrdemProducao.status.in_(status.upper().split(",")))
    if produto_id:
        st = st.where(OrdemProducao.produto_id == produto_id)
    return [_ordem_out(db, op) for op in db.scalars(st.order_by(OrdemProducao.id.desc()).limit(500))]


@router.get("/ordens/{id}")
def obter_ordem(id: int, ctx: Contexto = Depends(perm(ORDENS, "consultar")), db: Session = Depends(get_db)):
    return _ordem_out(db, _da_filial(db, OrdemProducao, id, ctx, "Ordem de produção"), True)


@router.get("/ordens/{id}/custeio")
def custeio_da_ordem(id: int, ctx: Contexto = Depends(perm(CUSTEIO, "consultar")), db: Session = Depends(get_db)):
    return custeio.custo_real(db, _da_filial(db, OrdemProducao, id, ctx, "Ordem de produção"))


@router.get("/ordens/{id}/encerramento")
def previa_encerramento(id: int, ctx: Contexto = Depends(perm(ENC, "consultar")), db: Session = Depends(get_db)):
    return custeio.previa_encerramento(db, _da_filial(db, OrdemProducao, id, ctx, "Ordem de produção"))


@router.post("/ordens", status_code=201)
def criar_ordem(dados: OrdemIn, ctx: Contexto = Depends(perm(ORDENS, "incluir")), db: Session = Depends(get_db)):
    op = execucao.salvar_ordem(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _ordem_out(db, op, True)


@router.put("/ordens/{id}")
def alterar_ordem(id: int, dados: OrdemIn, ctx: Contexto = Depends(perm(ORDENS, "alterar")),
                  db: Session = Depends(get_db)):
    op = _da_filial(db, OrdemProducao, id, ctx, "Ordem de produção")
    op = execucao.salvar_ordem(db, _filial(db, op), dados, ctx.usuario.id, op)
    db.commit()
    return _ordem_out(db, op, True)


@router.post("/ordens/{id}/firmar")
def firmar_ordem(id: int, ctx: Contexto = Depends(perm(ORDENS, "firmar")), db: Session = Depends(get_db)):
    op = execucao.firmar_ordem(db, _da_filial(db, OrdemProducao, id, ctx, "Ordem de produção"), ctx.usuario.id)
    db.commit()
    return _ordem_out(db, op, True)


@router.post("/ordens/{id}/liberar")
def liberar_ordem(id: int, dados: LiberarIn, ctx: Contexto = Depends(perm(ORDENS, "liberar")),
                  db: Session = Depends(get_db)):
    op = execucao.liberar_ordem(db, _da_filial(db, OrdemProducao, id, ctx, "Ordem de produção"), dados.parcial,
                                ctx.usuario.id)
    db.commit()
    return _ordem_out(db, op, True)


@router.post("/ordens/{id}/concluir")
def concluir_ordem(id: int, ctx: Contexto = Depends(perm(ORDENS, "concluir")), db: Session = Depends(get_db)):
    op = execucao.concluir_ordem(db, _da_filial(db, OrdemProducao, id, ctx, "Ordem de produção"), ctx.usuario.id)
    db.commit()
    return _ordem_out(db, op, True)


@router.post("/ordens/{id}/cancelar")
def cancelar_ordem(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(ORDENS, "cancelar")),
                   db: Session = Depends(get_db)):
    op = execucao.cancelar_ordem(db, _da_filial(db, OrdemProducao, id, ctx, "Ordem de produção"), dados.motivo,
                                 ctx.usuario.id)
    db.commit()
    return _ordem_out(db, op, True)


# ==== requisição de materiais (ERP-0250) ==================================================================

def _requisicao_out(db: Session, r: RequisicaoMaterial, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    d = _col(r, ordem_numero=n.ordem(r.ordem_id), local=n.local(r.local_id),
             itens=[_col(i, produto=n.produto(i.produto_id)) for i in r.itens])
    if detalhe:
        d["eventos"] = _eventos(db, "REQUISICAO", r.id)
    return d


@router.get("/requisicoes")
def listar_requisicoes(ordem_id: int | None = None, status: str | None = None,
                       ctx: Contexto = Depends(perm(REQ, "consultar")), db: Session = Depends(get_db)):
    return [_requisicao_out(db, r) for r in _lista(db, RequisicaoMaterial, ctx, status=status, ordem_id=ordem_id)]


@router.get("/requisicoes/{id}")
def obter_requisicao(id: int, ctx: Contexto = Depends(perm(REQ, "consultar")), db: Session = Depends(get_db)):
    return _requisicao_out(db, _da_filial(db, RequisicaoMaterial, id, ctx, "Requisição de materiais"), True)


@router.post("/requisicoes", status_code=201)
def criar_requisicao(dados: RequisicaoIn, ctx: Contexto = Depends(perm(REQ, "incluir")), db: Session = Depends(get_db)):
    r = execucao.salvar_requisicao(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _requisicao_out(db, r, True)


@router.put("/requisicoes/{id}")
def alterar_requisicao(id: int, dados: RequisicaoIn, ctx: Contexto = Depends(perm(REQ, "alterar")),
                       db: Session = Depends(get_db)):
    r = _da_filial(db, RequisicaoMaterial, id, ctx, "Requisição de materiais")
    r = execucao.salvar_requisicao(db, _filial(db, r), dados, ctx.usuario.id, r)
    db.commit()
    return _requisicao_out(db, r, True)


@router.post("/requisicoes/{id}/atender")
def atender_requisicao(id: int, ctx: Contexto = Depends(perm(REQ, "atender")), db: Session = Depends(get_db)):
    r = execucao.atender_requisicao(db, _da_filial(db, RequisicaoMaterial, id, ctx, "Requisição de materiais"),
                                    ctx.usuario.id)
    db.commit()
    return _requisicao_out(db, r, True)


@router.post("/requisicoes/{id}/cancelar")
def cancelar_requisicao(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(REQ, "cancelar")),
                        db: Session = Depends(get_db)):
    r = execucao.cancelar_requisicao(db, _da_filial(db, RequisicaoMaterial, id, ctx, "Requisição de materiais"),
                                     dados.motivo, ctx.usuario.id)
    db.commit()
    return _requisicao_out(db, r, True)


@router.post("/requisicoes/{id}/estornar")
def estornar_requisicao(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(REQ, "estornar")),
                        db: Session = Depends(get_db)):
    r = execucao.estornar_requisicao(db, _da_filial(db, RequisicaoMaterial, id, ctx, "Requisição de materiais"),
                                     dados.motivo, ctx.usuario.id)
    db.commit()
    return _requisicao_out(db, r, True)


# ==== apontamento (ERP-0251) ===============================================================================

def _apontamento_out(db: Session, a: Apontamento, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    d = _col(a, ordem_numero=n.ordem(a.ordem_id), centro_trabalho=n.centro(a.centro_trabalho_id),
             consumos=[_col(c, produto=n.produto(c.produto_id)) for c in a.consumos])
    if detalhe:
        d["eventos"] = _eventos(db, "APONTAMENTO", a.id)
    return d


@router.get("/apontamentos")
def listar_apontamentos(ordem_id: int | None = None, status: str | None = None,
                        ctx: Contexto = Depends(perm(APT, "consultar")), db: Session = Depends(get_db)):
    return [_apontamento_out(db, a) for a in _lista(db, Apontamento, ctx, status=status, ordem_id=ordem_id)]


@router.get("/apontamentos/{id}")
def obter_apontamento(id: int, ctx: Contexto = Depends(perm(APT, "consultar")), db: Session = Depends(get_db)):
    return _apontamento_out(db, _da_filial(db, Apontamento, id, ctx, "Apontamento"), True)


@router.post("/apontamentos", status_code=201)
def registrar_apontamento(dados: ApontamentoIn, ctx: Contexto = Depends(perm(APT, "incluir")),
                          db: Session = Depends(get_db)):
    a = execucao.registrar_apontamento(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _apontamento_out(db, a, True)


@router.put("/apontamentos/{id}")
def alterar_apontamento(id: int, dados: ApontamentoAlterarIn, ctx: Contexto = Depends(perm(APT, "alterar")),
                        db: Session = Depends(get_db)):
    a = execucao.alterar_apontamento(db, _da_filial(db, Apontamento, id, ctx, "Apontamento"), dados, ctx.usuario.id)
    db.commit()
    return _apontamento_out(db, a, True)


@router.post("/apontamentos/{id}/estornar")
def estornar_apontamento(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(APT, "estornar")),
                         db: Session = Depends(get_db)):
    a = execucao.estornar_apontamento(db, _da_filial(db, Apontamento, id, ctx, "Apontamento"), dados.motivo,
                                      ctx.usuario.id)
    db.commit()
    return _apontamento_out(db, a, True)


# ==== paradas e perdas (ERP-0252) ==========================================================================

def _parada_out(db: Session, p: Parada, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    d = _col(p, "ocorrencias", centro_trabalho=n.centro(p.centro_trabalho_id), ordem_numero=n.ordem(p.ordem_id))
    if detalhe:
        d["eventos"] = _eventos(db, "PARADA", p.id)
    return d


@router.get("/paradas")
def listar_paradas(status: str | None = None, centro_trabalho_id: int | None = None,
                   ctx: Contexto = Depends(perm(PAR, "consultar")), db: Session = Depends(get_db)):
    st = select(Parada).where(Parada.filial_id.in_(ctx.filiais_ids))
    if status:
        st = st.where(Parada.status.in_(status.upper().split(",")))
    if centro_trabalho_id:
        st = st.where(Parada.centro_trabalho_id == centro_trabalho_id)
    return [_parada_out(db, p) for p in db.scalars(st.order_by(Parada.inicio.desc()).limit(500))]


@router.get("/paradas/{id}")
def obter_parada(id: int, ctx: Contexto = Depends(perm(PAR, "consultar")), db: Session = Depends(get_db)):
    return _parada_out(db, _da_filial(db, Parada, id, ctx, "Parada"), True)


@router.post("/paradas", status_code=201)
def criar_parada(dados: ParadaIn, ctx: Contexto = Depends(perm(PAR, "incluir")), db: Session = Depends(get_db)):
    p = execucao.salvar_parada(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _parada_out(db, p, True)


@router.put("/paradas/{id}")
def alterar_parada(id: int, dados: ParadaIn, ctx: Contexto = Depends(perm(PAR, "alterar")),
                   db: Session = Depends(get_db)):
    p = _da_filial(db, Parada, id, ctx, "Parada")
    p = execucao.salvar_parada(db, _filial(db, p), dados, ctx.usuario.id, p)
    db.commit()
    return _parada_out(db, p, True)


@router.post("/paradas/{id}/encerrar")
def encerrar_parada(id: int, dados: EncerrarParadaIn, ctx: Contexto = Depends(perm(PAR, "encerrar")),
                    db: Session = Depends(get_db)):
    p = execucao.encerrar_parada(db, _da_filial(db, Parada, id, ctx, "Parada"), dados.fim, ctx.usuario.id)
    db.commit()
    return _parada_out(db, p, True)


@router.post("/paradas/{id}/tratar")
def tratar_parada(id: int, dados: TratarParadaIn, ctx: Contexto = Depends(perm(PAR, "tratar")),
                  db: Session = Depends(get_db)):
    p = execucao.tratar_parada(db, _da_filial(db, Parada, id, ctx, "Parada"), dados, ctx.usuario.id)
    db.commit()
    return _parada_out(db, p, True)


@router.post("/paradas/{id}/cancelar")
def cancelar_parada(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(PAR, "cancelar")),
                    db: Session = Depends(get_db)):
    p = execucao.cancelar_parada(db, _da_filial(db, Parada, id, ctx, "Parada"), dados.motivo, ctx.usuario.id)
    db.commit()
    return _parada_out(db, p, True)


# ==== inspeção em processo (ERP-0253) ======================================================================

def _inspecao_out(db: Session, i: InspecaoProcesso, detalhe: bool = False) -> dict:
    op = db.get(OrdemProducao, i.ordem_id)
    oper = next((o for o in op.operacoes if o.id == i.operacao_id), None)
    d = _col(i, "medicoes", ordem_numero=op.numero, operacao=f"{oper.sequencia} - {oper.descricao}" if oper else None,
             registrada_por_nome=_Nomes(db).usuario(i.registrada_por))
    if detalhe:
        d["eventos"] = _eventos(db, "INSPECAO", i.id)
    return d


@router.get("/inspecoes")
def listar_inspecoes(ordem_id: int | None = None, resultado: str | None = None,
                     ctx: Contexto = Depends(perm(INSP, "consultar")), db: Session = Depends(get_db)):
    return [_inspecao_out(db, i) for i in _lista(db, InspecaoProcesso, ctx, status=resultado, ordem_id=ordem_id,
                                                  campo_status="resultado")]


@router.get("/inspecoes/{id}")
def obter_inspecao(id: int, ctx: Contexto = Depends(perm(INSP, "consultar")), db: Session = Depends(get_db)):
    return _inspecao_out(db, _da_filial(db, InspecaoProcesso, id, ctx, "Inspeção"), True)


@router.post("/inspecoes", status_code=201)
def criar_inspecao(dados: InspecaoIn, ctx: Contexto = Depends(perm(INSP, "incluir")), db: Session = Depends(get_db)):
    i = execucao.salvar_inspecao(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _inspecao_out(db, i, True)


@router.put("/inspecoes/{id}")
def alterar_inspecao(id: int, dados: InspecaoIn, ctx: Contexto = Depends(perm(INSP, "alterar")),
                     db: Session = Depends(get_db)):
    i = _da_filial(db, InspecaoProcesso, id, ctx, "Inspeção")
    i = execucao.salvar_inspecao(db, _filial(db, i), dados, ctx.usuario.id, i)
    db.commit()
    return _inspecao_out(db, i, True)


@router.post("/inspecoes/{id}/registrar")
def registrar_inspecao(id: int, dados: RegistrarInspecaoIn, ctx: Contexto = Depends(perm(INSP, "registrar")),
                       db: Session = Depends(get_db)):
    i = execucao.registrar_inspecao(db, _da_filial(db, InspecaoProcesso, id, ctx, "Inspeção"), dados, ctx.usuario.id)
    db.commit()
    return _inspecao_out(db, i, True)


@router.post("/inspecoes/{id}/cancelar")
def cancelar_inspecao(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(INSP, "cancelar")),
                      db: Session = Depends(get_db)):
    i = execucao.cancelar_inspecao(db, _da_filial(db, InspecaoProcesso, id, ctx, "Inspeção"), dados.motivo,
                                   ctx.usuario.id)
    db.commit()
    return _inspecao_out(db, i, True)


# ==== entrada do produto acabado (ERP-0254) =================================================================

def _entrada_out(db: Session, e: EntradaProducao, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    d = _col(e, ordem_numero=n.ordem(e.ordem_id), produto=n.produto(e.produto_id), local=n.local(e.local_id))
    if detalhe:
        d["eventos"] = _eventos(db, "ENTRADA", e.id)
    return d


@router.get("/entradas")
def listar_entradas(ordem_id: int | None = None, status: str | None = None,
                    ctx: Contexto = Depends(perm(ENT, "consultar")), db: Session = Depends(get_db)):
    return [_entrada_out(db, e) for e in _lista(db, EntradaProducao, ctx, status=status, ordem_id=ordem_id)]


@router.get("/entradas/{id}")
def obter_entrada(id: int, ctx: Contexto = Depends(perm(ENT, "consultar")), db: Session = Depends(get_db)):
    return _entrada_out(db, _da_filial(db, EntradaProducao, id, ctx, "Entrada de produção"), True)


@router.post("/entradas", status_code=201)
def registrar_entrada(dados: EntradaIn, ctx: Contexto = Depends(perm(ENT, "incluir")), db: Session = Depends(get_db)):
    e = execucao.registrar_entrada(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _entrada_out(db, e, True)


@router.post("/entradas/{id}/estornar")
def estornar_entrada(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(ENT, "estornar")),
                     db: Session = Depends(get_db)):
    e = execucao.estornar_entrada(db, _da_filial(db, EntradaProducao, id, ctx, "Entrada de produção"), dados.motivo,
                                  ctx.usuario.id)
    db.commit()
    return _entrada_out(db, e, True)


# ==== retrabalho (ERP-0256) =================================================================================

def _retrabalho_out(db: Session, r: Retrabalho, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    d = _col(r, ordem_numero=n.ordem(r.ordem_origem_id), produto=n.produto(r.produto_id), local=n.local(r.local_id),
             solicitante=n.usuario(r.solicitante_id), aprovador=n.usuario(r.aprovador_id),
             etapas=[_col(e, centro_trabalho=n.centro(e.centro_trabalho_id)) for e in r.etapas])
    if detalhe:
        d["eventos"] = _eventos(db, "RETRABALHO", r.id)
    return d


@router.get("/retrabalhos")
def listar_retrabalhos(status: str | None = None, ordem_id: int | None = None,
                       ctx: Contexto = Depends(perm(RET, "consultar")), db: Session = Depends(get_db)):
    st = select(Retrabalho).where(Retrabalho.filial_id.in_(ctx.filiais_ids))
    if status:
        st = st.where(Retrabalho.status.in_(status.upper().split(",")))
    if ordem_id:
        st = st.where(Retrabalho.ordem_origem_id == ordem_id)
    return [_retrabalho_out(db, r) for r in db.scalars(st.order_by(Retrabalho.id.desc()).limit(500))]


@router.get("/retrabalhos/{id}")
def obter_retrabalho(id: int, ctx: Contexto = Depends(perm(RET, "consultar")), db: Session = Depends(get_db)):
    return _retrabalho_out(db, _da_filial(db, Retrabalho, id, ctx, "Retrabalho"), True)


@router.post("/retrabalhos", status_code=201)
def criar_retrabalho(dados: RetrabalhoIn, ctx: Contexto = Depends(perm(RET, "incluir")), db: Session = Depends(get_db)):
    r = custeio.salvar_retrabalho(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _retrabalho_out(db, r, True)


@router.put("/retrabalhos/{id}")
def alterar_retrabalho(id: int, dados: RetrabalhoIn, ctx: Contexto = Depends(perm(RET, "alterar")),
                       db: Session = Depends(get_db)):
    r = _da_filial(db, Retrabalho, id, ctx, "Retrabalho")
    r = custeio.salvar_retrabalho(db, _filial(db, r), dados, ctx.usuario.id, r)
    db.commit()
    return _retrabalho_out(db, r, True)


@router.post("/retrabalhos/{id}/decidir")
def decidir_retrabalho(id: int, dados: DecisaoIn, ctx: Contexto = Depends(perm(RET, "aprovar")),
                       db: Session = Depends(get_db)):
    r = custeio.decidir_retrabalho(db, _da_filial(db, Retrabalho, id, ctx, "Retrabalho"), dados, ctx.usuario.id)
    db.commit()
    return _retrabalho_out(db, r, True)


@router.post("/retrabalhos/{id}/etapas")
def registrar_etapas(id: int, dados: EtapasResultadoIn, ctx: Contexto = Depends(perm(RET, "executar")),
                     db: Session = Depends(get_db)):
    r = custeio.registrar_etapas(db, _da_filial(db, Retrabalho, id, ctx, "Retrabalho"), dados, ctx.usuario.id)
    db.commit()
    return _retrabalho_out(db, r, True)


@router.post("/retrabalhos/{id}/concluir")
def concluir_retrabalho(id: int, dados: ConcluirRetrabalhoIn, ctx: Contexto = Depends(perm(RET, "executar")),
                        db: Session = Depends(get_db)):
    r = custeio.concluir_retrabalho(db, _da_filial(db, Retrabalho, id, ctx, "Retrabalho"), dados, ctx.usuario.id)
    db.commit()
    return _retrabalho_out(db, r, True)


@router.post("/retrabalhos/{id}/cancelar")
def cancelar_retrabalho(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(RET, "cancelar")),
                        db: Session = Depends(get_db)):
    r = custeio.cancelar_retrabalho(db, _da_filial(db, Retrabalho, id, ctx, "Retrabalho"), dados.motivo,
                                    ctx.usuario.id)
    db.commit()
    return _retrabalho_out(db, r, True)


# ==== encerramento da OP (ERP-0257) ==========================================================================

def _encerramento_out(db: Session, e: EncerramentoOrdem, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    d = _col(e, "pendencias", ordem_numero=n.ordem(e.ordem_id), aprovado_por_nome=n.usuario(e.aprovado_por))
    if detalhe:
        d["eventos"] = _eventos(db, "ENCERRAMENTO", e.id)
    return d


@router.get("/encerramentos")
def listar_encerramentos(status: str | None = None, ordem_id: int | None = None,
                         ctx: Contexto = Depends(perm(ENC, "consultar")), db: Session = Depends(get_db)):
    return [_encerramento_out(db, e) for e in _lista(db, EncerramentoOrdem, ctx, status=status, ordem_id=ordem_id)]


@router.get("/encerramentos/{id}")
def obter_encerramento(id: int, ctx: Contexto = Depends(perm(ENC, "consultar")), db: Session = Depends(get_db)):
    return _encerramento_out(db, _da_filial(db, EncerramentoOrdem, id, ctx, "Encerramento"), True)


@router.post("/encerramentos", status_code=201)
def encerrar_ordem(dados: EncerramentoIn, ctx: Contexto = Depends(perm(ENC, "encerrar")),
                   db: Session = Depends(get_db)):
    e = custeio.encerrar_ordem(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _encerramento_out(db, e, True)


@router.post("/encerramentos/{id}/reabrir")
def reabrir_ordem(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(ENC, "reabrir")),
                  db: Session = Depends(get_db)):
    e = custeio.reabrir_ordem(db, _da_filial(db, EncerramentoOrdem, id, ctx, "Encerramento"), dados.motivo,
                              ctx.usuario.id)
    db.commit()
    return _encerramento_out(db, e, True)


# ==== claude-2 — V10 pacote B: terminal do posto e sequência (AUT-027 / AUT-028 / V10-PROD-02) =================

from decimal import Decimal as _Dec  # noqa: E402
from typing import Literal  # noqa: E402
from pydantic import BaseModel as _BM, Field as _F  # noqa: E402
from app.modules.producao import posto_v10, sequencia_v10  # noqa: E402


class PostoIniciarIn(_BM):
    operacao_id: int
    operador: str = _F(min_length=2, max_length=80)


class PostoPausarIn(_BM):
    motivo: Literal["SETUP", "MANUTENCAO", "QUEBRA", "FALTA_MATERIAL", "FALTA_OPERADOR", "QUALIDADE", "ENERGIA", "OUTROS"]


class PostoConcluirIn(_BM):
    quantidade_boa: _Dec = _F(default=_Dec(0), ge=0)
    quantidade_refugo: _Dec = _F(default=_Dec(0), ge=0)
    justificativa_perda: str | None = _F(default=None, max_length=255)
    finaliza_operacao: bool = False
    chave: str | None = _F(default=None, max_length=60)  # identifica o toque (duplo clique não duplica)


class ImpedimentoIn(_BM):
    operacao_id: int
    tipo: Literal["MATERIAL", "FERRAMENTA", "PROJETO", "EQUIPAMENTO", "OUTRO"]
    descricao: str = _F(min_length=5, max_length=255)


@router.get("/posto/fila")
def posto_fila(centro_trabalho_id: int | None = None, ctx: Contexto = Depends(perm(APT, "consultar")),
               db: Session = Depends(get_db)):
    return posto_v10.fila(db, ctx.exigir_filial().id, centro_trabalho_id)


@router.get("/posto/qr/{codigo}")
def posto_qr(codigo: str, ctx: Contexto = Depends(perm(APT, "consultar")), db: Session = Depends(get_db)):
    op = posto_v10.por_qr(db, ctx.exigir_filial().id, codigo)
    return [x for x in posto_v10.fila(db, op.filial_id) if x["ordem_id"] == op.id]


@router.post("/posto/iniciar", status_code=201)
def posto_iniciar(dados: PostoIniciarIn, ctx: Contexto = Depends(perm(APT, "incluir")), db: Session = Depends(get_db)):
    s = posto_v10.iniciar(db, ctx.exigir_filial(), dados.operacao_id, dados.operador, ctx.usuario.id)
    db.commit()
    return _col(s)


@router.post("/posto/{id}/pausar")
def posto_pausar(id: int, dados: PostoPausarIn, ctx: Contexto = Depends(perm(APT, "incluir")),
                 db: Session = Depends(get_db)):
    s = posto_v10.pausar(db, ctx.exigir_filial(), id, dados.motivo, ctx.usuario.id)
    db.commit()
    return _col(s)


@router.post("/posto/{id}/retomar")
def posto_retomar(id: int, ctx: Contexto = Depends(perm(APT, "incluir")), db: Session = Depends(get_db)):
    s = posto_v10.retomar(db, ctx.exigir_filial(), id, ctx.usuario.id)
    db.commit()
    return _col(s)


@router.post("/posto/{id}/concluir")
def posto_concluir(id: int, dados: PostoConcluirIn, ctx: Contexto = Depends(perm(APT, "incluir")),
                   db: Session = Depends(get_db)):
    s = posto_v10.concluir(db, ctx.exigir_filial(), id, dados, ctx.usuario.id)
    db.commit()
    return _col(s)


@router.post("/posto/{id}/cancelar")
def posto_cancelar(id: int, ctx: Contexto = Depends(perm(APT, "incluir")), db: Session = Depends(get_db)):
    s = posto_v10.cancelar(db, ctx.exigir_filial(), id, ctx.usuario.id)
    db.commit()
    return _col(s)


@router.post("/impedimentos", status_code=201)
def abrir_impedimento(dados: ImpedimentoIn, ctx: Contexto = Depends(perm(APT, "incluir")), db: Session = Depends(get_db)):
    i = sequencia_v10.abrir_impedimento(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _col(i)


@router.post("/impedimentos/{id}/resolver")
def resolver_impedimento(id: int, ctx: Contexto = Depends(perm(APT, "incluir")), db: Session = Depends(get_db)):
    i = sequencia_v10.resolver_impedimento(db, ctx.exigir_filial(), id, ctx.usuario.id)
    db.commit()
    return _col(i)


@router.get("/centros-trabalho/{id}/sequencia")
def propor_sequencia(id: int, ctx: Contexto = Depends(perm(CENTROS, "consultar")), db: Session = Depends(get_db)):
    """Proposta de ordem de produção do centro: prazo, agrupamento por setup e material disponível."""
    return sequencia_v10.propor(db, ctx.exigir_filial(), id)


@router.post("/centros-trabalho/{id}/sequencia/aceitar", status_code=201)
def aceitar_sequencia(id: int, ctx: Contexto = Depends(perm(CENTROS, "alterar")), db: Session = Depends(get_db)):
    s = sequencia_v10.aceitar(db, ctx.exigir_filial(), id, ctx.usuario.id)
    db.commit()
    return _col(s)


# claude-2 — V10 pacote B (AUT-029): plano de amostragem por produto/criticidade
from app.modules.producao import amostragem_v10  # noqa: E402
from app.modules.producao.models import PlanoAmostragem  # noqa: E402


class PlanoAmostragemIn(_BM):
    produto_id: int
    criticidade: Literal["BAIXA", "MEDIA", "ALTA", "CRITICA"] = "MEDIA"
    percentual: _Dec | None = _F(default=None, gt=0, le=100)  # vazio = padrão da criticidade
    minimo_amostra: int = _F(default=1, ge=1, le=100000)
    ativo: bool = True


@router.get("/planos-amostragem")
def listar_planos_amostragem(ctx: Contexto = Depends(perm(INSP, "consultar")), db: Session = Depends(get_db)):
    coligada = ctx.exigir_filial().coligada_id
    nomes = _Nomes(db)
    return [_col(p, produto=nomes.produto(p.produto_id)) for p in db.scalars(
        select(PlanoAmostragem).where(PlanoAmostragem.coligada_id == coligada).order_by(PlanoAmostragem.id))]


@router.put("/planos-amostragem")
def salvar_plano_amostragem(dados: PlanoAmostragemIn, ctx: Contexto = Depends(perm(INSP, "alterar")),
                            db: Session = Depends(get_db)):
    p = amostragem_v10.salvar_plano(db, ctx.exigir_filial().coligada_id, dados)
    db.commit()
    return _col(p)
