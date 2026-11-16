"""V10 pacote D: reivindicar tarefa atribuída a perfil (MEU-T02)."""
from test_workflow import _abrir, _perfil_aprovador, _processo, _token, _usuario


def test_reivindicar_tarefa_de_perfil(client):
    perfil = _perfil_aprovador(client, "FINPERF")
    _usuario(client, "Ana Fin", "ana.fin@erp.local", perfil)
    _usuario(client, "Beto Fin", "beto.fin@erp.local", perfil)
    _usuario(client, "Caio Sem", "caio.sem@erp.local")  # outro perfil
    _processo(client, [{"sequencia": 1, "descricao": "Financeiro", "perfil_id": perfil, "valor_minimo": 0}])
    inst_id = _abrir(client, 201, 100, solicitante_id=1)
    ana, beto, caio = (_token(client, f"{n}@erp.local") for n in ("ana.fin", "beto.fin", "caio.sem"))
    tarefa = client.get(f"/api/workflow/instancias/{inst_id}").json()["tarefas"][0]["id"]
    # quem não tem o perfil: 422; os dois do perfil veem a tarefa na fila
    assert client.post(f"/api/workflow/tarefas/{tarefa}/reivindicar", headers=caio).status_code == 422
    assert len(client.get("/api/workflow/tarefas", headers=beto).json()) == 1
    # Ana reivindica; Beto chega depois (409) e a tarefa some da fila dele
    assert client.post(f"/api/workflow/tarefas/{tarefa}/reivindicar", headers=ana).status_code == 200
    assert client.post(f"/api/workflow/tarefas/{tarefa}/reivindicar", headers=beto).status_code == 409
    assert client.get("/api/workflow/tarefas", headers=beto).json() == []
    assert len(client.get("/api/workflow/tarefas", headers=ana).json()) == 1
    assert client.post(f"/api/workflow/tarefas/{tarefa}/decidir", json={"decisao": "APROVAR"}, headers=beto).status_code == 422
    # só quem reivindicou devolve à fila; depois Beto assume e decide
    assert client.post(f"/api/workflow/tarefas/{tarefa}/liberar", headers=beto).status_code == 422
    assert client.post(f"/api/workflow/tarefas/{tarefa}/liberar", headers=ana).status_code == 200
    assert client.post(f"/api/workflow/tarefas/{tarefa}/reivindicar", headers=beto).status_code == 200
    r = client.post(f"/api/workflow/tarefas/{tarefa}/decidir", json={"decisao": "APROVAR"}, headers=beto)
    assert r.status_code == 200 and r.json()["estado"] == "APROVADA"
    ev = [e["acao"] for e in client.get(f"/api/workflow/instancias/{inst_id}").json()["eventos"]]
    assert ev.count("REIVINDICAR") == 2 and "LIBERAR" in ev
