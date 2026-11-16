"""Rotas da Manutenção e facilities (Atlas ERP-0269 a ERP-0278), em `/api/manutencao/...`."""
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.cadastros.models import Parceiro, Produto
from app.modules.core.models import Filial, Usuario
from app.modules.estoque.models import LocalEstoque
from app.modules.manutencao import service as svc
from app.modules.manutencao.models import (
    ApontamentoOrdem, ChamadoContrato, ContratoManutencao, Equipamento, InspecaoFacilities, MedicaoContrato,
    OrdemManutencao, ParadaEquipamento, PecaManutencao, PlanoPreventivo, SolicitacaoManutencao,
)
from app.modules.manutencao.schemas import (
    ApontamentoIn, ChamadoAtualizarIn, ChamadoIn, ConcluirInspecaoIn, ConcluirOrdemIn, ContratoIn, EncerrarParadaIn,
    EquipamentoIn, GerarOrdemIn, GerarPreventivasIn, InspecaoIn, MedicaoIn, MotivoIn, OrdemIn, ParadaIn, ParametrosIn,
    LeituraIn, PecaIn, PlanoIn, ReposicaoIn, SolicitacaoIn,
)
from app.modules.patrimonio.models import Bem
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/manutencao", tags=["Manutenção e facilities"])

(PAR, EQP, PLN, SOL, OS, EXE, PRD, PEC, CTR, INS, IND) = (
    "MAN_PARAMETROS", "MAN_EQUIPAMENTOS", "MAN_PLANOS", "MAN_SOLICITACOES", "MAN_ORDENS", "MAN_EXECUCAO",
    "MAN_PARADAS", "MAN_PECAS", "MAN_CONTRATOS", "MAN_INSPECOES", "MAN_INDICADORES")


class ReprogramarIn(BaseModel):
    data: date
    motivo: str = Field(min_length=3, max_length=255)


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

    def equipamento(self, id_):
        return self._get(Equipamento, id_, lambda e: f"{e.codigo} - {e.descricao}")

    def produto(self, id_):
        return self._get(Produto, id_, lambda p: f"{p.codigo} - {p.descricao}")

    def local(self, id_):
        return self._get(LocalEstoque, id_, lambda x: f"{x.codigo} - {x.descricao}")

    def parceiro(self, id_):
        return self._get(Parceiro, id_, lambda p: p.nome)

    def usuario(self, id_):
        return self._get(Usuario, id_, lambda u: u.nome)

    def bem(self, id_):
        return self._get(Bem, id_, lambda b: f"{b.plaqueta} - {b.descricao}")


def _da_filial(db: Session, modelo, id: int, ctx: Contexto, nome: str):
    o = db.get(modelo, id)
    if o is None or o.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, f"{nome} não encontrado(a)")
    return o


def _filial(db: Session, o) -> Filial:
    return db.get(Filial, o.filial_id)


def _eventos(db: Session, tipo: str, id_: int) -> list[dict]:
    return [_col(e) for e in svc.eventos(db, tipo, id_)]


def _filtro_status(st, modelo, status: str | None):
    return st.where(modelo.status.in_(status.upper().split(","))) if status else st


# ==== parâmetros ===============================================================================================

@router.get("/parametros")
def ver_parametros(ctx: Contexto = Depends(perm(PAR, "consultar")), db: Session = Depends(get_db)):
    p = svc.parametros(db, ctx.coligada.id)
    db.commit()
    return _col(p)


@router.put("/parametros")
def salvar_parametros(dados: ParametrosIn, ctx: Contexto = Depends(perm(PAR, "alterar")),
                      db: Session = Depends(get_db)):
    p = svc.salvar_parametros(db, ctx.coligada.id, dados)
    db.commit()
    return _col(p)


# ==== ERP-0269 equipamentos ======================================================================================

