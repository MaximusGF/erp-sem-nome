"""Engenharia de Sistemas — API em /api/ti: portal de demandas, triagem, configuração, conhecimento,
incidentes e painéis. Portfólio, quadro, sprints, qualidade e releases ficam em router_agil.py."""
import hashlib
import json
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.core.models import Usuario
from app.modules.seguranca.service import Contexto, perm
from app.modules.ti_projetos import conhecimento as kb
from app.modules.ti_projetos import demandas as dem
from app.modules.ti_projetos import models as m
from app.modules.ti_projetos import painel as pn
from app.modules.ti_projetos import regras as r
from app.modules.ti_projetos.models import (AnexoTI, ArtigoConhecimento, ComentarioTI, DemandaTI,
                                            HistoricoTI, ItemTI, ObservadorDemanda, ProdutoTI, ProjetoTI, RegraSLA,
                                            TipoDemanda)

router = APIRouter(prefix="/ti", tags=["Engenharia de Sistemas"])
DEM, TRI, CFG, KB, PAI = "TIP_DEMANDAS", "TIP_TRIAGEM", "TIP_CONFIG", "TIP_CONHECIMENTO", "TIP_PAINEL"
Crit = Literal["CRITICA", "ALTA", "MEDIA", "BAIXA"]
Urg = Literal["IMEDIATA", "ALTA", "PLANEJADA", "BAIXA"]
Prio = Literal["EXTRA_ALTO", "ALTO", "MEDIO", "BAIXO"]


# ---- saída comum (também usada por router_agil) ------------------------------------------------------------------

def cols(obj, excluir: tuple = ()) -> dict:
    return {c.name: getattr(obj, c.name) for c in obj.__table__.columns if c.name not in excluir}


def nomes(db: Session, ids) -> dict[int, str]:
    ids = {i for i in ids if i}
    return {i: n for i, n in db.execute(select(Usuario.id, Usuario.nome).where(Usuario.id.in_(ids)))} if ids else {}


def historico(db: Session, ctx, entidade: str, id: int) -> list[dict]:
    hs = list(db.scalars(select(HistoricoTI).where(HistoricoTI.coligada_id == ctx.coligada.id,
                                                   HistoricoTI.entidade == entidade, HistoricoTI.entidade_id == id)
                         .order_by(HistoricoTI.id)))
    n = nomes(db, [h.usuario_id for h in hs])
    return [{"de": h.de, "para": h.para, "em": h.em, "usuario": n.get(h.usuario_id), "comentario": h.comentario} for h in hs]


def comentarios(db: Session, ctx, entidade: str, id: int) -> list[dict]:
    st = select(ComentarioTI).where(ComentarioTI.entidade == entidade, ComentarioTI.entidade_id == id,
                                    ComentarioTI.coligada_id == ctx.coligada.id)
    if not dem.ve_tudo(ctx):
        st = st.where(ComentarioTI.interno.is_(False))
    cs = list(db.scalars(st.order_by(ComentarioTI.id)))
    n = nomes(db, [c.usuario_id for c in cs])
    return [{"id": c.id, "texto": c.texto, "interno": c.interno, "em": c.em, "usuario": n.get(c.usuario_id)} for c in cs]


def anexos(db: Session, ctx, entidade: str, id: int) -> list[dict]:
    st = select(AnexoTI.id, AnexoTI.nome, AnexoTI.tamanho, AnexoTI.enviado_em, AnexoTI.enviado_por_id).where(
        AnexoTI.entidade == entidade, AnexoTI.entidade_id == id, AnexoTI.coligada_id == ctx.coligada.id)
    linhas = list(db.execute(st.order_by(AnexoTI.id)))
    n = nomes(db, [x.enviado_por_id for x in linhas])
    return [{"id": x.id, "nome": x.nome, "tamanho": x.tamanho, "enviado_em": x.enviado_em, "por": n.get(x.enviado_por_id)}
            for x in linhas]


