"""Esqueci minha senha (claude-2): sem enumeração, link de uso único, política de senha e limites."""
import re
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.config import settings
from app.database import SessionLocal
from app.modules.seguranca import recuperacao as rec

SENHA = "Inicial!Forte2026"
NOVA = "Recuperada#Segura77"


@pytest.fixture(autouse=True)
def _limpar_limites():
    rec.pedidos_por_ip.zerar()
    rec.falhas_por_ip.zerar()
    yield


def _usuario(client, email="esquecido@empresa.local"):
    r = client.post("/api/usuarios", json={"nome": "Pessoa Esquecida", "email": email, "senha": SENHA, "admin": False,
                                           "trocar_senha": False})
    assert r.status_code == 201, r.text
    return r.json()


@pytest.fixture()
def com_email(monkeypatch):
    enviados = []
    monkeypatch.setattr(settings, "smtp_host", "smtp.teste.local")
    monkeypatch.setattr(settings, "url_publica", "https://erp.exemplo")
    import app.modules.workflow.notificacoes as notif
    monkeypatch.setattr(notif, "_email", lambda u, titulo, msg: enviados.append((u.email, titulo, msg)) or True)
    return enviados


def _token(enviados):
    return re.search(r"#t=([\w-]+)", enviados[-1][2]).group(1)


def test_resposta_igual_para_email_inexistente_e_existente(client, com_email):
    _usuario(client)
    a = client.post("/api/auth/senha/esqueci", json={"email": "ninguem@empresa.local"}, headers={"Authorization": ""})
    b = client.post("/api/auth/senha/esqueci", json={"email": "esquecido@empresa.local"}, headers={"Authorization": ""})
    assert a.status_code == b.status_code == 202 and a.json() == b.json()
    assert len(com_email) == 1 and com_email[0][0] == "esquecido@empresa.local"


def test_link_redefine_senha_uma_unica_vez_e_derruba_sessoes(client, com_email):
    _usuario(client)
    sessao = client.post("/api/auth/login", data={"username": "esquecido@empresa.local", "password": SENHA}).json()
    h_antiga = {"Authorization": "Bearer " + sessao["access_token"]}
    assert client.get("/api/auth/me", headers=h_antiga).status_code != 401  # sessão válida (sem empresa: 403)
    client.post("/api/auth/senha/esqueci", json={"email": "esquecido@empresa.local"}, headers={"Authorization": ""})
    token = _token(com_email)
    fraca = client.post("/api/auth/senha/redefinir", json={"token": token, "nova_senha": "123"}, headers={"Authorization": ""})
    assert fraca.status_code == 422  # política de senha; o link continua valendo
    ok = client.post("/api/auth/senha/redefinir", json={"token": token, "nova_senha": NOVA}, headers={"Authorization": ""})
    assert ok.status_code == 200, ok.text
    assert client.get("/api/auth/me", headers=h_antiga).status_code == 401  # sessões antigas derrubadas
    assert client.post("/api/auth/login", data={"username": "esquecido@empresa.local", "password": NOVA}).status_code == 200
    assert client.post("/api/auth/login", data={"username": "esquecido@empresa.local", "password": SENHA}).status_code == 401
    de_novo = client.post("/api/auth/senha/redefinir", json={"token": token, "nova_senha": "Outra#Senha9911"},
                          headers={"Authorization": ""})
    assert de_novo.status_code == 400  # uso único
    assert com_email[-1][1] == "Sua senha foi alterada"


def test_link_expirado_e_link_antigo_nao_valem(client, com_email):
    _usuario(client)
    client.post("/api/auth/senha/esqueci", json={"email": "esquecido@empresa.local"}, headers={"Authorization": ""})
    primeiro = _token(com_email)
    client.post("/api/auth/senha/esqueci", json={"email": "esquecido@empresa.local"}, headers={"Authorization": ""})
    segundo = _token(com_email)
    r = client.post("/api/auth/senha/redefinir", json={"token": primeiro, "nova_senha": NOVA}, headers={"Authorization": ""})
    assert r.status_code == 400  # só o link mais novo vale
    with SessionLocal() as db:
        for x in db.scalars(select(rec.SenhaRedefinicao)):
            x.expira_em = x.criada_em - timedelta(minutes=1)
        db.commit()
    r = client.post("/api/auth/senha/redefinir", json={"token": segundo, "nova_senha": NOVA}, headers={"Authorization": ""})
    assert r.status_code == 400


def test_sem_email_configurado_o_pedido_avisa_os_administradores(client, monkeypatch):
    monkeypatch.setattr(settings, "smtp_host", "")
    _usuario(client)
    r = client.post("/api/auth/senha/esqueci", json={"email": "esquecido@empresa.local"}, headers={"Authorization": ""})
    assert r.status_code == 202 and r.json()["por_email"] is False
    avisos = client.get("/api/workflow/notificacoes").json()["itens"]
    assert any("redefinição de senha" in a["titulo"] for a in avisos)
    with SessionLocal() as db:  # pedido pelo administrador não gera link utilizável
        assert db.scalar(select(rec.SenhaRedefinicao.canal)) == "ADMINISTRADOR"


def test_limites_por_ip_e_por_conta(client, com_email):
    _usuario(client)
    for _ in range(5):
        assert client.post("/api/auth/senha/esqueci", json={"email": "esquecido@empresa.local"},
                           headers={"Authorization": ""}).status_code == 202
    assert len(com_email) == 3  # no máximo 3 links por conta por hora
    assert client.post("/api/auth/senha/esqueci", json={"email": "esquecido@empresa.local"},
                       headers={"Authorization": ""}).status_code == 429  # 6º pedido do mesmo IP
    for _ in range(10):
        client.post("/api/auth/senha/redefinir", json={"token": "x" * 43, "nova_senha": NOVA}, headers={"Authorization": ""})
    assert client.post("/api/auth/senha/redefinir", json={"token": "y" * 43, "nova_senha": NOVA},
                       headers={"Authorization": ""}).status_code == 429
