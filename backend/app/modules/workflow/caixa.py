"""claude-2 — V10 pacote E: caixa única de pendências, tarefas avulsas com dono e preferências de aviso.

AUT-003, V10-MEU-01, MEU-T02 (agregador), V10-MEU-08 e MEU-T11 (preferências/inbox), AUT-072, V10-BI-03, F18.

- `Pendencia` (wkf_pendencias): tarefa avulsa de qualquer módulo, com dono, prazo, link e origem (tipo + id). A
  abertura é idempotente por (tipo, origem) enquanto houver uma ABERTA.
- `registrar_provedor`: cada módulo informa o que está pendente para um usuário (item = tipo, ref, titulo, link,
  prazo, versao). O agregador GET /api/workflow/caixa une tarefas de aprovação, pendências avulsas e provedores,
  checando a permissão de cada provedor e sem itens de filial fora do escopo do usuário.
- `PreferenciaNotificacao`: o usuário silencia um tipo por canal; `notificacoes.notificar` respeita.
"""
from __future__ import annotations

import importlib
import logging
from datetime import date, datetime

from app.modules.workflow.models import PreferenciaNotificacao
from typing import Callable

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, Timestamped, get_db
from app.modules.seguranca.service import Contexto, get_ctx, perm

ABERTA, CONCLUIDA, FALSO_POSITIVO, CANCELADA = "ABERTA", "CONCLUIDA", "FALSO_POSITIVO", "CANCELADA"


class PendenciaWorkflow(Timestamped, Base):
    __tablename__ = "wkf_pendencias"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(30), index=True)
    titulo: Mapped[str] = mapped_column(String(150))
    descricao: Mapped[str | None] = mapped_column(Text)
    responsavel_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    prazo: Mapped[datetime | None] = mapped_column(DateTime)
    link: Mapped[str | None] = mapped_column(String(200))
    origem_tipo: Mapped[str | None] = mapped_column(String(30), index=True)
    origem_id: Mapped[int | None] = mapped_column(index=True)
    estado: Mapped[str] = mapped_column(String(14), default=ABERTA, index=True)
    motivo: Mapped[str | None] = mapped_column(String(255))
    encerrada_em: Mapped[datetime | None] = mapped_column(DateTime)
    encerrada_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


# Alias público preservado; o registro SQLAlchemy usa o nome específico do módulo.
Pendencia = PendenciaWorkflow


# ---- pendências avulsas ---------------------------------------------------------------------------------------

def abrir_pendencia(db: Session, coligada_id: int, tipo: str, titulo: str, responsavel_id: int,
                    prazo: datetime | None = None, link: str | None = None, origem_tipo: str | None = None,
                    origem_id: int | None = None, descricao: str | None = None) -> tuple[Pendencia, bool]:
    """Abre a pendência; se já há uma ABERTA do mesmo tipo e origem, devolve a existente (criada=False)."""
    if origem_tipo and origem_id is not None:
        existente = db.scalar(select(Pendencia).where(
            Pendencia.tipo == tipo, Pendencia.origem_tipo == origem_tipo, Pendencia.origem_id == origem_id,
            Pendencia.estado == ABERTA))
        if existente:
            return existente, False
    p = Pendencia(coligada_id=coligada_id, tipo=tipo, titulo=titulo[:150], descricao=descricao,
                  responsavel_id=responsavel_id, prazo=prazo, link=link, origem_tipo=origem_tipo,
                  origem_id=origem_id)
    db.add(p)
    db.flush()
    return p, True


def encerrar_por_origem(db: Session, origem_tipo: str, origem_id: int, estado: str = CONCLUIDA,
                        motivo: str | None = None, usuario_id: int | None = None) -> int:
    n = 0
    for p in db.scalars(select(Pendencia).where(Pendencia.origem_tipo == origem_tipo,
                                                Pendencia.origem_id == origem_id, Pendencia.estado == ABERTA)):
        p.estado, p.motivo, p.encerrada_em, p.encerrada_por = estado, motivo, datetime.now(), usuario_id
        n += 1
    db.flush()
    return n


def encerrar(db: Session, p: Pendencia, estado: str, usuario_id: int, motivo: str | None) -> Pendencia:
    if p.estado != ABERTA:
        raise RegraNegocio(f"Pendência já {p.estado.lower().replace('_', ' ')}")
    if estado == FALSO_POSITIVO and not (motivo or "").strip():
        raise RegraNegocio("Informe o motivo do falso positivo")
    p.estado, p.motivo, p.encerrada_em, p.encerrada_por = estado, motivo, datetime.now(), usuario_id
    db.flush()
    return p


# ---- avisos: preferências e resolução pela origem ------------------------------------------------------------

def tipo_silenciado(db: Session, usuario_id: int, tipo: str, canal: str) -> bool:
    return bool(db.scalar(select(PreferenciaNotificacao.id).where(
        PreferenciaNotificacao.usuario_id == usuario_id, PreferenciaNotificacao.tipo == tipo.upper(),
        PreferenciaNotificacao.canal.in_((canal, "TODOS")), PreferenciaNotificacao.silenciado.is_(True)).limit(1)))


