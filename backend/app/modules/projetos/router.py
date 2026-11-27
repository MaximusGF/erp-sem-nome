"""Rotas de Projetos e obras (Atlas ERP-0232 a ERP-0243): portfólio, cadastro do projeto, EAP, cronograma e
marcos, alocação de recursos, apontamento de horas, despesas, consumo de material, requisição de compra,
medição de obra/contrato, mudança de escopo, riscos, entrega e aceite, encerramento e importação."""
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.cadastros.models import Parceiro, Produto
from app.modules.core.models import Usuario
from app.modules.estoque.models import LocalEstoque
from app.modules.folha.models import Funcionario
from app.modules.projetos import governanca, importacao, operacoes
from app.modules.projetos import service as prj
from app.modules.projetos.models import (
    Alocacao, Apontamento, Atividade, ConsumoMaterial, Despesa, Encerramento, Entrega, EntregaRessalva, EventoProjeto,
    ImportacaoProjeto, Marco, Medicao, Mudanca, Projeto, Risco,
)
from app.modules.projetos.schemas import (
    AceiteIn, AlocacaoIn, ApontamentoIn, AtingirMarcoIn, AtividadeIn, ConfirmarAlocacaoIn, ConsumoIn, DespesaIn, EncerramentoIn, EntregaIn,
    FaturarIn, ImportacaoIn, MarcoIn, MedicaoIn, MotivoIn, MudancaIn, ParametrosIn, ProgressoIn, ProjetoIn,
    RequisicaoCompraIn, RiscoIn,
)
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/projetos", tags=["Projetos e obras"])

(PORT, PARAM, PROJ, EAP, CRON, ALOC, APT, DESP, CONS, REQ, MED, MUD, RISC, ENTR, ENC, IMP) = (
    "PRJ_PORTFOLIO", "PRJ_PARAMETROS", "PRJ_PROJETOS", "PRJ_EAP", "PRJ_CRONOGRAMA", "PRJ_ALOCACOES",
    "PRJ_APONTAMENTOS", "PRJ_DESPESAS", "PRJ_CONSUMOS", "PRJ_REQUISICOES", "PRJ_MEDICOES", "PRJ_MUDANCAS",
    "PRJ_RISCOS", "PRJ_ENTREGAS", "PRJ_ENCERRAMENTO", "PRJ_IMPORTACAO")


# ==== apoio ===========================================================================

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

    def usuario(self, id_):
        return self._get(Usuario, id_, lambda u: u.nome)

    def funcionario(self, id_):
        return self._get(Funcionario, id_, lambda f: f"{f.matricula} - {f.nome}")

    def parceiro(self, id_):
        return self._get(Parceiro, id_, lambda p: p.nome)

    def atividade(self, id_):
        return self._get(Atividade, id_, lambda a: f"{a.codigo} - {a.entregavel}")

    def projeto(self, id_):
        return self._get(Projeto, id_, lambda p: f"{p.codigo} - {p.nome}")

    def produto(self, id_):
        return self._get(Produto, id_, lambda p: f"{p.codigo} - {p.descricao}")

    def local(self, id_):
        return self._get(LocalEstoque, id_, lambda l: f"{l.codigo} - {l.descricao}")


def _projeto(db: Session, id: int, ctx: Contexto) -> Projeto:
    p = db.get(Projeto, id)
    if p is None or p.coligada_id != ctx.coligada.id or p.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Projeto não encontrado")
    return p


def _doc(db: Session, modelo, id: int, ctx: Contexto, nome: str):
    o = db.get(modelo, id)
    if o is None:
        raise HTTPException(404, f"{nome} não encontrado(a)")
    p = db.get(Projeto, o.projeto_id)
    if p.coligada_id != ctx.coligada.id or p.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, f"{nome} não encontrado(a)")
    return o, p


def _do_ctx(st, ctx: Contexto, modelo, projeto_id: int | None, status: str | None):
    st = st.join(Projeto, Projeto.id == modelo.projeto_id).where(
        Projeto.coligada_id == ctx.coligada.id, Projeto.filial_id.in_(ctx.filiais_ids))
    if projeto_id:
        st = st.where(modelo.projeto_id == projeto_id)
    if status:
        st = st.where(modelo.status == status)
    return st


def _eventos(db: Session, tipo: str, id_: int) -> list[dict]:
    return [_col(e) for e in db.scalars(select(EventoProjeto).where(
        EventoProjeto.documento_tipo == tipo, EventoProjeto.documento_id == id_).order_by(EventoProjeto.id))]


def _uid(ctx: Contexto) -> int:
    return ctx.usuario.id


# ==== parâmetros e portfólio (ERP-0232) =======================================================

@router.get("/parametros")
def ver_parametros(ctx: Contexto = Depends(perm(PARAM, "consultar")), db: Session = Depends(get_db)):
    p = prj.parametros(db, ctx.coligada.id)
    db.commit()
    return _col(p)


@router.put("/parametros")
def salvar_parametros(dados: ParametrosIn, ctx: Contexto = Depends(perm(PARAM, "alterar")),
                      db: Session = Depends(get_db)):
    p = prj.salvar_parametros(db, ctx.coligada.id, dados)
    db.commit()
    return _col(p)


@router.get("/portfolio")
def portfolio(ano: int | None = None, status: str | None = None, ctx: Contexto = Depends(perm(PORT, "consultar")),
              db: Session = Depends(get_db)):
    return prj.portfolio(db, ctx.coligada.id, ctx.filiais_ids, ano, status)


# ==== projetos (ERP-0233) ======================================================================

def _out_projeto(db: Session, p: Projeto) -> dict:
    n = _Nomes(db)
    contrato = None
    if p.contrato_id:
        from app.modules.contratos.models import Contrato
        c = db.get(Contrato, p.contrato_id)
        contrato = f"{c.numero_interno} - {c.objeto[:60]}" if c else None
    return _col(p, gerente=n.usuario(p.gerente_id), cliente=n.parceiro(p.cliente_id), contrato=contrato,
                local_estoque=n.local(p.local_estoque_id),
                equipe=[_col(m, colaborador=n.funcionario(m.funcionario_id)) for m in p.equipe])


@router.get("/projetos")
def listar_projetos(status: str | None = None, tipo_projeto: str | None = None, q: str | None = None,
                    ctx: Contexto = Depends(perm(PROJ, "consultar")), db: Session = Depends(get_db)):
    st = select(Projeto).where(Projeto.coligada_id == ctx.coligada.id, Projeto.filial_id.in_(ctx.filiais_ids))
    if status:
        st = st.where(Projeto.status == status)
    if tipo_projeto:
        st = st.where(Projeto.tipo_projeto == tipo_projeto)
    if q:
        st = st.where(or_(Projeto.codigo.ilike(f"%{q}%"), Projeto.nome.ilike(f"%{q}%")))
    n = _Nomes(db)
    return [_col(p, gerente=n.usuario(p.gerente_id), cliente=n.parceiro(p.cliente_id))
            for p in db.scalars(st.order_by(Projeto.codigo))]


