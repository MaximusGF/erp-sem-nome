"""claude-2 — Hora no fuso do emitente para os documentos fiscais (dhEmi, dhSaiEnt, dhEvento).

O servidor roda em UTC; antes, a hora do servidor era carimbada com -03:00 na NF-e e -04:00 nos eventos, o que deixava a
nota de Manaus 3 a 4 horas fora (rejeição de data/hora). O Brasil não tem horário de verão desde 2019: o fuso é fixo por UF.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

_HORAS = {"AC": -5, "AM": -4, "RR": -4, "RO": -4, "MT": -4, "MS": -4}  # as demais UFs: -3 (Brasília)


def fuso(uf: str | None) -> timezone:
    return timezone(timedelta(hours=_HORAS.get((uf or "").upper(), -3)))


def local(uf: str | None, momento: datetime | None = None) -> datetime:
    """`momento` sem fuso é a hora do servidor (a do sistema operacional); devolve no fuso da UF."""
    m = momento or datetime.now(timezone.utc)
    if m.tzinfo is None:
        m = m.astimezone()  # hora local do servidor → com fuso
    return m.astimezone(fuso(uf))


def iso(uf: str | None, momento: datetime | None = None) -> str:
    """'2026-11-25T14:30:00-04:00' (formato das tags dh* do leiaute da NF-e)."""
    t = local(uf, momento)
    return t.strftime("%Y-%m-%dT%H:%M:%S") + t.strftime("%z")[:3] + ":" + t.strftime("%z")[3:]
