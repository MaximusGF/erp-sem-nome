"""Fuso de operação (America/Manaus): "hoje" só vira à meia-noite local, mesmo com o UTC já no dia seguinte."""
from datetime import date, datetime, timedelta, timezone

import jwt
from sqlalchemy import func, select

from app import relogio
from app.config import settings
from app.database import SessionLocal, opcoes_engine

# 01:30 UTC de 30/10 = 21:30 de 29/10 em Manaus (UTC-4)
UTC_JA_AMANHA = datetime(2026, 10, 30, 1, 30, tzinfo=timezone.utc)


def _relogio_simulado(monkeypatch):
    monkeypatch.setattr(settings, "tz", "America/Manaus")
    monkeypatch.setattr(relogio, "_utc", lambda: UTC_JA_AMANHA)


def test_relogio_no_fuso_de_manaus(monkeypatch):
    _relogio_simulado(monkeypatch)
    assert relogio.agora() == datetime(2026, 10, 29, 21, 30)
    assert relogio.hoje() == date(2026, 10, 29)
    assert relogio.agora_utc() == datetime(2026, 10, 30, 1, 30)
    assert relogio.para_utc(datetime(2026, 10, 29, 21, 30)) == UTC_JA_AMANHA


def test_registro_criado_agora_cai_no_dia_local(client, monkeypatch):
    from app.modules.cadastros.models import Regiao
    _relogio_simulado(monkeypatch)
    with SessionLocal() as db:
        r = Regiao(codigo="TZ1", descricao="Região criada às 21:30 de Manaus")
        db.add(r)
        db.commit()
        assert r.criado_em == datetime(2026, 10, 29, 21, 30)
        assert r.criado_em.date() == relogio.hoje()
        # a comparação por data no SQL (como a avaliação de fornecedores faz) também enxerga o dia local
        assert str(db.scalar(select(func.date(Regiao.criado_em)).where(Regiao.id == r.id))) == "2026-10-29"
        r.descricao = "alterada"
        db.commit()
        assert r.atualizado_em == datetime(2026, 10, 29, 21, 30)


def test_validade_do_token_em_utc(monkeypatch):
    from app.security import emitir_token
    _relogio_simulado(monkeypatch)
    expira = relogio.agora() + timedelta(hours=8)  # 05:30 de 30/10 em Manaus
    token = emitir_token(1, "jti", "COMPLETO", expira)
    dados = jwt.decode(token, settings.secret_key, algorithms=["HS256"], options={"verify_exp": False})
    assert dados["exp"] == int(datetime(2026, 10, 30, 9, 30, tzinfo=timezone.utc).timestamp())


def test_sessao_do_postgres_no_fuso_de_operacao():
    opcoes = opcoes_engine("postgresql+psycopg://erp:x@db:5432/erp")
    assert opcoes["connect_args"]["options"] == f"-c timezone={settings.tz}"
    assert "options" not in opcoes_engine("sqlite://").get("connect_args", {})