def resolver_avisos(db: Session, chave: str | None = None, origem_tipo: str | None = None,
                    origem_id: int | None = None) -> int:
    """Fecha (resolvida_em + lida) os avisos ainda abertos da mesma chave ou origem quando o objeto é concluído."""
    from app.modules.workflow.models import Notificacao
    st = select(Notificacao).where(Notificacao.resolvida_em.is_(None))
    if chave:
        st = st.where(Notificacao.chave == chave)
    elif origem_tipo and origem_id is not None:
        st = st.where(Notificacao.origem_tipo == origem_tipo, Notificacao.origem_id == origem_id)
    else:
        return 0
    agora, n = datetime.now(), 0
    for aviso in db.scalars(st):
        aviso.resolvida_em, aviso.lida_em = agora, aviso.lida_em or agora
        n += 1
    db.flush()
    return n


# ---- agregador ------------------------------------------------------------------------------------------------

Provedor = Callable[[Session, Contexto], list[dict]]
_PROVEDORES: dict[str, tuple[str, str, Provedor]] = {}  # nome -> (recurso, ação, função)


def registrar_provedor(nome: str, recurso: str, acao: str, fn: Provedor) -> None:
    _PROVEDORES[nome] = (recurso, acao, fn)


def _item(origem, tipo, ref, titulo, link, prazo=None, versao=None, filial_id=None, **extra) -> dict:
    return {"origem": origem, "tipo": tipo, "ref": ref, "titulo": titulo, "link": link, "prazo": prazo,
            "versao": versao, "filial_id": filial_id, **extra}


def _prov_pendencias(db: Session, ctx: Contexto) -> list[dict]:
    return [_item("workflow", p.tipo, f"pendencia:{p.id}", p.titulo, p.link, p.prazo, pendencia_id=p.id)
            for p in db.scalars(select(Pendencia).where(
                Pendencia.coligada_id == ctx.coligada.id, Pendencia.responsavel_id == ctx.usuario.id,
                Pendencia.estado == ABERTA).order_by(Pendencia.prazo.is_(None), Pendencia.prazo))]


def _prov_formalizacao(db: Session, ctx: Contexto) -> list[dict]:
    from app.modules.formalizacao import service as f
    from app.modules.formalizacao.models import Formalizacao
    permitidas = set(db.scalars(select(Formalizacao.id).where(Formalizacao.coligada_id == ctx.coligada.id, Formalizacao.filial_id.in_(ctx.filiais_ids))))
    return [_item("comercial", p["tipo"], f"formalizacao_pendencia:{p['pendencia_id']}",
                  f"{p['formalizacao']}: {p['pendencia']}", "/comercial/pendencias",
                  datetime.combine(p["prazo"], datetime.min.time()) if p["prazo"] else None)
            for p in f.pendencias_gerais(db, ctx.coligada.id) if p["formalizacao_id"] in permitidas and p["responsavel_id"] in (None, ctx.usuario.id)]


def _prov_pdi(db: Session, ctx: Contexto) -> list[dict]:
    from app.modules.desenvolvimento.models import PlanoDesenvolvimento as PDI
    return [_item("desenvolvimento", "PDI_A_PACTUAR", f"pdi:{p.id}", f"PDI #{p.id} aguardando pactuação",
                  "/desenvolvimento/pdi")
            for p in db.scalars(select(PDI).where(PDI.coligada_id == ctx.coligada.id,
                                                  PDI.gestor_id == ctx.usuario.id, PDI.status == "PROPOSTO"))]


def _prov_engenharia(db: Session, ctx: Contexto) -> list[dict]:
    from app.modules.engenharia.tecnico_models import PendenciaTecnica, DesenvolvimentoTecnico
    from app.modules.engenharia.models import ContratoEngenharia
    return [_item("engenharia", "PENDENCIA_TECNICA", f"eng_pendencia:{p.id}", p.descricao[:140],
                  "/engenharia/tecnico", datetime.combine(p.prazo, datetime.min.time()), critica=p.critica)
            for p in db.scalars(select(PendenciaTecnica).join(DesenvolvimentoTecnico, DesenvolvimentoTecnico.id == PendenciaTecnica.desenvolvimento_id).join(ContratoEngenharia, ContratoEngenharia.id == DesenvolvimentoTecnico.contrato_id).where(ContratoEngenharia.coligada_id == ctx.coligada.id, PendenciaTecnica.estado == "ABERTA",
                                                              PendenciaTecnica.registrada_por_id == ctx.usuario.id))]


registrar_provedor("pendencias", "WKF_TAREFAS", "consultar", _prov_pendencias)
registrar_provedor("formalizacao", "CML_PENDENCIAS", "consultar", _prov_formalizacao)
registrar_provedor("engenharia", "ENG_TECNICO", "consultar", _prov_engenharia)


