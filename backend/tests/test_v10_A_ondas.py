"""V10 pacote A — AUT-024 e V10-EST-04: onda de separação, tarefas por operador e dupla conferência."""
from datetime import date, timedelta

from tests.test_estoque_wms import _endereco, _entrar, _erro, _id, _local, _ok, _produto
from tests.test_estoque_wms import _tipo


def _pedido(client, produto, qtd):
    alfa = _id(client, "/api/cadastros/parceiros", "nome", "Construtora Alfa Ltda")
    return _ok(client.post("/api/movimentos", json={
        "tipo_id": _tipo(client, "2.1.01"), "parceiro_id": alfa,
        "condicao_pagamento_id": _id(client, "/api/cadastros/condicoes-pagamento", "codigo", "002"),
        "itens": [{"produto_id": produto, "quantidade": qtd, "preco_unitario": 30}]}), 201)


def test_onda_deixa_pedido_sem_saldo_fora_e_distribui_tarefas(client):
    produto, local = _produto(client, "1002"), _local(client)
    _endereco(client, local, "W")
    _entrar(client, produto, 10)
    p1, p2 = _pedido(client, produto, 6), _pedido(client, produto, 6)
    amanha = str(date.today() + timedelta(days=1))
    _erro(client.post("/api/estoque/ondas", json={"rota": "Zona Sul", "data_entrega": str(date.today() - timedelta(days=1)),
                                                  "movimento_ids": [p1["id"]]}), "passado")
    o = _ok(client.post("/api/estoque/ondas", json={"rota": "Zona Sul", "data_entrega": amanha,
                                                    "movimento_ids": [p1["id"], p2["id"]]}), 201)
    assert len(o["separacoes"]) == 1 and len(o["pedidos_fora"]) == 1 and "Sem saldo" in o["pedidos_fora"][0]["motivo"]
    d = _ok(client.post(f"/api/estoque/ondas/{o['id']}/distribuir", json={"operadores": [1]}))
    assert d["status"] == "DISTRIBUIDA" and d["tarefas"]
    _erro(client.post(f"/api/estoque/ondas/{o['id']}/distribuir", json={"operadores": [1]}), "já distribuída")
    _erro(client.post(f"/api/estoque/ondas/tarefas/{d['tarefas'][0]['id']}/coletar", json={
        "endereco_lido": "ZZ", "produto_lido": "1002", "quantidade": 1}), "")
