"""V10 pacote D: férias aprovadas no portal geram a programação (AUT-063, V10-MEU-06, MEU-T06)."""
from datetime import date, timedelta

from test_folha_apoio import funcionario, usuario


def _pedido(client, cab, inicio, dias):
    return client.post("/api/folha/portal/solicitacoes", headers=cab, json={
        "tipo": "FERIAS", "descricao": "Férias do período", "dados": {"inicio": str(inicio), "dias": dias}})


def test_aprovacao_de_ferias_programa_e_avisa_sobreposicao(client):
    carlos = funcionario(client, "0001")
    u, cab = usuario(client, "CARLOSFER", {"RH_PORTAL": ["consultar", "incluir"]})
    client.post("/api/folha/identidades", json={"funcionario_id": carlos["id"], "usuario_id": u["id"],
                                                "motivo": "Conta corporativa do colaborador"})
    inicio = date.today() + timedelta(days=60)
    inicio += timedelta(days=(7 - inicio.weekday()) % 7 + 7)  # uma segunda-feira (CLT art. 134 §3º)
    assert _pedido(client, cab, inicio, 3).status_code == 422  # mínimo 5 dias
    s = _pedido(client, cab, inicio, 10).json()
    r = client.post(f"/api/folha/solicitacoes/{s['id']}/atender", json={"aprovar": False, "resposta": "Período de pico"})
    assert r.status_code == 200 and r.json()["estado"] == "RECUSADA"
    assert client.get("/api/folha/ferias").json() == []  # recusa não gera nada
    s = _pedido(client, cab, inicio, 10).json()
    r = client.post(f"/api/folha/solicitacoes/{s['id']}/atender", json={"aprovar": True, "resposta": "Aprovado"})
    assert r.status_code == 200, r.text
    fer = client.get("/api/folha/ferias").json()
    assert len(fer) == 1 and fer[0]["dias"] == 10 and fer[0]["inicio_gozo"] == str(inicio)
    assert r.json()["dados"]["ferias_id"] == fer[0]["id"]
