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


def test_aviso_de_embarque_cria_remessa_sozinho_e_uma_vez_so(client):
    """V10-CPR-03: o ASN do portal gera a remessa firme da OC; reprocessar o evento não duplica."""
    from sqlalchemy import select
    from app.database import SessionLocal
    from app.modules.compras.remessas_v10 import RemessaOC, remessas_do_aviso
    from tests.test_portais import (HOJE as H, _conta, _erro as e2, _id, _oc, _ok as ok2, _parceiro)
    beta = _parceiro(client, "Distribuidora Beta Ltda")
    produto = _id(client, "/api/cadastros/produtos", "codigo", "1001")
    cond = _id(client, "/api/cadastros/condicoes-pagamento", "codigo", "003")
    local = next(l["id"] for l in client.get("/api/estoque/locais").json() if l["codigo"] == "01")
    _, h = _conta(client, "FORNECEDOR", beta, "vendas@beta.com.br", "Vendas Beta")
    oc = _oc(client, produto, beta, cond, local)
    ok2(client.post(f"/api/portal-fornecedor/pedidos/{oc['id']}/confirmar", headers=h, json={
        "confirmada": True, "data_prometida": str(H + timedelta(days=5)), "responsavel": "Ana"}))
    aviso = {"data_expedicao": str(H), "previsao_chegada": str(H + timedelta(days=3)), "transportadora": "Rápido",
             "volumes": 1, "peso_bruto": 50}
    ok2(client.post(f"/api/portal-fornecedor/pedidos/{oc['id']}/embarques", headers=h, json=aviso), 201)
    r = ok2(client.get(f"/api/compras/ordens/{oc['id']}/linhas"))
    rem = r[0]["remessas"]
    assert len(rem) == 1 and rem[0]["firme"] and rem[0]["fonte"] == "TRANSPORTADORA" and rem[0]["aviso_id"]
    assert rem[0]["eta"] == str(H + timedelta(days=3))
    with SessionLocal() as db:  # idempotente: nada novo para o mesmo aviso
        assert remessas_do_aviso(db, rem[0]["aviso_id"]) == 0
        assert len(db.scalars(select(RemessaOC)).all()) == 1