def demanda_out(db: Session, ctx, d: DemandaTI, completo: bool = False) -> dict:
    out = cols(d)
    n = nomes(db, [d.solicitante_id, d.triador_id, d.gestor_aprovador_id, d.classificado_por_id, d.aprovador_ti_id,
                   d.pedido_aprovacao_por_id])
    t = db.scalar(select(TipoDemanda).where(TipoDemanda.coligada_id == d.coligada_id, TipoDemanda.codigo == d.tipo_codigo))
    out.update(solicitante=n.get(d.solicitante_id), triador=n.get(d.triador_id), gestor_aprovador=n.get(d.gestor_aprovador_id),
               classificado_por=n.get(d.classificado_por_id), tipo_nome=t.nome if t else d.tipo_codigo,
               fluxo=t.fluxo if t else None, sla=r.situacao_sla(d), departamento=None,
               aprovador_ti=n.get(d.aprovador_ti_id), pedido_aprovacao_por=n.get(d.pedido_aprovacao_por_id))
    out["pedido_aprovacao"] = None
    if d.pedido_aprovacao and dem.ve_tudo(ctx):
        pedido = json.loads(d.pedido_aprovacao)
        out["pedido_aprovacao"] = {"decisao": pedido.get("decisao"), "resumo": dem.resumo_pedido(db, pedido),
                                   "parecer": pedido.get("parecer"), "prazo_compromisso": pedido.get("prazo_compromisso"),
                                   "novo_projeto": pedido.get("novo_projeto")}
    if d.departamento_id:
        from app.modules.folha.models import Departamento
        dp = db.get(Departamento, d.departamento_id)
        out["departamento"] = dp.descricao if dp else None
    if not dem.ve_tudo(ctx):  # a avaliação técnica da triagem fica no setor
        for k in [k for k in out if k.startswith("av_")] + ["parecer_aprovacao_ti"]:
            out.pop(k)
    if completo:
        out["historico"] = historico(db, ctx, "DEMANDA", d.id)
        out["comentarios"] = comentarios(db, ctx, "DEMANDA", d.id)
        out["anexos"] = anexos(db, ctx, "DEMANDA", d.id)
        out["itens"] = [{"id": i.id, "titulo": i.titulo, "status": i.status, "tipo": i.tipo, "projeto_id": i.projeto_id}
                        for i in db.scalars(select(ItemTI).where(ItemTI.demanda_id == d.id).order_by(ItemTI.id))]
        obs = list(db.scalars(select(ObservadorDemanda.usuario_id).where(ObservadorDemanda.demanda_id == d.id)))
        out["observadores"] = list(nomes(db, obs).values())
        out["observando"] = ctx.usuario.id in obs
        for k in ("duplicada_de_id", "transformada_em_id", "origem_id"):
            x = db.get(DemandaTI, getattr(d, k)) if getattr(d, k) else None
            out[k[:-3]] = {"id": x.id, "numero": x.numero, "titulo": x.titulo} if x else None
        p = db.get(ProjetoTI, d.projeto_id) if d.projeto_id else None
        out["projeto"] = {"id": p.id, "codigo": p.codigo, "nome": p.nome, "categoria": p.categoria} if p else None
        out["incidente"] = None
        if d.incidente_id:
            from app.modules.administracao.models import IncidenteTI
            inc = db.get(IncidenteTI, d.incidente_id)
            out["incidente"] = {"numero": inc.numero, "status": inc.status, "prioridade": inc.prioridade} if inc else None
        if dem.ve_tudo(ctx) and d.status not in m.D_FECHADAS:
            out["similares"] = r.similares(db, d.coligada_id, d.titulo, d.descricao, excluir_id=d.id)
            nivel, score, motivos = r.sugerir_prioridade(d)
            out["recomendacao"] = {"prioridade": nivel, "pontos": score, "motivos": motivos}
    return out


# ---- configuração --------------------------------------------------------------------------------------------------

class ConfigIn(BaseModel):
    proporcao_extra_alto: int = Field(ge=0, le=20)
    proporcao_alto: int = Field(ge=0, le=20)
    proporcao_medio: int = Field(ge=0, le=20)
    proporcao_baixo: int = Field(ge=0, le=20)
    envelhecimento_dias: int = Field(ge=0, le=365)
    wip_padrao: dict[str, int]
    sprint_max_dias: int = Field(ge=7, le=31)
    dias_verificacao_pos: int = Field(ge=1, le=90)
    definicao_pronto: str = Field(max_length=4000)


class TipoIn(BaseModel):
    codigo: str = Field(min_length=2, max_length=20, pattern=r"^[A-Z0-9_]+$")
    nome: str = Field(min_length=3, max_length=80)
    ajuda: str | None = Field(default=None, max_length=300)
    fluxo: Literal["SCRUM", "KANBAN", "EMERGENCIAL"]
    restrito: bool = False
    exige_gestor_area: bool = False
    aprovacao_automatica: bool = False
    criticidade_max_automatica: Crit = "MEDIA"
    gera_incidente: bool = False
    ativo: bool = True
    ordem: int = Field(default=0, ge=0, le=999)


class SlaIn(BaseModel):
    tipo_codigo: str | None = Field(default=None, max_length=20)
    criticidade: Crit
    primeira_resposta_horas: int = Field(ge=1, le=2000)
    solucao_horas: int | None = Field(default=None, ge=1, le=20000)


@router.get("/tipos")
def tipos(ctx: Contexto = Depends(perm(DEM, "consultar")), db: Session = Depends(get_db)):
    r.garantir_empresa(db, ctx.coligada.id)
    db.commit()
    pode_restrito = ctx.pode(DEM, "abrir_restrito")
    return [{**cols(t), "pode_abrir": pode_restrito or not t.restrito}
            for t in db.scalars(select(TipoDemanda).where(TipoDemanda.coligada_id == ctx.coligada.id,
                                                          TipoDemanda.ativo.is_(True))
                                .order_by(TipoDemanda.ordem, TipoDemanda.id))]


@router.get("/configuracao")
def ver_config(ctx: Contexto = Depends(perm(CFG, "consultar")), db: Session = Depends(get_db)):
    c = r.configuracao(db, ctx.coligada.id)
    db.commit()
    return {"configuracao": {**cols(c), "wip_padrao": json.loads(c.wip_padrao or "{}")},
            "colunas": list(m.COLUNAS),
            "tipos": [cols(t) for t in db.scalars(select(TipoDemanda).where(TipoDemanda.coligada_id == ctx.coligada.id)
                                                  .order_by(TipoDemanda.ordem, TipoDemanda.id))],
            "sla": [cols(s) for s in db.scalars(select(RegraSLA).where(RegraSLA.coligada_id == ctx.coligada.id)
                                                .order_by(RegraSLA.id))],
            "papeis": [{"codigo": k, "nome": v[0], "permissoes": {rec: list(a) for rec, a in v[1].items()}}
                       for k, v in r.PAPEIS.items()]}