@router.post("/projetos", status_code=201)
def incluir_projeto(dados: ProjetoIn, ctx: Contexto = Depends(perm(PROJ, "incluir")), db: Session = Depends(get_db)):
    p = prj.salvar_projeto(db, coligada_id=ctx.coligada.id, filial_id=ctx.exigir_filial().id, dados=dados,
                           usuario_id=_uid(ctx))
    db.commit()
    return _out_projeto(db, p)


@router.get("/projetos/{id}")
def consultar_projeto(id: int, ctx: Contexto = Depends(perm(PROJ, "consultar")), db: Session = Depends(get_db)):
    p = _projeto(db, id, ctx)
    return _out_projeto(db, p) | {"eventos": _eventos(db, "PROJETO", p.id)}


@router.put("/projetos/{id}")
def alterar_projeto(id: int, dados: ProjetoIn, ctx: Contexto = Depends(perm(PROJ, "alterar")),
                    db: Session = Depends(get_db)):
    p = _projeto(db, id, ctx)
    prj.salvar_projeto(db, coligada_id=p.coligada_id, filial_id=p.filial_id, dados=dados, usuario_id=_uid(ctx),
                       projeto=p)
    db.commit()
    return _out_projeto(db, p)


@router.delete("/projetos/{id}", status_code=204)
def excluir_projeto(id: int, ctx: Contexto = Depends(perm(PROJ, "excluir")), db: Session = Depends(get_db)):
    prj.excluir_projeto(db, _projeto(db, id, ctx))
    db.commit()
    return Response(status_code=204)


@router.post("/projetos/{id}/iniciar")
def iniciar_projeto(id: int, ctx: Contexto = Depends(perm(PROJ, "iniciar")), db: Session = Depends(get_db)):
    p = prj.iniciar_projeto(db, _projeto(db, id, ctx))
    db.commit()
    return _out_projeto(db, p)


@router.post("/projetos/{id}/suspender")
def suspender_projeto(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(PROJ, "suspender")),
                      db: Session = Depends(get_db)):
    p = prj.suspender_projeto(db, _projeto(db, id, ctx), dados.motivo)
    db.commit()
    return _out_projeto(db, p)


@router.post("/projetos/{id}/retomar")
def retomar_projeto(id: int, ctx: Contexto = Depends(perm(PROJ, "suspender")), db: Session = Depends(get_db)):
    p = prj.retomar_projeto(db, _projeto(db, id, ctx))
    db.commit()
    return _out_projeto(db, p)


@router.post("/projetos/{id}/cancelar")
def cancelar_projeto(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(PROJ, "cancelar")),
                     db: Session = Depends(get_db)):
    p = prj.cancelar_projeto(db, _projeto(db, id, ctx), dados.motivo)
    db.commit()
    return _out_projeto(db, p)


@router.get("/projetos/{id}/custos")
def custos(id: int, ctx: Contexto = Depends(perm(PROJ, "consultar")), db: Session = Depends(get_db)):
    """Orçamento × realizado × comprometido por origem e por atividade, receita e rentabilidade."""
    return prj.custos(db, _projeto(db, id, ctx))


@router.get("/projetos/{id}/eventos")
def linha_do_tempo(id: int, ctx: Contexto = Depends(perm(PROJ, "consultar")), db: Session = Depends(get_db)):
    p = _projeto(db, id, ctx)
    n = _Nomes(db)
    return [_col(e, usuario=n.usuario(e.usuario_id)) for e in db.scalars(
        select(EventoProjeto).where(EventoProjeto.projeto_id == p.id).order_by(EventoProjeto.id.desc()))]


@router.get("/projetos/{id}/pendencias")
def pendencias(id: int, ctx: Contexto = Depends(perm(ENC, "consultar")), db: Session = Depends(get_db)):
    return {"pendencias": governanca.pendencias_bloqueantes(db, _projeto(db, id, ctx))}


# ---- requisição de compra a partir do projeto ------------------------------------------------

@router.get("/projetos/{id}/requisicoes")
def requisicoes(id: int, ctx: Contexto = Depends(perm(REQ, "consultar")), db: Session = Depends(get_db)):
    return operacoes.requisicoes(db, _projeto(db, id, ctx))


@router.post("/projetos/{id}/requisicoes", status_code=201)
def requisitar(id: int, dados: RequisicaoCompraIn, ctx: Contexto = Depends(perm(REQ, "incluir")),
               db: Session = Depends(get_db)):
    p = _projeto(db, id, ctx)
    req = operacoes.requisitar_compra(db, p, dados, _uid(ctx))
    db.commit()
    return {"requisicao_id": req.id, "numero": req.numero, "status": req.status, "valor_estimado": req.valor_estimado,
            "centro_custo_id": req.centro_custo_id}


# ==== EAP (ERP-0234) e cronograma (ERP-0235) ===================================================

def _out_atividade(db: Session, a: Atividade) -> dict:
    n = _Nomes(db)
    return _col(a, pai=n.atividade(a.pai_id), resumo=bool(prj.filhas(db, a.id)),
                dependencias=[_col(d, antecessora=n.atividade(d.antecessora_id)) for d in a.dependencias])


@router.get("/atividades")
def listar_atividades(projeto_id: int | None = None, status: str | None = None,
                      ctx: Contexto = Depends(perm(EAP, "consultar")), db: Session = Depends(get_db)):
    st = _do_ctx(select(Atividade), ctx, Atividade, projeto_id, status)
    return [_out_atividade(db, a) for a in db.scalars(st.order_by(Atividade.projeto_id, Atividade.codigo))]


@router.post("/atividades", status_code=201)
def incluir_atividade(dados: AtividadeIn, ctx: Contexto = Depends(perm(EAP, "incluir")), db: Session = Depends(get_db)):
    a = prj.salvar_atividade(db, _projeto(db, dados.projeto_id, ctx), dados)
    db.commit()
    return _out_atividade(db, a)


@router.get("/atividades/{id}")
def consultar_atividade(id: int, ctx: Contexto = Depends(perm(EAP, "consultar")), db: Session = Depends(get_db)):
    a, _ = _doc(db, Atividade, id, ctx, "Atividade")
    return _out_atividade(db, a) | {"eventos": _eventos(db, "ATIVIDADE", a.id)}


