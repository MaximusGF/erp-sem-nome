"""Relógio do sistema no fuso de operação (variável TZ, padrão America/Manaus).

O ERP grava data e hora "de parede" (sem fuso) no fuso da empresa: `criado_em`, eventos, sessões e auditoria usam
`agora()`; competências e vencimentos usam `hoje()`. Assim "hoje" só vira à meia-noite local, e não às 20:00 de
Manaus, como acontecia quando contêineres e banco rodavam em UTC.

Linhas gravadas antes da adoção do fuso estão em UTC (4 horas à frente de Manaus): veja `docs/implantacao-producao.md`.

O único campo que continua em UTC é `seg_log_imutavel.timestamp_utc` (o nome já diz), convertido com `para_utc`.
Nos testes, troque `_utc` (monkeypatch) para simular qualquer instante.
"""
from datetime import date, datetime, timezone
from functools import lru_cache
from zoneinfo import ZoneInfo

from app.config import settings


@lru_cache(maxsize=8)
def _zona(nome: str) -> ZoneInfo:
    return ZoneInfo(nome)


def fuso() -> ZoneInfo:
    return _zona(settings.tz)


def _utc() -> datetime:
    """Instante atual com fuso UTC (ponto único para simular o relógio nos testes)."""
    return datetime.now(timezone.utc)


def agora() -> datetime:
    """Data e hora local do fuso de operação, sem tzinfo (como as colunas DateTime do banco)."""
    return _utc().astimezone(fuso()).replace(tzinfo=None)


def agora_utc() -> datetime:
    return _utc().replace(tzinfo=None)


def hoje() -> date:
    return agora().date()


def para_utc(local: datetime) -> datetime:
    """Converte uma data/hora local sem fuso (fuso de operação) para UTC com tzinfo."""
    if local.tzinfo is not None:
        return local.astimezone(timezone.utc)
    return local.replace(tzinfo=fuso()).astimezone(timezone.utc)


def para_utc_sem_fuso(local: datetime) -> datetime:
    return para_utc(local).replace(tzinfo=None)
