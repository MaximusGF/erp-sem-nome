"""Eventos de domínio com o envelope da v6 (event_id, versão do agregado, correlation_id, causation_id).

Gravados no outbox existente (`int_eventos_saida`) na mesma transação do agregado. A chave do agregado inclui a
versão: repetir o mesmo comando não duplica o evento (idempotência). O payload leva só referências, nunca dados
sensíveis (notas, avaliações, dados médicos).
"""
import json
import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.integracoes.models import EventoSaida


def novo_id() -> str:
    return str(uuid.uuid4())


def publicar_evento(db: Session, tipo: str, agregado_tipo: str, agregado_id: int, agregado_versao: int, *,
                    coligada_id: int, filial_id: int | None = None, ator: str | None = None,
                    correlation_id: str | None = None, causation_id: str | None = None,
                    dados: dict | None = None, classificacao: str = "internal") -> dict:
    from app.modules.integracoes.service import publicar
    chave = f"{agregado_tipo}:{agregado_id}:v{agregado_versao}"
    existente = db.scalar(select(EventoSaida).where(EventoSaida.tipo == tipo, EventoSaida.chave_agregado == chave))
    if existente is not None:
        return json.loads(existente.payload)
    envelope = {
        "event_id": novo_id(), "event_type": tipo, "schema_version": 1,
        "occurred_at": datetime.now().astimezone().isoformat(),
        "company_id": coligada_id, "branch_id": filial_id,
        "aggregate_type": agregado_tipo, "aggregate_id": agregado_id, "aggregate_version": agregado_versao,
        "correlation_id": correlation_id or novo_id(), "causation_id": causation_id,
        "actor_ref": ator, "classification": classificacao, "data": dados or {},
    }
    publicar(db, tipo, chave, envelope)
    return envelope


def eventos_do_agregado(db: Session, agregado_tipo: str, agregado_id: int) -> list[dict]:
    prefixo = f"{agregado_tipo}:{agregado_id}:v"
    linhas = db.scalars(select(EventoSaida).where(EventoSaida.chave_agregado.like(f"{prefixo}%"))
                        .order_by(EventoSaida.id))
    return [{**json.loads(e.payload), "estado": e.estado} for e in linhas]
