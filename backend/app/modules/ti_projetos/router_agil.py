"""Engenharia de Sistemas — API em /api/ti: portfólio (sistemas e projetos), quadro Scrum/Kanban/emergencial, itens,
sprints e cerimônias, qualidade (requisitos, casos de teste, revisão de código, rastreabilidade) e releases."""
import json
from datetime import date, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.seguranca.service import Contexto, perm
from app.modules.ti_projetos import agil
from app.modules.ti_projetos import demandas as dem
from app.modules.ti_projetos import models as m
from app.modules.ti_projetos import qualidade as ql
from app.modules.ti_projetos import regras as r
from app.modules.ti_projetos.models import (AcaoMelhoria, ApontamentoTI, CasoTesteTI, CerimoniaTI, DemandaTI,
                                            DependenciaTI, EpicoTI, ExecucaoTeste, ItemRequisito, ItemTI, IteracaoTI,
                                            MembroProjeto, MudancaEscopo, ProdutoTI, ProjetoTI, RequisitoTI,
                                            RevisaoCodigo)
from app.modules.ti_projetos.router import anexos, cols, comentarios, historico, nomes

router = APIRouter(prefix="/ti", tags=["Engenharia de Sistemas"])
POR, BKL, SPR, QUA, HOM, REL = "TIP_PORTFOLIO", "TIP_BACKLOG", "TIP_SPRINTS", "TIP_QUALIDADE", "TIP_HOMOLOGACAO", "TIP_RELEASES"
Prio = Literal["EXTRA_ALTO", "ALTO", "MEDIO", "BAIXO"]
TipoItem = Literal["HISTORIA", "TAREFA", "SUBTAREFA", "BUG", "DEFEITO", "DIVIDA_TECNICA", "ESTUDO", "INCIDENTE"]
Etapa = Literal["DISCUSSAO", "IMAGINAR", "CRIAR", "TESTAR", "COMPARTILHAR"]


# ---- ligações com a administração técnica ------------------------------------------------------------------------

@router.get("/ligacoes")
def ligacoes(ctx: Contexto = Depends(perm(BKL, "consultar")), db: Session = Depends(get_db)):
    """Suítes de teste, mudanças, releases e itens do CMDB da administração técnica, para ligar aos itens e sistemas."""
    from app.modules.administracao.models import ItemConfiguracao, Mudanca, Release, SuiteTeste
    return {"suites": [{"id": s.id, "nome": s.suite_testes, "status": s.status}
                       for s in db.scalars(select(SuiteTeste).order_by(SuiteTeste.id.desc()).limit(200))],
            "mudancas": [{"id": x.id, "numero": x.numero, "titulo": x.titulo, "status": x.status}
                         for x in db.scalars(select(Mudanca).order_by(Mudanca.id.desc()).limit(200))],
            "releases": [{"id": x.id, "release": x.release, "ambiente": x.ambiente_destino, "status": x.status}
                         for x in db.scalars(select(Release).order_by(Release.id.desc()).limit(200))],
            "itens_configuracao": [{"id": x.id, "codigo": x.codigo, "nome": x.nome, "tipo": x.tipo}
                                   for x in db.scalars(select(ItemConfiguracao).order_by(ItemConfiguracao.id).limit(500))]}


# ---- sistemas (produtos) --------------------------------------------------------------------------------------------

class ProdutoIn(BaseModel):
    nome: str = Field(min_length=2, max_length=120)
    descricao: str | None = Field(default=None, max_length=4000)
    dono_id: int | None = None
    tech_lead_id: int | None = None
    item_configuracao_id: int | None = None
    repositorio_url: str | None = Field(default=None, max_length=300, pattern=r"^https?://")
    meta_produto: str | None = Field(default=None, max_length=2000)
    status: Literal["EM_CONSTRUCAO", "ATIVO", "DESCONTINUADO"] = "ATIVO"


@router.get("/produtos")
def listar_produtos(ctx: Contexto = Depends(perm(POR, "consultar")), db: Session = Depends(get_db)):
    ps = list(db.scalars(select(ProdutoTI).where(ProdutoTI.coligada_id == ctx.coligada.id).order_by(ProdutoTI.nome)))
    n = nomes(db, [x for p in ps for x in (p.dono_id, p.tech_lead_id)])
    contagem = {k: v for k, v in db.execute(select(ProjetoTI.produto_id, func.count(ProjetoTI.id)).where(
        ProjetoTI.coligada_id == ctx.coligada.id, ProjetoTI.status.not_in((m.ENCERRADO, m.CANCELADO)))
        .group_by(ProjetoTI.produto_id))}
    abertas = {k: v for k, v in db.execute(select(DemandaTI.produto_id, func.count(DemandaTI.id)).where(
        DemandaTI.coligada_id == ctx.coligada.id, DemandaTI.status.not_in(m.D_FECHADAS)).group_by(DemandaTI.produto_id))}
    return [{**cols(p), "dono": n.get(p.dono_id), "tech_lead": n.get(p.tech_lead_id),
             "projetos_ativos": contagem.get(p.id, 0), "demandas_abertas": abertas.get(p.id, 0)} for p in ps]


@router.post("/produtos", status_code=201)
def criar_produto(dados: ProdutoIn, ctx: Contexto = Depends(perm(POR, "incluir")), db: Session = Depends(get_db)):
    p = agil.salvar_produto(db, ctx, dados.model_dump())
    db.commit()
    return cols(p)


@router.put("/produtos/{id}")
def alterar_produto(id: int, dados: ProdutoIn, ctx: Contexto = Depends(perm(POR, "alterar")), db: Session = Depends(get_db)):
    p = agil.salvar_produto(db, ctx, dados.model_dump(), agil.produto(db, ctx, id))
    db.commit()
    return cols(p)


# ---- projetos ------------------------------------------------------------------------------------------------------

class ProjetoIn(BaseModel):
    nome: str = Field(min_length=3, max_length=150)
    objetivo: str = Field(min_length=10, max_length=8000)
    produto_id: int | None = None
    categoria: Literal["PROJETO", "INICIATIVA"] = "PROJETO"
    metodo: Literal["SCRUM", "KANBAN", "HIBRIDO"] = "SCRUM"
    modulo_erp: str | None = Field(default=None, max_length=14)
    patrocinador_id: int | None = None
    responsavel_id: int | None = None
    po_id: int | None = None
    scrum_master_id: int | None = None
    tech_lead_id: int | None = None
    inicio: date | None = None
    previsao_fim: date | None = None
    orcamento_horas: int | None = Field(default=None, ge=1, le=100000)
    exige_revisao_codigo: bool = True
    exige_testes: bool = True
    definicao_pronto: str | None = Field(default=None, max_length=4000)
    observacao: str | None = Field(default=None, max_length=4000)


class ProjetoAlterarIn(BaseModel):
    nome: str | None = Field(default=None, min_length=3, max_length=150)
    objetivo: str | None = Field(default=None, min_length=10, max_length=8000)
    produto_id: int | None = None
    metodo: Literal["SCRUM", "KANBAN", "HIBRIDO"] | None = None
    modulo_erp: str | None = Field(default=None, max_length=14)
    patrocinador_id: int | None = None
    responsavel_id: int | None = None
    po_id: int | None = None
    scrum_master_id: int | None = None
    tech_lead_id: int | None = None
    inicio: date | None = None
    previsao_fim: date | None = None
    orcamento_horas: int | None = Field(default=None, ge=1, le=100000)
    exige_revisao_codigo: bool | None = None
    exige_testes: bool | None = None
    definicao_pronto: str | None = Field(default=None, max_length=4000)
    colunas: dict[str, dict] | None = None
    observacao: str | None = Field(default=None, max_length=4000)


