"""Entregas por módulo — rotas /api/entregas (claude-2 — 07/12/2026)."""
from datetime import date, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.core.models import Usuario
from app.modules.entregas import models as m
from app.modules.entregas import service as sv
from app.modules.entregas.models import ComentarioEntrega, HistoricoEntrega, PedidoEntrega, TipoEntrega
from app.modules.entregas.modulos import SETORES, recursos
from app.modules.seguranca.service import Contexto, get_ctx

router = APIRouter(prefix="/entregas", tags=["Entregas por módulo"])
Crit = Literal["CRITICA", "ALTA", "MEDIA", "BAIXA"]
Urg = Literal["IMEDIATA", "ALTA", "PLANEJADA", "BAIXA"]


def exigir(ctx: Contexto, modulo: str, qual: str, acao: str) -> None:
    ctx.exigir(recursos(modulo)[qual], acao)


def _nomes(db: Session, ids) -> dict[int, str]:
    ids = [i for i in set(ids) if i]
    return {u.id: u.nome for u in db.scalars(select(Usuario).where(Usuario.id.in_(ids or [0])))}


def pedido_out(db: Session, ctx, p: PedidoEntrega, completo: bool = False) -> dict:
    t = db.scalar(select(TipoEntrega).where(TipoEntrega.coligada_id == p.coligada_id, TipoEntrega.modulo == p.modulo,
                                            TipoEntrega.codigo == p.tipo_codigo))
    n = _nomes(db, [p.solicitante_id, p.gestor_id, p.triador_id, p.aprovador_id, p.responsavel_id])
    setor_ = sv.do_setor(ctx, p.modulo)
    out = {c.name: getattr(p, c.name) for c in PedidoEntrega.__table__.columns}
    out.update(setor=SETORES[p.modulo][1], tipo_nome=t.nome if t else p.tipo_codigo, solicitante=n.get(p.solicitante_id),
               gestor=n.get(p.gestor_id), triador=n.get(p.triador_id), aprovador=n.get(p.aprovador_id),
               responsavel=n.get(p.responsavel_id), sla=sv.situacao_sla(p), sou_do_setor=setor_,
               minha=p.solicitante_id == ctx.usuario.id)
    if completo:
        out["campos"] = t.campos if t else []
        out["checklist"] = [{"indice": i, "item": item, "feito": i in (p.checklist_feito or [])}
                            for i, item in enumerate((t.checklist if t else []) or [])]
        coms = list(db.scalars(select(ComentarioEntrega).where(ComentarioEntrega.pedido_id == p.id)
                               .order_by(ComentarioEntrega.id)))
        hist = list(db.scalars(select(HistoricoEntrega).where(HistoricoEntrega.pedido_id == p.id)
                               .order_by(HistoricoEntrega.id)))
        nc = _nomes(db, [c.usuario_id for c in coms] + [h.usuario_id for h in hist])
        out["comentarios"] = [{"id": c.id, "texto": c.texto, "interno": c.interno, "em": c.em, "usuario": nc.get(c.usuario_id)}
                              for c in coms if setor_ or not c.interno]
        out["historico"] = [{"de": h.de, "para": h.para, "em": h.em, "usuario": nc.get(h.usuario_id),
                             "comentario": h.comentario} for h in hist]
        ligados = {k: db.get(PedidoEntrega, getattr(p, k)) for k in ("duplicado_de_id", "encaminhado_para_id", "origem_id")
                   if getattr(p, k)}
        out["ligados"] = {k[:-3]: {"id": x.id, "numero": x.numero, "modulo": x.modulo, "titulo": x.titulo}
                          for k, x in ligados.items() if x}
        out["pode"] = {"triar": sv.do_setor(ctx, p.modulo) and ctx.pode(recursos(p.modulo)["atender"], "triar"),
                       "atender": ctx.pode(recursos(p.modulo)["atender"], "atender"),
                       "aprovar": sv.pode_aprovar(ctx, p.modulo) and p.solicitante_id != ctx.usuario.id,
                       "gestor": p.gestor_id == ctx.usuario.id or ctx.usuario.admin}
    return out


