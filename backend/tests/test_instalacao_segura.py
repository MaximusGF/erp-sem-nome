"""Segurança da instalação: recusa de subida em produção com segredos fracos e limite de login por IP."""
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from starlette.requests import Request

from app.config import settings
from app.instalacao import ConfiguracaoInsegura, verificar_instalacao
from app.limite_login import ip_cliente, limitador

FORTE = "u7Q-2xR9_kLm4ZpV8sTq0wYb3NcF6hJd1GaE5rKo"


def _cfg(**k):
    base = dict(producao=True, secret_key=FORTE, chave_cripto=FORTE[::-1] + "X", admin_password="Adm!n-Forte-2026#",
                database_url="postgresql+psycopg://erp:S3nha-Do-Banco!Forte@db:5432/erp", consulta_usuario="",
                consulta_senha="", seed_demo=True, habilitar_docs=True)
    base.update(k)
    return SimpleNamespace(**base)


def test_producao_recusa_segredos_padrao(monkeypatch):
    monkeypatch.delenv("DB_PASSWORD", raising=False)
    cfg = _cfg(secret_key="dev-secret-troque-em-producao-0123456789", chave_cripto="",
               admin_password="Admin@2026", database_url="postgresql+psycopg://erp:erp@db:5432/erp")
    with pytest.raises(ConfiguracaoInsegura) as erro:
        verificar_instalacao(cfg)
    msg = str(erro.value)
    for variavel in ("SECRET_KEY", "ENCRYPTION_KEY", "ADMIN_PASSWORD", "DB_PASSWORD"):
        assert variavel in msg
    assert cfg.seed_demo is True  # nada é aplicado quando a subida é recusada


def test_producao_recusa_segredos_fracos(monkeypatch):
    monkeypatch.setenv("DB_PASSWORD", "curta")
    cfg = _cfg(secret_key="abc" * 4, admin_password="semnumeroesimbolo", chave_cripto=FORTE)
    with pytest.raises(ConfiguracaoInsegura) as erro:
        verificar_instalacao(cfg)
    msg = str(erro.value)
    assert "SECRET_KEY é curta demais" in msg and "ADMIN_PASSWORD é fraca" in msg and "DB_PASSWORD é curta" in msg


def test_producao_forca_seed_e_docs_desligados(monkeypatch):
    monkeypatch.delenv("DB_PASSWORD", raising=False)
    cfg = _cfg()
    verificar_instalacao(cfg)
    assert cfg.seed_demo is False and cfg.habilitar_docs is False


def test_desenvolvimento_nao_confere():
    cfg = _cfg(producao=False, secret_key="x", seed_demo=True)
    verificar_instalacao(cfg)
    assert cfg.seed_demo is True


def test_api_nao_sobe_em_producao_com_padroes():
    backend = Path(__file__).resolve().parents[1]
    env = {**os.environ, "AMBIENTE": "producao", "DATABASE_URL": "sqlite://", "SECRET_KEY": "", "ADMIN_PASSWORD": "",
           "ENCRYPTION_KEY": "", "PYTHONIOENCODING": "utf-8"}
    env.pop("DB_PASSWORD", None)
    r = subprocess.run([sys.executable, "-c", "import app.main"], cwd=backend, env=env, capture_output=True,
                       text=True, encoding="utf-8", timeout=300)
    assert r.returncode != 0
    assert "AMBIENTE=producao" in r.stderr and "SECRET_KEY" in r.stderr


def test_limite_de_falhas_de_login_por_ip(client, monkeypatch):
    monkeypatch.setattr(settings, "login_limite_falhas", 3)
    limitador.zerar()
    for _ in range(3):
        r = client.post("/api/auth/login", data={"username": "admin@erp.local", "password": "errada"})
        assert r.status_code == 401
    r = client.post("/api/auth/login", data={"username": "admin@erp.local", "password": "Teste@1234"})
    assert r.status_code == 429, r.text
    assert "Muitas tentativas" in r.json()["detail"] and int(r.headers["Retry-After"]) > 0
    # passada a janela (aqui, zerando o contador), o login volta a funcionar
    limitador.zerar()
    r = client.post("/api/auth/login", data={"username": "admin@erp.local", "password": "Teste@1234"})
    assert r.status_code == 200


def _req(host: str, cabecalhos: dict) -> Request:
    return Request({"type": "http", "client": (host, 1234), "headers": [
        (k.lower().encode(), v.encode()) for k, v in cabecalhos.items()]})


def test_ip_do_cliente_atras_do_proxy():
    assert ip_cliente(_req("172.18.0.5", {"X-Real-IP": "200.1.2.3"})) == "200.1.2.3"
    assert ip_cliente(_req("172.18.0.5", {"X-Forwarded-For": "10.9.9.9, 200.1.2.3, 172.18.0.4"})) == "200.1.2.3"
    # conexão direta (não confiável) não escolhe o próprio IP pelo cabeçalho
    assert ip_cliente(_req("200.9.9.9", {"X-Real-IP": "1.1.1.1"})) == "200.9.9.9"
