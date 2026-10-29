"""Rotas de Qualidade e conformidade (Atlas ERP-0258 a ERP-0268), em `/api/qualidade/...`."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.cadastros.models import Parceiro, Produto
from app.modules.compras.models import OrdemCompra
from app.modules.compras.models_p2p import Recebimento
from app.modules.core.models import Filial, Usuario
from app.modules.estoque.models import LocalEstoque
from app.modules.estoque.models_wms import Inspecao as InspecaoRecebimento
from app.modules.estoque.models_wms import Lote, PlanoInspecao
from app.modules.qualidade import service as svc
from app.modules.qualidade.models import (
    AuditoriaQualidade, Calibracao, Capa, HomologacaoQualidade, IndicadorQualidade, InspecaoQualidade, Instrumento,
    NaoConformidade, PlanoControle, Quarentena, Reclamacao,
)
from app.modules.qualidade.schemas import (
    AcaoCapaIn, AceiteIn, AmostrasIn, AnaliseNcIn, AnaliseReclamacaoIn, ApurarIn, AuditoriaIn, AvaliarHomologacaoIn,
    BloqueioInstrumentoIn, CalibracaoIn, CapaIn, ConcluirAcaoIn, ConcluirAuditoriaIn, ConcluirInspecaoIn,
    DecisaoQuarentenaIn, EncerrarNcIn, HomologacaoIn, IndicadorIn, InspecaoIn, InstrumentoIn, MotivoIn,
    NaoConformidadeIn, NcDaInspecaoIn, PlanoIn, PlanoMelhoriaIn, QuarentenaIn, ReclamacaoIn, RespostaReclamacaoIn,
    VerificacaoIn,
)
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/qualidade", tags=["Qualidade e conformidade"])

(PAINEL, PLANOS, INSP, NC, QRT, CAPA, AUD, HOM, CAL, REC, IND) = (
    "QUA_PAINEL", "QUA_PLANOS", "QUA_INSPECOES", "QUA_NC", "QUA_QUARENTENA", "QUA_CAPA", "QUA_AUDITORIAS",
    "QUA_HOMOLOGACAO", "QUA_CALIBRACAO", "QUA_RECLAMACOES", "QUA_INDICADORES")
EST_QUALIDADE = "EST_QUALIDADE"  # inspeção de recebimento: recurso e regras do estoque


# ==== apoio ===================================================================================================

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

    def lote(self, id_):
        return self._get(Lote, id_, lambda x: x.numero)

    def parceiro(self, id_):
        return self._get(Parceiro, id_, lambda p: p.nome)

    def usuario(self, id_):
        return self._get(Usuario, id_, lambda u: u.nome)

    def local(self, id_):
        return self._get(LocalEstoque, id_, lambda x: f"{x.codigo} - {x.descricao}")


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


def _eventos(db: Session, tipo: str, id_: int) -> list[dict]:
    return [_col(e) for e in svc.eventos(db, tipo, id_)]


def _filtro_status(st, modelo, status: str | None):
    return st.where(modelo.status.in_(status.upper().split(","))) if status else st


# ==== painel ==================================================================================================

@router.get("/painel")
def painel(ctx: Contexto = Depends(perm(PAINEL, "consultar")), db: Session = Depends(get_db)):
    return svc.painel(db, ctx.filiais_ids, ctx.coligada.id)


@router.get("/metricas")
def metricas(ctx: Contexto = Depends(perm(IND, "consultar"))):
    return [{"metrica": k, "descricao": v} for k, v in svc.METRICAS.items()]


# ==== ERP-0258 plano de controle ==============================================================================

def _plano_out(db: Session, p: PlanoControle, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    d = _col(p, "parametros", produto=n.produto(p.produto_id), criado_por_nome=n.usuario(p.criado_por),
             aprovado_por_nome=n.usuario(p.aprovado_por))
    if detalhe:
        d["eventos"] = _eventos(db, "PLANO", p.id)
        d["versoes"] = [{"id": v.id, "versao": v.versao, "status": v.status} for v in db.scalars(
            select(PlanoControle).where(PlanoControle.coligada_id == p.coligada_id,
                                        PlanoControle.codigo == p.codigo).order_by(PlanoControle.versao))]
    return d


@router.get("/planos")
def listar_planos(status: str | None = None, tipo: str | None = None, produto_id: int | None = None,
                  ctx: Contexto = Depends(perm(PLANOS, "consultar")), db: Session = Depends(get_db)):
    st = _filtro_status(select(PlanoControle).where(PlanoControle.coligada_id == ctx.coligada.id), PlanoControle,
                        status)
    if tipo:
        st = st.where(PlanoControle.tipo == tipo.upper())
    if produto_id:
        st = st.where(PlanoControle.produto_id == produto_id)
    return [_plano_out(db, p) for p in db.scalars(st.order_by(PlanoControle.codigo, PlanoControle.versao))]


@router.get("/planos/{id}")
def obter_plano(id: int, ctx: Contexto = Depends(perm(PLANOS, "consultar")), db: Session = Depends(get_db)):
    return _plano_out(db, _da_coligada(db, PlanoControle, id, ctx, "Plano de controle"), True)


@router.post("/planos", status_code=201)
def criar_plano(dados: PlanoIn, ctx: Contexto = Depends(perm(PLANOS, "incluir")), db: Session = Depends(get_db)):
    p = svc.salvar_plano(db, ctx.coligada.id, dados, ctx.usuario.id)
    db.commit()
    return _plano_out(db, p, True)


@router.put("/planos/{id}")
def alterar_plano(id: int, dados: PlanoIn, ctx: Contexto = Depends(perm(PLANOS, "alterar")),
                  db: Session = Depends(get_db)):
    p = svc.salvar_plano(db, ctx.coligada.id, dados, ctx.usuario.id,
                         _da_coligada(db, PlanoControle, id, ctx, "Plano de controle"))
    db.commit()
    return _plano_out(db, p, True)


@router.post("/planos/{id}/aprovar")
def aprovar_plano(id: int, ctx: Contexto = Depends(perm(PLANOS, "aprovar")), db: Session = Depends(get_db)):
    p = svc.aprovar_plano(db, _da_coligada(db, PlanoControle, id, ctx, "Plano de controle"), ctx.usuario.id)
    db.commit()
    return _plano_out(db, p, True)


@router.post("/planos/{id}/revisar", status_code=201)
def revisar_plano(id: int, ctx: Contexto = Depends(perm(PLANOS, "revisar")), db: Session = Depends(get_db)):
    p = svc.revisar_plano(db, _da_coligada(db, PlanoControle, id, ctx, "Plano de controle"), ctx.usuario.id)
    db.commit()
    return _plano_out(db, p, True)


# ==== ERP-0259 inspeção de recebimento (do estoque) ===========================================================

def _recebimento_out(db: Session, i: InspecaoRecebimento, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    lote = db.get(Lote, i.lote_id)
    rec = db.get(Recebimento, lote.recebimento_id) if lote.recebimento_id else None
    oc = db.get(OrdemCompra, rec.ordem_id) if rec else None
    plano = db.get(PlanoInspecao, i.plano_id) if i.plano_id else None
    nc = svc.nc_da_inspecao_recebimento(db, i.id)
    d = {"id": i.id, "numero": i.numero, "status": i.status, "resultado": i.resultado_medicao,
         "pedido_compra": oc.numero if oc else None, "ordem_compra_id": oc.id if oc else None,
         "recebimento": rec.numero if rec else (i.recebimento_ref or lote.documento_origem),
         "nota_fiscal": rec.nota_fiscal if rec else lote.nf_origem,
         "fornecedor_id": lote.fornecedor_id, "fornecedor": n.parceiro(lote.fornecedor_id),
         "produto_id": lote.produto_id, "sku": n.produto(lote.produto_id), "lote_id": lote.id, "lote": lote.numero,
         "lote_status": lote.status, "quantidade_recebida": i.quantidade_lote, "quantidade_inspecionada": i.amostra,
         "defeitos": sum(1 for e in i.ensaios if e.resultado == "NOK"), "nao_conformidade": i.nao_conformidade,
         "plano": f"{plano.codigo} - {plano.descricao}" if plano else None, "inspetor": n.usuario(i.responsavel_id),
         "nc_id": nc.id if nc else None, "nc_numero": nc.numero if nc else None,
         "criterios": [{"id": e.id, "item": e.criterio, "minimo": e.minimo, "maximo": e.maximo,
                        "valor_observado": e.valor_medido, "conforme": None if e.resultado is None
                        else e.resultado == "OK"} for e in i.ensaios]}
    if detalhe and nc is not None:
        d["nc_status"] = nc.status
    return d


@router.get("/recebimento")
def listar_recebimento(status: str | None = None, ctx: Contexto = Depends(perm(EST_QUALIDADE, "consultar")),
                       db: Session = Depends(get_db)):
    st = _filtro_status(select(InspecaoRecebimento).where(InspecaoRecebimento.filial_id.in_(ctx.filiais_ids)),
                        InspecaoRecebimento, status)
    return [_recebimento_out(db, i) for i in db.scalars(st.order_by(InspecaoRecebimento.id.desc()).limit(500))]


@router.get("/recebimento/{id}")
def obter_recebimento(id: int, ctx: Contexto = Depends(perm(EST_QUALIDADE, "consultar")),
                      db: Session = Depends(get_db)):
    return _recebimento_out(db, _da_filial(db, InspecaoRecebimento, id, ctx, "Inspeção de recebimento"), True)


@router.post("/recebimento/{id}/nao-conformidade", status_code=201)
def nc_do_recebimento(id: int, dados: NcDaInspecaoIn, ctx: Contexto = Depends(perm(NC, "incluir")),
                      db: Session = Depends(get_db)):
    insp = _da_filial(db, InspecaoRecebimento, id, ctx, "Inspeção de recebimento")
    nc = svc.abrir_nc_recebimento(db, db.get(Filial, insp.filial_id), insp, dados, ctx.usuario.id)
    db.commit()
    return _nc_out(db, nc, True)


# ==== ERP-0260 inspeção em estoque / processo / final =========================================================

def _inspecao_out(db: Session, i: InspecaoQualidade, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    lote = db.get(Lote, i.lote_id) if i.lote_id else None
    plano = db.get(PlanoControle, i.plano_id) if i.plano_id else None
    instr = db.get(Instrumento, i.instrumento_id) if i.instrumento_id else None
    d = _col(i, "amostras", produto=n.produto(i.produto_id), lote=lote.numero if lote else None,
             lote_status=lote.status if lote else None, validade=lote.data_validade if lote else None,
             local=n.local(i.local_id), inspetor=n.usuario(i.inspetor_id),
             plano=f"{plano.codigo} v{plano.versao}" if plano else None,
             instrumento=instr.codigo if instr else None)
    if detalhe:
        d["eventos"] = _eventos(db, "INSPECAO", i.id)
        d["parametros_plano"] = [_col(p) for p in plano.parametros] if plano else []
    return d


@router.get("/inspecoes")
def listar_inspecoes(status: str | None = None, tipo: str | None = None,
                     ctx: Contexto = Depends(perm(INSP, "consultar")), db: Session = Depends(get_db)):
    st = _filtro_status(select(InspecaoQualidade).where(InspecaoQualidade.filial_id.in_(ctx.filiais_ids)),
                        InspecaoQualidade, status)
    if tipo:
        st = st.where(InspecaoQualidade.tipo == tipo.upper())
    return [_inspecao_out(db, i) for i in db.scalars(st.order_by(InspecaoQualidade.id.desc()).limit(500))]


@router.get("/inspecoes/{id}")
def obter_inspecao(id: int, ctx: Contexto = Depends(perm(INSP, "consultar")), db: Session = Depends(get_db)):
    return _inspecao_out(db, _da_filial(db, InspecaoQualidade, id, ctx, "Inspeção"), True)


@router.post("/inspecoes", status_code=201)
def criar_inspecao(dados: InspecaoIn, ctx: Contexto = Depends(perm(INSP, "incluir")), db: Session = Depends(get_db)):
    i = svc.criar_inspecao(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _inspecao_out(db, i, True)


@router.put("/inspecoes/{id}")
def alterar_inspecao(id: int, dados: InspecaoIn, ctx: Contexto = Depends(perm(INSP, "alterar")),
                     db: Session = Depends(get_db)):
    i = _da_filial(db, InspecaoQualidade, id, ctx, "Inspeção")
    i = svc.criar_inspecao(db, db.get(Filial, i.filial_id), dados, ctx.usuario.id, i)
    db.commit()
    return _inspecao_out(db, i, True)


@router.post("/inspecoes/{id}/iniciar")
def iniciar_inspecao(id: int, ctx: Contexto = Depends(perm(INSP, "inspecionar")), db: Session = Depends(get_db)):
    i = svc.iniciar_inspecao(db, _da_filial(db, InspecaoQualidade, id, ctx, "Inspeção"), ctx.usuario.id)
    db.commit()
    return _inspecao_out(db, i, True)


@router.post("/inspecoes/{id}/amostras")
def amostras_inspecao(id: int, dados: AmostrasIn, ctx: Contexto = Depends(perm(INSP, "inspecionar")),
                      db: Session = Depends(get_db)):
    i = svc.registrar_amostras(db, _da_filial(db, InspecaoQualidade, id, ctx, "Inspeção"), dados.amostras,
                               ctx.usuario.id)
    db.commit()
    return _inspecao_out(db, i, True)


@router.post("/inspecoes/{id}/concluir")
def concluir_inspecao(id: int, dados: ConcluirInspecaoIn, ctx: Contexto = Depends(perm(INSP, "concluir")),
                      db: Session = Depends(get_db)):
    i = svc.concluir_inspecao(db, _da_filial(db, InspecaoQualidade, id, ctx, "Inspeção"), dados.resultado,
                              dados.severidade, ctx.usuario.id)
    db.commit()
    return _inspecao_out(db, i, True)


@router.post("/inspecoes/{id}/cancelar")
def cancelar_inspecao(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(INSP, "cancelar")),
                      db: Session = Depends(get_db)):
    i = svc.cancelar_inspecao(db, _da_filial(db, InspecaoQualidade, id, ctx, "Inspeção"), dados.motivo,
                              ctx.usuario.id)
    db.commit()
    return _inspecao_out(db, i, True)


# ==== ERP-0261 não conformidade ===============================================================================

def _nc_out(db: Session, nc: NaoConformidade, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    quar = db.get(Quarentena, nc.quarentena_id) if nc.quarentena_id else None
    d = _col(nc, "evidencias", produto=n.produto(nc.produto_id), lote=n.lote(nc.lote_id),
             responsavel=n.usuario(nc.responsavel_id), fornecedor=n.parceiro(nc.fornecedor_id),
             cliente=n.parceiro(nc.cliente_id), quarentena_numero=quar.numero if quar else None,
             quarentena_status=quar.status if quar else None)
    if detalhe:
        d["eventos"] = _eventos(db, "NC", nc.id)
        d["capas"] = [{"id": c.id, "numero": c.numero, "tipo": c.tipo, "status": c.status, "eficaz": c.eficaz}
                      for c in svc.capas_da_nc(db, nc.id)]
    return d


@router.get("/nao-conformidades")
def listar_ncs(status: str | None = None, origem: str | None = None, severidade: str | None = None,
               ctx: Contexto = Depends(perm(NC, "consultar")), db: Session = Depends(get_db)):
    st = _filtro_status(select(NaoConformidade).where(NaoConformidade.filial_id.in_(ctx.filiais_ids)),
                        NaoConformidade, status)
    if origem:
        st = st.where(NaoConformidade.origem == origem.upper())
    if severidade:
        st = st.where(NaoConformidade.severidade == severidade.upper())
    return [_nc_out(db, x) for x in db.scalars(st.order_by(NaoConformidade.id.desc()).limit(500))]


@router.get("/nao-conformidades/{id}")
def obter_nc(id: int, ctx: Contexto = Depends(perm(NC, "consultar")), db: Session = Depends(get_db)):
    return _nc_out(db, _da_filial(db, NaoConformidade, id, ctx, "Não conformidade"), True)


@router.post("/nao-conformidades", status_code=201)
def criar_nc(dados: NaoConformidadeIn, ctx: Contexto = Depends(perm(NC, "incluir")), db: Session = Depends(get_db)):
    nc = svc.salvar_nc(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _nc_out(db, nc, True)


@router.put("/nao-conformidades/{id}")
def alterar_nc(id: int, dados: NaoConformidadeIn, ctx: Contexto = Depends(perm(NC, "alterar")),
               db: Session = Depends(get_db)):
    nc = _da_filial(db, NaoConformidade, id, ctx, "Não conformidade")
    nc = svc.salvar_nc(db, db.get(Filial, nc.filial_id), dados, ctx.usuario.id, nc)
    db.commit()
    return _nc_out(db, nc, True)


@router.post("/nao-conformidades/{id}/analisar")
def analisar_nc(id: int, dados: AnaliseNcIn, ctx: Contexto = Depends(perm(NC, "analisar")),
                db: Session = Depends(get_db)):
    nc = svc.analisar_nc(db, _da_filial(db, NaoConformidade, id, ctx, "Não conformidade"), dados.causa_provavel,
                         ctx.usuario.id)
    db.commit()
    return _nc_out(db, nc, True)


@router.post("/nao-conformidades/{id}/encerrar")
def encerrar_nc(id: int, dados: EncerrarNcIn, ctx: Contexto = Depends(perm(NC, "encerrar")),
                db: Session = Depends(get_db)):
    nc = svc.encerrar_nc(db, _da_filial(db, NaoConformidade, id, ctx, "Não conformidade"), dados.disposicao,
                         dados.custo, ctx.usuario.id)
    db.commit()
    return _nc_out(db, nc, True)


@router.post("/nao-conformidades/{id}/cancelar")
def cancelar_nc(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(NC, "cancelar")),
                db: Session = Depends(get_db)):
    nc = svc.cancelar_nc(db, _da_filial(db, NaoConformidade, id, ctx, "Não conformidade"), dados.motivo,
                         ctx.usuario.id)
    db.commit()
    return _nc_out(db, nc, True)


# ==== ERP-0262 quarentena e liberação =========================================================================

def _quarentena_out(db: Session, x: Quarentena, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    nc = db.get(NaoConformidade, x.nao_conformidade_id) if x.nao_conformidade_id else None
    itens = []
    for i in x.itens:
        lote = db.get(Lote, i.lote_id)
        itens.append({**_col(i), "lote": lote.numero, "lote_status": lote.status, "produto": n.produto(lote.produto_id)})
    d = _col(x, itens=itens, nc_numero=nc.numero if nc else None, retido_por_nome=n.usuario(x.retido_por),
             autorizado_por_nome=n.usuario(x.autorizado_por))
    if detalhe:
        d["eventos"] = _eventos(db, "QUARENTENA", x.id)
    return d


@router.get("/quarentenas")
def listar_quarentenas(status: str | None = None, ctx: Contexto = Depends(perm(QRT, "consultar")),
                       db: Session = Depends(get_db)):
    st = _filtro_status(select(Quarentena).where(Quarentena.filial_id.in_(ctx.filiais_ids)), Quarentena, status)
    return [_quarentena_out(db, x) for x in db.scalars(st.order_by(Quarentena.id.desc()).limit(500))]


@router.get("/quarentenas/{id}")
def obter_quarentena(id: int, ctx: Contexto = Depends(perm(QRT, "consultar")), db: Session = Depends(get_db)):
    return _quarentena_out(db, _da_filial(db, Quarentena, id, ctx, "Quarentena"), True)


@router.post("/quarentenas", status_code=201)
def criar_quarentena(dados: QuarentenaIn, ctx: Contexto = Depends(perm(QRT, "incluir")),
                     db: Session = Depends(get_db)):
    x = svc.criar_quarentena(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _quarentena_out(db, x, True)


@router.put("/quarentenas/{id}")
def alterar_quarentena(id: int, dados: QuarentenaIn, ctx: Contexto = Depends(perm(QRT, "alterar")),
                       db: Session = Depends(get_db)):
    x = svc.alterar_quarentena(db, _da_filial(db, Quarentena, id, ctx, "Quarentena"), dados, ctx.usuario.id)
    db.commit()
    return _quarentena_out(db, x, True)


@router.post("/quarentenas/{id}/decidir")
def decidir_quarentena(id: int, dados: DecisaoQuarentenaIn, ctx: Contexto = Depends(perm(QRT, "decidir")),
                       db: Session = Depends(get_db)):
    x = svc.decidir_quarentena(db, _da_filial(db, Quarentena, id, ctx, "Quarentena"), dados, ctx.usuario.id)
    db.commit()
    return _quarentena_out(db, x, True)


@router.post("/quarentenas/{id}/cancelar")
def cancelar_quarentena(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(QRT, "cancelar")),
                        db: Session = Depends(get_db)):
    x = svc.cancelar_quarentena(db, _da_filial(db, Quarentena, id, ctx, "Quarentena"), dados.motivo, ctx.usuario.id)
    db.commit()
    return _quarentena_out(db, x, True)


# ==== ERP-0263 CAPA ===========================================================================================

def _capa_out(db: Session, c: Capa, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    nc = db.get(NaoConformidade, c.nao_conformidade_id) if c.nao_conformidade_id else None
    acoes = [{**_col(a), "responsavel": n.usuario(a.responsavel_id),
              "atrasada": a.status == "PENDENTE" and a.prazo < date.today()} for a in c.acoes]
    d = _col(c, acoes=acoes, nc_numero=nc.numero if nc else None, dono=n.usuario(c.dono_id),
             verificado_por_nome=n.usuario(c.verificado_por),
             vencida=c.status in ("ABERTA", "EM_EXECUCAO", "EM_VERIFICACAO") and c.data_limite < date.today())
    if detalhe:
        d["eventos"] = _eventos(db, "CAPA", c.id)
    return d


@router.get("/capas")
def listar_capas(status: str | None = None, tipo: str | None = None, ctx: Contexto = Depends(perm(CAPA, "consultar")),
                 db: Session = Depends(get_db)):
    st = _filtro_status(select(Capa).where(Capa.filial_id.in_(ctx.filiais_ids)), Capa, status)
    if tipo:
        st = st.where(Capa.tipo == tipo.upper())
    return [_capa_out(db, c) for c in db.scalars(st.order_by(Capa.id.desc()).limit(500))]


@router.get("/capas/{id}")
def obter_capa(id: int, ctx: Contexto = Depends(perm(CAPA, "consultar")), db: Session = Depends(get_db)):
    return _capa_out(db, _da_filial(db, Capa, id, ctx, "CAPA"), True)


@router.post("/capas", status_code=201)
def criar_capa(dados: CapaIn, ctx: Contexto = Depends(perm(CAPA, "incluir")), db: Session = Depends(get_db)):
    c = svc.salvar_capa(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _capa_out(db, c, True)


@router.put("/capas/{id}")
def alterar_capa(id: int, dados: CapaIn, ctx: Contexto = Depends(perm(CAPA, "alterar")),
                 db: Session = Depends(get_db)):
    c = _da_filial(db, Capa, id, ctx, "CAPA")
    c = svc.salvar_capa(db, db.get(Filial, c.filial_id), dados, ctx.usuario.id, c)
    db.commit()
    return _capa_out(db, c, True)


@router.post("/capas/{id}/executar")
def executar_capa(id: int, ctx: Contexto = Depends(perm(CAPA, "executar")), db: Session = Depends(get_db)):
    c = svc.executar_capa(db, _da_filial(db, Capa, id, ctx, "CAPA"), ctx.usuario.id)
    db.commit()
    return _capa_out(db, c, True)


@router.post("/capas/{id}/acoes", status_code=201)
def incluir_acao(id: int, dados: AcaoCapaIn, ctx: Contexto = Depends(perm(CAPA, "alterar")),
                 db: Session = Depends(get_db)):
    c = svc.incluir_acao(db, _da_filial(db, Capa, id, ctx, "CAPA"), dados, ctx.usuario.id)
    db.commit()
    return _capa_out(db, c, True)


@router.post("/capas/{id}/acoes/{acao_id}/concluir")
def concluir_acao(id: int, acao_id: int, dados: ConcluirAcaoIn, ctx: Contexto = Depends(perm(CAPA, "executar")),
                  db: Session = Depends(get_db)):
    c = svc.concluir_acao(db, _da_filial(db, Capa, id, ctx, "CAPA"), acao_id, dados.evidencia, ctx.usuario.id)
    db.commit()
    return _capa_out(db, c, True)


@router.post("/capas/{id}/verificar")
def verificar_capa(id: int, dados: VerificacaoIn, ctx: Contexto = Depends(perm(CAPA, "verificar")),
                   db: Session = Depends(get_db)):
    c = svc.verificar_capa(db, _da_filial(db, Capa, id, ctx, "CAPA"), dados, ctx.usuario.id)
    db.commit()
    return _capa_out(db, c, True)


@router.post("/capas/{id}/cancelar")
def cancelar_capa(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(CAPA, "cancelar")),
                  db: Session = Depends(get_db)):
    c = svc.cancelar_capa(db, _da_filial(db, Capa, id, ctx, "CAPA"), dados.motivo, ctx.usuario.id)
    db.commit()
    return _capa_out(db, c, True)


# ==== ERP-0264 auditoria interna ==============================================================================

def _auditoria_out(db: Session, a: AuditoriaQualidade, detalhe: bool = False) -> dict:
    achados = []
    for x in a.achados:
        nc = db.get(NaoConformidade, x.nao_conformidade_id) if x.nao_conformidade_id else None
        achados.append({**_col(x), "nc_numero": nc.numero if nc else None, "nc_status": nc.status if nc else None})
    d = _col(a, achados=achados)
    if detalhe:
        d["eventos"] = _eventos(db, "AUDITORIA", a.id)
    return d


@router.get("/auditorias")
def listar_auditorias(status: str | None = None, ctx: Contexto = Depends(perm(AUD, "consultar")),
                      db: Session = Depends(get_db)):
    st = _filtro_status(select(AuditoriaQualidade).where(AuditoriaQualidade.filial_id.in_(ctx.filiais_ids)),
                        AuditoriaQualidade, status)
    return [_auditoria_out(db, a) for a in db.scalars(st.order_by(AuditoriaQualidade.data_prevista.desc(),
                                                                  AuditoriaQualidade.id.desc()).limit(500))]


@router.get("/auditorias/{id}")
def obter_auditoria(id: int, ctx: Contexto = Depends(perm(AUD, "consultar")), db: Session = Depends(get_db)):
    return _auditoria_out(db, _da_filial(db, AuditoriaQualidade, id, ctx, "Auditoria"), True)


@router.post("/auditorias", status_code=201)
def criar_auditoria(dados: AuditoriaIn, ctx: Contexto = Depends(perm(AUD, "incluir")), db: Session = Depends(get_db)):
    a = svc.salvar_auditoria(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _auditoria_out(db, a, True)


@router.put("/auditorias/{id}")
def alterar_auditoria(id: int, dados: AuditoriaIn, ctx: Contexto = Depends(perm(AUD, "alterar")),
                      db: Session = Depends(get_db)):
    a = _da_filial(db, AuditoriaQualidade, id, ctx, "Auditoria")
    a = svc.salvar_auditoria(db, db.get(Filial, a.filial_id), dados, ctx.usuario.id, a)
    db.commit()
    return _auditoria_out(db, a, True)


@router.post("/auditorias/{id}/iniciar")
def iniciar_auditoria(id: int, ctx: Contexto = Depends(perm(AUD, "executar")), db: Session = Depends(get_db)):
    a = svc.iniciar_auditoria(db, _da_filial(db, AuditoriaQualidade, id, ctx, "Auditoria"), ctx.usuario.id)
    db.commit()
    return _auditoria_out(db, a, True)


@router.post("/auditorias/{id}/concluir")
def concluir_auditoria(id: int, dados: ConcluirAuditoriaIn, ctx: Contexto = Depends(perm(AUD, "concluir")),
                       db: Session = Depends(get_db)):
    a = svc.concluir_auditoria(db, _da_filial(db, AuditoriaQualidade, id, ctx, "Auditoria"), dados, ctx.usuario.id)
    db.commit()
    return _auditoria_out(db, a, True)


@router.post("/auditorias/{id}/encerrar")
def encerrar_auditoria(id: int, ctx: Contexto = Depends(perm(AUD, "encerrar")), db: Session = Depends(get_db)):
    a = svc.encerrar_auditoria(db, _da_filial(db, AuditoriaQualidade, id, ctx, "Auditoria"), ctx.usuario.id)
    db.commit()
    return _auditoria_out(db, a, True)


@router.post("/auditorias/{id}/cancelar")
def cancelar_auditoria(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(AUD, "cancelar")),
                       db: Session = Depends(get_db)):
    a = svc.cancelar_auditoria(db, _da_filial(db, AuditoriaQualidade, id, ctx, "Auditoria"), dados.motivo,
                               ctx.usuario.id)
    db.commit()
    return _auditoria_out(db, a, True)


# ==== ERP-0265 homologação de fornecedor ======================================================================

def _homologacao_out(db: Session, h: HomologacaoQualidade, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    vigente = h.status in ("HOMOLOGADO", "HOMOLOGADO_CONDICIONAL") and (h.validade is None
                                                                       or h.validade >= date.today())
    d = _col(h, "criterios", fornecedor=n.parceiro(h.fornecedor_id), avaliado_por_nome=n.usuario(h.avaliado_por),
             vigente=vigente)
    if detalhe:
        d["eventos"] = _eventos(db, "HOMOLOGACAO", h.id)
    return d


@router.get("/homologacoes")
def listar_homologacoes(status: str | None = None, fornecedor_id: int | None = None,
                        ctx: Contexto = Depends(perm(HOM, "consultar")), db: Session = Depends(get_db)):
    st = _filtro_status(select(HomologacaoQualidade).where(HomologacaoQualidade.coligada_id == ctx.coligada.id),
                        HomologacaoQualidade, status)
    if fornecedor_id:
        st = st.where(HomologacaoQualidade.fornecedor_id == fornecedor_id)
    return [_homologacao_out(db, h) for h in db.scalars(st.order_by(HomologacaoQualidade.id.desc()).limit(500))]


@router.get("/homologacoes/{id}")
def obter_homologacao(id: int, ctx: Contexto = Depends(perm(HOM, "consultar")), db: Session = Depends(get_db)):
    return _homologacao_out(db, _da_coligada(db, HomologacaoQualidade, id, ctx, "Homologação"), True)


@router.post("/homologacoes", status_code=201)
def criar_homologacao(dados: HomologacaoIn, ctx: Contexto = Depends(perm(HOM, "incluir")),
                      db: Session = Depends(get_db)):
    h = svc.salvar_homologacao(db, ctx.coligada.id, dados)
    db.commit()
    return _homologacao_out(db, h, True)


@router.put("/homologacoes/{id}")
def alterar_homologacao(id: int, dados: HomologacaoIn, ctx: Contexto = Depends(perm(HOM, "alterar")),
                        db: Session = Depends(get_db)):
    h = svc.salvar_homologacao(db, ctx.coligada.id, dados,
                               _da_coligada(db, HomologacaoQualidade, id, ctx, "Homologação"))
    db.commit()
    return _homologacao_out(db, h, True)


@router.post("/homologacoes/{id}/avaliar")
def avaliar_homologacao(id: int, dados: AvaliarHomologacaoIn, ctx: Contexto = Depends(perm(HOM, "avaliar")),
                        db: Session = Depends(get_db)):
    h = svc.avaliar_homologacao(db, _da_coligada(db, HomologacaoQualidade, id, ctx, "Homologação"),
                                dados.justificativa, ctx.usuario.id)
    db.commit()
    return _homologacao_out(db, h, True)


@router.post("/homologacoes/{id}/suspender")
def suspender_homologacao(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(HOM, "suspender")),
                          db: Session = Depends(get_db)):
    h = svc.suspender_homologacao(db, _da_coligada(db, HomologacaoQualidade, id, ctx, "Homologação"), dados.motivo,
                                  ctx.usuario.id)
    db.commit()
    return _homologacao_out(db, h, True)


# ==== ERP-0266 instrumentos e calibrações =====================================================================

def _instrumento_out(db: Session, i: Instrumento, detalhe: bool = False) -> dict:
    d = _col(i, situacao=svc.situacao_instrumento(i))
    if detalhe:
        d["calibracoes"] = [_col(c) for c in db.scalars(select(Calibracao).where(
            Calibracao.instrumento_id == i.id).order_by(Calibracao.data_execucao.desc()))]
        d["eventos"] = _eventos(db, "INSTRUMENTO", i.id)
    return d


@router.get("/instrumentos")
def listar_instrumentos(situacao: str | None = None, ctx: Contexto = Depends(perm(CAL, "consultar")),
                        db: Session = Depends(get_db)):
    lista = [_instrumento_out(db, i) for i in db.scalars(select(Instrumento).where(
        Instrumento.coligada_id == ctx.coligada.id).order_by(Instrumento.codigo))]
    return [x for x in lista if x["situacao"] in situacao.upper().split(",")] if situacao else lista


@router.get("/instrumentos/{id}")
def obter_instrumento(id: int, ctx: Contexto = Depends(perm(CAL, "consultar")), db: Session = Depends(get_db)):
    return _instrumento_out(db, _da_coligada(db, Instrumento, id, ctx, "Instrumento"), True)


@router.post("/instrumentos", status_code=201)
def criar_instrumento(dados: InstrumentoIn, ctx: Contexto = Depends(perm(CAL, "incluir")),
                      db: Session = Depends(get_db)):
    i = svc.salvar_instrumento(db, ctx.coligada.id, dados)
    db.commit()
    return _instrumento_out(db, i, True)


@router.put("/instrumentos/{id}")
def alterar_instrumento(id: int, dados: InstrumentoIn, ctx: Contexto = Depends(perm(CAL, "alterar")),
                        db: Session = Depends(get_db)):
    i = svc.salvar_instrumento(db, ctx.coligada.id, dados, _da_coligada(db, Instrumento, id, ctx, "Instrumento"))
    db.commit()
    return _instrumento_out(db, i, True)


@router.post("/instrumentos/{id}/bloqueio")
def bloqueio_instrumento(id: int, dados: BloqueioInstrumentoIn, ctx: Contexto = Depends(perm(CAL, "bloquear")),
                         db: Session = Depends(get_db)):
    i = svc.bloquear_instrumento(db, _da_coligada(db, Instrumento, id, ctx, "Instrumento"), dados.bloquear,
                                 dados.motivo, ctx.usuario.id)
    db.commit()
    return _instrumento_out(db, i, True)


def _calibracao_da_coligada(db: Session, id: int, ctx: Contexto) -> Calibracao:
    c = db.get(Calibracao, id)
    if c is None or db.get(Instrumento, c.instrumento_id).coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Calibração não encontrada")
    return c


def _calibracao_out(db: Session, c: Calibracao, detalhe: bool = False) -> dict:
    i = db.get(Instrumento, c.instrumento_id)
    d = _col(c, "pontos", instrumento=f"{i.codigo} - {i.descricao}", tolerancia=i.tolerancia)
    if detalhe:
        d["eventos"] = _eventos(db, "CALIBRACAO", c.id)
    return d


@router.get("/calibracoes")
def listar_calibracoes(instrumento_id: int | None = None, status: str | None = None,
                       ctx: Contexto = Depends(perm(CAL, "consultar")), db: Session = Depends(get_db)):
    st = select(Calibracao).join(Instrumento, Instrumento.id == Calibracao.instrumento_id).where(
        Instrumento.coligada_id == ctx.coligada.id)
    st = _filtro_status(st, Calibracao, status)
    if instrumento_id:
        st = st.where(Calibracao.instrumento_id == instrumento_id)
    return [_calibracao_out(db, c) for c in db.scalars(st.order_by(Calibracao.data_execucao.desc()).limit(500))]


@router.get("/calibracoes/{id}")
def obter_calibracao(id: int, ctx: Contexto = Depends(perm(CAL, "consultar")), db: Session = Depends(get_db)):
    return _calibracao_out(db, _calibracao_da_coligada(db, id, ctx), True)


@router.post("/calibracoes", status_code=201)
def criar_calibracao(dados: CalibracaoIn, ctx: Contexto = Depends(perm(CAL, "incluir")),
                     db: Session = Depends(get_db)):
    c = svc.salvar_calibracao(db, ctx.coligada.id, dados, ctx.usuario.id)
    db.commit()
    return _calibracao_out(db, c, True)


@router.put("/calibracoes/{id}")
def alterar_calibracao(id: int, dados: CalibracaoIn, ctx: Contexto = Depends(perm(CAL, "alterar")),
                       db: Session = Depends(get_db)):
    c = svc.salvar_calibracao(db, ctx.coligada.id, dados, ctx.usuario.id, _calibracao_da_coligada(db, id, ctx))
    db.commit()
    return _calibracao_out(db, c, True)


@router.post("/calibracoes/{id}/efetivar")
def efetivar_calibracao(id: int, ctx: Contexto = Depends(perm(CAL, "efetivar")), db: Session = Depends(get_db)):
    c = svc.efetivar_calibracao(db, _calibracao_da_coligada(db, id, ctx), ctx.usuario.id)
    db.commit()
    return _calibracao_out(db, c, True)


@router.post("/calibracoes/{id}/cancelar")
def cancelar_calibracao(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(CAL, "alterar")),
                        db: Session = Depends(get_db)):
    c = _calibracao_da_coligada(db, id, ctx)
    if c.status != "RASCUNHO":
        raise RegraNegocio(f"Calibração {c.status.lower()} não pode ser cancelada")
    c.status = "CANCELADA"
    svc.evento(db, "CALIBRACAO", c.id, "Cancelada", dados.motivo, ctx.usuario.id)
    db.commit()
    return _calibracao_out(db, c, True)


# ==== ERP-0267 reclamações e garantia =========================================================================

def _reclamacao_out(db: Session, r: Reclamacao, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    nc = db.get(NaoConformidade, r.nao_conformidade_id) if r.nao_conformidade_id else None
    d = _col(r, "evidencias", cliente=n.parceiro(r.cliente_id), produto=n.produto(r.produto_id),
             lote=n.lote(r.lote_id), atrasada=r.status in ("ABERTA", "EM_ANALISE", "RESPONDIDA") and svc.atrasada(r),
             nc_numero=nc.numero if nc else None, nc_status=nc.status if nc else None)
    if detalhe:
        d["eventos"] = _eventos(db, "RECLAMACAO", r.id)
    return d


@router.get("/reclamacoes")
def listar_reclamacoes(status: str | None = None, cliente_id: int | None = None,
                       ctx: Contexto = Depends(perm(REC, "consultar")), db: Session = Depends(get_db)):
    st = _filtro_status(select(Reclamacao).where(Reclamacao.filial_id.in_(ctx.filiais_ids)), Reclamacao, status)
    if cliente_id:
        st = st.where(Reclamacao.cliente_id == cliente_id)
    return [_reclamacao_out(db, r) for r in db.scalars(st.order_by(Reclamacao.id.desc()).limit(500))]


@router.get("/reclamacoes/{id}")
def obter_reclamacao(id: int, ctx: Contexto = Depends(perm(REC, "consultar")), db: Session = Depends(get_db)):
    return _reclamacao_out(db, _da_filial(db, Reclamacao, id, ctx, "Reclamação"), True)


@router.post("/reclamacoes", status_code=201)
def criar_reclamacao(dados: ReclamacaoIn, ctx: Contexto = Depends(perm(REC, "incluir")),
                     db: Session = Depends(get_db)):
    r = svc.salvar_reclamacao(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _reclamacao_out(db, r, True)


@router.put("/reclamacoes/{id}")
def alterar_reclamacao(id: int, dados: ReclamacaoIn, ctx: Contexto = Depends(perm(REC, "alterar")),
                       db: Session = Depends(get_db)):
    r = _da_filial(db, Reclamacao, id, ctx, "Reclamação")
    r = svc.salvar_reclamacao(db, db.get(Filial, r.filial_id), dados, ctx.usuario.id, r)
    db.commit()
    return _reclamacao_out(db, r, True)


@router.post("/reclamacoes/{id}/analisar")
def analisar_reclamacao(id: int, dados: AnaliseReclamacaoIn, ctx: Contexto = Depends(perm(REC, "analisar")),
                        db: Session = Depends(get_db)):
    r = svc.analisar_reclamacao(db, _da_filial(db, Reclamacao, id, ctx, "Reclamação"), dados, ctx.usuario.id)
    db.commit()
    return _reclamacao_out(db, r, True)


@router.post("/reclamacoes/{id}/responder")
def responder_reclamacao(id: int, dados: RespostaReclamacaoIn, ctx: Contexto = Depends(perm(REC, "responder")),
                         db: Session = Depends(get_db)):
    r = svc.responder_reclamacao(db, _da_filial(db, Reclamacao, id, ctx, "Reclamação"), dados, ctx.usuario.id)
    db.commit()
    return _reclamacao_out(db, r, True)


@router.post("/reclamacoes/{id}/encerrar")
def encerrar_reclamacao(id: int, dados: AceiteIn, ctx: Contexto = Depends(perm(REC, "encerrar")),
                        db: Session = Depends(get_db)):
    r = svc.encerrar_reclamacao(db, _da_filial(db, Reclamacao, id, ctx, "Reclamação"), dados.aceite,
                                dados.observacao, ctx.usuario.id)
    db.commit()
    return _reclamacao_out(db, r, True)


@router.post("/reclamacoes/{id}/cancelar")
def cancelar_reclamacao(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(REC, "cancelar")),
                        db: Session = Depends(get_db)):
    r = svc.cancelar_reclamacao(db, _da_filial(db, Reclamacao, id, ctx, "Reclamação"), dados.motivo,
                                ctx.usuario.id)
    db.commit()
    return _reclamacao_out(db, r, True)


# ==== ERP-0268 indicadores e melhorias ========================================================================

def _indicador_out(db: Session, i: IndicadorQualidade, detalhe: bool = False) -> dict:
    ultima = i.serie[-1] if i.serie else None
    d = _col(i, "serie", ultimo_valor=ultima.valor if ultima else None,
             ultimo_resultado=ultima.resultado if ultima else None,
             pendente_plano=sum(1 for s in i.serie if s.resultado == "NAO_ATINGIDO" and not s.plano_melhoria),
             descricao_metrica=svc.METRICAS.get(i.metrica))
    if detalhe:
        d["eventos"] = _eventos(db, "INDICADOR", i.id)
    return d


@router.get("/indicadores")
def listar_indicadores(ctx: Contexto = Depends(perm(IND, "consultar")), db: Session = Depends(get_db)):
    return [_indicador_out(db, i) for i in db.scalars(select(IndicadorQualidade).where(
        IndicadorQualidade.coligada_id == ctx.coligada.id).order_by(IndicadorQualidade.codigo))]


@router.get("/indicadores/{id}")
def obter_indicador(id: int, ctx: Contexto = Depends(perm(IND, "consultar")), db: Session = Depends(get_db)):
    return _indicador_out(db, _da_coligada(db, IndicadorQualidade, id, ctx, "Indicador"), True)


@router.post("/indicadores", status_code=201)
def criar_indicador(dados: IndicadorIn, ctx: Contexto = Depends(perm(IND, "incluir")), db: Session = Depends(get_db)):
    i = svc.salvar_indicador(db, ctx.coligada.id, dados)
    db.commit()
    return _indicador_out(db, i, True)


@router.put("/indicadores/{id}")
def alterar_indicador(id: int, dados: IndicadorIn, ctx: Contexto = Depends(perm(IND, "alterar")),
                      db: Session = Depends(get_db)):
    i = svc.salvar_indicador(db, ctx.coligada.id, dados, _da_coligada(db, IndicadorQualidade, id, ctx, "Indicador"))
    db.commit()
    return _indicador_out(db, i, True)


@router.post("/indicadores/{id}/apurar")
def apurar_indicador(id: int, dados: ApurarIn, ctx: Contexto = Depends(perm(IND, "apurar")),
                     db: Session = Depends(get_db)):
    i = _da_coligada(db, IndicadorQualidade, id, ctx, "Indicador")
    svc.apurar_indicador(db, i, dados.competencia, dados.valor, ctx.filiais_ids, ctx.usuario.id)
    db.commit()
    return _indicador_out(db, i, True)


@router.post("/indicadores/{id}/serie/{serie_id}/plano")
def plano_melhoria(id: int, serie_id: int, dados: PlanoMelhoriaIn, ctx: Contexto = Depends(perm(IND, "apurar")),
                   db: Session = Depends(get_db)):
    i = _da_coligada(db, IndicadorQualidade, id, ctx, "Indicador")
    svc.plano_melhoria(db, i, serie_id, dados, ctx.filial, ctx.usuario.id)
    db.commit()
    return _indicador_out(db, i, True)