@router.put("/configuracao")
def salvar_config(dados: ConfigIn, ctx: Contexto = Depends(perm(CFG, "alterar")), db: Session = Depends(get_db)):
    if not any((dados.proporcao_extra_alto, dados.proporcao_alto, dados.proporcao_medio, dados.proporcao_baixo)):
        raise RegraNegocio("A proporção precisa de pelo menos um nível")
    if any(k not in m.COLUNAS or v < 0 or v > 99 for k, v in dados.wip_padrao.items()):
        raise RegraNegocio("Limite de WIP inválido")
    c = r.configuracao(db, ctx.coligada.id)
    for k, v in dados.model_dump().items():
        setattr(c, k, json.dumps(v) if k == "wip_padrao" else v)
    db.commit()
    return {"ok": True}


@router.post("/tipos", status_code=201)
def criar_tipo(dados: TipoIn, ctx: Contexto = Depends(perm(CFG, "alterar")), db: Session = Depends(get_db)):
    if db.scalar(select(TipoDemanda.id).where(TipoDemanda.coligada_id == ctx.coligada.id, TipoDemanda.codigo == dados.codigo)):
        raise RegraNegocio("Já existe um tipo com esse código")
    t = TipoDemanda(coligada_id=ctx.coligada.id, **dados.model_dump())
    db.add(t)
    db.commit()
    return cols(t)


@router.put("/tipos/{id}")
def alterar_tipo(id: int, dados: TipoIn, ctx: Contexto = Depends(perm(CFG, "alterar")), db: Session = Depends(get_db)):
    t = db.get(TipoDemanda, id)
    if t is None or t.coligada_id != ctx.coligada.id:
        raise r.nao_encontrado("Tipo")
    for k, v in dados.model_dump(exclude={"codigo"}).items():
        setattr(t, k, v)
    db.commit()
    return cols(t)


def _sla_existe(db, coligada_id: int, tipo_codigo: str | None, criticidade: str):
    filtro = RegraSLA.tipo_codigo == tipo_codigo if tipo_codigo else RegraSLA.tipo_codigo.is_(None)
    return db.scalar(select(RegraSLA.id).where(RegraSLA.coligada_id == coligada_id, RegraSLA.criticidade == criticidade,
                                               filtro))


@router.post("/sla", status_code=201)
def criar_sla(dados: SlaIn, ctx: Contexto = Depends(perm(CFG, "alterar")), db: Session = Depends(get_db)):
    if dados.tipo_codigo and not db.scalar(select(TipoDemanda.id).where(TipoDemanda.coligada_id == ctx.coligada.id,
                                                                        TipoDemanda.codigo == dados.tipo_codigo)):
        raise RegraNegocio("Tipo de demanda não encontrado")
    if _sla_existe(db, ctx.coligada.id, dados.tipo_codigo, dados.criticidade):
        raise RegraNegocio("Já existe regra para essa combinação")
    s = RegraSLA(coligada_id=ctx.coligada.id, **dados.model_dump())
    db.add(s)
    db.commit()
    return cols(s)


@router.put("/sla/{id}")
def alterar_sla(id: int, dados: SlaIn, ctx: Contexto = Depends(perm(CFG, "alterar")), db: Session = Depends(get_db)):
    s = db.get(RegraSLA, id)
    if s is None or s.coligada_id != ctx.coligada.id:
        raise r.nao_encontrado("Regra de SLA")
    s.primeira_resposta_horas, s.solucao_horas = dados.primeira_resposta_horas, dados.solucao_horas
    db.commit()
    return cols(s)


@router.delete("/sla/{id}", status_code=204)
def excluir_sla(id: int, ctx: Contexto = Depends(perm(CFG, "alterar")), db: Session = Depends(get_db)):
    s = db.get(RegraSLA, id)
    if s is None or s.coligada_id != ctx.coligada.id:
        raise r.nao_encontrado("Regra de SLA")
    if s.tipo_codigo is None:
        raise RegraNegocio("A regra geral da criticidade não é excluída (altere os prazos)")
    db.delete(s)
    db.commit()


@router.get("/pessoas")
def pessoas(ctx: Contexto = Depends(perm(DEM, "consultar")), db: Session = Depends(get_db)):
    """Usuários ativos com acesso à empresa, para escolher patrocinador, responsável, revisor e membros."""
    from app.modules.seguranca.models import UsuarioAcesso
    st = select(Usuario).where(Usuario.ativo, or_(Usuario.admin, Usuario.id.in_(
        select(UsuarioAcesso.usuario_id).where(UsuarioAcesso.coligada_id == ctx.coligada.id))))
    return [{"id": u.id, "nome": u.nome} for u in db.scalars(st.order_by(Usuario.nome))]


@router.get("/opcoes")
def opcoes(ctx: Contexto = Depends(perm(DEM, "consultar")), db: Session = Depends(get_db)):
    """Departamentos (RH) e sistemas do portfólio para o formulário da demanda."""
    from app.modules.folha.models import Departamento
    return {"departamentos": [{"id": d.id, "nome": d.descricao} for d in db.scalars(
                select(Departamento).where(or_(Departamento.coligada_id == ctx.coligada.id,
                                               Departamento.coligada_id.is_(None))).order_by(Departamento.descricao))],
            "sistemas": [{"id": p.id, "nome": p.nome} for p in db.scalars(
                select(ProdutoTI).where(ProdutoTI.coligada_id == ctx.coligada.id, ProdutoTI.status != "DESCONTINUADO")
                .order_by(ProdutoTI.nome))],
            "meu_departamento": r.departamento_do_usuario(db, ctx.usuario.id),
            "gestor_de_area": bool(r.departamentos_geridos(db, ctx.usuario.id)) or ctx.pode(DEM, "gerir_area"),
            "setor": dem.ve_tudo(ctx)}


# ---- demandas ----------------------------------------------------------------------------------------------------