def _equipamento_out(db: Session, e: Equipamento, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    d = _col(e, "pecas", bem=n.bem(e.bem_id), responsavel=n.usuario(e.responsavel_id), **svc.status_manutencao(db, e))
    for pc in d["pecas"]:
        pc["produto"] = n.produto(pc["produto_id"])
    if detalhe:
        d["eventos"] = _eventos(db, "EQUIPAMENTO", e.id)
        d["ordens"] = [{"id": o.id, "numero": o.numero, "tipo": o.tipo, "status": o.status,
                        "inicio_previsto": o.inicio_previsto, "custo_total": o.custo_total}
                       for o in db.scalars(select(OrdemManutencao).where(OrdemManutencao.equipamento_id == e.id)
                                           .order_by(OrdemManutencao.id.desc()).limit(20))]
        d["planos"] = [{"id": p.id, "numero": p.numero, "descricao": p.descricao, "status": p.status,
                        "proxima_execucao": p.proxima_execucao}
                       for p in db.scalars(select(PlanoPreventivo).where(PlanoPreventivo.equipamento_id == e.id))]
    return d


@router.get("/equipamentos")
def listar_equipamentos(status: str | None = None, criticidade: str | None = None, q: str | None = None,
                        ctx: Contexto = Depends(perm(EQP, "consultar")), db: Session = Depends(get_db)):
    st = _filtro_status(select(Equipamento).where(Equipamento.filial_id.in_(ctx.filiais_ids)), Equipamento, status)
    if criticidade:
        st = st.where(Equipamento.criticidade == criticidade.upper())
    if q:
        st = st.where(or_(Equipamento.codigo.ilike(f"%{q}%"), Equipamento.descricao.ilike(f"%{q}%")))
    return [_equipamento_out(db, e) for e in db.scalars(st.order_by(Equipamento.codigo))]


@router.get("/bens-disponiveis")
def bens_disponiveis(ctx: Contexto = Depends(perm(EQP, "consultar")), db: Session = Depends(get_db)):
    """Bens patrimoniais ativos da filial ainda sem equipamento (para vincular no cadastro)."""
    usados = select(Equipamento.bem_id).where(Equipamento.bem_id.is_not(None))
    return [{"id": b.id, "plaqueta": b.plaqueta, "descricao": b.descricao, "localizacao": b.localizacao,
             "centro_custo_id": b.centro_custo_id, "filial_id": b.filial_id}
            for b in db.scalars(select(Bem).where(Bem.filial_id.in_(ctx.filiais_ids), Bem.status == "ATIVO",
                                                  Bem.id.not_in(usados)).order_by(Bem.plaqueta))]


@router.post("/equipamentos", status_code=201)
def criar_equipamento(dados: EquipamentoIn, ctx: Contexto = Depends(perm(EQP, "incluir")),
                      db: Session = Depends(get_db)):
    e = svc.salvar_equipamento(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _equipamento_out(db, e, True)


@router.get("/equipamentos/{id}")
def ver_equipamento(id: int, ctx: Contexto = Depends(perm(EQP, "consultar")), db: Session = Depends(get_db)):
    return _equipamento_out(db, _da_filial(db, Equipamento, id, ctx, "Equipamento"), True)


@router.put("/equipamentos/{id}")
def alterar_equipamento(id: int, dados: EquipamentoIn, ctx: Contexto = Depends(perm(EQP, "alterar")),
                        db: Session = Depends(get_db)):
    e = _da_filial(db, Equipamento, id, ctx, "Equipamento")
    e = svc.salvar_equipamento(db, _filial(db, e), dados, ctx.usuario.id, e)
    db.commit()
    return _equipamento_out(db, e, True)


@router.post("/equipamentos/{id}/inativar")
def inativar_equipamento(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(EQP, "inativar")),
                         db: Session = Depends(get_db)):
    e = svc.inativar_equipamento(db, _da_filial(db, Equipamento, id, ctx, "Equipamento"), dados.motivo,
                                 ctx.usuario.id)
    db.commit()
    return _equipamento_out(db, e, True)


@router.post("/equipamentos/{id}/reativar")
def reativar_equipamento(id: int, ctx: Contexto = Depends(perm(EQP, "inativar")), db: Session = Depends(get_db)):
    e = svc.reativar_equipamento(db, _da_filial(db, Equipamento, id, ctx, "Equipamento"), ctx.usuario.id)
    db.commit()
    return _equipamento_out(db, e, True)


# ==== ERP-0270 planos preventivos e calendário ======================================================================

def _plano_out(db: Session, p: PlanoPreventivo, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    d = _col(p, "tarefas", equipamento=n.equipamento(p.equipamento_id),
             vencido=p.status == "ATIVO" and p.proxima_execucao < date.today(),
             proximas=[svc.somar_periodo(p.proxima_execucao, p.periodicidade, i) for i in range(4)])
    if detalhe:
        d["eventos"] = _eventos(db, "PLANO", p.id)
        d["ordens"] = [{"id": o.id, "numero": o.numero, "status": o.status, "inicio_previsto": o.inicio_previsto}
                       for o in db.scalars(select(OrdemManutencao).where(OrdemManutencao.plano_id == p.id)
                                           .order_by(OrdemManutencao.id.desc()).limit(20))]
    return d


@router.get("/planos")
def listar_planos(status: str | None = None, equipamento_id: int | None = None,
                  ctx: Contexto = Depends(perm(PLN, "consultar")), db: Session = Depends(get_db)):
    st = _filtro_status(select(PlanoPreventivo).where(PlanoPreventivo.filial_id.in_(ctx.filiais_ids)),
                        PlanoPreventivo, status)
    if equipamento_id:
        st = st.where(PlanoPreventivo.equipamento_id == equipamento_id)
    return [_plano_out(db, p) for p in db.scalars(st.order_by(PlanoPreventivo.proxima_execucao))]


@router.get("/calendario")
def calendario(inicio: date | None = None, fim: date | None = None, equipamento_id: int | None = None,
               ctx: Contexto = Depends(perm(PLN, "consultar")), db: Session = Depends(get_db)):
    inicio = inicio or date.today().replace(day=1)
    fim = fim or inicio + timedelta(days=41)
    return svc.calendario(db, ctx.filiais_ids, inicio, fim, equipamento_id)


@router.post("/planos", status_code=201)
def criar_plano(dados: PlanoIn, ctx: Contexto = Depends(perm(PLN, "incluir")), db: Session = Depends(get_db)):
    p = svc.salvar_plano(db, ctx.filiais_ids, dados, ctx.usuario.id)
    db.commit()
    return _plano_out(db, p, True)


@router.post("/planos/gerar")
def gerar_preventivas(dados: GerarPreventivasIn, ctx: Contexto = Depends(perm(PLN, "gerar")),
                      db: Session = Depends(get_db)):
    if dados.plano_id is not None:
        _da_filial(db, PlanoPreventivo, dados.plano_id, ctx, "Plano")
    criadas = svc.gerar_preventivas(db, ctx.filiais_ids, dados.ate, ctx.usuario.id, dados.plano_id)
    db.commit()
    return [{"id": o.id, "numero": o.numero, "plano_id": o.plano_id, "inicio_previsto": o.inicio_previsto}
            for o in criadas]


@router.get("/planos/{id}")
def ver_plano(id: int, ctx: Contexto = Depends(perm(PLN, "consultar")), db: Session = Depends(get_db)):
    return _plano_out(db, _da_filial(db, PlanoPreventivo, id, ctx, "Plano"), True)


@router.put("/planos/{id}")
def alterar_plano(id: int, dados: PlanoIn, ctx: Contexto = Depends(perm(PLN, "alterar")),
                  db: Session = Depends(get_db)):
    p = svc.salvar_plano(db, ctx.filiais_ids, dados, ctx.usuario.id, _da_filial(db, PlanoPreventivo, id, ctx, "Plano"))
    db.commit()
    return _plano_out(db, p, True)


@router.post("/planos/{id}/ativar")
def ativar_plano(id: int, ctx: Contexto = Depends(perm(PLN, "ativar")), db: Session = Depends(get_db)):
    p = svc.ativar_plano(db, _da_filial(db, PlanoPreventivo, id, ctx, "Plano"), ctx.usuario.id)
    db.commit()
    return _plano_out(db, p, True)


@router.post("/planos/{id}/suspender")
def suspender_plano(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(PLN, "suspender")),
                    db: Session = Depends(get_db)):
    p = svc.suspender_plano(db, _da_filial(db, PlanoPreventivo, id, ctx, "Plano"), dados.motivo, ctx.usuario.id)
    db.commit()
    return _plano_out(db, p, True)


@router.post("/planos/{id}/encerrar")
def encerrar_plano(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(PLN, "encerrar")),
                   db: Session = Depends(get_db)):
    p = svc.suspender_plano(db, _da_filial(db, PlanoPreventivo, id, ctx, "Plano"), dados.motivo, ctx.usuario.id,
                            encerrar=True)
    db.commit()
    return _plano_out(db, p, True)