@router.put("/atividades/{id}")
def alterar_atividade(id: int, dados: AtividadeIn, ctx: Contexto = Depends(perm(EAP, "alterar")),
                      db: Session = Depends(get_db)):
    a, p = _doc(db, Atividade, id, ctx, "Atividade")
    if dados.projeto_id != p.id:
        raise HTTPException(422, "A atividade não muda de projeto")
    prj.salvar_atividade(db, p, dados, a)
    db.commit()
    return _out_atividade(db, a)


@router.delete("/atividades/{id}", status_code=204)
def excluir_atividade(id: int, ctx: Contexto = Depends(perm(EAP, "excluir")), db: Session = Depends(get_db)):
    a, p = _doc(db, Atividade, id, ctx, "Atividade")
    prj.excluir_atividade(db, p, a)
    db.commit()
    return Response(status_code=204)


@router.post("/atividades/{id}/iniciar")
def iniciar_atividade(id: int, dados: ProgressoIn, ctx: Contexto = Depends(perm(EAP, "executar")),
                      db: Session = Depends(get_db)):
    a, p = _doc(db, Atividade, id, ctx, "Atividade")
    prj.iniciar_atividade(db, p, a, dados.data)
    db.commit()
    return _out_atividade(db, a)


@router.post("/atividades/{id}/progresso")
def progresso_atividade(id: int, dados: ProgressoIn, ctx: Contexto = Depends(perm(EAP, "executar")),
                        db: Session = Depends(get_db)):
    a, p = _doc(db, Atividade, id, ctx, "Atividade")
    if dados.percentual_concluido is None:
        raise HTTPException(422, "Informe o percentual concluído")
    prj.progresso_atividade(db, p, a, dados.percentual_concluido)
    db.commit()
    return _out_atividade(db, a)


@router.post("/atividades/{id}/concluir")
def concluir_atividade(id: int, dados: ProgressoIn, ctx: Contexto = Depends(perm(EAP, "executar")),
                       db: Session = Depends(get_db)):
    a, p = _doc(db, Atividade, id, ctx, "Atividade")
    prj.concluir_atividade(db, p, a, dados.data)
    db.commit()
    return _out_atividade(db, a)


@router.post("/atividades/{id}/cancelar")
def cancelar_atividade(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(EAP, "cancelar")),
                       db: Session = Depends(get_db)):
    a, p = _doc(db, Atividade, id, ctx, "Atividade")
    prj.cancelar_atividade(db, p, a, dados.motivo)
    db.commit()
    return _out_atividade(db, a)


@router.get("/projetos/{id}/cronograma")
def cronograma(id: int, ctx: Contexto = Depends(perm(CRON, "consultar")), db: Session = Depends(get_db)):
    return prj.cronograma(db, _projeto(db, id, ctx))


@router.get("/marcos")
def listar_marcos(projeto_id: int | None = None, status: str | None = None,
                  ctx: Contexto = Depends(perm(CRON, "consultar")), db: Session = Depends(get_db)):
    n = _Nomes(db)
    st = _do_ctx(select(Marco), ctx, Marco, projeto_id, status)
    return [_col(m, projeto=n.projeto(m.projeto_id), atividade=n.atividade(m.atividade_id))
            for m in db.scalars(st.order_by(Marco.data_alvo))]


@router.post("/marcos", status_code=201)
def incluir_marco(dados: MarcoIn, ctx: Contexto = Depends(perm(CRON, "incluir")), db: Session = Depends(get_db)):
    m = prj.salvar_marco(db, _projeto(db, dados.projeto_id, ctx), dados)
    db.commit()
    return _col(m)


@router.get("/marcos/{id}")
def consultar_marco(id: int, ctx: Contexto = Depends(perm(CRON, "consultar")), db: Session = Depends(get_db)):
    m, _ = _doc(db, Marco, id, ctx, "Marco")
    return _col(m, eventos=_eventos(db, "MARCO", m.id))


@router.put("/marcos/{id}")
def alterar_marco(id: int, dados: MarcoIn, ctx: Contexto = Depends(perm(CRON, "alterar")), db: Session = Depends(get_db)):
    m, p = _doc(db, Marco, id, ctx, "Marco")
    prj.salvar_marco(db, p, dados, m)
    db.commit()
    return _col(m)


@router.post("/marcos/{id}/atingir")
def atingir_marco(id: int, dados: AtingirMarcoIn, ctx: Contexto = Depends(perm(CRON, "atingir")),
                  db: Session = Depends(get_db)):
    m, p = _doc(db, Marco, id, ctx, "Marco")
    prj.atingir_marco(db, p, m, dados.data, dados.evidencia)
    db.commit()
    return _col(m)


@router.post("/marcos/{id}/cancelar")
def cancelar_marco(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(CRON, "cancelar")),
                   db: Session = Depends(get_db)):
    m, p = _doc(db, Marco, id, ctx, "Marco")
    prj.cancelar_marco(db, p, m, dados.motivo)
    db.commit()
    return _col(m)


# ==== alocação de recursos (ERP-0236) ============================================================

def _out_alocacao(db: Session, a: Alocacao, p: Projeto) -> dict:
    n = _Nomes(db)
    return _col(a, "semanas", projeto=n.projeto(a.projeto_id), colaborador=n.funcionario(a.funcionario_id),
                atividade=n.atividade(a.atividade_id), conflitos=prj.conflitos_alocacao(db, a, p.coligada_id))


@router.get("/alocacoes")
def listar_alocacoes(projeto_id: int | None = None, funcionario_id: int | None = None, status: str | None = None,
                     ctx: Contexto = Depends(perm(ALOC, "consultar")), db: Session = Depends(get_db)):
    st = _do_ctx(select(Alocacao), ctx, Alocacao, projeto_id, status)
    if funcionario_id:
        st = st.where(Alocacao.funcionario_id == funcionario_id)
    n = _Nomes(db)
    saida = []
    for a in db.scalars(st.order_by(Alocacao.id.desc())):
        p = db.get(Projeto, a.projeto_id)
        conflitos = prj.conflitos_alocacao(db, a, p.coligada_id)
        saida.append(_col(a, projeto=n.projeto(a.projeto_id), colaborador=n.funcionario(a.funcionario_id),
                          atividade=n.atividade(a.atividade_id), semanas=len(a.semanas),
                          conflito=any(c["conflito"] for c in conflitos) if a.status == "RASCUNHO" else False))
    return saida


@router.post("/alocacoes", status_code=201)
def incluir_alocacao(dados: AlocacaoIn, ctx: Contexto = Depends(perm(ALOC, "incluir")), db: Session = Depends(get_db)):
    p = _projeto(db, dados.projeto_id, ctx)
    a = prj.salvar_alocacao(db, p, dados)
    db.commit()
    return _out_alocacao(db, a, p)