PROVEDORES = ("app.modules.folha.caixa", "app.modules.desenvolvimento.caixa", "app.modules.portal.caixa",
              "app.modules.corporativo.caixa", "app.modules.qualidade.caixa")
log = logging.getLogger(__name__)


def item(tipo, ref, titulo, link, prazo=None, versao=None, **extra):
    return _item("modulo", tipo, ref, titulo, link, prazo, versao, **extra)


def caixa(db: Session, ctx: Contexto) -> dict:
    """Caixa D/E: todos os provedores, uma entrada por referência e isolamento de falhas."""
    from app.modules.workflow import service
    itens = {}
    for t in service.minhas_tarefas(db, ctx.usuario, ctx.coligada.id):
        ref = f"tarefa:{t['tarefa_id']}"
        itens[ref] = _item("workflow", "WORKFLOW", ref, t["descricao"], "/workflow/tarefas", t["prazo"],
                           t.get("versao_documento"), tarefa_id=t["tarefa_id"], etapa=t["etapa"])
    falhas = []
    def incluir(nome, fn):
        try:
            for it in fn(db, ctx):
                if it.get("filial_id") and it["filial_id"] not in ctx.filiais_ids:
                    continue
                prazo = it.get("prazo")
                if isinstance(prazo, date) and not isinstance(prazo, datetime):
                    it["prazo"] = datetime.combine(prazo, datetime.min.time())
                itens.setdefault(it["ref"], it)
        except Exception:
            log.exception("Caixa: provedor %s indisponível", nome)
            falhas.append(nome)
    for mod in PROVEDORES:
        incluir(mod.split(".")[-2], lambda db, ctx, mod=mod: importlib.import_module(mod).pendencias_da_caixa(db, ctx))
    for nome, (recurso, acao, fn) in _PROVEDORES.items():
        if ctx.pode(recurso, acao):
            incluir(nome, fn)
    lista = sorted(itens.values(), key=lambda i: (i["prazo"] is None, i["prazo"] or datetime.max, i["ref"]))
    agora, por_tipo = datetime.now(), {}
    for it in lista:
        it["vencida"] = bool(it["prazo"] and it["prazo"] < agora)
        por_tipo[it["tipo"]] = por_tipo.get(it["tipo"], 0) + 1
    return {"total": len(lista), "vencidas": sum(i["vencida"] for i in lista), "por_tipo": por_tipo,
            "itens": lista, "modulos_indisponiveis": falhas}


montar = caixa


# ---- rotas ----------------------------------------------------------------------------------------------------

router = APIRouter(prefix="/workflow", tags=["Workflow e aprovações"])


class EncerrarIn(BaseModel):
    motivo: str | None = Field(default=None, max_length=255)


def _minha(db: Session, id: int, ctx: Contexto) -> Pendencia:
    p = db.get(Pendencia, id)
    if p is None or p.coligada_id != ctx.coligada.id or (p.responsavel_id != ctx.usuario.id and not ctx.usuario.admin):
        raise HTTPException(404, "Pendência não encontrada")
    return p


@router.post("/pendencias/{id}/concluir")
def concluir_pendencia(id: int, dados: EncerrarIn, ctx: Contexto = Depends(perm("WKF_TAREFAS", "alterar")),
                       db: Session = Depends(get_db)):
    p = encerrar(db, _minha(db, id, ctx), CONCLUIDA, ctx.usuario.id, dados.motivo)
    db.commit()
    return {"id": p.id, "estado": p.estado}


@router.get("/preferencias-notificacao")
def minhas_preferencias(ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    return [{"tipo": p.tipo, "canal": p.canal, "silenciado": p.silenciado, "resumo": p.resumo}
            for p in db.scalars(select(PreferenciaNotificacao).where(
                PreferenciaNotificacao.usuario_id == ctx.usuario.id))]


class PreferenciaIn(BaseModel):
    tipo: str = Field(min_length=2, max_length=30)
    canal: str = Field(default="TODOS", pattern="^(SISTEMA|EMAIL|TODOS)$")
    silenciado: bool = False
    resumo: bool = False


@router.put("/preferencias-notificacao")
def definir_preferencia(dados: PreferenciaIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    dados.tipo = dados.tipo.upper()
    p = db.scalar(select(PreferenciaNotificacao).where(
        PreferenciaNotificacao.usuario_id == ctx.usuario.id, PreferenciaNotificacao.tipo == dados.tipo,
        PreferenciaNotificacao.canal == dados.canal))
    if p is None:
        p = PreferenciaNotificacao(usuario_id=ctx.usuario.id, tipo=dados.tipo, canal=dados.canal)
        db.add(p)
    p.silenciado, p.resumo = dados.silenciado, dados.resumo
    db.commit()
    return {"tipo": p.tipo, "canal": p.canal, "silenciado": p.silenciado, "resumo": p.resumo}