@router.post("/planos/{id}/reprogramar")
def reprogramar_plano(id: int, dados: ReprogramarIn, ctx: Contexto = Depends(perm(PLN, "alterar")),
                      db: Session = Depends(get_db)):
    p = svc.reprogramar_plano(db, _da_filial(db, PlanoPreventivo, id, ctx, "Plano"), dados.data, dados.motivo,
                              ctx.usuario.id)
    db.commit()
    return _plano_out(db, p, True)


# ==== ERP-0271 solicitações =======================================================================================

def _solicitacao_out(db: Session, s: SolicitacaoManutencao, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    d = _col(s, "evidencias", equipamento=n.equipamento(s.equipamento_id), triado_por_nome=n.usuario(s.triado_por),
             ordem_numero=db.get(OrdemManutencao, s.ordem_id).numero if s.ordem_id else None,
             atrasada=s.status in ("ABERTA", "APROVADA") and s.prazo_desejado < date.today())
    if detalhe:
        d["eventos"] = _eventos(db, "SOLICITACAO", s.id)
    return d


@router.get("/solicitacoes")
def listar_solicitacoes(status: str | None = None, prioridade: str | None = None,
                        ctx: Contexto = Depends(perm(SOL, "consultar")), db: Session = Depends(get_db)):
    st = _filtro_status(select(SolicitacaoManutencao).where(SolicitacaoManutencao.filial_id.in_(ctx.filiais_ids)),
                        SolicitacaoManutencao, status)
    if prioridade:
        st = st.where(SolicitacaoManutencao.prioridade == prioridade.upper())
    return [_solicitacao_out(db, s) for s in db.scalars(st.order_by(SolicitacaoManutencao.id.desc()))]


@router.post("/solicitacoes", status_code=201)
def criar_solicitacao(dados: SolicitacaoIn, ctx: Contexto = Depends(perm(SOL, "incluir")),
                      db: Session = Depends(get_db)):
    s = svc.salvar_solicitacao(db, ctx.exigir_filial(), dados, ctx.usuario)
    db.commit()
    return _solicitacao_out(db, s, True)


@router.get("/solicitacoes/{id}")
def ver_solicitacao(id: int, ctx: Contexto = Depends(perm(SOL, "consultar")), db: Session = Depends(get_db)):
    return _solicitacao_out(db, _da_filial(db, SolicitacaoManutencao, id, ctx, "Solicitação"), True)


@router.put("/solicitacoes/{id}")
def alterar_solicitacao(id: int, dados: SolicitacaoIn, ctx: Contexto = Depends(perm(SOL, "alterar")),
                        db: Session = Depends(get_db)):
    s = _da_filial(db, SolicitacaoManutencao, id, ctx, "Solicitação")
    s = svc.salvar_solicitacao(db, _filial(db, s), dados, ctx.usuario, s)
    db.commit()
    return _solicitacao_out(db, s, True)


@router.post("/solicitacoes/{id}/aprovar")
def aprovar_solicitacao(id: int, ctx: Contexto = Depends(perm(SOL, "aprovar")), db: Session = Depends(get_db)):
    s = svc.aprovar_solicitacao(db, _da_filial(db, SolicitacaoManutencao, id, ctx, "Solicitação"), ctx.usuario.id)
    db.commit()
    return _solicitacao_out(db, s, True)


@router.post("/solicitacoes/{id}/rejeitar")
def rejeitar_solicitacao(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(SOL, "rejeitar")),
                         db: Session = Depends(get_db)):
    s = svc.recusar_solicitacao(db, _da_filial(db, SolicitacaoManutencao, id, ctx, "Solicitação"), dados.motivo,
                                ctx.usuario.id)
    db.commit()
    return _solicitacao_out(db, s, True)