@router.get("/alocacoes/{id}")
def consultar_alocacao(id: int, ctx: Contexto = Depends(perm(ALOC, "consultar")), db: Session = Depends(get_db)):
    a, p = _doc(db, Alocacao, id, ctx, "Alocação")
    return _out_alocacao(db, a, p) | {"eventos": _eventos(db, "ALOCACAO", a.id)}


@router.put("/alocacoes/{id}")
def alterar_alocacao(id: int, dados: AlocacaoIn, ctx: Contexto = Depends(perm(ALOC, "alterar")),
                     db: Session = Depends(get_db)):
    a, p = _doc(db, Alocacao, id, ctx, "Alocação")
    prj.salvar_alocacao(db, p, dados, a)
    db.commit()
    return _out_alocacao(db, a, p)


@router.post("/alocacoes/{id}/confirmar")
def confirmar_alocacao(id: int, dados: ConfirmarAlocacaoIn | None = None,
                       ctx: Contexto = Depends(perm(ALOC, "confirmar")), db: Session = Depends(get_db)):
    a, p = _doc(db, Alocacao, id, ctx, "Alocação")
    prj.confirmar_alocacao(db, p, a, dados.justificativa_competencia if dados else None)
    db.commit()
    return _out_alocacao(db, a, p)


@router.post("/alocacoes/{id}/encerrar")
def encerrar_alocacao(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(ALOC, "encerrar")),
                      db: Session = Depends(get_db)):
    a, p = _doc(db, Alocacao, id, ctx, "Alocação")
    prj.encerrar_alocacao(db, p, a, False, dados.motivo)
    db.commit()
    return _out_alocacao(db, a, p)


@router.post("/alocacoes/{id}/cancelar")
def cancelar_alocacao(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(ALOC, "cancelar")),
                      db: Session = Depends(get_db)):
    a, p = _doc(db, Alocacao, id, ctx, "Alocação")
    prj.encerrar_alocacao(db, p, a, True, dados.motivo)
    db.commit()
    return _out_alocacao(db, a, p)


# ==== apontamento de horas (ERP-0237) ============================================================

def _out_apontamento(db: Session, a: Apontamento) -> dict:
    n = _Nomes(db)
    return _col(a, "eventos", projeto=n.projeto(a.projeto_id), colaborador=n.funcionario(a.funcionario_id),
                tarefa=n.atividade(a.atividade_id), aprovador=n.usuario(a.aprovador_id))


@router.get("/apontamentos")
def listar_apontamentos(projeto_id: int | None = None, funcionario_id: int | None = None, status: str | None = None,
                        de: date | None = None, ate: date | None = None,
                        ctx: Contexto = Depends(perm(APT, "consultar")), db: Session = Depends(get_db)):
    st = _do_ctx(select(Apontamento), ctx, Apontamento, projeto_id, status)
    if funcionario_id:
        st = st.where(Apontamento.funcionario_id == funcionario_id)
    if de:
        st = st.where(Apontamento.data_trabalho >= de)
    if ate:
        st = st.where(Apontamento.data_trabalho <= ate)
    n = _Nomes(db)
    return [_col(a, projeto=n.projeto(a.projeto_id), colaborador=n.funcionario(a.funcionario_id),
                 tarefa=n.atividade(a.atividade_id))
            for a in db.scalars(st.order_by(Apontamento.data_trabalho.desc(), Apontamento.id.desc()))]


@router.post("/apontamentos", status_code=201)
def incluir_apontamento(dados: ApontamentoIn, ctx: Contexto = Depends(perm(APT, "incluir")),
                        db: Session = Depends(get_db)):
    a = prj.salvar_apontamento(db, _projeto(db, dados.projeto_id, ctx), dados, _uid(ctx))
    db.commit()
    return _out_apontamento(db, a)


@router.get("/apontamentos/{id}")
def consultar_apontamento(id: int, ctx: Contexto = Depends(perm(APT, "consultar")), db: Session = Depends(get_db)):
    a, _ = _doc(db, Apontamento, id, ctx, "Apontamento")
    return _out_apontamento(db, a) | {"trilha": _eventos(db, "APONTAMENTO", a.id)}


@router.put("/apontamentos/{id}")
def alterar_apontamento(id: int, dados: ApontamentoIn, ctx: Contexto = Depends(perm(APT, "alterar")),
                        db: Session = Depends(get_db)):
    a, p = _doc(db, Apontamento, id, ctx, "Apontamento")
    prj.salvar_apontamento(db, p, dados, _uid(ctx), a)
    db.commit()
    return _out_apontamento(db, a)


@router.post("/apontamentos/{id}/enviar")
def enviar_apontamento(id: int, ctx: Contexto = Depends(perm(APT, "enviar")), db: Session = Depends(get_db)):
    a, p = _doc(db, Apontamento, id, ctx, "Apontamento")
    prj.enviar_apontamento(db, p, a)
    db.commit()
    return _out_apontamento(db, a)


@router.post("/apontamentos/{id}/aprovar")
def aprovar_apontamento(id: int, ctx: Contexto = Depends(perm(APT, "aprovar")), db: Session = Depends(get_db)):
    a, p = _doc(db, Apontamento, id, ctx, "Apontamento")
    prj.aprovar_apontamento(db, p, a, _uid(ctx))
    db.commit()
    return _out_apontamento(db, a)


@router.post("/apontamentos/{id}/reprovar")
def reprovar_apontamento(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(APT, "reprovar")),
                         db: Session = Depends(get_db)):
    a, p = _doc(db, Apontamento, id, ctx, "Apontamento")
    prj.reprovar_apontamento(db, p, a, dados.motivo)
    db.commit()
    return _out_apontamento(db, a)


@router.post("/apontamentos/{id}/estornar")
def estornar_apontamento(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(APT, "estornar")),
                         db: Session = Depends(get_db)):
    a, p = _doc(db, Apontamento, id, ctx, "Apontamento")
    prj.estornar_apontamento(db, p, a, dados.motivo)
    db.commit()
    return _out_apontamento(db, a)


# ==== despesas (ERP-0238) e consumo de material ===================================================

def _out_despesa(db: Session, d: Despesa) -> dict:
    n = _Nomes(db)
    return _col(d, "itens", projeto=n.projeto(d.projeto_id), fornecedor=n.parceiro(d.fornecedor_id),
                atividade=n.atividade(d.atividade_id), aprovador=n.usuario(d.aprovador_id),
                valor_comprometido=d.valor_total if d.status == "APROVADA" else 0,
                valor_incorrido=d.valor_total if d.status == "LANCADA" else 0)


