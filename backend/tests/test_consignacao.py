"""Consignação enviada (remessa 5917, retorno 1918, faturamento do vendido 5114, saldo por parceiro) e recebida
(entrada 1917 fora do estoque valorizado, compra 1113 que entra no estoque com título, uso e devolução 5918)."""
from datetime import datetime

from app.modules.fiscal.nfe import montar_chave
from tests.test_portais import _comprar, _erro, _id, _ok, _parceiro

BETA = "12345678000195"


def _local(client):
    return next(x["id"] for x in client.get("/api/estoque/locais").json() if x["codigo"] == "01")


def _saldo(client, produto, local):
    linhas = client.get("/api/estoque/saldos").json()
    linhas = linhas if isinstance(linhas, list) else linhas.get("linhas", [])
    return sum(float(x["quantidade"]) for x in linhas if x["produto_id"] == produto and x["local_id"] == local)


def _doc(cnpj, numero):
    return {"numero": numero, "serie": "1", "chave_acesso": montar_chave("SP", datetime.now(), cnpj, "55", "1", numero)}


def _cfops(client, movimento_id):
    return {i["cfop"] for i in _ok(client.get(f"/api/movimentos/{movimento_id}"))["itens"]}


def test_consignacao_enviada_remessa_retorno_faturamento_e_saldo(client):
    _comprar(client)
    alfa = _parceiro(client, "Construtora Alfa Ltda")
    cimento = _id(client, "/api/cadastros/produtos", "codigo", "1001")
    local = _local(client)
    cond = _id(client, "/api/cadastros/condicoes-pagamento", "codigo", "003")
    _erro(client.post("/api/estoque/consignacoes", json={
        "tipo": "ENVIADA", "parceiro_id": _parceiro(client, "Distribuidora Beta Ltda"), "local_id": local,
        "itens": [{"produto_id": cimento, "quantidade": 20, "preco_unitario": 45}]}), "para um cliente")
    c = _ok(client.post("/api/estoque/consignacoes", json={
        "tipo": "ENVIADA", "parceiro_id": alfa, "local_id": local, "condicao_pagamento_id": cond,
        "itens": [{"produto_id": cimento, "quantidade": 20, "preco_unitario": 45}]}), 201)
    remessa = c["eventos"][0]
    assert remessa["operacao"] == "REMESSA" and _cfops(client, remessa["movimento_id"]) == {"5917"}
    terceiros = next(x["id"] for x in client.get("/api/estoque/locais").json() if x["codigo"] == "CSG-TERC")
    assert _saldo(client, cimento, local) == 480 and _saldo(client, cimento, terceiros) == 20  # continua nosso
    item = c["itens"][0]["id"]

    _erro(client.post(f"/api/estoque/consignacoes/{c['id']}/retorno", json={
        "itens": [{"item_id": item, "quantidade": 30}]}), "excede o saldo")
    c = _ok(client.post(f"/api/estoque/consignacoes/{c['id']}/retorno", json={
        "itens": [{"item_id": item, "quantidade": 5}]}))
    assert _cfops(client, c["eventos"][-1]["movimento_id"]) == {"1918"}
    assert _saldo(client, cimento, local) == 485 and _saldo(client, cimento, terceiros) == 15

    c = _ok(client.post(f"/api/estoque/consignacoes/{c['id']}/faturamento", json={
        "itens": [{"item_id": item, "quantidade": 10}]}))
    venda = c["eventos"][-1]
    assert venda["operacao"] == "VENDA" and venda["valor"] == 450 and _cfops(client, venda["movimento_id"]) == {"5114"}
    assert _saldo(client, cimento, terceiros) == 5
    titulos = [t for t in client.get("/api/financeiro/titulos?tipo=RECEBER").json() if t["parceiro_id"] == alfa]
    assert sum(t["valor"] for t in titulos) == 450
    saldos = _ok(client.get("/api/estoque/consignacoes/saldos?tipo=ENVIADA"))
    assert [(s["parceiro_id"], s["quantidade"], s["valor"]) for s in saldos] == [(alfa, 5, 225)]
    assert c["status"] == "ABERTA" and c["itens"][0]["saldo"] == 5


def test_consignacao_recebida_fora_do_estoque_ate_a_compra(client):
    beta = _parceiro(client, "Distribuidora Beta Ltda")
    produto = _id(client, "/api/cadastros/produtos", "codigo", "1002")
    local = _local(client)
    cond = _id(client, "/api/cadastros/condicoes-pagamento", "codigo", "003")
    antes = _saldo(client, produto, local)
    _erro(client.post("/api/estoque/consignacoes", json={
        "tipo": "RECEBIDA", "parceiro_id": beta, "local_id": local, "condicao_pagamento_id": cond,
        "itens": [{"produto_id": produto, "quantidade": 50, "preco_unitario": 10}]}), "consignante")
    c = _ok(client.post("/api/estoque/consignacoes", json={
        "tipo": "RECEBIDA", "parceiro_id": beta, "local_id": local, "condicao_pagamento_id": cond,
        "documento": _doc(BETA, 900), "itens": [{"produto_id": produto, "quantidade": 50, "preco_unitario": 10}]}), 201)
    assert _cfops(client, c["eventos"][0]["movimento_id"]) == {"1917"}
    assert _saldo(client, produto, local) == antes  # estoque de terceiro não entra no valorizado
    item = c["itens"][0]["id"]

    c = _ok(client.post(f"/api/estoque/consignacoes/{c['id']}/compra", json={
        "itens": [{"item_id": item, "quantidade": 10}], "documento": _doc(BETA, 901)}))
    compra = c["eventos"][-1]
    assert compra["operacao"] == "COMPRA" and _cfops(client, compra["movimento_id"]) == {"1113"}
    assert _saldo(client, produto, local) == antes + 10
    pagar = [t for t in client.get("/api/financeiro/titulos?tipo=PAGAR").json() if t["parceiro_id"] == beta]
    assert sum(t["valor"] for t in pagar) == 100
    # uso: a compra entra e já sai como consumo
    c = _ok(client.post(f"/api/estoque/consignacoes/{c['id']}/compra", json={
        "itens": [{"item_id": item, "quantidade": 5}], "documento": _doc(BETA, 902), "consumir": True}))
    assert c["eventos"][-1]["operacao"] == "CONSUMO" and _saldo(client, produto, local) == antes + 10
    c = _ok(client.post(f"/api/estoque/consignacoes/{c['id']}/devolucao", json={
        "itens": [{"item_id": item, "quantidade": 35}]}))
    assert _cfops(client, c["eventos"][-1]["movimento_id"]) == {"5918"} and c["status"] == "ENCERRADA"
    _erro(client.post(f"/api/estoque/consignacoes/{c['id']}/devolucao", json={
        "itens": [{"item_id": item, "quantidade": 1}]}), "encerrada")
    assert _ok(client.get("/api/estoque/consignacoes/saldos?tipo=RECEBIDA")) == []