@router.post("/solicitacoes/{id}/cancelar")
def cancelar_solicitacao(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(SOL, "cancelar")),
                         db: Session = Depends(get_db)):
    s = svc.recusar_solicitacao(db, _da_filial(db, SolicitacaoManutencao, id, ctx, "Solicitação"), dados.motivo,
                                ctx.usuario.id, cancelar=True)
    db.commit()
    return _solicitacao_out(db, s, True)


@router.post("/solicitacoes/{id}/gerar-ordem", status_code=201)
def gerar_ordem(id: int, dados: GerarOrdemIn, ctx: Contexto = Depends(perm(OS, "incluir")),
                db: Session = Depends(get_db)):
    o = svc.gerar_ordem_da_solicitacao(db, _da_filial(db, SolicitacaoManutencao, id, ctx, "Solicitação"), dados,
                                       ctx.usuario.id)
    db.commit()
    return _ordem_out(db, o, True)


# ==== ERP-0272 ordens e ERP-0273 execução ============================================================================

def _ordem_out(db: Session, o: OrdemManutencao, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    d = _col(o, "operacoes", equipamento=n.equipamento(o.equipamento_id), fornecedor=n.parceiro(o.fornecedor_id),
             horas_previstas=svc.horas_previstas(o),
             solicitacao_numero=db.get(SolicitacaoManutencao, o.solicitacao_id).numero if o.solicitacao_id else None,
             plano_numero=db.get(PlanoPreventivo, o.plano_id).numero if o.plano_id else None,
             contrato_numero=db.get(ContratoManutencao, o.contrato_id).numero if o.contrato_id else None,
             atrasada=o.status in svc.OS_ABERTAS and o.fim_previsto < svc.agora())
    d["pecas"] = [_col(pc, produto=n.produto(pc.produto_id), local=n.local(pc.local_id)) for pc in o.pecas]
    if detalhe:
        d["eventos"] = _eventos(db, "ORDEM", o.id)
        d["apontamentos"] = [
            _col(a, "consumos", usuario=n.usuario(a.usuario_id))
            for a in db.scalars(select(ApontamentoOrdem).where(ApontamentoOrdem.ordem_id == o.id)
                                .order_by(ApontamentoOrdem.id))]
        for a in d["apontamentos"]:
            for c in a["consumos"]:
                c["produto"], c["local"] = n.produto(c["produto_id"]), n.local(c["local_id"])
    return d


@router.get("/ordens")
def listar_ordens(status: str | None = None, tipo: str | None = None, equipamento_id: int | None = None,
                  ctx: Contexto = Depends(perm(OS, "consultar")), db: Session = Depends(get_db)):
    st = _filtro_status(select(OrdemManutencao).where(OrdemManutencao.filial_id.in_(ctx.filiais_ids)),
                        OrdemManutencao, status)
    if tipo:
        st = st.where(OrdemManutencao.tipo == tipo.upper())
    if equipamento_id:
        st = st.where(OrdemManutencao.equipamento_id == equipamento_id)
    return [_ordem_out(db, o) for o in db.scalars(st.order_by(OrdemManutencao.id.desc()))]


@router.get("/execucao")
def fila_execucao(ctx: Contexto = Depends(perm(EXE, "consultar")), db: Session = Depends(get_db)):
    """OS liberadas e em execução (fila do técnico)."""
    st = select(OrdemManutencao).where(OrdemManutencao.filial_id.in_(ctx.filiais_ids),
                                       OrdemManutencao.status.in_(("PLANEJADA", "EM_EXECUCAO")))
    return [_ordem_out(db, o) for o in db.scalars(st.order_by(OrdemManutencao.inicio_previsto))]


@router.post("/ordens", status_code=201)
def criar_ordem(dados: OrdemIn, ctx: Contexto = Depends(perm(OS, "incluir")), db: Session = Depends(get_db)):
    o = svc.salvar_ordem(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _ordem_out(db, o, True)


@router.get("/ordens/{id}")
def ver_ordem(id: int, ctx: Contexto = Depends(perm(OS, "consultar")), db: Session = Depends(get_db)):
    return _ordem_out(db, _da_filial(db, OrdemManutencao, id, ctx, "OS"), True)


@router.put("/ordens/{id}")
def alterar_ordem(id: int, dados: OrdemIn, ctx: Contexto = Depends(perm(OS, "alterar")),
                  db: Session = Depends(get_db)):
    o = _da_filial(db, OrdemManutencao, id, ctx, "OS")
    o = svc.salvar_ordem(db, _filial(db, o), dados, ctx.usuario.id, o)
    db.commit()
    return _ordem_out(db, o, True)


@router.post("/ordens/{id}/liberar")
def liberar_ordem(id: int, ctx: Contexto = Depends(perm(OS, "liberar")), db: Session = Depends(get_db)):
    o = svc.liberar_ordem(db, _da_filial(db, OrdemManutencao, id, ctx, "OS"), ctx.usuario.id)
    db.commit()
    return _ordem_out(db, o, True)


@router.post("/ordens/{id}/iniciar")
def iniciar_ordem(id: int, ctx: Contexto = Depends(perm(EXE, "executar")), db: Session = Depends(get_db)):
    o = svc.iniciar_ordem(db, _da_filial(db, OrdemManutencao, id, ctx, "OS"), ctx.usuario.id)
    db.commit()
    return _ordem_out(db, o, True)


@router.post("/ordens/{id}/apontamentos", status_code=201)
def apontar(id: int, dados: ApontamentoIn, ctx: Contexto = Depends(perm(EXE, "executar")),
            db: Session = Depends(get_db)):
    o = _da_filial(db, OrdemManutencao, id, ctx, "OS")
    svc.registrar_apontamento(db, o, dados, ctx.usuario.id)
    db.commit()
    return _ordem_out(db, o, True)


@router.post("/ordens/{id}/apontamentos/{apontamento_id}/estornar")
def estornar_apontamento(id: int, apontamento_id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(EXE, "estornar")),
                         db: Session = Depends(get_db)):
    o = _da_filial(db, OrdemManutencao, id, ctx, "OS")
    ap = db.get(ApontamentoOrdem, apontamento_id)
    if ap is None or ap.ordem_id != o.id:
        raise HTTPException(404, "Apontamento não encontrado")
    svc.estornar_apontamento(db, o, ap, dados.motivo, ctx.usuario.id)
    db.commit()
    return _ordem_out(db, o, True)


@router.post("/ordens/{id}/concluir")
def concluir_ordem(id: int, dados: ConcluirOrdemIn, ctx: Contexto = Depends(perm(OS, "concluir")),
                   db: Session = Depends(get_db)):
    o = svc.concluir_ordem(db, _da_filial(db, OrdemManutencao, id, ctx, "OS"), dados, ctx.usuario.id)
    db.commit()
    return _ordem_out(db, o, True)


@router.post("/ordens/{id}/cancelar")
def cancelar_ordem(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(OS, "cancelar")),
                   db: Session = Depends(get_db)):
    o = svc.cancelar_ordem(db, _da_filial(db, OrdemManutencao, id, ctx, "OS"), dados.motivo, ctx.usuario.id)
    db.commit()
    return _ordem_out(db, o, True)


