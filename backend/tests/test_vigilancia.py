"""Vigilância e logs (claude-2 — 07/12/2026): toda requisição registrada, erro inesperado com rastro e aviso,
bloqueio de IP por enxurrada e por varredura, com incidente, aviso aos administradores e liberação manual."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import vigilancia as vig
from app.auditoria import descarregar
from app.config import settings
from app.database import SessionLocal
from app.main import app

ADMIN_IP, ATACANTE, VARREDOR = "198.51.100.10", "203.0.113.66", "203.0.113.77"


@pytest.fixture()
def vigilancia_ligada(monkeypatch):
    for k, v in {"vigilancia_ativa": True, "vigilancia_por_segundo": 1000, "vigilancia_por_minuto": 8,
                 "vigilancia_varredura": 5, "vigilancia_bloqueio_min": 15,
                 "vigilancia_ips_liberados": [ADMIN_IP]}.items():
        monkeypatch.setattr(settings, k, v)
    vig.VIGIA.limpar()
    yield
    vig.VIGIA.limpar()


def _de(ip: str, headers=None, erros=True) -> TestClient:
    c = TestClient(app, client=(ip, 50000), raise_server_exceptions=erros)
    c.headers.update(headers or {})
    return c


def _avisos(titulo: str) -> list:
    from app.modules.workflow.models import Notificacao
    with SessionLocal() as db:
        return list(db.scalars(select(Notificacao.titulo).where(Notificacao.titulo.like(f"%{titulo}%"))))


def test_toda_requisicao_fica_registrada(client):
    assert client.get("/api/auth/me").status_code == 200
    assert client.get("/api/rota-que-nao-existe").status_code == 404
    descarregar()
    logs = client.get("/api/seguranca/auditoria", params={"metodo": "GET"}).json()
    rotas = {(x["rota"], x["status"]) for x in logs}
    assert ("/api/auth/me", 200) in rotas and ("/api/rota-que-nao-existe", 404) in rotas
    me = next(x for x in logs if x["rota"] == "/api/auth/me")
    assert me["usuario"] == "admin@erp.local" and me["ip"] and "agente" in me["detalhe"]


def test_erro_inesperado_grava_rastro_e_avisa(client):
    from fastapi import Depends

    from app.modules.seguranca.service import get_ctx

    @app.get("/api/_teste/quebra")
    def _quebra(ctx=Depends(get_ctx)):
        raise RuntimeError("falha de teste no cálculo")
    try:
        r = _de("testclient", client.headers, erros=False).get("/api/_teste/quebra")
        assert r.status_code == 500 and "Código do erro: E-" in r.json()["detail"]
        codigo = r.json()["codigo_erro"]
        e = client.get("/api/seguranca/erros", params={"codigo": codigo}).json()
        assert len(e) == 1 and e[0]["tipo"].endswith("RuntimeError") and "falha de teste" in e[0]["mensagem"]
        assert "Traceback" in e[0]["rastro"] and e[0]["usuario"] == "admin@erp.local"
        descarregar()
        assert any(x["rota"] == "/api/_teste/quebra" and x["status"] == 500
                   for x in client.get("/api/seguranca/auditoria").json())
        assert _avisos("Erro no sistema: RuntimeError")
    finally:
        app.router.routes[:] = [rt for rt in app.router.routes if getattr(rt, "path", "") != "/api/_teste/quebra"]


def test_enxurrada_bloqueia_o_ip_abre_incidente_e_avisa(client, vigilancia_ligada):
    adm = _de(ADMIN_IP, client.headers)
    atacante = _de(ATACANTE, client.headers)
    respostas = [atacante.get("/api/auth/me").status_code for _ in range(12)]
    assert 429 in respostas and respostas[:8] == [200] * 8
    r = atacante.get("/api/auth/me")
    assert r.status_code == 429 and int(r.headers["Retry-After"]) > 0 and "bloqueado" in r.json()["detail"]
    for _ in range(3):
        assert adm.get("/api/auth/me").status_code == 200  # IP liberado e os demais seguem normais
    vig.sincronizar(forcar=True)
    b = next(x for x in adm.get("/api/seguranca/bloqueios", params={"ativos": True}).json() if x["ip"] == ATACANTE)
    assert b["motivo"] == "ENXURRADA" and b["incidente"] and b["recusadas"] >= 1
    assert _avisos(f"enxurrada de requisições de {ATACANTE}")
    resumo = adm.get("/api/seguranca/vigilancia/resumo").json()
    assert resumo["bloqueios_ativos"] >= 1 and resumo["limites"]["por_minuto"] == 8
    # liberado na tela, volta a responder
    assert adm.post(f"/api/seguranca/bloqueios/{b['id']}/liberar").status_code == 200
    vig.VIGIA.janelas.pop(ATACANTE, None)
    assert atacante.get("/api/auth/me").status_code == 200
    assert adm.post(f"/api/seguranca/bloqueios/{b['id']}/liberar").status_code == 422


def test_varredura_bloqueia_e_bloqueio_manual(client, vigilancia_ligada):
    adm = _de(ADMIN_IP, client.headers)
    varredor = _de(VARREDOR)
    status = [varredor.get(f"/api/clientes/{i}").status_code for i in range(8)]
    assert status[0] in (401, 404) and 429 in status
    vig.sincronizar(forcar=True)
    b = next(x for x in adm.get("/api/seguranca/bloqueios").json() if x["ip"] == VARREDOR)
    assert b["motivo"] == "VARREDURA" and b["ativo"]
    # bloqueio manual pelo administrador; IP inválido é recusado
    assert adm.post("/api/seguranca/bloqueios", json={"ip": "não é ip", "motivo": "teste manual"}).status_code == 422
    assert adm.post("/api/seguranca/bloqueios", json={"ip": "192.0.2.55", "minutos": 30,
                                                       "motivo": "Origem suspeita vista no firewall"}).status_code == 201
    m = next(x for x in adm.get("/api/seguranca/bloqueios", params={"ativos": True}).json() if x["ip"] == "192.0.2.55")
    assert m["motivo"] == "MANUAL" and m["criado_por"] == "admin@erp.local"
    assert _de("192.0.2.55").get("/api/auth/me").status_code == 429