class DemandaIn(BaseModel):
    tipo_codigo: str = Field(max_length=20)
    area: str = Field(min_length=2, max_length=80)
    departamento_id: int | None = None
    titulo: str = Field(min_length=5, max_length=150)
    descricao: str = Field(min_length=10, max_length=8000)
    resultado_esperado: str | None = Field(default=None, max_length=4000)
    beneficio: str | None = Field(default=None, max_length=4000)
    modulo_erp: str | None = Field(default=None, max_length=14)
    sistema_origem: str | None = Field(default=None, max_length=60)
    produto_id: int | None = None
    pessoas_afetadas: int = Field(default=1, ge=1, le=100000)
    prazo_desejado: date | None = None
    criticidade: Crit = "MEDIA"
    urgencia: Urg = "PLANEJADA"
    impacto_negocio: int = Field(default=3, ge=1, le=5)


class ComplementoIn(BaseModel):
    titulo: str | None = Field(default=None, min_length=5, max_length=150)
    descricao: str | None = Field(default=None, min_length=10, max_length=8000)
    resultado_esperado: str | None = Field(default=None, max_length=4000)
    beneficio: str | None = Field(default=None, max_length=4000)
    pessoas_afetadas: int | None = Field(default=None, ge=1, le=100000)
    prazo_desejado: date | None = None


class AprovarIn(BaseModel):
    aprovado: bool
    parecer: str | None = Field(default=None, max_length=2000)


class ClassificarIn(BaseModel):
    criticidade: Crit | None = None
    urgencia: Urg | None = None
    impacto_negocio: int | None = Field(default=None, ge=1, le=5)
    risco: int | None = Field(default=None, ge=1, le=5)
    pessoas_afetadas: int | None = Field(default=None, ge=1, le=100000)
    prioridade: Prio | None = None
    justificativa: str | None = Field(default=None, max_length=2000)


class AvaliarIn(BaseModel):
    av_problema_existe: bool | None = None
    av_sistema_existente: str | None = Field(default=None, max_length=2000)
    av_corrigir_existente: bool | None = None
    av_nova_aplicacao: bool | None = None
    av_integracoes: str | None = Field(default=None, max_length=2000)
    av_setores_afetados: str | None = Field(default=None, max_length=2000)
    av_custo_horas: int | None = Field(default=None, ge=0, le=100000)
    av_riscos_seguranca: str | None = Field(default=None, max_length=2000)
    av_dependencias: str | None = Field(default=None, max_length=2000)
    av_beneficio: str | None = Field(default=None, max_length=2000)


class NovoProjetoIn(BaseModel):
    nome: str = Field(min_length=3, max_length=150)
    objetivo: str = Field(min_length=10, max_length=8000)
    metodo: Literal["SCRUM", "KANBAN", "HIBRIDO"] = "SCRUM"
    produto_id: int | None = None
    previsao_fim: date | None = None
    po_id: int | None = None


class DecidirIn(BaseModel):
    decisao: Literal["APROVADA_PLANEJAMENTO", "APROVADA_ESTUDO", "AGUARDANDO_INFORMACOES", "DEVOLVIDA", "DUPLICADA",
                     "REJEITADA", "TRANSFORMADA", "VINCULADA"]
    parecer: str | None = Field(default=None, max_length=4000)
    projeto_id: int | None = None
    novo_projeto: NovoProjetoIn | None = None
    sustentacao: bool = False
    duplicada_de_id: int | None = None
    novo_tipo: str | None = Field(default=None, max_length=20)
    prazo_compromisso: date | None = None


class TextoIn(BaseModel):
    texto: str = Field(min_length=1, max_length=8000)
    interno: bool = False


class MotivoIn(BaseModel):
    motivo: str | None = Field(default=None, max_length=2000)


class ConfirmarIn(BaseModel):
    resolveu: bool
    satisfacao: int | None = Field(default=None, ge=1, le=5)
    comentario: str | None = Field(default=None, max_length=4000)


class DefeitoIn(BaseModel):
    titulo: str = Field(min_length=5, max_length=150)
    descricao: str = Field(min_length=10, max_length=8000)


@router.get("/demandas")
def listar_demandas(escopo: Literal["minhas", "area", "todas"] = "minhas", status: str | None = Query(None, max_length=24),
                    tipo: str | None = Query(None, max_length=20), prioridade: str | None = Query(None, max_length=10),
                    abertas: bool = False, q: str | None = Query(None, max_length=80),
                    ctx: Contexto = Depends(perm(DEM, "consultar")), db: Session = Depends(get_db)):
    st = select(DemandaTI).where(DemandaTI.coligada_id == ctx.coligada.id)
    if escopo == "todas":
        if not dem.ve_tudo(ctx):
            raise HTTPException(403, "Ver todas as demandas é do setor de sistemas")
    elif escopo == "area":
        if not ctx.pode(DEM, "gerir_area"):
            raise HTTPException(403, "Só o gestor da área vê as demandas do departamento")
        st = st.where(DemandaTI.departamento_id.in_(list(r.departamentos_geridos(db, ctx.usuario.id)) or [0]))
    else:
        obs = select(ObservadorDemanda.demanda_id).where(ObservadorDemanda.usuario_id == ctx.usuario.id)
        st = st.where(or_(DemandaTI.solicitante_id == ctx.usuario.id, DemandaTI.id.in_(obs)))
    if status:
        st = st.where(DemandaTI.status == status)
    if abertas:
        st = st.where(DemandaTI.status.not_in(m.D_FECHADAS))
    if tipo:
        st = st.where(DemandaTI.tipo_codigo == tipo)
    if prioridade:
        st = st.where(DemandaTI.prioridade == prioridade)
    if q:
        st = st.where(or_(DemandaTI.titulo.ilike(f"%{q}%"), DemandaTI.numero.ilike(f"%{q}%"), DemandaTI.area.ilike(f"%{q}%")))
    return [demanda_out(db, ctx, d) for d in db.scalars(st.order_by(DemandaTI.id.desc()).limit(500))]