class MotivoIn(BaseModel):
    motivo: str | None = Field(default=None, max_length=2000)


def _horas_apontadas(db, projeto_id: int) -> float:
    return round(db.scalar(select(func.coalesce(func.sum(ApontamentoTI.horas), 0)).join(
        ItemTI, ItemTI.id == ApontamentoTI.item_id).where(ItemTI.projeto_id == projeto_id)) or 0, 1)


def _projeto_out(db: Session, ctx, p: ProjetoTI, completo: bool = False) -> dict:
    out = cols(p, excluir=("colunas",))
    n = nomes(db, [p.patrocinador_id, p.responsavel_id, p.po_id, p.scrum_master_id, p.tech_lead_id, p.aprovado_por_id])
    st = {k: v for k, v in db.execute(select(ItemTI.status, func.count(ItemTI.id)).where(
        ItemTI.projeto_id == p.id, ItemTI.tipo != "SUBTAREFA").group_by(ItemTI.status))}
    validos = sum(v for k, v in st.items() if k != m.ITEM_CANCELADO)
    prod = db.get(ProdutoTI, p.produto_id) if p.produto_id else None
    out.update(patrocinador=n.get(p.patrocinador_id), responsavel=n.get(p.responsavel_id), po=n.get(p.po_id),
               scrum_master=n.get(p.scrum_master_id), tech_lead=n.get(p.tech_lead_id),
               produto=prod.nome if prod else None, itens_por_status=st, itens=validos,
               progresso=round(100 * st.get(m.ITEM_PUBLICADO, 0) / validos) if validos else 0,
               atrasado=bool(p.previsao_fim and p.previsao_fim < r.data_hoje()
                             and p.status not in (m.PUBLICADO, m.ENCERRADO, m.CANCELADO)),
               horas_apontadas=_horas_apontadas(db, p.id), aprovado_por=n.get(p.aprovado_por_id),
               aguardando_aprovacao=agil.aguardando_aprovacao(p))
    if completo:
        membros = list(db.scalars(select(MembroProjeto).where(MembroProjeto.projeto_id == p.id).order_by(MembroProjeto.id)))
        nm = nomes(db, [x.usuario_id for x in membros])
        out["membros"] = [{"id": x.id, "usuario_id": x.usuario_id, "nome": nm.get(x.usuario_id), "papel": x.papel,
                           "horas_semana": x.horas_semana} for x in membros]
        out["epicos"] = [cols(e) for e in db.scalars(select(EpicoTI).where(EpicoTI.projeto_id == p.id)
                                                     .order_by(EpicoTI.ordem, EpicoTI.id))]
        mus = list(db.scalars(select(MudancaEscopo).where(MudancaEscopo.projeto_id == p.id).order_by(MudancaEscopo.id.desc())))
        nmu = nomes(db, [x for mu in mus for x in (mu.solicitante_id, mu.decidido_por_id)])
        out["mudancas"] = [{**cols(mu), "solicitante": nmu.get(mu.solicitante_id), "decidido_por": nmu.get(mu.decidido_por_id)}
                           for mu in mus]
        out["iteracoes"] = [cols(it) for it in db.scalars(select(IteracaoTI).where(IteracaoTI.projeto_id == p.id)
                                                          .order_by(IteracaoTI.inicio.desc()))]
        out["colunas"] = _colunas(db, p)
        out["colunas_personalizadas"] = json.loads(p.colunas) if p.colunas else {}
        out["definicao_pronto_lista"] = agil.definicao_pronto(db, p)
        out["velocidade"] = agil.velocidade(db, p)
        out["demandas"] = [{"id": d.id, "numero": d.numero, "titulo": d.titulo, "status": d.status}
                           for d in db.scalars(select(DemandaTI).where(DemandaTI.projeto_id == p.id).order_by(DemandaTI.id))]
        out["historico"] = historico(db, ctx, "PROJETO", p.id)
    return out


def _colunas(db: Session, p: ProjetoTI) -> list[dict]:
    rot = r.wip_e_rotulos(db, p)
    return [{"status": c, **rot[c]} for c in m.COLUNAS]


@router.get("/projetos")
def listar_projetos(status: str | None = Query(None, max_length=14), ativos: bool = False,
                    produto_id: int | None = None, ctx: Contexto = Depends(perm(POR, "consultar")),
                    db: Session = Depends(get_db)):
    st = select(ProjetoTI).where(ProjetoTI.coligada_id == ctx.coligada.id)
    if status:
        st = st.where(ProjetoTI.status == status)
    if ativos:
        st = st.where(ProjetoTI.status.not_in((m.ENCERRADO, m.CANCELADO)))
    if produto_id:
        st = st.where(ProjetoTI.produto_id == produto_id)
    return [_projeto_out(db, ctx, p) for p in db.scalars(st.order_by(ProjetoTI.id.desc()))]


@router.post("/projetos", status_code=201)
def criar_projeto(dados: ProjetoIn, ctx: Contexto = Depends(perm(POR, "incluir")), db: Session = Depends(get_db)):
    p = agil.criar_projeto(db, ctx, dados.model_dump())
    db.commit()
    return _projeto_out(db, ctx, p, completo=True)


@router.get("/projetos/{id}")
def ver_projeto(id: int, ctx: Contexto = Depends(perm(POR, "consultar")), db: Session = Depends(get_db)):
    return _projeto_out(db, ctx, agil.projeto(db, ctx, id), completo=True)


@router.put("/projetos/{id}")
def alterar_projeto(id: int, dados: ProjetoAlterarIn, ctx: Contexto = Depends(perm(POR, "alterar")),
                    db: Session = Depends(get_db)):
    p = agil.projeto(db, ctx, id)
    corpo = dados.model_dump(exclude_unset=True)
    if corpo.get("produto_id"):
        agil.produto(db, ctx, corpo["produto_id"])
    p = agil.alterar_projeto(db, ctx, p, corpo)
    db.commit()
    return _projeto_out(db, ctx, p, completo=True)


@router.post("/projetos/{id}/aprovar")
def aprovar_projeto(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm("TIP_APROVACAO", "aprovar")),
                    db: Session = Depends(get_db)):
    """O gestor de TI aprova o projeto proposto (sem isso o quadro e as sprints não andam)."""
    p = agil.aprovar_projeto(db, ctx, agil.projeto(db, ctx, id), dados.motivo)
    db.commit()
    return _projeto_out(db, ctx, p, completo=True)


@router.post("/projetos/{id}/acao/{acao}")
def acao_projeto(id: int, acao: Literal["iniciar", "suspender", "encerrar", "cancelar"], dados: MotivoIn,
                 ctx: Contexto = Depends(perm(POR, "alterar")), db: Session = Depends(get_db)):
    if acao in ("encerrar", "cancelar"):
        ctx.exigir(POR, "encerrar")
    p = agil.acao_projeto(db, ctx, agil.projeto(db, ctx, id), acao, dados.motivo)
    db.commit()
    return _projeto_out(db, ctx, p, completo=True)


# ---- membros, épicos e mudanças --------------------------------------------------------------------------------------

class MembroIn(BaseModel):
    usuario_id: int
    papel: Literal["PO", "SCRUM_MASTER", "DEV", "QA", "TECH_LEAD", "ANALISTA"]
    horas_semana: int = Field(default=40, ge=1, le=60)


class EpicoIn(BaseModel):
    titulo: str = Field(min_length=3, max_length=150)
    descricao: str | None = Field(default=None, max_length=4000)
    status: Literal["ABERTO", "CONCLUIDO", "CANCELADO"] = "ABERTO"
    ordem: int = Field(default=0, ge=0, le=9999)


