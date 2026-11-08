"""Domínios 20 a 30 (v5): relógio do SLA pausa em dia não útil (25-07)."""
from datetime import datetime
from types import SimpleNamespace

from app.database import SessionLocal


def test_sla_pausa_em_dia_nao_util(client):
    from app.modules.workflow.service import _prazo
    processo = SimpleNamespace(sla_horas_padrao=2)
    with SessionLocal() as db:
        domingo = datetime(2026, 11, 15, 10, 0)
        assert _prazo(processo, None, db, domingo) == datetime(2026, 11, 16, 2, 0)  # domingo não conta
        assert _prazo(processo, None, None, domingo) == datetime(2026, 11, 15, 12, 0)  # sem calendário: horas corridas
