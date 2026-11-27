"""Regressão do pentest PT04/PT11/PT12: destinos de rede cadastrados por usuários."""
import httpx
import pytest

from app.common import RegraNegocio
from app.modules.importacao import extra
from app.modules.seguranca.destinos import exigir_host_permitido, exigir_url_permitida

BASE = {"tipo": "BANCO", "entidade": "CENTROS_CUSTO", "consulta": "select cod, nome from centros"}


@pytest.mark.parametrize("url", ["http://127.0.0.1/x", "http://localhost:8000/api", "http://169.254.169.254/latest/",
                                 "http://10.0.0.5/", "http://192.168.1.10/", "http://[::1]/", "http://0.0.0.0/",
                                 "http://[::ffff:127.0.0.1]/", "ftp://exemplo.com/", "http://u:s@exemplo.com/"])
def test_url_interna_ou_invalida_recusada(url):
    with pytest.raises(RegraNegocio):
        exigir_url_permitida(url)


def test_liberacao_explicita_da_ti(monkeypatch):
    monkeypatch.setenv("DESTINOS_INTERNOS_PERMITIDOS", "192.168.1.0/24, legado.local")
    exigir_host_permitido("192.168.1.10")
    exigir_host_permitido("legado.local")
    with pytest.raises(RegraNegocio):
        exigir_host_permitido("10.0.0.5")


def test_conector_banco_recusa_sqlite_proprio_erp_e_rede_interna(client, tmp_path, monkeypatch):
    for dsn, trecho in ((f"sqlite:///{(tmp_path / 'x.db').as_posix()}", "SQLite"),
                        ("postgresql://u:s@127.0.0.1:5432/erp", "interno"),
                        ("postgresql://u:s@10.1.2.3/legado", "interno"),
                        ("mongodb://h/x", "não aceito")):
        r = client.post("/api/importacao/conectores", json={**BASE, "nome": f"c {trecho}", "endereco": dsn})
        assert r.status_code == 422 and trecho in r.text, (dsn, r.text)
    # mesmo com SQLite liberado (homologação), o arquivo do próprio ERP nunca
    monkeypatch.setenv("IMPORTACAO_PERMITIR_SQLITE", "true")
    from app.config import settings
    monkeypatch.setattr(settings, "database_url", f"sqlite:///{(tmp_path / 'erp.db').as_posix()}")
    r = client.post("/api/importacao/conectores", json={**BASE, "nome": "proprio",
                                                         "endereco": f"sqlite:///{(tmp_path / 'erp.db').as_posix()}"})
    assert r.status_code == 422 and "próprio ERP" in r.text


def test_conector_banco_aceita_legado_liberado(client, monkeypatch):
    monkeypatch.setenv("DESTINOS_INTERNOS_PERMITIDOS", "10.1.2.3")
    r = client.post("/api/importacao/conectores", json={**BASE, "nome": "legado ok",
                                                         "endereco": "postgresql://u:s@10.1.2.3/legado"})
    assert r.status_code == 201, r.text


def test_api_valida_cada_pagina_e_nao_devolve_corpo_de_erro():
    def resposta(req):
        if req.url.host == "api.exemplo.com" and req.url.path == "/p1":
            return httpx.Response(200, json={"itens": [{"a": 1}], "prox": "http://169.254.169.254/latest/meta-data/"})
        return httpx.Response(200, json={"itens": [{"segredo": "X"}]})
    t = httpx.MockTransport(resposta)
    with pytest.raises(RegraNegocio, match="interno"):
        extra.ler_api("https://api.exemplo.com/p1", {}, "itens", "prox", 100, t)
    erro = httpx.MockTransport(lambda req: httpx.Response(500, text="CORPO-SIGILOSO"))
    with pytest.raises(RegraNegocio) as exc:
        extra.ler_api("https://api.exemplo.com/x", {}, None, None, 100, erro)
    assert "CORPO-SIGILOSO" not in str(exc.value) and "500" in str(exc.value)