class MudancaIn(BaseModel):
    tipo: Literal["ESCOPO", "PRAZO", "ORCAMENTO"]
    descricao: str = Field(min_length=10, max_length=4000)
    justificativa: str = Field(min_length=10, max_length=4000)
    impacto: str | None = Field(default=None, max_length=4000)
    nova_data: date | None = None
    novas_horas: int | None = Field(default=None, ge=1, le=100000)


class DecisaoIn(BaseModel):
    aprovado: bool
    parecer: str | None = Field(default=None, max_length=4000)


@router.post("/projetos/{id}/membros", status_code=201)
def definir_membro(id: int, dados: MembroIn, ctx: Contexto = Depends(perm(POR, "alterar")), db: Session = Depends(get_db)):
    p = agil.projeto(db, ctx, id)
    agil.definir_membro(db, ctx, p, dados.usuario_id, dados.papel, dados.horas_semana)
    db.commit()
    return _projeto_out(db, ctx, p, completo=True)


@router.delete("/membros/{id}", status_code=204)
def remover_membro(id: int, ctx: Contexto = Depends(perm(POR, "alterar")), db: Session = Depends(get_db)):
    mb = db.get(MembroProjeto, id)
    if mb is None:
        raise r.nao_encontrado("Membro")
    agil.projeto(db, ctx, mb.projeto_id)
    db.delete(mb)
    db.commit()


@router.post("/projetos/{id}/epicos", status_code=201)
def criar_epico(id: int, dados: EpicoIn, ctx: Contexto = Depends(perm(BKL, "incluir")), db: Session = Depends(get_db)):
    p = agil.projeto(db, ctx, id)
    e = EpicoTI(projeto_id=p.id, **dados.model_dump())
    db.add(e)
    db.commit()
    return cols(e)


@router.put("/epicos/{id}")
def alterar_epico(id: int, dados: EpicoIn, ctx: Contexto = Depends(perm(BKL, "alterar")), db: Session = Depends(get_db)):
    e = db.get(EpicoTI, id)
    if e is None:
        raise r.nao_encontrado("Épico")
    agil.projeto(db, ctx, e.projeto_id)
    for k, v in dados.model_dump().items():
        setattr(e, k, v)
    db.commit()
    return cols(e)


@router.post("/projetos/{id}/mudancas", status_code=201)
def solicitar_mudanca(id: int, dados: MudancaIn, ctx: Contexto = Depends(perm(BKL, "consultar")),
                      db: Session = Depends(get_db)):
    mu = agil.solicitar_mudanca(db, ctx, agil.projeto(db, ctx, id), dados.model_dump())
    db.commit()
    return cols(mu)


@router.post("/mudancas/{id}/decidir")
def decidir_mudanca(id: int, dados: DecisaoIn, ctx: Contexto = Depends(perm(POR, "consultar")),
                    db: Session = Depends(get_db)):
    mu = db.get(MudancaEscopo, id)
    if mu is None:
        raise r.nao_encontrado("Mudança")
    agil.projeto(db, ctx, mu.projeto_id)
    mu = agil.decidir_mudanca(db, ctx, mu, dados.aprovado, dados.parecer)
    db.commit()
    return cols(mu)


# ---- quadro e itens ----------------------------------------------------------------------------------------------

def _item_resumo(i: ItemTI, n: dict, numeros: dict, deps: dict) -> dict:
    return {"id": i.id, "titulo": i.titulo, "tipo": i.tipo, "status": i.status, "prioridade": i.prioridade,
            "esforco": i.esforco, "responsavel_id": i.responsavel_id, "responsavel": n.get(i.responsavel_id),
            "bloqueado": i.bloqueado, "motivo_bloqueio": i.motivo_bloqueio, "emergencial": i.emergencial,
            "etapa_dev": i.etapa_dev, "iteracao_id": i.iteracao_id, "epico_id": i.epico_id, "pai_id": i.pai_id,
            "demanda_id": i.demanda_id, "demanda": numeros.get(i.demanda_id), "dependencias_pendentes": deps.get(i.id, 0),
            "ordem": i.ordem, "criado_em": i.criado_em}


@router.get("/projetos/{id}/quadro")
def quadro(id: int, iteracao_id: int | None = None, ctx: Contexto = Depends(perm(BKL, "consultar")),
           db: Session = Depends(get_db)):
    """Colunas com rótulo do método (Scrum ou Kanban), limite de WIP e os itens (sem as subtarefas)."""
    p = agil.projeto(db, ctx, id)
    st = select(ItemTI).where(ItemTI.projeto_id == p.id, ItemTI.status != m.ITEM_CANCELADO)
    if iteracao_id:
        st = st.where(or_(ItemTI.iteracao_id == iteracao_id, ItemTI.status == m.BACKLOG))
    itens = list(db.scalars(st.order_by(ItemTI.emergencial.desc(), ItemTI.ordem, ItemTI.prioridade_score.desc(), ItemTI.id)))
    n = nomes(db, [i.responsavel_id for i in itens])
    numeros = {d.id: d.numero for d in db.scalars(select(DemandaTI).where(DemandaTI.id.in_(
        [i.demanda_id for i in itens if i.demanda_id] or [0])))}
    pend = {}
    for dep in db.scalars(select(DependenciaTI).where(DependenciaTI.item_id.in_([i.id for i in itens] or [0]))):
        alvo = db.get(ItemTI, dep.depende_de_id)
        if alvo and alvo.status not in m.FEITO + (m.ITEM_CANCELADO,):
            pend[dep.item_id] = pend.get(dep.item_id, 0) + 1
    colunas = []
    for c in _colunas(db, p):
        dentro = [i for i in itens if i.status == c["status"] and i.tipo != "SUBTAREFA"]
        colunas.append({**c, "quantidade": len(dentro), "acima_wip": bool(c.get("wip") and len(dentro) > c["wip"]),
                        "itens": [_item_resumo(i, n, numeros, pend) for i in dentro]})
    return {"projeto": {"id": p.id, "codigo": p.codigo, "nome": p.nome, "metodo": p.metodo, "categoria": p.categoria,
                        "status": p.status}, "colunas": colunas,
            "subtarefas": [_item_resumo(i, n, numeros, pend) for i in itens if i.tipo == "SUBTAREFA"]}


class ItemIn(BaseModel):
    tipo: TipoItem = "HISTORIA"
    titulo: str = Field(min_length=3, max_length=150)
    descricao: str | None = Field(default=None, max_length=8000)
    criterios_aceite: str | None = Field(default=None, max_length=4000)
    prioridade: Prio = "MEDIO"
    esforco: int | None = None
    estimativa_horas: float | None = Field(default=None, gt=0, le=1000)
    responsavel_id: int | None = None
    epico_id: int | None = None
    pai_id: int | None = None
    iteracao_id: int | None = None
    demanda_id: int | None = None
    emergencial: bool = False
    suite_teste_id: int | None = None
    ordem: int = Field(default=0, ge=0, le=99999)


class ItemAlterarIn(BaseModel):
    tipo: TipoItem | None = None
    titulo: str | None = Field(default=None, min_length=3, max_length=150)
    descricao: str | None = Field(default=None, max_length=8000)
    criterios_aceite: str | None = Field(default=None, max_length=4000)
    prioridade: Prio | None = None
    esforco: int | None = None
    estimativa_horas: float | None = Field(default=None, gt=0, le=1000)
    responsavel_id: int | None = None
    epico_id: int | None = None
    iteracao_id: int | None = None
    etapa_dev: Etapa | None = None
    suite_teste_id: int | None = None
    mudanca_id: int | None = None
    release_id: int | None = None
    pronto_confirmado: list[int] | None = None
    ordem: int | None = Field(default=None, ge=0, le=99999)


