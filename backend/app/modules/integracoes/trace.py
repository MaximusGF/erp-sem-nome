"""Trace distribuído (W3C Trace Context) das integrações (ERP-0340).

- A API pública (`/api/v1/...`) lê o `traceparent` de quem chama (ou abre um trace novo), responde com o
  `traceparent` do trecho do ERP e grava o span da requisição.
- A operação de integração usa o trace id como correlation id; o evento publicado leva o `traceId` e cada entrega
  de webhook vira um span filho, com o `traceparent` no cabeçalho para o assinante continuar o trace.
- `GET /integracoes/traces/{trace_id}` monta a árvore: requisição → operação → eventos → webhooks.
"""
import contextvars
import json
import re
import secrets
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.integracoes.resolucao_models import SpanTrace

_ATUAL: contextvars.ContextVar[tuple[str, str] | None] = contextvars.ContextVar("trace_atual", default=None)
_TRACEPARENT = re.compile(r"^00-([0-9a-f]{32})-([0-9a-f]{16})-([0-9a-f]{2})$")


def novo_trace_id() -> str:
    return secrets.token_hex(16)


def novo_span_id() -> str:
    return secrets.token_hex(8)


def ler_traceparent(valor: str | None) -> tuple[str, str] | None:
    """(trace_id, span_id do chamador) de um cabeçalho válido; ids zerados são inválidos pela especificação."""
    m = _TRACEPARENT.match((valor or "").strip().lower())
    if not m or set(m.group(1)) == {"0"} or set(m.group(2)) == {"0"}:
        return None
    return m.group(1), m.group(2)


def montar_traceparent(trace_id: str, span_id: str) -> str:
    return f"00-{trace_id}-{span_id}-01"


def atual() -> tuple[str, str] | None:
    return _ATUAL.get()


def definir(trace_id: str, span_id: str):
    return _ATUAL.set((trace_id, span_id))


def restaurar(token) -> None:
    _ATUAL.reset(token)


def registrar_span(db: Session, *, nome: str, tipo: str, inicio: datetime, fim: datetime | None = None,
                   status: str = "OK", atributos: dict | None = None, referencia: str | None = None,
                   trace_id: str | None = None, span_id: str | None = None, parent_span_id: str | None = None) -> SpanTrace | None:
    """Grava um span no trace corrente (ou no informado). Sem trace, não grava."""
    if trace_id is None:
        ctx = atual()
        if ctx is None:
            return None
        trace_id, parent_span_id = ctx[0], parent_span_id or ctx[1]
    fim = fim or datetime.now()
    s = SpanTrace(trace_id=trace_id, span_id=span_id or novo_span_id(), parent_span_id=parent_span_id, nome=nome[:200],
                  tipo=tipo, inicio=inicio, fim=fim, duracao_ms=int((fim - inicio).total_seconds() * 1000), status=status,
                  atributos=json.dumps(atributos or {}, ensure_ascii=False, default=str), referencia=referencia)
    db.add(s)
    db.flush()
    return s


def arvore(db: Session, trace_id: str) -> dict:
    spans = list(db.scalars(select(SpanTrace).where(SpanTrace.trace_id == trace_id).order_by(SpanTrace.inicio, SpanTrace.id)))
    if not spans:
        return {"trace_id": trace_id, "spans": [], "raiz": []}
    por_id = {s.span_id: {"span_id": s.span_id, "parent_span_id": s.parent_span_id, "nome": s.nome, "tipo": s.tipo,
                          "inicio": s.inicio, "fim": s.fim, "duracao_ms": s.duracao_ms, "status": s.status,
                          "atributos": json.loads(s.atributos or "{}"), "referencia": s.referencia, "filhos": []}
              for s in spans}
    raiz = []
    for item in por_id.values():
        pai = por_id.get(item["parent_span_id"]) if item["parent_span_id"] else None
        (pai["filhos"] if pai else raiz).append(item)
    inicio = min(s.inicio for s in spans)
    fim = max((s.fim or s.inicio) for s in spans)
    return {"trace_id": trace_id, "inicio": inicio, "fim": fim, "duracao_ms": int((fim - inicio).total_seconds() * 1000),
            "spans": len(spans), "erros": sum(1 for s in spans if s.status == "ERRO"), "raiz": raiz}


def recentes(db: Session, limite: int = 100, somente_erros: bool = False) -> list[dict]:
    stmt = select(SpanTrace).where(SpanTrace.tipo == "HTTP_ENTRADA").order_by(SpanTrace.id.desc()).limit(limite)
    if somente_erros:
        stmt = stmt.where(SpanTrace.status == "ERRO")
    return [{"trace_id": s.trace_id, "nome": s.nome, "inicio": s.inicio, "duracao_ms": s.duracao_ms, "status": s.status,
             "atributos": json.loads(s.atributos or "{}")} for s in db.scalars(stmt)]