@router.get("/demandas/fila-publica")
def fila_publica(ctx: Contexto = Depends(perm(DEM, "consultar")), db: Session = Depends(get_db)):
    return dem.fila_publica(db, ctx)


@router.get("/demandas/similares")
def similares(titulo: str = Query(min_length=3, max_length=150), descricao: str = Query("", max_length=4000),
              ctx: Contexto = Depends(perm(DEM, "consultar")), db: Session = Depends(get_db)):
    """Antes de abrir: demandas parecidas (acompanhar em vez de duplicar) e artigos que talvez já resolvam."""
    parecidas = r.similares(db, ctx.coligada.id, titulo, descricao)
    if not dem.ve_tudo(ctx):  # quem pede vê o mesmo da fila pública: título de tipo restrito fica oculto (aberta ou fechada)
        restritos = set(db.scalars(select(TipoDemanda.codigo).where(TipoDemanda.coligada_id == ctx.coligada.id,
                                                                    TipoDemanda.restrito.is_(True))))
        ocultas = set(db.scalars(select(DemandaTI.id).where(
            DemandaTI.id.in_([x["id"] for x in parecidas] or [0]), DemandaTI.tipo_codigo.in_(restritos or {""}),
            DemandaTI.solicitante_id != ctx.usuario.id)))
        parecidas = [{**{k: x[k] for k in ("id", "numero", "status", "similaridade")},
                      "titulo": "Demanda restrita" if x["id"] in ocultas else x["titulo"]} for x in parecidas]
    return {"demandas": parecidas, "artigos": r.artigos_relacionados(db, ctx.coligada.id, f"{titulo} {descricao}",
                                                                      so_publicos=not dem.ve_tudo(ctx))}


@router.get("/demandas/por-mes")
def por_mes(ctx: Contexto = Depends(perm(DEM, "consultar")), db: Session = Depends(get_db)):
    """Demandas recebidas por mês (o PDF pede a contagem mensal)."""
    return dem.demandas_do_mes(db, ctx.coligada.id)


@router.post("/demandas", status_code=201)
def abrir_demanda(dados: DemandaIn, ctx: Contexto = Depends(perm(DEM, "incluir")), db: Session = Depends(get_db)):
    d = dem.criar(db, ctx, dados.model_dump())
    db.commit()
    return demanda_out(db, ctx, d, completo=True)


@router.get("/demandas/{id}")
def ver_demanda(id: int, ctx: Contexto = Depends(perm(DEM, "consultar")), db: Session = Depends(get_db)):
    return demanda_out(db, ctx, dem.obter(db, ctx, id), completo=True)


def _pronto(db, ctx, d):
    db.commit()
    return demanda_out(db, ctx, d, completo=True)


@router.post("/demandas/{id}/gestor")
def gestor(id: int, dados: AprovarIn, ctx: Contexto = Depends(perm(DEM, "gerir_area")), db: Session = Depends(get_db)):
    return _pronto(db, ctx, dem.decidir_gestor(db, ctx, dem.obter(db, ctx, id), dados.aprovado, dados.parecer))


@router.post("/demandas/{id}/aprovacao")
def aprovacao_ti(id: int, dados: AprovarIn, ctx: Contexto = Depends(perm("TIP_APROVACAO", "aprovar")),
                 db: Session = Depends(get_db)):
    """O gestor de TI aprova (aplica a decisão recomendada pela triagem) ou devolve à triagem com o motivo."""
    return _pronto(db, ctx, dem.decidir_aprovacao(db, ctx, dem.obter(db, ctx, id), dados.aprovado, dados.parecer))


@router.get("/aprovacoes")
def aprovacoes(ctx: Contexto = Depends(perm("TIP_APROVACAO", "consultar")), db: Session = Depends(get_db)):
    """O que espera o gestor de TI: demandas que a triagem recomendou para projeto e projetos propostos."""
    from app.modules.ti_projetos import agil
    demandas = [demanda_out(db, ctx, d) for d in db.scalars(select(DemandaTI).where(
        DemandaTI.coligada_id == ctx.coligada.id, DemandaTI.status == m.D_AGUARDANDO_APROVACAO).order_by(DemandaTI.id))]
    projetos = [p for p in db.scalars(select(ProjetoTI).where(ProjetoTI.coligada_id == ctx.coligada.id,
                                                              ProjetoTI.status == m.PROPOSTO).order_by(ProjetoTI.id))
                if agil.aguardando_aprovacao(p)]
    n = nomes(db, [p.responsavel_id for p in projetos])
    return {"demandas": demandas, "projetos": [{"id": p.id, "codigo": p.codigo, "nome": p.nome, "objetivo": p.objetivo,
                                                "metodo": p.metodo, "previsao_fim": p.previsao_fim,
                                                "orcamento_horas": p.orcamento_horas, "responsavel": n.get(p.responsavel_id),
                                                "criado_em": p.criado_em} for p in projetos],
            "pode_aprovar": r.pode_aprovar(ctx),
            # quem aprova hoje: muda só pelos perfis (Segurança → Perfis); os administradores também aprovam
            "aprovadores": sorted(u.nome for u in r.usuarios_com(db, ctx.coligada.id, "TIP_APROVACAO", "aprovar"))}