class MoverIn(BaseModel):
    para: Literal["BACKLOG", "PRONTO_PARA_FAZER", "EM_DESENVOLVIMENTO", "EM_REVISAO", "EM_TESTES", "EM_HOMOLOGACAO",
                  "PRONTO_PARA_PUBLICAR", "PUBLICADO", "CANCELADO"]
    comentario: str | None = Field(default=None, max_length=2000)


class BloquearIn(BaseModel):
    bloqueado: bool
    motivo: str | None = Field(default=None, max_length=300)


class PublicarIn(BaseModel):
    release_id: int | None = None
    mudanca_id: int | None = None


class IdIn(BaseModel):
    id: int


class RevisaoIn(BaseModel):
    repositorio: str | None = Field(default=None, max_length=200)
    branch: str | None = Field(default=None, max_length=120)
    pull_request: str | None = Field(default=None, max_length=300)
    commit: str | None = Field(default=None, max_length=64)
    revisor_id: int | None = None


class ComentarioIn(BaseModel):
    texto: str = Field(min_length=1, max_length=8000)


def _item_out(db: Session, ctx, i: ItemTI) -> dict:
    p = db.get(ProjetoTI, i.projeto_id)
    out = cols(i)
    n = nomes(db, [i.responsavel_id, i.aceito_por_id])
    out.update(responsavel=n.get(i.responsavel_id), aceito_por=n.get(i.aceito_por_id),
               projeto={"id": p.id, "codigo": p.codigo, "nome": p.nome, "metodo": p.metodo,
                        "exige_revisao_codigo": p.exige_revisao_codigo, "exige_testes": p.exige_testes})
    d = db.get(DemandaTI, i.demanda_id) if i.demanda_id else None
    out["demanda"] = {"id": d.id, "numero": d.numero, "titulo": d.titulo, "solicitante_id": d.solicitante_id} if d else None
    dod = agil.definicao_pronto(db, p)
    feitos = set(json.loads(i.pronto_confirmado or "[]"))
    out["definicao_pronto"] = [{"indice": k, "texto": t, "feito": k in feitos} for k, t in enumerate(dod)]
    out["dependencias"] = [{"id": dep.id, "item_id": x.id, "titulo": x.titulo, "status": x.status}
                           for dep in db.scalars(select(DependenciaTI).where(DependenciaTI.item_id == i.id))
                           if (x := db.get(ItemTI, dep.depende_de_id))]
    out["bloqueia"] = [{"item_id": x.id, "titulo": x.titulo, "status": x.status}
                       for dep in db.scalars(select(DependenciaTI).where(DependenciaTI.depende_de_id == i.id))
                       if (x := db.get(ItemTI, dep.item_id))]
    reqs = list(db.scalars(select(RequisitoTI).join(ItemRequisito, ItemRequisito.requisito_id == RequisitoTI.id)
                           .where(ItemRequisito.item_id == i.id)))
    out["requisitos"] = [{"id": q.id, "codigo": q.codigo, "titulo": q.titulo, "status": q.status} for q in reqs]
    out["casos"] = [{"id": c.id, "codigo": c.codigo, "titulo": c.titulo, "tipo": c.tipo,
                     "ultimo": agil.ultimo_resultado(db, c.id, i.id)} for c in agil._casos_do_item(db, i)]
    rvs = list(db.scalars(select(RevisaoCodigo).where(RevisaoCodigo.item_id == i.id).order_by(RevisaoCodigo.id.desc())))
    nr = nomes(db, [x for rv in rvs for x in (rv.autor_id, rv.revisor_id)])
    out["revisoes"] = [{**cols(rv), "autor": nr.get(rv.autor_id), "revisor": nr.get(rv.revisor_id)} for rv in rvs]
    subs = list(db.scalars(select(ItemTI).where(ItemTI.pai_id == i.id).order_by(ItemTI.id)))
    out["subitens"] = [{"id": s.id, "titulo": s.titulo, "tipo": s.tipo, "status": s.status} for s in subs]
    out["horas_apontadas"] = round(db.scalar(select(func.coalesce(func.sum(ApontamentoTI.horas), 0))
                                             .where(ApontamentoTI.item_id == i.id)) or 0, 1)
    out["quem_homologa"] = agil.quem_homologa(db, i)
    out["comentarios"] = comentarios(db, ctx, "ITEM", i.id)
    out["anexos"] = anexos(db, ctx, "ITEM", i.id)
    out["historico"] = historico(db, ctx, "ITEM", i.id)
    return out


@router.post("/projetos/{id}/itens", status_code=201)
def criar_item(id: int, dados: ItemIn, ctx: Contexto = Depends(perm(BKL, "incluir")), db: Session = Depends(get_db)):
    p = agil.projeto(db, ctx, id)
    corpo = dados.model_dump()
    if corpo.get("demanda_id"):
        dmd = db.get(DemandaTI, corpo["demanda_id"])
        if dmd is None or dmd.coligada_id != ctx.coligada.id:
            raise RegraNegocio("Demanda não encontrada")
        corpo["prioridade"] = dmd.prioridade or corpo["prioridade"]
        corpo["prioridade_score"] = dmd.prioridade_score or 0
    i = agil.criar_item(db, ctx, p, corpo)
    db.commit()
    return _item_out(db, ctx, i)


@router.get("/itens/{id}")
def ver_item(id: int, ctx: Contexto = Depends(perm(BKL, "consultar")), db: Session = Depends(get_db)):
    return _item_out(db, ctx, agil.item(db, ctx, id))


@router.put("/itens/{id}")
def alterar_item(id: int, dados: ItemAlterarIn, ctx: Contexto = Depends(perm(BKL, "alterar")), db: Session = Depends(get_db)):
    i = agil.alterar_item(db, ctx, agil.item(db, ctx, id), dados.model_dump(exclude_unset=True))
    db.commit()
    return _item_out(db, ctx, i)


@router.post("/itens/{id}/mover")
def mover(id: int, dados: MoverIn, ctx: Contexto = Depends(perm(BKL, "alterar")), db: Session = Depends(get_db)):
    i = agil.mover(db, ctx, agil.item(db, ctx, id), dados.para, dados.comentario)
    db.commit()
    return _item_out(db, ctx, i)


@router.post("/itens/{id}/bloquear")
def bloquear(id: int, dados: BloquearIn, ctx: Contexto = Depends(perm(BKL, "alterar")), db: Session = Depends(get_db)):
    i = agil.bloquear(db, ctx, agil.item(db, ctx, id), dados.bloqueado, dados.motivo)
    db.commit()
    return _item_out(db, ctx, i)


@router.post("/itens/{id}/homologar")
def homologar(id: int, dados: DecisaoIn, ctx: Contexto = Depends(perm("TIP_DEMANDAS", "consultar")),
              db: Session = Depends(get_db)):
    """Aceite: quem pediu (ou o patrocinador, o PO ou quem tem o aceite) aprova ou devolve com o motivo."""
    i = agil.homologar(db, ctx, agil.item(db, ctx, id), dados.aprovado, dados.parecer)
    db.commit()
    return {"id": i.id, "status": i.status}


@router.post("/itens/{id}/publicar")
def publicar(id: int, dados: PublicarIn, ctx: Contexto = Depends(perm(BKL, "publicar")), db: Session = Depends(get_db)):
    i = agil.publicar(db, ctx, agil.item(db, ctx, id), dados.release_id, dados.mudanca_id)
    db.commit()
    return _item_out(db, ctx, i)