# ==== ERP-0274 paradas ==============================================================================================

def _parada_out(db: Session, p: ParadaEquipamento, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    fim = p.fim or (svc.agora() if p.status == "ABERTA" else None)
    d = _col(p, "eventos", equipamento=n.equipamento(p.equipamento_id), responsavel=n.usuario(p.responsavel_id),
             duracao_horas=svc._horas(p.inicio, fim) if fim else None,
             ordem_numero=db.get(OrdemManutencao, p.ordem_id).numero if p.ordem_id else None)
    if detalhe:
        d["historico"] = _eventos(db, "PARADA", p.id)
    return d


@router.get("/paradas")
def listar_paradas(status: str | None = None, equipamento_id: int | None = None,
                   ctx: Contexto = Depends(perm(PRD, "consultar")), db: Session = Depends(get_db)):
    st = _filtro_status(select(ParadaEquipamento).where(ParadaEquipamento.filial_id.in_(ctx.filiais_ids)),
                        ParadaEquipamento, status)
    if equipamento_id:
        st = st.where(ParadaEquipamento.equipamento_id == equipamento_id)
    return [_parada_out(db, p) for p in db.scalars(st.order_by(ParadaEquipamento.inicio.desc()))]


@router.post("/paradas", status_code=201)
def criar_parada(dados: ParadaIn, ctx: Contexto = Depends(perm(PRD, "incluir")), db: Session = Depends(get_db)):
    p = svc.salvar_parada(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _parada_out(db, p, True)


@router.get("/paradas/{id}")
def ver_parada(id: int, ctx: Contexto = Depends(perm(PRD, "consultar")), db: Session = Depends(get_db)):
    return _parada_out(db, _da_filial(db, ParadaEquipamento, id, ctx, "Parada"), True)


@router.put("/paradas/{id}")
def alterar_parada(id: int, dados: ParadaIn, ctx: Contexto = Depends(perm(PRD, "alterar")),
                   db: Session = Depends(get_db)):
    p = _da_filial(db, ParadaEquipamento, id, ctx, "Parada")
    p = svc.salvar_parada(db, _filial(db, p), dados, ctx.usuario.id, p)
    db.commit()
    return _parada_out(db, p, True)


@router.post("/paradas/{id}/encerrar")
def encerrar_parada(id: int, dados: EncerrarParadaIn, ctx: Contexto = Depends(perm(PRD, "encerrar")),
                    db: Session = Depends(get_db)):
    p = svc.encerrar_parada(db, _da_filial(db, ParadaEquipamento, id, ctx, "Parada"), dados, ctx.usuario.id)
    db.commit()
    return _parada_out(db, p, True)


@router.post("/paradas/{id}/cancelar")
def cancelar_parada(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(PRD, "cancelar")),
                    db: Session = Depends(get_db)):
    p = svc.cancelar_parada(db, _da_filial(db, ParadaEquipamento, id, ctx, "Parada"), dados.motivo, ctx.usuario.id)
    db.commit()
    return _parada_out(db, p, True)


# ==== ERP-0275 peças e ferramentas ====================================================================================

def _peca_out(db: Session, p: PecaManutencao, detalhe: bool = False) -> dict:
    from app.modules.compras.models import Requisicao
    n = _Nomes(db)
    req = db.get(Requisicao, p.requisicao_id) if p.requisicao_id else None
    d = _col(p, produto=n.produto(p.produto_id), local=n.local(p.local_id),
             equipamento=n.equipamento(p.equipamento_id), **svc.posicao_peca(db, p),
             requisicao_numero=req.numero if req else None, requisicao_status=req.status if req else None)
    if detalhe:
        d["saidas"] = svc.saidas_peca(db, p)
        d["eventos"] = _eventos(db, "PECA", p.id)
    return d


@router.get("/pecas")
def listar_pecas(tipo: str | None = None, abaixo_minimo: bool = False, ctx: Contexto = Depends(perm(PEC, "consultar")),
                 db: Session = Depends(get_db)):
    st = select(PecaManutencao).where(PecaManutencao.filial_id.in_(ctx.filiais_ids), PecaManutencao.ativo.is_(True))
    if tipo:
        st = st.where(PecaManutencao.tipo == tipo.upper())
    linhas = [_peca_out(db, p) for p in db.scalars(st.order_by(PecaManutencao.id))]
    return [x for x in linhas if x["abaixo_minimo"]] if abaixo_minimo else linhas


@router.post("/pecas", status_code=201)
def criar_peca(dados: PecaIn, ctx: Contexto = Depends(perm(PEC, "incluir")), db: Session = Depends(get_db)):
    p = svc.salvar_peca(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _peca_out(db, p, True)


@router.get("/pecas/{id}")
def ver_peca(id: int, ctx: Contexto = Depends(perm(PEC, "consultar")), db: Session = Depends(get_db)):
    return _peca_out(db, _da_filial(db, PecaManutencao, id, ctx, "Peça"), True)


@router.put("/pecas/{id}")
def alterar_peca(id: int, dados: PecaIn, ctx: Contexto = Depends(perm(PEC, "alterar")),
                 db: Session = Depends(get_db)):
    p = _da_filial(db, PecaManutencao, id, ctx, "Peça")
    p = svc.salvar_peca(db, _filial(db, p), dados, ctx.usuario.id, p)
    db.commit()
    return _peca_out(db, p, True)


@router.post("/pecas/{id}/requisitar")
def requisitar_reposicao(id: int, dados: ReposicaoIn, ctx: Contexto = Depends(perm(PEC, "requisitar")),
                         db: Session = Depends(get_db)):
    p = _da_filial(db, PecaManutencao, id, ctx, "Peça")
    svc.requisitar_reposicao(db, p, dados, ctx.usuario.id)
    db.commit()
    return _peca_out(db, p, True)


@router.post("/pecas/{id}/inativar")
def inativar_peca(id: int, ctx: Contexto = Depends(perm(PEC, "alterar")), db: Session = Depends(get_db)):
    p = _da_filial(db, PecaManutencao, id, ctx, "Peça")
    p.ativo = False
    svc.evento(db, "PECA", p.id, "Inativada", "", p.filial_id, ctx.usuario.id)
    db.commit()
    return _peca_out(db, p)


# ==== ERP-0276 contratos ===============================================================================================

def _contrato_out(db: Session, c: ContratoManutencao, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    d = _col(c, prestador=n.parceiro(c.prestador_id),
             equipamentos=[{"equipamento_id": x.equipamento_id, "equipamento": n.equipamento(x.equipamento_id)}
                           for x in c.equipamentos],
             vencendo=c.status == "VIGENTE" and c.vigencia_fim <= date.today() + timedelta(days=30))
    d["chamados"] = [_col(ch, dentro_sla=svc.dentro_sla(ch),
                          ordem_numero=db.get(OrdemManutencao, ch.ordem_id).numero if ch.ordem_id else None)
                     for ch in c.chamados]
    if detalhe:
        d["medicoes"] = [_col(m) for m in db.scalars(select(MedicaoContrato).where(
            MedicaoContrato.contrato_id == c.id).order_by(MedicaoContrato.competencia))]
        d["eventos"] = _eventos(db, "CONTRATO", c.id)
    return d


@router.get("/contratos")
def listar_contratos(status: str | None = None, ctx: Contexto = Depends(perm(CTR, "consultar")),
                     db: Session = Depends(get_db)):
    st = _filtro_status(select(ContratoManutencao).where(ContratoManutencao.filial_id.in_(ctx.filiais_ids)),
                        ContratoManutencao, status)
    return [_contrato_out(db, c) for c in db.scalars(st.order_by(ContratoManutencao.id.desc()))]


@router.post("/contratos", status_code=201)
def criar_contrato(dados: ContratoIn, ctx: Contexto = Depends(perm(CTR, "incluir")), db: Session = Depends(get_db)):
    c = svc.salvar_contrato(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _contrato_out(db, c, True)


@router.get("/contratos/{id}")
def ver_contrato(id: int, ctx: Contexto = Depends(perm(CTR, "consultar")), db: Session = Depends(get_db)):
    return _contrato_out(db, _da_filial(db, ContratoManutencao, id, ctx, "Contrato"), True)


@router.put("/contratos/{id}")
def alterar_contrato(id: int, dados: ContratoIn, ctx: Contexto = Depends(perm(CTR, "alterar")),
                     db: Session = Depends(get_db)):
    c = _da_filial(db, ContratoManutencao, id, ctx, "Contrato")
    c = svc.salvar_contrato(db, _filial(db, c), dados, ctx.usuario.id, c)
    db.commit()
    return _contrato_out(db, c, True)


@router.post("/contratos/{id}/ativar")
def ativar_contrato(id: int, ctx: Contexto = Depends(perm(CTR, "ativar")), db: Session = Depends(get_db)):
    c = svc.ativar_contrato(db, _da_filial(db, ContratoManutencao, id, ctx, "Contrato"), ctx.usuario.id)
    db.commit()
    return _contrato_out(db, c, True)


@router.post("/contratos/{id}/encerrar")
def encerrar_contrato(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(CTR, "encerrar")),
                      db: Session = Depends(get_db)):
    c = svc.encerrar_contrato(db, _da_filial(db, ContratoManutencao, id, ctx, "Contrato"), dados.motivo,
                              ctx.usuario.id)
    db.commit()
    return _contrato_out(db, c, True)


@router.post("/contratos/{id}/cancelar")
def cancelar_contrato(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(CTR, "cancelar")),
                      db: Session = Depends(get_db)):
    c = svc.encerrar_contrato(db, _da_filial(db, ContratoManutencao, id, ctx, "Contrato"), dados.motivo,
                              ctx.usuario.id, cancelar=True)
    db.commit()
    return _contrato_out(db, c, True)


@router.post("/contratos/{id}/chamados", status_code=201)
def registrar_chamado(id: int, dados: ChamadoIn, ctx: Contexto = Depends(perm(CTR, "alterar")),
                      db: Session = Depends(get_db)):
    c = _da_filial(db, ContratoManutencao, id, ctx, "Contrato")
    svc.registrar_chamado(db, c, dados, ctx.usuario.id)
    db.commit()
    return _contrato_out(db, c, True)


@router.put("/contratos/{id}/chamados/{chamado_id}")
def atualizar_chamado(id: int, chamado_id: int, dados: ChamadoAtualizarIn,
                      ctx: Contexto = Depends(perm(CTR, "alterar")), db: Session = Depends(get_db)):
    c = _da_filial(db, ContratoManutencao, id, ctx, "Contrato")
    ch = db.get(ChamadoContrato, chamado_id)
    if ch is None or ch.contrato_id != c.id:
        raise HTTPException(404, "Chamado não encontrado")
    svc.atualizar_chamado(db, c, ch, dados, ctx.usuario.id)
    db.commit()
    return _contrato_out(db, c, True)


@router.post("/contratos/{id}/medicoes", status_code=201)
def medir_contrato(id: int, dados: MedicaoIn, ctx: Contexto = Depends(perm(CTR, "medir")),
                   db: Session = Depends(get_db)):
    c = _da_filial(db, ContratoManutencao, id, ctx, "Contrato")
    svc.medir_contrato(db, c, dados, ctx.usuario.id)
    db.commit()
    return _contrato_out(db, c, True)


@router.post("/contratos/{id}/medicoes/{medicao_id}/cancelar")
def cancelar_medicao(id: int, medicao_id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(CTR, "medir")),
                     db: Session = Depends(get_db)):
    c = _da_filial(db, ContratoManutencao, id, ctx, "Contrato")
    m = db.get(MedicaoContrato, medicao_id)
    if m is None or m.contrato_id != c.id:
        raise HTTPException(404, "Medição não encontrada")
    svc.cancelar_medicao(db, c, m, dados.motivo, ctx.usuario.id)
    db.commit()
    return _contrato_out(db, c, True)


# ==== ERP-0277 inspeções de facilities ================================================================================

def _inspecao_out(db: Session, i: InspecaoFacilities, detalhe: bool = False) -> dict:
    n = _Nomes(db)
    s = db.get(SolicitacaoManutencao, i.solicitacao_id) if i.solicitacao_id else None
    d = _col(i, "itens", equipamento=n.equipamento(i.equipamento_id), solicitacao_numero=s.numero if s else None,
             nao_conformes=sum(1 for x in i.itens if x.resultado == "NAO_CONFORME"))
    if detalhe:
        d["eventos"] = _eventos(db, "INSPECAO", i.id)
    return d


@router.get("/inspecoes")
def listar_inspecoes(status: str | None = None, ctx: Contexto = Depends(perm(INS, "consultar")),
                     db: Session = Depends(get_db)):
    st = _filtro_status(select(InspecaoFacilities).where(InspecaoFacilities.filial_id.in_(ctx.filiais_ids)),
                        InspecaoFacilities, status)
    return [_inspecao_out(db, i) for i in db.scalars(st.order_by(InspecaoFacilities.data.desc()))]


@router.post("/inspecoes", status_code=201)
def criar_inspecao(dados: InspecaoIn, ctx: Contexto = Depends(perm(INS, "incluir")), db: Session = Depends(get_db)):
    i = svc.salvar_inspecao(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _inspecao_out(db, i, True)


@router.get("/inspecoes/{id}")
def ver_inspecao(id: int, ctx: Contexto = Depends(perm(INS, "consultar")), db: Session = Depends(get_db)):
    return _inspecao_out(db, _da_filial(db, InspecaoFacilities, id, ctx, "Inspeção"), True)


@router.put("/inspecoes/{id}")
def alterar_inspecao(id: int, dados: InspecaoIn, ctx: Contexto = Depends(perm(INS, "alterar")),
                     db: Session = Depends(get_db)):
    i = _da_filial(db, InspecaoFacilities, id, ctx, "Inspeção")
    i = svc.salvar_inspecao(db, _filial(db, i), dados, ctx.usuario.id, i)
    db.commit()
    return _inspecao_out(db, i, True)


@router.post("/inspecoes/{id}/concluir")
def concluir_inspecao(id: int, dados: ConcluirInspecaoIn, ctx: Contexto = Depends(perm(INS, "concluir")),
                      db: Session = Depends(get_db)):
    i = svc.concluir_inspecao(db, _da_filial(db, InspecaoFacilities, id, ctx, "Inspeção"), dados, ctx.usuario)
    db.commit()
    return _inspecao_out(db, i, True)


@router.post("/inspecoes/{id}/cancelar")
def cancelar_inspecao(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(INS, "cancelar")),
                      db: Session = Depends(get_db)):
    i = svc.cancelar_inspecao(db, _da_filial(db, InspecaoFacilities, id, ctx, "Inspeção"), dados.motivo,
                              ctx.usuario.id)
    db.commit()
    return _inspecao_out(db, i, True)


# ==== ERP-0278 indicadores ==============================================================================================

@router.get("/indicadores")
def indicadores(inicio: date | None = None, fim: date | None = None, equipamento_id: int | None = None,
                unidade: str | None = None, ctx: Contexto = Depends(perm(IND, "consultar")),
                db: Session = Depends(get_db)):
    fim = fim or date.today()
    inicio = inicio or fim.replace(day=1)
    return svc.indicadores(db, ctx.filiais_ids, inicio, fim, equipamento_id, unidade)


# ==== rotina agendada: OS preventivas pelo plano =========================================================================

def _rotina_preventivas(db: Session) -> str:
    filiais = list(db.scalars(select(Filial.id)))
    return f"{len(svc.gerar_preventivas(db, filiais, None, None))} OS preventiva(s) gerada(s)"


def _registrar_rotina() -> None:
    from app import agendador
    agendador.ROTINAS.setdefault("gerar_preventivas_manutencao",
                                 ("Gerar as OS preventivas dos planos de manutenção", _rotina_preventivas))


_registrar_rotina()


# ==== claude-2 — V10 pacote B: leituras de contador e gatilho por uso (AUT-030 / V10-SUP-01) =====================

@router.get("/equipamentos/{id}/leituras")
def listar_leituras(id: int, ctx: Contexto = Depends(perm(EQP, "consultar")), db: Session = Depends(get_db)):
    from app.modules.manutencao.models import LeituraEquipamento
    svc.equipamento_da_filial(db, id, ctx.filiais_ids, ativo=False)
    return [_col(l) for l in db.scalars(select(LeituraEquipamento).where(LeituraEquipamento.equipamento_id == id)
                                        .order_by(LeituraEquipamento.valor.desc(), LeituraEquipamento.id.desc()).limit(200))]


@router.post("/equipamentos/{id}/leituras", status_code=201)
def registrar_leitura(id: int, dados: LeituraIn, ctx: Contexto = Depends(perm(EQP, "alterar")),
                      db: Session = Depends(get_db)):
    from app.modules.manutencao import gatilhos_v10
    l = gatilhos_v10.registrar_leitura(db, ctx.filiais_ids, id, dados, ctx.usuario.id)
    db.commit()
    return _col(l)
