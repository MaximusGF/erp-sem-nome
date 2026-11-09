"""CEP consultado pelo servidor (o navegador não pode chamar o ViaCEP por causa da Content-Security-Policy)."""
import httpx
import pytest

from app.modules.cadastros import cep as mod


@pytest.fixture(autouse=True)
def _limpar():
    mod._CACHE.clear()
    mod._POR_IP.clear()
    yield
    mod._CACHE.clear()


def _falha(_cep):
    raise httpx.ConnectError("sem rede")


def test_cep_preenche_endereco_e_ibge(client, monkeypatch):
    monkeypatch.setattr(mod, "FONTES", (lambda c: {"cep": c, "logradouro": "Rua Teste", "bairro": "Ponta Negra",
                                                   "cidade": "Manaus", "uf": "AM", "codigo_ibge": "1302603",
                                                   "complemento": "", "fonte": "ViaCEP"},))
    r = client.get("/api/publico/cep/69.057-080", headers={"Authorization": ""})
    assert r.status_code == 200, r.text
    assert r.json()["cidade"] == "Manaus" and r.json()["uf"] == "AM" and r.json()["codigo_ibge"] == "1302603"


def test_reserva_quando_a_primeira_fonte_cai_e_cache(client, monkeypatch):
    chamadas = []

    def reserva(c):
        chamadas.append(c)
        return {"cep": c, "logradouro": "", "bairro": "", "cidade": "Manaus", "uf": "AM", "codigo_ibge": "",
                "complemento": "", "fonte": "BrasilAPI"}
    monkeypatch.setattr(mod, "FONTES", (_falha, reserva))
    assert client.get("/api/publico/cep/69057080").json()["fonte"] == "BrasilAPI"
    assert client.get("/api/publico/cep/69057080").status_code == 200
    assert len(chamadas) == 1  # a segunda veio do cache


def test_cep_inexistente_invalido_e_fora_do_ar(client, monkeypatch):
    monkeypatch.setattr(mod, "FONTES", (lambda c: None,))
    assert client.get("/api/publico/cep/00000000").status_code == 404
    assert client.get("/api/publico/cep/123").status_code == 422
    monkeypatch.setattr(mod, "FONTES", (_falha, _falha))
    assert client.get("/api/publico/cep/11111111").status_code == 503