@router.post("/itens/{id}/dependencias", status_code=201)
def ligar_dependencia(id: int, dados: IdIn, ctx: Contexto = Depends(perm(BKL, "alterar")), db: Session = Depends(get_db)):
    i = agil.item(db, ctx, id)
    agil.ligar_dependencia(db, ctx, i, dados.id)
    db.commit()
    return _item_out(db, ctx, i)


@router.delete("/dependencias/{id}", status_code=204)
def remover_dependencia(id: int, ctx: Contexto = Depends(perm(BKL, "alterar")), db: Session = Depends(get_db)):
    dep = db.get(DependenciaTI, id)
    if dep is None:
        raise r.nao_encontrado("Dependência")
    agil.item(db, ctx, dep.item_id)
    db.delete(dep)
    db.commit()


@router.post("/itens/{id}/requisitos", status_code=201)
def ligar_requisito(id: int, dados: IdIn, ctx: Contexto = Depends(perm(BKL, "alterar")), db: Session = Depends(get_db)):
    i = agil.item(db, ctx, id)
    ql.ligar_requisito(db, ctx, i, dados.id)
    db.commit()
    return _item_out(db, ctx, i)


@router.delete("/itens/{id}/requisitos/{requisito_id}", status_code=204)
def desligar_requisito(id: int, requisito_id: int, ctx: Contexto = Depends(perm(BKL, "alterar")),
                       db: Session = Depends(get_db)):
    i = agil.item(db, ctx, id)
    lig = db.scalar(select(ItemRequisito).where(ItemRequisito.item_id == i.id, ItemRequisito.requisito_id == requisito_id))
    if lig:
        db.delete(lig)
        db.commit()


@router.post("/itens/{id}/revisoes", status_code=201)
def solicitar_revisao(id: int, dados: RevisaoIn, ctx: Contexto = Depends(perm(BKL, "alterar")),
                      db: Session = Depends(get_db)):
    i = agil.item(db, ctx, id)
    ql.solicitar_revisao(db, ctx, i, dados.model_dump())
    db.commit()
    return _item_out(db, ctx, i)


@router.post("/itens/{id}/comentarios", status_code=201)
def comentar_item(id: int, dados: ComentarioIn, ctx: Contexto = Depends(perm(BKL, "consultar")),
                  db: Session = Depends(get_db)):
    i = agil.item(db, ctx, id)
    dem.comentar(db, ctx, "ITEM", i.id, dados.texto, interno=True)
    for uid in {i.responsavel_id} - {ctx.usuario.id, None}:
        r.avisar(db, uid, f"Comentário em: {i.titulo}", dados.texto[:300], f"/ti/projetos/{i.projeto_id}", "TI_ITEM", i.id)
    db.commit()
    return _item_out(db, ctx, i)


# ---- revisão de código e homologações ------------------------------------------------------------------------------

@router.get("/revisoes")
def revisoes(pendentes: bool = True, ctx: Contexto = Depends(perm(QUA, "consultar")), db: Session = Depends(get_db)):
    """Revisões de código da empresa; por padrão, as pendentes (as pedidas a mim primeiro)."""
    ids = list(db.scalars(select(ProjetoTI.id).where(ProjetoTI.coligada_id == ctx.coligada.id)))
    st = select(RevisaoCodigo, ItemTI).join(ItemTI, ItemTI.id == RevisaoCodigo.item_id).where(
        ItemTI.projeto_id.in_(ids or [0]))
    if pendentes:
        st = st.where(RevisaoCodigo.status == "PENDENTE")
    linhas = list(db.execute(st.order_by(RevisaoCodigo.id.desc()).limit(300)))
    n = nomes(db, [x for rv, _ in linhas for x in (rv.autor_id, rv.revisor_id)])
    saida = [{**cols(rv), "autor": n.get(rv.autor_id), "revisor": n.get(rv.revisor_id), "item_titulo": i.titulo,
              "projeto_id": i.projeto_id, "para_mim": rv.revisor_id == ctx.usuario.id} for rv, i in linhas]
    return sorted(saida, key=lambda x: not x["para_mim"])


@router.post("/revisoes/{id}/responder")
def responder_revisao(id: int, dados: DecisaoIn, ctx: Contexto = Depends(perm(QUA, "revisar_codigo")),
                      db: Session = Depends(get_db)):
    rv = db.get(RevisaoCodigo, id)
    if rv is None:
        raise r.nao_encontrado("Revisão")
    agil.item(db, ctx, rv.item_id)
    rv = ql.revisar(db, ctx, rv, dados.aprovado, dados.parecer)
    db.commit()
    return cols(rv)


@router.get("/homologacoes")
def homologacoes(ctx: Contexto = Depends(perm("TIP_DEMANDAS", "consultar")), db: Session = Depends(get_db)):
    """Itens esperando aceite: os meus (pedi a demanda, patrocino ou sou PO) e, para quem aceita, todos da empresa."""
    todos = ctx.pode(HOM, "aceitar")
    prjs = {p.id: p for p in db.scalars(select(ProjetoTI).where(ProjetoTI.coligada_id == ctx.coligada.id))}
    itens = list(db.scalars(select(ItemTI).where(ItemTI.projeto_id.in_(list(prjs) or [0]),
                                                 ItemTI.status == m.ITEM_HOMOLOGACAO).order_by(ItemTI.id)))
    saida = []
    for i in itens:
        quem = agil.quem_homologa(db, i)
        if not (todos or quem == ctx.usuario.id):
            continue
        d = db.get(DemandaTI, i.demanda_id) if i.demanda_id else None
        p = prjs[i.projeto_id]
        saida.append({"id": i.id, "titulo": i.titulo, "tipo": i.tipo, "descricao": i.descricao,
                      "criterios_aceite": i.criterios_aceite, "projeto": p.codigo, "projeto_nome": p.nome,
                      "demanda": d.numero if d else None, "demanda_titulo": d.titulo if d else None,
                      "responsavel": nomes(db, [i.responsavel_id]).get(i.responsavel_id),
                      "para_mim": quem == ctx.usuario.id,
                      "pode_aceitar": i.responsavel_id != ctx.usuario.id and (todos or quem == ctx.usuario.id)})
    return saida


# ---- apontamento de horas ------------------------------------------------------------------------------------------

class ApontamentoIn(BaseModel):
    item_id: int | None = None
    data: date
    horas: float = Field(gt=0, le=16)
    atividade: Literal["DESENVOLVIMENTO", "REUNIAO", "ESTUDO", "SUPORTE"] = "DESENVOLVIMENTO"
    descricao: str | None = Field(default=None, max_length=300)


@router.post("/apontamentos", status_code=201)
def apontar(dados: ApontamentoIn, ctx: Contexto = Depends(perm("TIP_DEMANDAS", "consultar")),
            db: Session = Depends(get_db)):
    ctx.exigir(BKL, "consultar")
    a = agil.apontar(db, ctx, dados.model_dump())
    db.commit()
    return cols(a)


@router.get("/apontamentos")
def meus_apontamentos(dias: int = Query(14, ge=1, le=120), ctx: Contexto = Depends(perm("TIP_DEMANDAS", "consultar")),
                      db: Session = Depends(get_db)):
    desde = r.data_hoje() - timedelta(days=dias)
    linhas = list(db.execute(select(ApontamentoTI, ItemTI.titulo).outerjoin(ItemTI, ItemTI.id == ApontamentoTI.item_id)
                             .where(ApontamentoTI.coligada_id == ctx.coligada.id,
                                    ApontamentoTI.usuario_id == ctx.usuario.id, ApontamentoTI.data >= desde)
                             .order_by(ApontamentoTI.data.desc(), ApontamentoTI.id.desc())))
    return [{**cols(a), "item_titulo": t} for a, t in linhas]