@router.post("/demandas/{id}/assumir")
def assumir(id: int, ctx: Contexto = Depends(perm(TRI, "triar")), db: Session = Depends(get_db)):
    return _pronto(db, ctx, dem.assumir(db, ctx, dem.obter(db, ctx, id)))


@router.post("/demandas/{id}/classificar")
def classificar(id: int, dados: ClassificarIn, ctx: Contexto = Depends(perm(TRI, "triar")), db: Session = Depends(get_db)):
    return _pronto(db, ctx, dem.classificar(db, ctx, dem.obter(db, ctx, id), dados.model_dump()))


@router.post("/demandas/{id}/avaliar")
def avaliar(id: int, dados: AvaliarIn, ctx: Contexto = Depends(perm(TRI, "triar")), db: Session = Depends(get_db)):
    return _pronto(db, ctx, dem.avaliar(db, ctx, dem.obter(db, ctx, id), dados.model_dump(exclude_unset=True)))


@router.post("/demandas/{id}/decidir")
def decidir(id: int, dados: DecidirIn, ctx: Contexto = Depends(perm(TRI, "triar")), db: Session = Depends(get_db)):
    return _pronto(db, ctx, dem.decidir(db, ctx, dem.obter(db, ctx, id), dados.decisao, dados.model_dump()))


@router.post("/demandas/{id}/concluir-estudo")
def concluir_estudo(id: int, dados: TextoIn, ctx: Contexto = Depends(perm(TRI, "triar")), db: Session = Depends(get_db)):
    return _pronto(db, ctx, dem.concluir_estudo(db, ctx, dem.obter(db, ctx, id), dados.texto))


@router.post("/demandas/{id}/responder")
def responder(id: int, dados: TextoIn, ctx: Contexto = Depends(perm(DEM, "consultar")), db: Session = Depends(get_db)):
    return _pronto(db, ctx, dem.responder_informacao(db, ctx, dem.obter(db, ctx, id), dados.texto))


@router.put("/demandas/{id}/complementar")
def complementar(id: int, dados: ComplementoIn, ctx: Contexto = Depends(perm(DEM, "consultar")),
                 db: Session = Depends(get_db)):
    return _pronto(db, ctx, dem.complementar(db, ctx, dem.obter(db, ctx, id), dados.model_dump(exclude_unset=True)))


@router.post("/demandas/{id}/cancelar")
def cancelar(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(DEM, "consultar")), db: Session = Depends(get_db)):
    return _pronto(db, ctx, dem.cancelar(db, ctx, dem.obter(db, ctx, id), dados.motivo))


@router.post("/demandas/{id}/confirmar")
def confirmar(id: int, dados: ConfirmarIn, ctx: Contexto = Depends(perm(DEM, "consultar")), db: Session = Depends(get_db)):
    return _pronto(db, ctx, dem.confirmar(db, ctx, dem.obter(db, ctx, id), dados.resolveu, dados.satisfacao,
                                          dados.comentario))


@router.post("/demandas/{id}/defeito", status_code=201)
def defeito(id: int, dados: DefeitoIn, ctx: Contexto = Depends(perm(DEM, "consultar")), db: Session = Depends(get_db)):
    d = dem.obter(db, ctx, id)
    if d.solicitante_id != ctx.usuario.id and not dem.ve_tudo(ctx):
        raise HTTPException(403, "Quem reporta é quem pediu ou o setor")
    i = dem.reportar_defeito(db, ctx, d, dados.titulo, dados.descricao)
    db.commit()
    return {"item_id": i.id, "projeto_id": i.projeto_id}


@router.post("/demandas/{id}/comentarios", status_code=201)
def comentar(id: int, dados: TextoIn, ctx: Contexto = Depends(perm(DEM, "consultar")), db: Session = Depends(get_db)):
    d = dem.obter(db, ctx, id)
    c = dem.comentar(db, ctx, "DEMANDA", d.id, dados.texto, dados.interno)
    if not c.interno:
        dem._avisar_interessados(db, d, f"{d.numero}: novo comentário", dados.texto[:300], ctx.usuario.id)
    return _pronto(db, ctx, d)


@router.post("/demandas/{id}/observar")
def observar(id: int, ctx: Contexto = Depends(perm(DEM, "consultar")), db: Session = Depends(get_db)):
    """Liga e desliga o acompanhamento da demanda (quem pediu acompanha sempre)."""
    d = dem.obter(db, ctx, id)
    o = db.scalar(select(ObservadorDemanda).where(ObservadorDemanda.demanda_id == d.id,
                                                  ObservadorDemanda.usuario_id == ctx.usuario.id))
    if o and d.solicitante_id != ctx.usuario.id:
        db.delete(o)
    elif not o:
        dem.observar(db, d, ctx.usuario.id)
    return _pronto(db, ctx, d)


# ---- anexos ------------------------------------------------------------------------------------------------------

LIMITE_ANEXO = 10 * 1024 * 1024


def _alvo_anexo(db: Session, ctx, entidade: str, id: int, gravar: bool) -> None:
    if entidade == "DEMANDA":
        d = dem.obter(db, ctx, id)
        if gravar and d.status in m.D_FECHADAS:
            raise RegraNegocio("Demanda encerrada")
    elif entidade == "ITEM":
        from app.modules.ti_projetos import agil
        ctx.exigir("TIP_BACKLOG", "alterar" if gravar else "consultar")
        agil.item(db, ctx, id)
    elif entidade == "ARTIGO":
        kb.artigo(db, ctx, id, editar=gravar)
    else:
        raise r.nao_encontrado("Destino")