@router.get("/despesas")
def listar_despesas(projeto_id: int | None = None, status: str | None = None, categoria: str | None = None,
                    ctx: Contexto = Depends(perm(DESP, "consultar")), db: Session = Depends(get_db)):
    st = _do_ctx(select(Despesa), ctx, Despesa, projeto_id, status)
    if categoria:
        st = st.where(Despesa.categoria == categoria)
    n = _Nomes(db)
    return [_col(d, projeto=n.projeto(d.projeto_id), fornecedor=n.parceiro(d.fornecedor_id),
                 atividade=n.atividade(d.atividade_id)) for d in db.scalars(st.order_by(Despesa.id.desc()))]


@router.post("/despesas", status_code=201)
def incluir_despesa(dados: DespesaIn, ctx: Contexto = Depends(perm(DESP, "incluir")), db: Session = Depends(get_db)):
    d = operacoes.salvar_despesa(db, _projeto(db, dados.projeto_id, ctx), dados, _uid(ctx))
    db.commit()
    return _out_despesa(db, d)


@router.get("/despesas/{id}")
def consultar_despesa(id: int, ctx: Contexto = Depends(perm(DESP, "consultar")), db: Session = Depends(get_db)):
    d, _ = _doc(db, Despesa, id, ctx, "Despesa")
    return _out_despesa(db, d) | {"eventos": _eventos(db, "DESPESA", d.id)}


@router.put("/despesas/{id}")
def alterar_despesa(id: int, dados: DespesaIn, ctx: Contexto = Depends(perm(DESP, "alterar")),
                    db: Session = Depends(get_db)):
    d, p = _doc(db, Despesa, id, ctx, "Despesa")
    operacoes.salvar_despesa(db, p, dados, _uid(ctx), d)
    db.commit()
    return _out_despesa(db, d)


@router.post("/despesas/{id}/aprovar")
def aprovar_despesa(id: int, ctx: Contexto = Depends(perm(DESP, "aprovar")), db: Session = Depends(get_db)):
    d, p = _doc(db, Despesa, id, ctx, "Despesa")
    operacoes.aprovar_despesa(db, p, d, _uid(ctx))
    db.commit()
    return _out_despesa(db, d)


@router.post("/despesas/{id}/lancar")
def lancar_despesa(id: int, ctx: Contexto = Depends(perm(DESP, "lancar")), db: Session = Depends(get_db)):
    d, p = _doc(db, Despesa, id, ctx, "Despesa")
    operacoes.lancar_despesa(db, p, d)
    db.commit()
    return _out_despesa(db, d)


@router.post("/despesas/{id}/cancelar")
def cancelar_despesa(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(DESP, "cancelar")),
                     db: Session = Depends(get_db)):
    d, p = _doc(db, Despesa, id, ctx, "Despesa")
    operacoes.cancelar_despesa(db, p, d, dados.motivo)
    db.commit()
    return _out_despesa(db, d)


def _out_consumo(db: Session, c: ConsumoMaterial) -> dict:
    n = _Nomes(db)
    return _col(c, projeto=n.projeto(c.projeto_id), local=n.local(c.local_id), atividade=n.atividade(c.atividade_id),
                linhas=[_col(l, produto=n.produto(l.produto_id)) for l in c.linhas])


@router.get("/consumos")
def listar_consumos(projeto_id: int | None = None, status: str | None = None,
                    ctx: Contexto = Depends(perm(CONS, "consultar")), db: Session = Depends(get_db)):
    st = _do_ctx(select(ConsumoMaterial), ctx, ConsumoMaterial, projeto_id, status)
    n = _Nomes(db)
    return [_col(c, projeto=n.projeto(c.projeto_id), local=n.local(c.local_id), atividade=n.atividade(c.atividade_id))
            for c in db.scalars(st.order_by(ConsumoMaterial.id.desc()))]


@router.post("/consumos", status_code=201)
def incluir_consumo(dados: ConsumoIn, ctx: Contexto = Depends(perm(CONS, "incluir")), db: Session = Depends(get_db)):
    c = operacoes.salvar_consumo(db, _projeto(db, dados.projeto_id, ctx), dados, _uid(ctx))
    db.commit()
    return _out_consumo(db, c)


@router.get("/consumos/{id}")
def consultar_consumo(id: int, ctx: Contexto = Depends(perm(CONS, "consultar")), db: Session = Depends(get_db)):
    c, _ = _doc(db, ConsumoMaterial, id, ctx, "Consumo")
    return _out_consumo(db, c) | {"eventos": _eventos(db, "CONSUMO", c.id)}


@router.put("/consumos/{id}")
def alterar_consumo(id: int, dados: ConsumoIn, ctx: Contexto = Depends(perm(CONS, "alterar")),
                    db: Session = Depends(get_db)):
    c, p = _doc(db, ConsumoMaterial, id, ctx, "Consumo")
    operacoes.salvar_consumo(db, p, dados, _uid(ctx), c)
    db.commit()
    return _out_consumo(db, c)


@router.post("/consumos/{id}/baixar")
def baixar_consumo(id: int, ctx: Contexto = Depends(perm(CONS, "baixar")), db: Session = Depends(get_db)):
    c, p = _doc(db, ConsumoMaterial, id, ctx, "Consumo")
    operacoes.baixar_consumo(db, p, c)
    db.commit()
    return _out_consumo(db, c)


@router.post("/consumos/{id}/estornar")
def estornar_consumo(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(CONS, "estornar")),
                     db: Session = Depends(get_db)):
    c, p = _doc(db, ConsumoMaterial, id, ctx, "Consumo")
    operacoes.estornar_consumo(db, p, c, dados.motivo)
    db.commit()
    return _out_consumo(db, c)


@router.post("/consumos/{id}/cancelar")
def cancelar_consumo(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(CONS, "cancelar")),
                     db: Session = Depends(get_db)):
    c, p = _doc(db, ConsumoMaterial, id, ctx, "Consumo")
    operacoes.cancelar_consumo(db, p, c, dados.motivo)
    db.commit()
    return _out_consumo(db, c)


# ==== medição de obra e contrato (ERP-0239) =========================================================

def _out_medicao(db: Session, m: Medicao) -> dict:
    n = _Nomes(db)
    return _col(m, "itens", projeto=n.projeto(m.projeto_id), etapa=n.atividade(m.atividade_id),
                fiscal=n.usuario(m.fiscal_responsavel_id), aprovador=n.usuario(m.aprovador_id))


@router.get("/medicoes")
def listar_medicoes(projeto_id: int | None = None, status: str | None = None,
                    ctx: Contexto = Depends(perm(MED, "consultar")), db: Session = Depends(get_db)):
    st = _do_ctx(select(Medicao), ctx, Medicao, projeto_id, status)
    n = _Nomes(db)
    return [_col(m, projeto=n.projeto(m.projeto_id), etapa=n.atividade(m.atividade_id),
                 fiscal=n.usuario(m.fiscal_responsavel_id)) for m in db.scalars(st.order_by(Medicao.id.desc()))]