@router.delete("/apontamentos/{id}", status_code=204)
def excluir_apontamento(id: int, ctx: Contexto = Depends(perm("TIP_DEMANDAS", "consultar")),
                        db: Session = Depends(get_db)):
    a = db.get(ApontamentoTI, id)
    if a is None or a.coligada_id != ctx.coligada.id or a.usuario_id != ctx.usuario.id:
        raise r.nao_encontrado("Apontamento")
    if (r.data_hoje() - a.data).days > 7:
        raise RegraNegocio("Apontamento de mais de 7 dias não é excluído")
    db.delete(a)
    db.commit()


# ---- sprints -------------------------------------------------------------------------------------------------------

class IteracaoIn(BaseModel):
    nome: str = Field(min_length=2, max_length=80)
    objetivo: str | None = Field(default=None, max_length=300)
    inicio: date
    fim: date
    capacidade_pontos: int | None = Field(default=None, ge=1, le=1000)
    capacidade_horas: float | None = Field(default=None, ge=1, le=20000)


class IteracaoAlterarIn(BaseModel):
    nome: str | None = Field(default=None, min_length=2, max_length=80)
    objetivo: str | None = Field(default=None, max_length=300)
    capacidade_pontos: int | None = Field(default=None, ge=1, le=1000)
    capacidade_horas: float | None = Field(default=None, ge=1, le=20000)


class ItensSprintIn(BaseModel):
    adicionar: list[int] = Field(default_factory=list, max_length=300)
    remover: list[int] = Field(default_factory=list, max_length=300)


class EncerrarIn(BaseModel):
    meta_atingida: bool | None = None


def _iteracao_out(db: Session, ctx, it: IteracaoTI) -> dict:
    p = db.get(ProjetoTI, it.projeto_id)
    itens = list(db.scalars(select(ItemTI).where(ItemTI.iteracao_id == it.id, ItemTI.status != m.ITEM_CANCELADO)
                            .order_by(ItemTI.ordem, ItemTI.id)))
    n = nomes(db, [i.responsavel_id for i in itens])
    cer = list(db.scalars(select(CerimoniaTI).where(CerimoniaTI.iteracao_id == it.id).order_by(CerimoniaTI.data)))
    horas = round(db.scalar(select(func.coalesce(func.sum(ApontamentoTI.horas), 0)).where(
        ApontamentoTI.item_id.in_([i.id for i in itens] or [0]))) or 0, 1)
    return {**cols(it), "projeto": {"id": p.id, "codigo": p.codigo, "nome": p.nome, "metodo": p.metodo},
            "itens": [_item_resumo(i, n, {}, {}) for i in itens],
            "pontos_planejados": sum(i.esforco or 0 for i in itens),
            "pontos_prontos": sum(i.esforco or 0 for i in itens if i.status in m.FEITO),
            "horas_apontadas": horas, "burndown": agil.burndown(db, it),
            "cerimonias": [{**cols(c), "acoes": [cols(a) for a in db.scalars(select(AcaoMelhoria).where(
                AcaoMelhoria.cerimonia_id == c.id))]} for c in cer],
            "timebox": {k: v for k, v in agil.TIMEBOX_MIN.items()}}


@router.get("/iteracoes")
def listar_iteracoes(ativas: bool = False, ctx: Contexto = Depends(perm(SPR, "consultar")), db: Session = Depends(get_db)):
    ids = {p.id: p for p in db.scalars(select(ProjetoTI).where(ProjetoTI.coligada_id == ctx.coligada.id))}
    st = select(IteracaoTI).where(IteracaoTI.projeto_id.in_(list(ids) or [0]))
    if ativas:
        st = st.where(IteracaoTI.status != m.ITERACAO_ENCERRADA)
    return [{**cols(it), "projeto": ids[it.projeto_id].codigo, "projeto_nome": ids[it.projeto_id].nome}
            for it in db.scalars(st.order_by(IteracaoTI.inicio.desc()).limit(300))]


@router.post("/projetos/{id}/iteracoes", status_code=201)
def criar_iteracao(id: int, dados: IteracaoIn, ctx: Contexto = Depends(perm(SPR, "incluir")), db: Session = Depends(get_db)):
    it = agil.criar_iteracao(db, ctx, agil.projeto(db, ctx, id), dados.model_dump())
    db.commit()
    return _iteracao_out(db, ctx, it)


@router.get("/iteracoes/{id}")
def ver_iteracao(id: int, ctx: Contexto = Depends(perm(SPR, "consultar")), db: Session = Depends(get_db)):
    return _iteracao_out(db, ctx, agil.iteracao(db, ctx, id))


@router.put("/iteracoes/{id}")
def alterar_iteracao(id: int, dados: IteracaoAlterarIn, ctx: Contexto = Depends(perm(SPR, "alterar")),
                     db: Session = Depends(get_db)):
    it = agil.iteracao(db, ctx, id)
    if it.status == m.ITERACAO_ENCERRADA:
        raise RegraNegocio("Sprint encerrada não muda")
    corpo = dados.model_dump(exclude_unset=True)
    if it.status == m.ITERACAO_ANDAMENTO and "objetivo" in corpo and corpo["objetivo"] != it.objetivo:
        r.historico(db, ctx.coligada.id, "ITERACAO", it.id, it.status, it.status, ctx.usuario.id,
                    f"Meta alterada: {it.objetivo} → {corpo['objetivo']}")
    for k, v in corpo.items():
        setattr(it, k, v)
    db.commit()
    return _iteracao_out(db, ctx, it)


@router.post("/iteracoes/{id}/itens")
def itens_da_sprint(id: int, dados: ItensSprintIn, ctx: Contexto = Depends(perm(SPR, "alterar")),
                    db: Session = Depends(get_db)):
    """Sprint Backlog: entra o que o time puxa; sai o que não cabe (volta ao Product Backlog)."""
    it = agil.iteracao(db, ctx, id)
    if it.status == m.ITERACAO_ENCERRADA:
        raise RegraNegocio("Sprint encerrada não muda")
    for k in dados.adicionar:
        i = agil.item(db, ctx, k)
        if i.projeto_id != it.projeto_id:
            raise RegraNegocio(f"Item #{i.id} é de outro projeto")
        if i.status in (m.ITEM_PUBLICADO, m.ITEM_CANCELADO):
            raise RegraNegocio(f"Item #{i.id} já fechado")
        i.iteracao_id = it.id
        if it.status == m.ITERACAO_ANDAMENTO:
            r.historico(db, ctx.coligada.id, "ITERACAO", it.id, it.status, it.status, ctx.usuario.id,
                        f"Item #{i.id} entrou com a sprint em andamento")
            if i.status == m.BACKLOG:
                i.status = m.PRONTO_FAZER
    for k in dados.remover:
        i = agil.item(db, ctx, k)
        if i.iteracao_id == it.id:
            i.iteracao_id = None
            if i.status == m.PRONTO_FAZER:
                i.status = m.BACKLOG
    db.commit()
    return _iteracao_out(db, ctx, it)


@router.get("/iteracoes/{id}/sugestao")
def sugestao(id: int, ctx: Contexto = Depends(perm(SPR, "consultar")), db: Session = Depends(get_db)):
    return agil.sugerir_sprint(db, ctx, agil.iteracao(db, ctx, id))


@router.post("/iteracoes/{id}/iniciar")
def iniciar_iteracao(id: int, ctx: Contexto = Depends(perm(SPR, "alterar")), db: Session = Depends(get_db)):
    it = agil.iniciar_iteracao(db, ctx, agil.iteracao(db, ctx, id))
    db.commit()
    return _iteracao_out(db, ctx, it)


