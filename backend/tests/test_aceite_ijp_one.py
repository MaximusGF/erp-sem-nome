"""Testes de aceite do backlog IJP One que não tinham caso próprio (TEST-BANK-002)."""
from tests.test_bancario import _convenio, _favorecido, _lote, _retorno_cnab, _titulo
from tests.apoio_segregacao import segundo_aprovador


def test_bank_002_resultado_desconhecido_nao_reenvia_as_cegas(client):
    convenio = _convenio(client)
    titulo = _titulo(client, 650, "BAN-UNK")
    lote = _lote(client, convenio, _favorecido(client), titulo)
    client.post(f"/api/bancario/lotes/{lote['id']}/autorizar", headers=segundo_aprovador(client))
    remessa = client.post(f"/api/bancario/lotes/{lote['id']}/remessa").json()
    client.post(f"/api/bancario/remessas/{remessa['id']}/transmitir")
    client.post("/api/bancario/retornos", data={"convenio_id": convenio["id"]},
                files={"arquivo": ("r.ret", _retorno_cnab(client, remessa["id"], "ZZ").encode("latin-1"))})
    ordem = client.get(f"/api/bancario/ordens?lote_id={lote['id']}").json()[0]
    assert ordem["estado"] == "RESULTADO_DESCONHECIDO"
    assert client.get(f"/api/financeiro/titulos/{titulo['id']}").json()["status"] == "ABERTO"  # nada baixado
    assert client.post(f"/api/bancario/ordens/{ordem['id']}/reprocessar", json={}).status_code == 422  # não reenvia às cegas
    assert client.post(f"/api/bancario/remessas/{remessa['id']}/transmitir").status_code == 422
    assert client.post(f"/api/bancario/ordens/{ordem['id']}/consultar").status_code in (200, 422)  # o caminho é consultar o banco