@router.post("/medicoes", status_code=201)
def incluir_medicao(dados: MedicaoIn, ctx: Contexto = Depends(perm(MED, "incluir")), db: Session = Depends(get_db)):
    m = operacoes.salvar_medicao(db, _projeto(db, dados.projeto_id, ctx), dados, _uid(ctx))
    db.commit()
    return _out_medicao(db, m)


@router.get("/medicoes/{id}")
def consultar_medicao(id: int, ctx: Contexto = Depends(perm(MED, "consultar")), db: Session = Depends(get_db)):
    m, _ = _doc(db, Medicao, id, ctx, "Medição")
    return _out_medicao(db, m) | {"eventos": _eventos(db, "MEDICAO", m.id)}


@router.get("/medicoes/{id}/boletim")
def boletim(id: int, ctx: Contexto = Depends(perm(MED, "consultar")), db: Session = Depends(get_db)):
    m, p = _doc(db, Medicao, id, ctx, "Medição")
    return operacoes.boletim(db, p, m)


@router.put("/medicoes/{id}")
def alterar_medicao(id: int, dados: MedicaoIn, ctx: Contexto = Depends(perm(MED, "alterar")),
                    db: Session = Depends(get_db)):
    m, p = _doc(db, Medicao, id, ctx, "Medição")
    operacoes.salvar_medicao(db, p, dados, _uid(ctx), m)
    db.commit()
    return _out_medicao(db, m)


@router.post("/medicoes/{id}/enviar")
def enviar_medicao(id: int, ctx: Contexto = Depends(perm(MED, "enviar")), db: Session = Depends(get_db)):
    m, p = _doc(db, Medicao, id, ctx, "Medição")
    operacoes.enviar_medicao(db, p, m)
    db.commit()
    return _out_medicao(db, m)


@router.post("/medicoes/{id}/aprovar")
def aprovar_medicao(id: int, ctx: Contexto = Depends(perm(MED, "aprovar")), db: Session = Depends(get_db)):
    m, p = _doc(db, Medicao, id, ctx, "Medição")
    operacoes.aprovar_medicao(db, p, m, _uid(ctx))
    db.commit()
    return _out_medicao(db, m)


@router.post("/medicoes/{id}/reprovar")
def reprovar_medicao(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(MED, "reprovar")),
                     db: Session = Depends(get_db)):
    m, p = _doc(db, Medicao, id, ctx, "Medição")
    operacoes.reprovar_medicao(db, p, m, dados.motivo)
    db.commit()
    return _out_medicao(db, m)


@router.post("/medicoes/{id}/faturar")
def faturar_medicao(id: int, dados: FaturarIn, ctx: Contexto = Depends(perm(MED, "faturar")),
                    db: Session = Depends(get_db)):
    m, p = _doc(db, Medicao, id, ctx, "Medição")
    operacoes.faturar_medicao(db, p, m, dados.vencimento)
    db.commit()
    return _out_medicao(db, m)


@router.post("/medicoes/{id}/cancelar")
def cancelar_medicao(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(MED, "cancelar")),
                     db: Session = Depends(get_db)):
    m, p = _doc(db, Medicao, id, ctx, "Medição")
    operacoes.cancelar_medicao(db, p, m, dados.motivo)
    db.commit()
    return _out_medicao(db, m)


# ==== mudança de escopo (ERP-0240) ===================================================================

def _out_mudanca(db: Session, m: Mudanca, p: Projeto) -> dict:
    n = _Nomes(db)
    return _col(m, projeto=n.projeto(m.projeto_id), aprovador=n.usuario(m.aprovador_id),
                itens=[_col(i, atividade=n.atividade(i.atividade_id)) for i in m.itens],
                analise=governanca.analise_impacto(db, p, m))


@router.get("/mudancas")
def listar_mudancas(projeto_id: int | None = None, status: str | None = None,
                    ctx: Contexto = Depends(perm(MUD, "consultar")), db: Session = Depends(get_db)):
    st = _do_ctx(select(Mudanca), ctx, Mudanca, projeto_id, status)
    n = _Nomes(db)
    return [_col(m, projeto=n.projeto(m.projeto_id)) for m in db.scalars(st.order_by(Mudanca.id.desc()))]


@router.post("/mudancas", status_code=201)
def incluir_mudanca(dados: MudancaIn, ctx: Contexto = Depends(perm(MUD, "incluir")), db: Session = Depends(get_db)):
    p = _projeto(db, dados.projeto_id, ctx)
    m = governanca.salvar_mudanca(db, p, dados, _uid(ctx))
    db.commit()
    return _out_mudanca(db, m, p)


@router.get("/mudancas/{id}")
def consultar_mudanca(id: int, ctx: Contexto = Depends(perm(MUD, "consultar")), db: Session = Depends(get_db)):
    m, p = _doc(db, Mudanca, id, ctx, "Mudança")
    return _out_mudanca(db, m, p) | {"eventos": _eventos(db, "MUDANCA", m.id)}


@router.put("/mudancas/{id}")
def alterar_mudanca(id: int, dados: MudancaIn, ctx: Contexto = Depends(perm(MUD, "alterar")),
                    db: Session = Depends(get_db)):
    m, p = _doc(db, Mudanca, id, ctx, "Mudança")
    governanca.salvar_mudanca(db, p, dados, _uid(ctx), m)
    db.commit()
    return _out_mudanca(db, m, p)


@router.post("/mudancas/{id}/submeter")
def submeter_mudanca(id: int, ctx: Contexto = Depends(perm(MUD, "submeter")), db: Session = Depends(get_db)):
    m, p = _doc(db, Mudanca, id, ctx, "Mudança")
    governanca.submeter_mudanca(db, p, m)
    db.commit()
    return _out_mudanca(db, m, p)


@router.post("/mudancas/{id}/aprovar")
def aprovar_mudanca(id: int, ctx: Contexto = Depends(perm(MUD, "aprovar")), db: Session = Depends(get_db)):
    m, p = _doc(db, Mudanca, id, ctx, "Mudança")
    governanca.aprovar_mudanca(db, p, m, _uid(ctx))
    db.commit()
    return _out_mudanca(db, m, p)


@router.post("/mudancas/{id}/reprovar")
def reprovar_mudanca(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(MUD, "reprovar")),
                     db: Session = Depends(get_db)):
    m, p = _doc(db, Mudanca, id, ctx, "Mudança")
    governanca.encerrar_mudanca(db, p, m, "REPROVADA", dados.motivo)
    db.commit()
    return _out_mudanca(db, m, p)