# ---- catálogo e meus pedidos (todo colaborador) ---------------------------------------------------------------------

@router.get("/catalogo")
def catalogo(ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    """Setores a que o usuário pode pedir (módulo em uso na filial e permissão de abrir) e os tipos de cada um."""
    from app.modules.modulos_empresa.service import ativo
    saida = []
    for modulo, (prefixo, nome, _sist) in SETORES.items():
        if not ctx.pode(recursos(modulo)["pedidos"], "incluir"):
            continue
        if ctx.filial is not None and not ativo(db, ctx.filial.id, modulo):
            continue
        cfg = sv.configuracao(db, ctx.coligada.id, modulo)
        tipos = [{"codigo": t.codigo, "nome": t.nome, "ajuda": t.ajuda, "campos": t.campos, "exige_gestor": t.exige_gestor,
                  "exige_aprovacao": t.exige_aprovacao, "sla_solucao_horas": t.sla_solucao_horas}
                 for t in db.scalars(select(TipoEntrega).where(TipoEntrega.coligada_id == ctx.coligada.id,
                                                               TipoEntrega.modulo == modulo, TipoEntrega.ativo.is_(True))
                                     .order_by(TipoEntrega.ordem, TipoEntrega.id))]
        if tipos:
            saida.append({"modulo": modulo, "nome": nome, "orientacao": cfg.orientacao, "tipos": tipos})
    return saida


@router.get("/meus")
def meus(ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    """Tudo o que eu pedi a qualquer setor, e o que espera a minha aprovação como gestor imediato."""
    meus_ = list(db.scalars(select(PedidoEntrega).where(PedidoEntrega.coligada_id == ctx.coligada.id,
                                                        PedidoEntrega.solicitante_id == ctx.usuario.id)
                            .order_by(PedidoEntrega.id.desc()).limit(300)))
    gestor = list(db.scalars(select(PedidoEntrega).where(PedidoEntrega.coligada_id == ctx.coligada.id,
                                                         PedidoEntrega.gestor_id == ctx.usuario.id,
                                                         PedidoEntrega.status == m.AGUARDANDO_GESTOR)))
    return {"meus": [pedido_out(db, ctx, p) for p in meus_], "para_aprovar": [pedido_out(db, ctx, p) for p in gestor]}


class PedidoIn(BaseModel):
    tipo_codigo: str = Field(min_length=2, max_length=24)
    titulo: str = Field(min_length=5, max_length=150)
    descricao: str = Field(min_length=10, max_length=8000)
    area: str | None = Field(default=None, max_length=80)
    campos_valores: dict = Field(default_factory=dict)
    criticidade: Crit = "MEDIA"
    urgencia: Urg = "PLANEJADA"
    prazo_desejado: date | None = None


@router.post("/{modulo}/pedidos", status_code=201)
def abrir(modulo: str, dados: PedidoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    modulo = sv.setor(modulo)
    exigir(ctx, modulo, "pedidos", "incluir")
    if len(str(dados.campos_valores)) > 20000:
        raise RegraNegocio("Campos grandes demais")
    p = sv.abrir(db, ctx, modulo, dados.model_dump())
    db.commit()
    return pedido_out(db, ctx, p, completo=True)


@router.get("/{modulo}/pedidos")
def listar(modulo: str, status: str | None = Query(None, max_length=24), ctx: Contexto = Depends(get_ctx),
           db: Session = Depends(get_db)):
    """O setor vê todos; os demais, só os próprios."""
    modulo = sv.setor(modulo)
    exigir(ctx, modulo, "pedidos", "consultar")
    st = select(PedidoEntrega).where(PedidoEntrega.coligada_id == ctx.coligada.id, PedidoEntrega.modulo == modulo)
    if not sv.do_setor(ctx, modulo):
        st = st.where(PedidoEntrega.solicitante_id == ctx.usuario.id)
    if status:
        st = st.where(PedidoEntrega.status == status)
    return [pedido_out(db, ctx, p) for p in db.scalars(st.order_by(PedidoEntrega.id.desc()).limit(500))]


@router.get("/{modulo}/pedidos/{id}")
def detalhe(modulo: str, id: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    modulo = sv.setor(modulo)
    return pedido_out(db, ctx, sv.obter(db, ctx, modulo, id), completo=True)


# ---- ações -----------------------------------------------------------------------------------------------------------

class DecisaoIn(BaseModel):
    aprovado: bool
    parecer: str | None = Field(default=None, max_length=4000)


class TriagemIn(BaseModel):
    decisao: Literal["APROVAR", "PEDIR_INFORMACOES", "REJEITAR", "DUPLICADO", "ENCAMINHAR"]
    parecer: str | None = Field(default=None, max_length=4000)
    criticidade: Crit | None = None
    urgencia: Urg | None = None
    duplicado_de_id: int | None = None
    modulo_destino: str | None = Field(default=None, max_length=12)
    tipo_destino: str | None = Field(default=None, max_length=24)


class TextoIn(BaseModel):
    texto: str = Field(min_length=1, max_length=8000)
    interno: bool = False


class IniciarIn(BaseModel):
    responsavel_id: int | None = None


class ChecklistIn(BaseModel):
    feitos: list[int] = Field(default_factory=list, max_length=200)


class AceiteIn(BaseModel):
    aceito: bool
    satisfacao: int | None = Field(default=None, ge=1, le=5)
    comentario: str | None = Field(default=None, max_length=4000)


def _pronto(db, ctx, p):
    db.commit()
    return pedido_out(db, ctx, p, completo=True)


@router.post("/{modulo}/pedidos/{id}/gestor")
def gestor(modulo: str, id: int, dados: DecisaoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    p = sv.obter(db, ctx, sv.setor(modulo), id)
    return _pronto(db, ctx, sv.decidir_gestor(db, ctx, p, dados.aprovado, dados.parecer))


@router.post("/{modulo}/pedidos/{id}/assumir")
def assumir(modulo: str, id: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    modulo = sv.setor(modulo)
    exigir(ctx, modulo, "atender", "triar")
    return _pronto(db, ctx, sv.assumir(db, ctx, sv.obter(db, ctx, modulo, id)))


@router.post("/{modulo}/pedidos/{id}/decidir")
def decidir(modulo: str, id: int, dados: TriagemIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    modulo = sv.setor(modulo)
    exigir(ctx, modulo, "atender", "triar")
    return _pronto(db, ctx, sv.decidir(db, ctx, sv.obter(db, ctx, modulo, id), dados.decisao, dados.model_dump()))


@router.post("/{modulo}/pedidos/{id}/aprovacao")
def aprovacao(modulo: str, id: int, dados: DecisaoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    modulo = sv.setor(modulo)
    exigir(ctx, modulo, "aprovar", "aprovar")
    return _pronto(db, ctx, sv.decidir_aprovacao(db, ctx, sv.obter(db, ctx, modulo, id), dados.aprovado, dados.parecer))


@router.post("/{modulo}/pedidos/{id}/iniciar")
def iniciar(modulo: str, id: int, dados: IniciarIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    modulo = sv.setor(modulo)
    exigir(ctx, modulo, "atender", "atender")
    if dados.responsavel_id and not db.get(Usuario, dados.responsavel_id):
        raise RegraNegocio("Responsável não encontrado")
    return _pronto(db, ctx, sv.iniciar(db, ctx, sv.obter(db, ctx, modulo, id), dados.responsavel_id))


@router.post("/{modulo}/pedidos/{id}/perguntar")
def perguntar(modulo: str, id: int, dados: TextoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    modulo = sv.setor(modulo)
    exigir(ctx, modulo, "atender", "atender")
    return _pronto(db, ctx, sv.perguntar(db, ctx, sv.obter(db, ctx, modulo, id), dados.texto))


@router.post("/{modulo}/pedidos/{id}/responder")
def responder(modulo: str, id: int, dados: TextoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    p = sv.obter(db, ctx, sv.setor(modulo), id)
    return _pronto(db, ctx, sv.responder_pergunta(db, ctx, p, dados.texto))


@router.put("/{modulo}/pedidos/{id}/checklist")
def checklist(modulo: str, id: int, dados: ChecklistIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    modulo = sv.setor(modulo)
    exigir(ctx, modulo, "atender", "atender")
    return _pronto(db, ctx, sv.marcar_checklist(db, ctx, sv.obter(db, ctx, modulo, id), dados.feitos))


@router.post("/{modulo}/pedidos/{id}/entregar")
def entregar(modulo: str, id: int, dados: TextoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    modulo = sv.setor(modulo)
    exigir(ctx, modulo, "atender", "atender")
    return _pronto(db, ctx, sv.entregar(db, ctx, sv.obter(db, ctx, modulo, id), dados.texto))


@router.post("/{modulo}/pedidos/{id}/aceite")
def aceite(modulo: str, id: int, dados: AceiteIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    p = sv.obter(db, ctx, sv.setor(modulo), id)
    return _pronto(db, ctx, sv.aceitar(db, ctx, p, dados.aceito, dados.satisfacao, dados.comentario))


@router.post("/{modulo}/pedidos/{id}/cancelar")
def cancelar(modulo: str, id: int, dados: TextoIn | None = None, ctx: Contexto = Depends(get_ctx),
             db: Session = Depends(get_db)):
    p = sv.obter(db, ctx, sv.setor(modulo), id)
    return _pronto(db, ctx, sv.cancelar(db, ctx, p, dados.texto if dados else None))


@router.post("/{modulo}/pedidos/{id}/comentarios", status_code=201)
def comentar(modulo: str, id: int, dados: TextoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    p = sv.obter(db, ctx, sv.setor(modulo), id)
    sv.comentar(db, ctx, p, dados.texto, dados.interno)
    return _pronto(db, ctx, p)


# ---- telas do setor ----------------------------------------------------------------------------------------------------

@router.get("/{modulo}/quadro")
def quadro(modulo: str, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    """Triagem (aguardando, em triagem, aguardando aprovação) e o quadro (na fila → em validação)."""
    modulo = sv.setor(modulo)
    exigir(ctx, modulo, "atender", "consultar")
    abertos = list(db.scalars(select(PedidoEntrega).where(PedidoEntrega.coligada_id == ctx.coligada.id,
                                                          PedidoEntrega.modulo == modulo,
                                                          PedidoEntrega.status.not_in(m.FECHADOS + (m.AGUARDANDO_GESTOR,)))))
    abertos.sort(key=lambda p: (sv.ORDEM_PRIORIDADE.get(p.prioridade, 9), p.prazo_solucao or p.criado_em))
    saida = [pedido_out(db, ctx, p) for p in abertos]
    cfg = sv.configuracao(db, ctx.coligada.id, modulo)
    return {"triagem": [p for p in saida if p["status"] in (m.AGUARDANDO_TRIAGEM, m.EM_TRIAGEM, m.AGUARDANDO_APROVACAO)],
            "colunas": [{"status": s, "itens": [p for p in saida if p["status"] == s]} for s in m.QUADRO],
            "wip_andamento": cfg.wip_andamento,
            "equipe": [{"id": uid, "nome": nome} for uid, nome in _nomes(db, sv.usuarios_com(
                db, ctx.coligada.id, recursos(modulo)["atender"], "atender")).items()]}


@router.get("/{modulo}/aprovacoes")
def aprovacoes(modulo: str, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    modulo = sv.setor(modulo)
    exigir(ctx, modulo, "aprovar", "consultar")
    lista = db.scalars(select(PedidoEntrega).where(PedidoEntrega.coligada_id == ctx.coligada.id, PedidoEntrega.modulo == modulo,
                                                   PedidoEntrega.status == m.AGUARDANDO_APROVACAO).order_by(PedidoEntrega.id))
    return {"pedidos": [pedido_out(db, ctx, p) for p in lista], "pode_aprovar": sv.pode_aprovar(ctx, modulo),
            "aprovadores": sorted(_nomes(db, sv.usuarios_com(db, ctx.coligada.id, recursos(modulo)["aprovar"],
                                                             "aprovar")).values())}


@router.get("/{modulo}/painel")
def painel(modulo: str, dias: int = Query(30, ge=7, le=365), ctx: Contexto = Depends(get_ctx),
           db: Session = Depends(get_db)):
    modulo = sv.setor(modulo)
    exigir(ctx, modulo, "atender", "consultar")
    desde = sv.agora() - timedelta(days=dias)
    base = select(PedidoEntrega).where(PedidoEntrega.coligada_id == ctx.coligada.id, PedidoEntrega.modulo == modulo)
    todos = list(db.scalars(base.where(PedidoEntrega.criado_em >= desde)))
    concluidos = [p for p in todos if p.status == m.CONCLUIDO]
    abertos = list(db.scalars(base.where(PedidoEntrega.status.not_in(m.FECHADOS))))
    entregues = [p for p in todos if p.entregue_em and p.prazo_solucao]
    notas = [p.satisfacao for p in concluidos if p.satisfacao]
    horas = [(p.entregue_em - p.criado_em).total_seconds() / 3600 for p in todos if p.entregue_em]
    t_nome = {t.codigo: t.nome for t in db.scalars(select(TipoEntrega).where(TipoEntrega.coligada_id == ctx.coligada.id,
                                                                            TipoEntrega.modulo == modulo))}
    por_tipo: dict[str, int] = {}
    for p in todos:
        por_tipo[t_nome.get(p.tipo_codigo, p.tipo_codigo)] = por_tipo.get(t_nome.get(p.tipo_codigo, p.tipo_codigo), 0) + 1
    por_status: dict[str, int] = {}
    for p in abertos:
        por_status[p.status] = por_status.get(p.status, 0) + 1
    return {"recebidos": len(todos), "concluidos": len(concluidos), "abertos": len(abertos),
            "atrasados": sum(1 for p in abertos if sv.situacao_sla(p)["solucao"] == "VENCIDO"),
            "no_prazo_pct": round(100 * sum(1 for p in entregues if p.entregue_em <= p.prazo_solucao) / len(entregues))
            if entregues else None,
            "tempo_medio_horas": round(sum(horas) / len(horas), 1) if horas else None,
            "satisfacao": round(sum(notas) / len(notas), 1) if notas else None, "respostas": len(notas),
            "reabertos": sum(1 for p in todos if p.reaberto_vezes), "por_tipo": por_tipo, "por_status": por_status}


# ---- configuração do setor ---------------------------------------------------------------------------------------------

class ConfigIn(BaseModel):
    wip_andamento: int = Field(ge=0, le=500)
    dias_aceite_automatico: int = Field(ge=1, le=60)
    orientacao: str | None = Field(default=None, max_length=2000)


class CampoIn(BaseModel):
    chave: str = Field(min_length=1, max_length=40, pattern=r"^[a-z0-9_]+$")
    rotulo: str = Field(min_length=1, max_length=80)
    tipo: Literal["texto", "texto_longo", "numero", "valor", "data", "opcao"] = "texto"
    obrigatorio: bool = True
    opcoes: list[str] = Field(default_factory=list, max_length=30)


class TipoIn(BaseModel):
    codigo: str = Field(min_length=2, max_length=24, pattern=r"^[A-Z0-9_]+$")
    nome: str = Field(min_length=3, max_length=80)
    ajuda: str | None = Field(default=None, max_length=300)
    exige_gestor: bool = False
    exige_aprovacao: bool = False
    sla_resposta_horas: int = Field(ge=1, le=2000)
    sla_solucao_horas: int = Field(ge=1, le=20000)
    campos: list[CampoIn] = Field(default_factory=list, max_length=30)
    checklist: list[str] = Field(default_factory=list, max_length=30)
    ativo: bool = True
    ordem: int = Field(default=0, ge=0, le=999)


@router.get("/{modulo}/configuracao")
def ver_configuracao(modulo: str, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    modulo = sv.setor(modulo)
    exigir(ctx, modulo, "config", "consultar")
    c = sv.configuracao(db, ctx.coligada.id, modulo)
    tipos = db.scalars(select(TipoEntrega).where(TipoEntrega.coligada_id == ctx.coligada.id, TipoEntrega.modulo == modulo)
                       .order_by(TipoEntrega.ordem, TipoEntrega.id))
    rec = recursos(modulo)
    return {"setor": SETORES[modulo][1], "configuracao": {"wip_andamento": c.wip_andamento,
                                                          "dias_aceite_automatico": c.dias_aceite_automatico,
                                                          "orientacao": c.orientacao},
            "tipos": [{c_.name: getattr(t, c_.name) for c_ in TipoEntrega.__table__.columns} for t in tipos],
            "pode_alterar": ctx.pode(rec["config"], "alterar"),
            "perfis": [f"ENT_{SETORES[modulo][0]}_ATEND", f"ENT_{SETORES[modulo][0]}_GESTOR"]}


@router.put("/{modulo}/configuracao")
def salvar_configuracao(modulo: str, dados: ConfigIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    modulo = sv.setor(modulo)
    exigir(ctx, modulo, "config", "alterar")
    c = sv.configuracao(db, ctx.coligada.id, modulo)
    c.wip_andamento, c.dias_aceite_automatico = dados.wip_andamento, dados.dias_aceite_automatico
    c.orientacao = (dados.orientacao or "").strip() or None
    db.commit()
    return ver_configuracao(modulo, ctx, db)


@router.put("/{modulo}/tipos/{codigo}")
def salvar_tipo(modulo: str, codigo: str, dados: TipoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    """Cria ou altera um tipo de pedido do setor (campos, prazos, checklist e aprovações)."""
    modulo = sv.setor(modulo)
    exigir(ctx, modulo, "config", "alterar")
    if codigo != dados.codigo:
        raise RegraNegocio("O código do tipo não muda")
    if len({c.chave for c in dados.campos}) != len(dados.campos):
        raise RegraNegocio("Há campos com a mesma chave")
    if any(c.tipo == "opcao" and not c.opcoes for c in dados.campos):
        raise RegraNegocio("Campo de opção precisa das opções")
    t = db.scalar(select(TipoEntrega).where(TipoEntrega.coligada_id == ctx.coligada.id, TipoEntrega.modulo == modulo,
                                            TipoEntrega.codigo == codigo))
    if t is None:
        t = TipoEntrega(coligada_id=ctx.coligada.id, modulo=modulo, codigo=codigo)
        db.add(t)
    if t.id and len(dados.checklist) != len(t.checklist or []) and db.scalar(select(func.count(PedidoEntrega.id)).where(
            PedidoEntrega.coligada_id == ctx.coligada.id, PedidoEntrega.modulo == modulo,
            PedidoEntrega.tipo_codigo == codigo, PedidoEntrega.status.in_((m.NA_FILA, m.EM_ANDAMENTO)))):
        raise RegraNegocio("Há pedidos deste tipo na fila ou em andamento: mude o checklist depois que forem entregues")
    for k in ("nome", "ajuda", "exige_gestor", "exige_aprovacao", "sla_resposta_horas", "sla_solucao_horas", "ativo", "ordem"):
        setattr(t, k, getattr(dados, k))
    t.campos = [c.model_dump() for c in dados.campos]
    t.checklist = [x.strip() for x in dados.checklist if x.strip()]
    db.commit()
    return ver_configuracao(modulo, ctx, db)


@router.get("/setores")
def setores(ctx: Contexto = Depends(get_ctx)):
    """Setores com área de entregas e o que o usuário pode em cada um (usado pelo menu e pela central)."""
    return [{"modulo": mod, "nome": nome, "prefixo": pre,
             "pode": {k: ctx.pode(r, "consultar") for k, r in recursos(mod).items()}} for mod, (pre, nome, _) in SETORES.items()]