@router.post("/iteracoes/{id}/encerrar")
def encerrar_iteracao(id: int, dados: EncerrarIn, ctx: Contexto = Depends(perm(SPR, "alterar")),
                      db: Session = Depends(get_db)):
    it = agil.iteracao(db, ctx, id)
    resumo = agil.encerrar_iteracao(db, ctx, it, dados.meta_atingida)
    db.commit()
    return {**_iteracao_out(db, ctx, it), "resumo": resumo}


# ---- cerimônias e melhorias ------------------------------------------------------------------------------------------

class AcaoIn(BaseModel):
    descricao: str = Field(min_length=3, max_length=300)
    responsavel_id: int | None = None
    prazo: date | None = None


class CerimoniaIn(BaseModel):
    tipo: Literal["PLANEJAMENTO", "DAILY", "REVISAO", "RETROSPECTIVA"]
    iteracao_id: int | None = None
    projeto_id: int | None = None
    data: date
    duracao_min: int = Field(ge=1, le=600)
    participantes: str | None = Field(default=None, max_length=2000)
    notas: str | None = Field(default=None, max_length=8000)
    impedimentos: str | None = Field(default=None, max_length=4000)
    meta: str | None = Field(default=None, max_length=300)
    feedbacks: list[str] = Field(default_factory=list, max_length=50)
    acoes: list[AcaoIn] = Field(default_factory=list, max_length=30)


class AcaoAlterarIn(BaseModel):
    status: Literal["ABERTA", "CONCLUIDA", "CANCELADA"]


@router.post("/cerimonias", status_code=201)
def registrar_cerimonia(dados: CerimoniaIn, ctx: Contexto = Depends(perm(SPR, "consultar")), db: Session = Depends(get_db)):
    # a daily é do time todo; as demais, de quem conduz a sprint
    if dados.tipo != "DAILY":
        ctx.exigir(SPR, "incluir")
    if dados.projeto_id:
        agil.projeto(db, ctx, dados.projeto_id)
    corpo = dados.model_dump()
    corpo["acoes"] = [a.model_dump() for a in dados.acoes]
    c = agil.registrar_cerimonia(db, ctx, corpo)
    db.commit()
    return cols(c)


@router.get("/cerimonias")
def listar_cerimonias(projeto_id: int | None = None, tipo: str | None = Query(None, max_length=22),
                      ctx: Contexto = Depends(perm(SPR, "consultar")), db: Session = Depends(get_db)):
    st = select(CerimoniaTI).where(CerimoniaTI.coligada_id == ctx.coligada.id)
    if projeto_id:
        st = st.where(CerimoniaTI.projeto_id == projeto_id)
    if tipo:
        st = st.where(CerimoniaTI.tipo == tipo)
    cs = list(db.scalars(st.order_by(CerimoniaTI.data.desc(), CerimoniaTI.id.desc()).limit(300)))
    n = nomes(db, [c.registrado_por_id for c in cs])
    return [{**cols(c), "registrado_por": n.get(c.registrado_por_id)} for c in cs]


@router.get("/acoes-melhoria")
def acoes_melhoria(abertas: bool = True, ctx: Contexto = Depends(perm(SPR, "consultar")), db: Session = Depends(get_db)):
    st = select(AcaoMelhoria, CerimoniaTI).join(CerimoniaTI, CerimoniaTI.id == AcaoMelhoria.cerimonia_id).where(
        CerimoniaTI.coligada_id == ctx.coligada.id)
    if abertas:
        st = st.where(AcaoMelhoria.status == "ABERTA")
    linhas = list(db.execute(st.order_by(AcaoMelhoria.prazo.is_(None), AcaoMelhoria.prazo, AcaoMelhoria.id)))
    n = nomes(db, [a.responsavel_id for a, _ in linhas])
    return [{**cols(a), "responsavel": n.get(a.responsavel_id), "cerimonia": c.tipo, "data_cerimonia": c.data,
             "atrasada": bool(a.prazo and a.prazo < r.data_hoje() and a.status == "ABERTA")} for a, c in linhas]


@router.put("/acoes-melhoria/{id}")
def alterar_acao(id: int, dados: AcaoAlterarIn, ctx: Contexto = Depends(perm(SPR, "consultar")),
                 db: Session = Depends(get_db)):
    a = db.get(AcaoMelhoria, id)
    c = db.get(CerimoniaTI, a.cerimonia_id) if a else None
    if a is None or c is None or c.coligada_id != ctx.coligada.id:
        raise r.nao_encontrado("Ação")
    if not (a.responsavel_id == ctx.usuario.id or ctx.pode(SPR, "alterar")):
        raise HTTPException(403, "Quem atualiza é o responsável pela ação ou o Scrum Master")
    a.status = dados.status
    db.commit()
    return cols(a)


# ---- requisitos ----------------------------------------------------------------------------------------------------

class RequisitoIn(BaseModel):
    tipo: Literal["FUNCIONAL", "NAO_FUNCIONAL", "REGRA_NEGOCIO", "PERMISSAO", "SEGURANCA"] = "FUNCIONAL"
    titulo: str = Field(min_length=3, max_length=150)
    descricao: str = Field(min_length=5, max_length=8000)
    prioridade: Literal["DEVE", "DEVERIA", "PODERIA"] = "DEVE"
    epico_id: int | None = None
    demanda_id: int | None = None


class StatusIn(BaseModel):
    status: str = Field(max_length=14)


@router.get("/projetos/{id}/requisitos")
def listar_requisitos(id: int, ctx: Contexto = Depends(perm(QUA, "consultar")), db: Session = Depends(get_db)):
    p = agil.projeto(db, ctx, id)
    return [cols(q) for q in db.scalars(select(RequisitoTI).where(RequisitoTI.projeto_id == p.id).order_by(RequisitoTI.id))]


@router.post("/projetos/{id}/requisitos", status_code=201)
def criar_requisito(id: int, dados: RequisitoIn, ctx: Contexto = Depends(perm(QUA, "incluir")),
                    db: Session = Depends(get_db)):
    q = ql.salvar_requisito(db, ctx, agil.projeto(db, ctx, id), dados.model_dump())
    db.commit()
    return cols(q)


@router.put("/requisitos/{id}")
def alterar_requisito(id: int, dados: RequisitoIn, ctx: Contexto = Depends(perm(QUA, "alterar")),
                      db: Session = Depends(get_db)):
    q = ql.requisito(db, ctx, id)
    q = ql.salvar_requisito(db, ctx, db.get(ProjetoTI, q.projeto_id), dados.model_dump(exclude_unset=True), q)
    db.commit()
    return cols(q)


@router.post("/requisitos/{id}/status")
def status_requisito(id: int, dados: StatusIn, ctx: Contexto = Depends(perm(QUA, "alterar")), db: Session = Depends(get_db)):
    q = ql.mudar_requisito(db, ctx, ql.requisito(db, ctx, id), dados.status)
    db.commit()
    return cols(q)


# ---- casos de teste ------------------------------------------------------------------------------------------------

class CasoIn(BaseModel):
    titulo: str = Field(min_length=3, max_length=150)
    tipo: Literal["UNITARIO", "INTEGRACAO", "REGRESSAO", "SEGURANCA", "ACEITE", "DESEMPENHO"] = "ACEITE"
    requisito_id: int | None = None
    item_id: int | None = None
    pre_condicoes: str | None = Field(default=None, max_length=4000)
    passos: str = Field(min_length=3, max_length=8000)
    resultado_esperado: str = Field(min_length=3, max_length=4000)
    automatizado: bool = False
    ativo: bool = True


