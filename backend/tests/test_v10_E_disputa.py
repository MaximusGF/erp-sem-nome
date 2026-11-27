"""V10-FIN-04 — título em disputa sai da régua e fica sem encargos até a decisão."""
from datetime import date, timedelta

from test_tesouraria import _parceiro, _titulo  # noqa: F401

HOJE = date.today()


def _regua(client):
    r = client.post("/api/tesouraria/reguas", json={"descricao": "Régua", "etapas": [
        {"dias": 1, "acao": "EMAIL", "mensagem": "{cliente}, {documento} venceu"}]})
    assert r.status_code == 201, r.text


def test_disputa_suspende_regua_e_retoma_na_decisao(client):
    _parceiro(client, "RECEBER")
    t = _titulo(client, valor=900, numero="DP-1", vencimento=HOJE - timedelta(days=3),
                emissao=str(HOJE - timedelta(days=40)))
    _regua(client)
    admin = next(u["id"] for u in client.get("/api/bi/usuarios").json() if u["email"] == "admin@erp.local")
    assert client.post(f"/api/tesouraria/titulos/{t['id']}/disputa", json={"motivo": "", "responsavel_id": admin}
                       ).status_code == 422
    r = client.post(f"/api/tesouraria/titulos/{t['id']}/disputa", json={"motivo": "Cliente contesta a entrega",
                                                                       "responsavel_id": admin})
    assert r.status_code == 201, r.text
    assert client.post(f"/api/tesouraria/titulos/{t['id']}/disputa", json={"motivo": "x y z",
                                                                          "responsavel_id": admin}).status_code == 422
    assert client.post(f"/api/tesouraria/reguas/executar?data={HOJE}").json() == {}  # fora da régua
    assert client.post(f"/api/tesouraria/titulos/{t['id']}/disputa/decidir",
                       json={"decisao": "TALVEZ", "observacao": "ok ok"}).status_code == 422
    d = client.post(f"/api/tesouraria/titulos/{t['id']}/disputa/decidir",
                    json={"decisao": "DESFAVORAVEL", "observacao": "Entrega comprovada"})
    assert d.status_code == 200 and d.json()["em_disputa"] is False
    assert client.post(f"/api/tesouraria/reguas/executar?data={HOJE}").json() == {"EMAIL": 1}  # régua retomada
    ficha = client.get(f"/api/financeiro/titulos/{t['id']}/ficha").json()
    descs = [o["descricao"] for o in ficha["cobranca"]["ocorrencias"]]
    assert any("Disputa aberta" in x for x in descs) and any("Disputa decidida" in x for x in descs)