@router.post("/anexos/{entidade}/{id}", status_code=201)
async def anexar(entidade: Literal["DEMANDA", "ITEM", "ARTIGO"], id: int, arquivo: UploadFile = File(...),
                 ctx: Contexto = Depends(perm(DEM, "consultar")), db: Session = Depends(get_db)):
    _alvo_anexo(db, ctx, entidade, id, gravar=True)
    try:
        conteudo = await arquivo.read(LIMITE_ANEXO + 1)
    finally:
        await arquivo.close()
    if len(conteudo) > LIMITE_ANEXO:
        raise RegraNegocio("Anexo de até 10 MB")
    if not conteudo:
        raise RegraNegocio("Arquivo vazio")
    a = AnexoTI(coligada_id=ctx.coligada.id, entidade=entidade, entidade_id=id, nome=(arquivo.filename or "arquivo")[:200],
                tipo=(arquivo.content_type or "application/octet-stream")[:100], tamanho=len(conteudo),
                sha256=hashlib.sha256(conteudo).hexdigest(), conteudo=conteudo, enviado_por_id=ctx.usuario.id,
                enviado_em=r.agora())
    db.add(a)
    db.commit()
    return {"id": a.id, "nome": a.nome, "tamanho": a.tamanho}


@router.get("/anexos/{id}/arquivo")
def baixar_anexo(id: int, ctx: Contexto = Depends(perm(DEM, "consultar")), db: Session = Depends(get_db)):
    from app.download_seguro import resposta_arquivo
    a = db.get(AnexoTI, id)
    if a is None or a.coligada_id != ctx.coligada.id:
        raise r.nao_encontrado("Anexo")
    _alvo_anexo(db, ctx, a.entidade, a.entidade_id, gravar=False)
    return resposta_arquivo(a.conteudo, a.nome, a.tipo, inline=False)


@router.delete("/anexos/{id}", status_code=204)
def excluir_anexo(id: int, ctx: Contexto = Depends(perm(DEM, "consultar")), db: Session = Depends(get_db)):
    a = db.get(AnexoTI, id)
    if a is None or a.coligada_id != ctx.coligada.id:
        raise r.nao_encontrado("Anexo")
    _alvo_anexo(db, ctx, a.entidade, a.entidade_id, gravar=True)
    if a.enviado_por_id != ctx.usuario.id and not ctx.usuario.admin:
        raise HTTPException(403, "Só quem enviou exclui o anexo")
    db.delete(a)
    db.commit()


# ---- triagem e fila ----------------------------------------------------------------------------------------------

@router.get("/triagem")
def triagem(ctx: Contexto = Depends(perm(TRI, "consultar")), db: Session = Depends(get_db)):
    """Central de triagem: o que espera o setor, com SLA, recomendação de prioridade e possíveis duplicadas."""
    st = select(DemandaTI).where(DemandaTI.coligada_id == ctx.coligada.id, DemandaTI.status.in_(
        (m.D_AGUARDANDO_TRIAGEM, m.D_EM_TRIAGEM, m.D_EM_ESTUDO, m.D_AGUARDANDO_INFO, m.D_DEVOLVIDA, m.D_AGUARDANDO_GESTOR,
         m.D_AGUARDANDO_APROVACAO)))
    saida = []
    for d in db.scalars(st.order_by(DemandaTI.id)):
        o = demanda_out(db, ctx, d)
        o["possiveis_duplicadas"] = len(r.similares(db, d.coligada_id, d.titulo, d.descricao, excluir_id=d.id, minimo=0.45))
        nivel, score, _ = r.sugerir_prioridade(d)
        o["recomendacao"] = {"prioridade": nivel, "pontos": score}
        saida.append(o)
    saida.sort(key=lambda x: (x["prazo_primeira_resposta"] is None, x["prazo_primeira_resposta"] or r.agora()))
    return saida


@router.get("/fila-equilibrada")
def fila_equilibrada(projeto_id: int | None = None, ctx: Contexto = Depends(perm("TIP_BACKLOG", "consultar")),
                     db: Session = Depends(get_db)):
    """Backlog na ordem da política de capacidade (proporção 1 · 2 · 1 · 3, envelhecimento, emergenciais primeiro)."""
    prjs = {p.id: p for p in db.scalars(select(ProjetoTI).where(ProjetoTI.coligada_id == ctx.coligada.id))}
    if projeto_id and projeto_id not in prjs:
        raise r.nao_encontrado("Projeto")
    st = select(ItemTI).where(ItemTI.projeto_id.in_([projeto_id] if projeto_id else list(prjs) or [0]),
                              ItemTI.status.in_((m.BACKLOG, m.PRONTO_FAZER)), ItemTI.tipo != "SUBTAREFA")
    itens = {i.id: i for i in db.scalars(st)}
    cfg = r.configuracao(db, ctx.coligada.id)
    linhas = r.fila_equilibrada(db, ctx.coligada.id, list(itens.values()))
    numeros = {d.id: d.numero for d in db.scalars(select(DemandaTI).where(DemandaTI.id.in_(
        [i.demanda_id for i in itens.values() if i.demanda_id] or [0])))}
    for x in linhas:
        i = itens[x["item_id"]]
        x.update(titulo=i.titulo, tipo=i.tipo, esforco=i.esforco, status=i.status, projeto=prjs[i.projeto_id].codigo,
                 projeto_id=i.projeto_id, demanda=numeros.get(i.demanda_id), bloqueado=i.bloqueado,
                 espera_dias=(r.agora() - i.criado_em).days if i.criado_em else 0)
    return {"ciclo": r.ciclo(cfg), "envelhecimento_dias": cfg.envelhecimento_dias, "itens": linhas}


