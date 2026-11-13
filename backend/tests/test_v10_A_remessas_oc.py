"""V10 pacote A — V10-CPR-03: confirmação por linha, remessas parciais e ETA com fonte."""
from datetime import timedelta

from tests.test_compras_p2p import HOJE, _erro, _oc_simples, _ok, _produto


def test_remessas_somam_limite_e_eta_sem_fonte_nao_e_firme(client):
    _, oc = _oc_simples(client, _produto(client), quantidade=100, preco=30)
    item = oc["itens"][0]["id"]
    base = f"/api/compras/ordens/{oc['id']}"
    _erro(client.post(f"{base}/confirmacao-linhas", json={"linhas": [
        {"item_id": item, "quantidade": 150, "data": str(HOJE + timedelta(days=5))}]}), "maior que a pedida")
    r = _ok(client.post(f"{base}/confirmacao-linhas", json={"linhas": [
        {"item_id": item, "quantidade": 80, "data": str(HOJE + timedelta(days=5)), "fonte": "FORNECEDOR"}]}))
    assert r[0]["confirmada"] == 80
    _ok(client.post(f"{base}/remessas", json={"item_id": item, "quantidade": 50, "eta": str(HOJE + timedelta(days=6))}), 201)
    r = _ok(client.post(f"{base}/remessas", json={"item_id": item, "quantidade": 30, "eta": str(HOJE + timedelta(days=9)),
                                                  "fonte": "transportadora"}), 201)
    assert r[0]["em_remessas"] == 80
    assert [x["firme"] for x in r[0]["remessas"]] == [False, True]  # sem fonte = estimada, não firme
    _erro(client.post(f"{base}/remessas", json={"item_id": item, "quantidade": 1, "eta": str(HOJE + timedelta(days=9))}),
          "passam da quantidade confirmada")
    _erro(client.post(f"{base}/remessas", json={"item_id": item, "quantidade": 1, "eta": str(HOJE), "fonte": "xx"}),
          "fonte")