class ExecucaoIn(BaseModel):
    resultado: Literal["PASSOU", "FALHOU", "BLOQUEADO"]
    item_id: int | None = None
    versao: str | None = Field(default=None, max_length=40)
    observacao: str | None = Field(default=None, max_length=4000)
    evidencia: str | None = Field(default=None, max_length=300)
    abrir_defeito: bool = False


def _caso_out(db, c: CasoTesteTI) -> dict:
    return {**cols(c), "ultimo": agil.ultimo_resultado(db, c.id)}


@router.get("/projetos/{id}/casos")
def listar_casos(id: int, ctx: Contexto = Depends(perm(QUA, "consultar")), db: Session = Depends(get_db)):
    p = agil.projeto(db, ctx, id)
    return [_caso_out(db, c) for c in db.scalars(select(CasoTesteTI).where(CasoTesteTI.projeto_id == p.id)
                                                 .order_by(CasoTesteTI.id))]


@router.post("/projetos/{id}/casos", status_code=201)
def criar_caso(id: int, dados: CasoIn, ctx: Contexto = Depends(perm(QUA, "incluir")), db: Session = Depends(get_db)):
    c = ql.salvar_caso(db, ctx, agil.projeto(db, ctx, id), dados.model_dump())
    db.commit()
    return _caso_out(db, c)


@router.put("/casos/{id}")
def alterar_caso(id: int, dados: CasoIn, ctx: Contexto = Depends(perm(QUA, "alterar")), db: Session = Depends(get_db)):
    c = ql.caso(db, ctx, id)
    c = ql.salvar_caso(db, ctx, db.get(ProjetoTI, c.projeto_id), dados.model_dump(), c)
    db.commit()
    return _caso_out(db, c)


@router.post("/casos/{id}/executar", status_code=201)
def executar(id: int, dados: ExecucaoIn, ctx: Contexto = Depends(perm(QUA, "executar_testes")),
             db: Session = Depends(get_db)):
    e = ql.executar(db, ctx, ql.caso(db, ctx, id), dados.model_dump())
    db.commit()
    return cols(e)


@router.get("/casos/{id}/execucoes")
def execucoes(id: int, ctx: Contexto = Depends(perm(QUA, "consultar")), db: Session = Depends(get_db)):
    c = ql.caso(db, ctx, id)
    es = list(db.scalars(select(ExecucaoTeste).where(ExecucaoTeste.caso_id == c.id).order_by(ExecucaoTeste.id.desc())))
    n = nomes(db, [e.executado_por_id for e in es])
    return [{**cols(e), "executado_por": n.get(e.executado_por_id)} for e in es]


@router.get("/projetos/{id}/rastreabilidade")
def rastreabilidade(id: int, ctx: Contexto = Depends(perm(QUA, "consultar")), db: Session = Depends(get_db)):
    return ql.rastreabilidade(db, ctx, agil.projeto(db, ctx, id))


@router.get("/projetos/{id}/qualidade")
def qualidade(id: int, ctx: Contexto = Depends(perm(QUA, "consultar")), db: Session = Depends(get_db)):
    """Visão de qualidade do projeto: requisitos por situação, cobertura e resultado dos testes, defeitos e revisões."""
    p = agil.projeto(db, ctx, id)
    reqs = list(db.scalars(select(RequisitoTI).where(RequisitoTI.projeto_id == p.id)))
    casos = list(db.scalars(select(CasoTesteTI).where(CasoTesteTI.projeto_id == p.id, CasoTesteTI.ativo.is_(True))))
    ultimos = [agil.ultimo_resultado(db, c.id) for c in casos]
    cobertos = {c.requisito_id for c in casos if c.requisito_id}
    defeitos = list(db.scalars(select(ItemTI).where(ItemTI.projeto_id == p.id, ItemTI.tipo.in_(("BUG", "DEFEITO")))))
    ids = list(db.scalars(select(ItemTI.id).where(ItemTI.projeto_id == p.id)))
    rv = {k: v for k, v in db.execute(select(RevisaoCodigo.status, func.count(RevisaoCodigo.id)).where(
        RevisaoCodigo.item_id.in_(ids or [0])).group_by(RevisaoCodigo.status))}
    ativos = [q for q in reqs if q.status != "DESCARTADO"]
    return {"requisitos": {s: sum(1 for q in reqs if q.status == s) for s in
                           ("RASCUNHO", "APROVADO", "IMPLEMENTADO", "VALIDADO", "DESCARTADO")},
            "cobertura_pct": round(100 * sum(1 for q in ativos if q.id in cobertos) / len(ativos)) if ativos else None,
            "casos": len(casos), "automatizados": sum(1 for c in casos if c.automatizado),
            "resultados": {s or "SEM_EXECUCAO": ultimos.count(s) for s in ("PASSOU", "FALHOU", "BLOQUEADO", None)},
            "defeitos": {"abertos": sum(1 for d in defeitos if d.status not in (m.ITEM_PUBLICADO, m.ITEM_CANCELADO)),
                         "por_origem": {o or "OUTRA": sum(1 for d in defeitos if d.origem_defeito == o)
                                        for o in ("TESTE", "POS_IMPLANTACAO", "REVISAO", None)}},
            "revisoes": rv}


# ---- releases ------------------------------------------------------------------------------------------------------

class PacoteReleaseIn(BaseModel):
    release: str = Field(min_length=1, max_length=20)
    commit_hash: str = Field(min_length=7, max_length=40, pattern=r"^[0-9a-fA-F]+$")
    ambiente_destino: Literal["PRODUCAO", "HOMOLOGACAO", "DESENVOLVIMENTO"] = "PRODUCAO"
    plano_rollback: str = Field(min_length=10, max_length=8000)
    checklist_migracao: str | None = Field(default=None, max_length=8000)
    data_implantacao: datetime | None = None
    item_ids: list[int] = Field(min_length=1, max_length=300)


@router.get("/releases/prontos")
def prontos_para_release(ctx: Contexto = Depends(perm(REL, "consultar")), db: Session = Depends(get_db)):
    """Itens aceitos esperando ir para produção (com a release em que já estão, se houver)."""
    from app.modules.administracao.models import Release
    prjs = {p.id: p for p in db.scalars(select(ProjetoTI).where(ProjetoTI.coligada_id == ctx.coligada.id))}
    itens = list(db.scalars(select(ItemTI).where(ItemTI.projeto_id.in_(list(prjs) or [0]),
                                                 ItemTI.status == m.PRONTO_PUBLICAR).order_by(ItemTI.id)))
    rels = {x.id: x for x in db.scalars(select(Release).where(Release.id.in_(
        [i.release_id for i in itens if i.release_id] or [0])))}
    return [{"id": i.id, "titulo": i.titulo, "tipo": i.tipo, "projeto": prjs[i.projeto_id].codigo,
             "emergencial": i.emergencial, "homologacao_dispensada": i.homologacao_dispensada,
             "release": ({"id": rels[i.release_id].id, "release": rels[i.release_id].release,
                          "status": rels[i.release_id].status} if i.release_id in rels else None)} for i in itens]


@router.post("/releases", status_code=201)
def criar_pacote_release(dados: PacoteReleaseIn, ctx: Contexto = Depends(perm(REL, "incluir")),
                         db: Session = Depends(get_db)):
    out = agil.criar_pacote_release(db, ctx, dados.model_dump())
    db.commit()
    return out


@router.post("/releases/{id}/sincronizar")
def sincronizar_release(id: int, ctx: Contexto = Depends(perm(REL, "publicar")), db: Session = Depends(get_db)):
    out = agil.sincronizar_release(db, ctx, id)
    db.commit()
    return out