# ---- incidentes e problemas ------------------------------------------------------------------------------------------

class ProblemaIn(BaseModel):
    titulo: str = Field(min_length=5, max_length=150)
    incidente_ids: list[int] = Field(min_length=1, max_length=200)
    causa_raiz: str | None = Field(default=None, max_length=4000)
    solucao_contorno: str | None = Field(default=None, max_length=4000)


@router.get("/incidentes")
def listar_incidentes(ctx: Contexto = Depends(perm(TRI, "consultar")), db: Session = Depends(get_db)):
    return kb.incidentes(db, ctx)


@router.post("/problemas", status_code=201)
def criar_problema(dados: ProblemaIn, ctx: Contexto = Depends(perm(TRI, "triar")), db: Session = Depends(get_db)):
    out = kb.agrupar_em_problema(db, ctx, dados.titulo, dados.incidente_ids, dados.causa_raiz, dados.solucao_contorno)
    db.commit()
    return out


# ---- base de conhecimento ------------------------------------------------------------------------------------------

class ArtigoIn(BaseModel):
    titulo: str = Field(min_length=5, max_length=150)
    categoria: Literal["SOLUCAO", "PROCEDIMENTO", "COMO_USAR", "ERRO_CONHECIDO"] = "SOLUCAO"
    sintomas: str | None = Field(default=None, max_length=4000)
    causa: str | None = Field(default=None, max_length=4000)
    solucao: str = Field(min_length=5, max_length=20000)
    tags: str | None = Field(default=None, max_length=200)
    produto_id: int | None = None
    problema_id: int | None = None
    demanda_id: int | None = None
    publico: bool = False


class StatusArtigoIn(BaseModel):
    status: Literal["PUBLICADO", "ARQUIVADO", "RASCUNHO"]


class UtilIn(BaseModel):
    util: bool


def _artigo_out(db, ctx, a: ArtigoConhecimento, completo=False) -> dict:
    out = {**cols(a), "autor": nomes(db, [a.autor_id]).get(a.autor_id)}
    if completo:
        out["anexos"] = anexos(db, ctx, "ARTIGO", a.id)
    return out


@router.get("/artigos")
def listar_artigos(q: str | None = Query(None, max_length=120), ctx: Contexto = Depends(perm(KB, "consultar")),
                   db: Session = Depends(get_db)):
    return [_artigo_out(db, ctx, a) for a in kb.buscar_artigos(db, ctx, q)]


@router.get("/artigos/{id}")
def ver_artigo(id: int, ctx: Contexto = Depends(perm(KB, "consultar")), db: Session = Depends(get_db)):
    return _artigo_out(db, ctx, kb.artigo(db, ctx, id), completo=True)


@router.post("/artigos", status_code=201)
def criar_artigo(dados: ArtigoIn, ctx: Contexto = Depends(perm(KB, "incluir")), db: Session = Depends(get_db)):
    if dados.produto_id:
        p = db.get(ProdutoTI, dados.produto_id)
        if p is None or p.coligada_id != ctx.coligada.id:
            raise RegraNegocio("Sistema não encontrado")
    a = kb.salvar_artigo(db, ctx, dados.model_dump())
    db.commit()
    return _artigo_out(db, ctx, a, completo=True)


@router.put("/artigos/{id}")
def alterar_artigo(id: int, dados: ArtigoIn, ctx: Contexto = Depends(perm(KB, "alterar")), db: Session = Depends(get_db)):
    if dados.produto_id:
        p = db.get(ProdutoTI, dados.produto_id)
        if p is None or p.coligada_id != ctx.coligada.id:
            raise RegraNegocio("Sistema não encontrado")
    a = kb.salvar_artigo(db, ctx, dados.model_dump(), kb.artigo(db, ctx, id, editar=True))
    db.commit()
    return _artigo_out(db, ctx, a, completo=True)


@router.post("/artigos/{id}/status")
def status_artigo(id: int, dados: StatusArtigoIn, ctx: Contexto = Depends(perm(KB, "publicar")),
                  db: Session = Depends(get_db)):
    a = kb.publicar_artigo(db, ctx, kb.artigo(db, ctx, id, editar=True), dados.status)
    db.commit()
    return _artigo_out(db, ctx, a, completo=True)


@router.post("/artigos/{id}/util")
def util(id: int, dados: UtilIn, ctx: Contexto = Depends(perm(KB, "consultar")), db: Session = Depends(get_db)):
    a = kb.artigo(db, ctx, id)
    if dados.util:
        a.util_sim += 1
    else:
        a.util_nao += 1
    db.commit()
    return {"util_sim": a.util_sim, "util_nao": a.util_nao}


# ---- painéis -------------------------------------------------------------------------------------------------------

@router.get("/painel/gerencial")
def painel_gerencial(dias: int = Query(30, ge=7, le=730), ctx: Contexto = Depends(perm(PAI, "gerencial")),
                     db: Session = Depends(get_db)):
    return pn.gerencial(db, ctx, dias)


@router.get("/painel/equipe")
def painel_equipe(ctx: Contexto = Depends(perm("TIP_BACKLOG", "consultar")), db: Session = Depends(get_db)):
    return pn.equipe(db, ctx)


@router.get("/painel/meu")
def painel_meu(ctx: Contexto = Depends(perm(DEM, "consultar")), db: Session = Depends(get_db)):
    return pn.solicitante(db, ctx)