@router.post("/mudancas/{id}/cancelar")
def cancelar_mudanca(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(MUD, "cancelar")),
                     db: Session = Depends(get_db)):
    m, p = _doc(db, Mudanca, id, ctx, "Mudança")
    governanca.encerrar_mudanca(db, p, m, "CANCELADA", dados.motivo)
    db.commit()
    return _out_mudanca(db, m, p)


# ==== riscos e impedimentos (ERP-0241) ==================================================================

def _out_risco(db: Session, r: Risco, p: Projeto) -> dict:
    n = _Nomes(db)
    return _col(r, projeto=n.projeto(r.projeto_id), responsavel=n.usuario(r.responsavel_id),
                alto=r.exposicao >= prj.parametros(db, p.coligada_id).limite_risco_alto,
                planos=[_col(x, responsavel=n.usuario(x.responsavel_id)) for x in r.planos])


@router.get("/riscos")
def listar_riscos(projeto_id: int | None = None, status: str | None = None, tipo: str | None = None,
                  ctx: Contexto = Depends(perm(RISC, "consultar")), db: Session = Depends(get_db)):
    st = _do_ctx(select(Risco), ctx, Risco, projeto_id, status)
    if tipo:
        st = st.where(Risco.tipo == tipo)
    n = _Nomes(db)
    limite = prj.parametros(db, ctx.coligada.id).limite_risco_alto
    return [_col(r, projeto=n.projeto(r.projeto_id), responsavel=n.usuario(r.responsavel_id),
                 alto=r.exposicao >= limite) for r in db.scalars(st.order_by(Risco.exposicao.desc(), Risco.id))]


@router.post("/riscos", status_code=201)
def incluir_risco(dados: RiscoIn, ctx: Contexto = Depends(perm(RISC, "incluir")), db: Session = Depends(get_db)):
    p = _projeto(db, dados.projeto_id, ctx)
    r = governanca.salvar_risco(db, p, dados)
    db.commit()
    return _out_risco(db, r, p)


@router.get("/riscos/{id}")
def consultar_risco(id: int, ctx: Contexto = Depends(perm(RISC, "consultar")), db: Session = Depends(get_db)):
    r, p = _doc(db, Risco, id, ctx, "Risco")
    return _out_risco(db, r, p) | {"eventos": _eventos(db, "RISCO", r.id)}


@router.put("/riscos/{id}")
def alterar_risco(id: int, dados: RiscoIn, ctx: Contexto = Depends(perm(RISC, "alterar")),
                  db: Session = Depends(get_db)):
    r, p = _doc(db, Risco, id, ctx, "Risco")
    governanca.salvar_risco(db, p, dados, r)
    db.commit()
    return _out_risco(db, r, p)


@router.post("/riscos/{id}/tratar")
def tratar_risco(id: int, ctx: Contexto = Depends(perm(RISC, "tratar")), db: Session = Depends(get_db)):
    r, p = _doc(db, Risco, id, ctx, "Risco")
    governanca.tratar_risco(db, p, r)
    db.commit()
    return _out_risco(db, r, p)


@router.post("/riscos/{id}/mitigar")
def mitigar_risco(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(RISC, "encerrar")),
                  db: Session = Depends(get_db)):
    r, p = _doc(db, Risco, id, ctx, "Risco")
    governanca.encerrar_risco(db, p, r, "MITIGADO", dados.motivo)
    db.commit()
    return _out_risco(db, r, p)


@router.post("/riscos/{id}/encerrar")
def encerrar_risco(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(RISC, "encerrar")),
                   db: Session = Depends(get_db)):
    r, p = _doc(db, Risco, id, ctx, "Risco")
    governanca.encerrar_risco(db, p, r, "ENCERRADO", dados.motivo)
    db.commit()
    return _out_risco(db, r, p)


# ==== entrega e aceite (ERP-0242) ===========================================================================

def _out_entrega(db: Session, e: Entrega) -> dict:
    n = _Nomes(db)
    return _col(e, "checkpoints", projeto=n.projeto(e.projeto_id), atividade=n.atividade(e.atividade_id),
                responsavel_entrega=n.usuario(e.responsavel_entrega_id),
                ressalvas=[_col(r, responsavel=n.usuario(r.responsavel_id)) for r in db.scalars(  # claude-2 — V10 B2
                    select(EntregaRessalva).where(EntregaRessalva.entrega_id == e.id).order_by(EntregaRessalva.id))])


@router.get("/entregas")
def listar_entregas(projeto_id: int | None = None, status: str | None = None,
                    ctx: Contexto = Depends(perm(ENTR, "consultar")), db: Session = Depends(get_db)):
    st = _do_ctx(select(Entrega), ctx, Entrega, projeto_id, status)
    n = _Nomes(db)
    return [_col(e, projeto=n.projeto(e.projeto_id), atividade=n.atividade(e.atividade_id),
                 responsavel_entrega=n.usuario(e.responsavel_entrega_id))
            for e in db.scalars(st.order_by(Entrega.id.desc()))]


@router.post("/entregas", status_code=201)
def incluir_entrega(dados: EntregaIn, ctx: Contexto = Depends(perm(ENTR, "incluir")), db: Session = Depends(get_db)):
    e = governanca.salvar_entrega(db, _projeto(db, dados.projeto_id, ctx), dados)
    db.commit()
    return _out_entrega(db, e)


@router.get("/entregas/{id}")
def consultar_entrega(id: int, ctx: Contexto = Depends(perm(ENTR, "consultar")), db: Session = Depends(get_db)):
    e, _ = _doc(db, Entrega, id, ctx, "Entrega")
    return _out_entrega(db, e) | {"eventos": _eventos(db, "ENTREGA", e.id)}


@router.get("/entregas/{id}/termo")
def termo_entrega(id: int, ctx: Contexto = Depends(perm(ENTR, "consultar")), db: Session = Depends(get_db)):
    e, p = _doc(db, Entrega, id, ctx, "Entrega")
    return governanca.termo_entrega(db, p, e)


@router.put("/entregas/{id}")
def alterar_entrega(id: int, dados: EntregaIn, ctx: Contexto = Depends(perm(ENTR, "alterar")),
                    db: Session = Depends(get_db)):
    e, p = _doc(db, Entrega, id, ctx, "Entrega")
    governanca.salvar_entrega(db, p, dados, e)
    db.commit()
    return _out_entrega(db, e)


@router.post("/entregas/{id}/registrar")
def registrar_entrega(id: int, ctx: Contexto = Depends(perm(ENTR, "registrar")), db: Session = Depends(get_db)):
    e, p = _doc(db, Entrega, id, ctx, "Entrega")
    governanca.registrar_entrega(db, p, e)
    db.commit()
    return _out_entrega(db, e)


@router.post("/entregas/{id}/aceitar")
def aceitar_entrega(id: int, dados: AceiteIn, ctx: Contexto = Depends(perm(ENTR, "aceitar")),
                    db: Session = Depends(get_db)):
    e, p = _doc(db, Entrega, id, ctx, "Entrega")
    governanca.aceitar_entrega(db, p, e, dados)
    db.commit()
    return _out_entrega(db, e)


# claude-2 — V10 pacote B2 (V10-PROJ-05): punch list do aceite com ressalva
def _ressalva(db: Session, id: int, ctx: Contexto):
    r = db.get(EntregaRessalva, id)
    if r is None:
        raise HTTPException(404, "Ressalva não encontrada")
    e, p = _doc(db, Entrega, r.entrega_id, ctx, "Entrega")
    return r, e, p


@router.post("/entregas/ressalvas/{id}/transferir")
def transferir_ressalva(id: int, ctx: Contexto = Depends(perm(ENTR, "aceitar")), db: Session = Depends(get_db)):
    r, e, p = _ressalva(db, id, ctx)
    governanca.transferir_ressalva(db, p, e, r)
    db.commit()
    return _out_entrega(db, e)


@router.post("/entregas/ressalvas/{id}/resolver")
def resolver_ressalva(id: int, ctx: Contexto = Depends(perm(ENTR, "aceitar")), db: Session = Depends(get_db)):
    r, e, p = _ressalva(db, id, ctx)
    governanca.resolver_ressalva(db, p, e, r)
    db.commit()
    return _out_entrega(db, e)


@router.post("/entregas/{id}/recusar")
def recusar_entrega(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(ENTR, "recusar")),
                    db: Session = Depends(get_db)):
    e, p = _doc(db, Entrega, id, ctx, "Entrega")
    governanca.recusar_entrega(db, p, e, dados.motivo)
    db.commit()
    return _out_entrega(db, e)


@router.post("/entregas/{id}/cancelar")
def cancelar_entrega(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(ENTR, "cancelar")),
                     db: Session = Depends(get_db)):
    e, p = _doc(db, Entrega, id, ctx, "Entrega")
    governanca.cancelar_entrega(db, p, e, dados.motivo)
    db.commit()
    return _out_entrega(db, e)


# ==== encerramento (ERP-0243) ================================================================================

def _out_encerramento(db: Session, e: Encerramento, p: Projeto) -> dict:
    n = _Nomes(db)
    return _col(e, "licoes", projeto=n.projeto(e.projeto_id), aprovador=n.usuario(e.aprovador_id),
                status_projeto=p.status,
                pendencias_bloqueantes=governanca.pendencias_bloqueantes(db, p) if e.status != "APROVADO" else [])


@router.get("/encerramentos")
def listar_encerramentos(projeto_id: int | None = None, status: str | None = None,
                         ctx: Contexto = Depends(perm(ENC, "consultar")), db: Session = Depends(get_db)):
    st = _do_ctx(select(Encerramento), ctx, Encerramento, projeto_id, status)
    n = _Nomes(db)
    return [_col(e, projeto=n.projeto(e.projeto_id), aprovador=n.usuario(e.aprovador_id))
            for e in db.scalars(st.order_by(Encerramento.id.desc()))]


@router.post("/encerramentos", status_code=201)
def incluir_encerramento(dados: EncerramentoIn, ctx: Contexto = Depends(perm(ENC, "incluir")),
                         db: Session = Depends(get_db)):
    p = _projeto(db, dados.projeto_id, ctx)
    e = governanca.salvar_encerramento(db, p, dados, _uid(ctx))
    db.commit()
    return _out_encerramento(db, e, p)


@router.get("/encerramentos/{id}")
def consultar_encerramento(id: int, ctx: Contexto = Depends(perm(ENC, "consultar")), db: Session = Depends(get_db)):
    e, p = _doc(db, Encerramento, id, ctx, "Encerramento")
    return _out_encerramento(db, e, p) | {"eventos": _eventos(db, "ENCERRAMENTO", e.id)}


@router.put("/encerramentos/{id}")
def alterar_encerramento(id: int, dados: EncerramentoIn, ctx: Contexto = Depends(perm(ENC, "alterar")),
                         db: Session = Depends(get_db)):
    e, p = _doc(db, Encerramento, id, ctx, "Encerramento")
    governanca.salvar_encerramento(db, p, dados, _uid(ctx), e)
    db.commit()
    return _out_encerramento(db, e, p)


@router.post("/encerramentos/{id}/submeter")
def submeter_encerramento(id: int, ctx: Contexto = Depends(perm(ENC, "submeter")), db: Session = Depends(get_db)):
    e, p = _doc(db, Encerramento, id, ctx, "Encerramento")
    governanca.submeter_encerramento(db, p, e)
    db.commit()
    return _out_encerramento(db, e, p)


@router.post("/encerramentos/{id}/aprovar")
def aprovar_encerramento(id: int, ctx: Contexto = Depends(perm(ENC, "aprovar")), db: Session = Depends(get_db)):
    e, p = _doc(db, Encerramento, id, ctx, "Encerramento")
    governanca.aprovar_encerramento(db, p, e, _uid(ctx))
    db.commit()
    return _out_encerramento(db, e, p)


@router.post("/encerramentos/{id}/reprovar")
def reprovar_encerramento(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(ENC, "reprovar")),
                          db: Session = Depends(get_db)):
    e, p = _doc(db, Encerramento, id, ctx, "Encerramento")
    governanca.reprovar_encerramento(db, p, e, dados.motivo)
    db.commit()
    return _out_encerramento(db, e, p)


# ==== importação de projetos e EAP ============================================================================

@router.get("/importacoes")
def listar_importacoes(ctx: Contexto = Depends(perm(IMP, "consultar")), db: Session = Depends(get_db)):
    import json
    n = _Nomes(db)
    return [_col(i, resultado=json.loads(i.resultado), usuario=n.usuario(i.usuario_id)) for i in db.scalars(
        select(ImportacaoProjeto).where(ImportacaoProjeto.coligada_id == ctx.coligada.id)
        .order_by(ImportacaoProjeto.id.desc()).limit(50))]


@router.get("/importacoes/modelo/{entidade}")
def modelo_importacao(entidade: Literal["PROJETOS", "ATIVIDADES"], ctx: Contexto = Depends(perm(IMP, "consultar"))):
    return Response(importacao.modelo(entidade), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="modelo_{entidade.lower()}.csv"'})


@router.post("/importacoes", status_code=201)
def importar(dados: ImportacaoIn, ctx: Contexto = Depends(perm(IMP, "executar")), db: Session = Depends(get_db)):
    import json
    log = importacao.importar(db, ctx, dados, _uid(ctx))
    db.commit()
    return _col(log, resultado=json.loads(log.resultado))
