"""Pedido ao fornecedor pela formalização: no ERP vira uma OC real pelo Compras, ligada de volta à formalização."""
from datetime import date, timedelta

from tests.test_formalizacao import _planejado_ate_assinatura

HOJE = date.today()


def _fornecedor(client) -> int:
    return next(p["id"] for p in client.get("/api/cadastros/parceiros?eh_fornecedor=true").json()
                if p["cpf_cnpj"] == "12345678000195")


def _liberada(client):
    f_id, _ = _planejado_ate_assinatura(client)
    client.post(f"/api/comercial/formalizacoes/{f_id}/aprovar-financeira", json={"entrada_confirmada": True})
    client.post(f"/api/comercial/formalizacoes/{f_id}/contrato", json={"numero": "CT-BON-90", "sistema_dono": "ERP"})
    client.post(f"/api/comercial/formalizacoes/{f_id}/assinar", json={})
    revisoes = client.get(f"/api/comercial/formalizacoes/{f_id}/revisoes").json()
    client.post(f"/api/comercial/revisoes/{revisoes[0]['id']}/concluir", json={"situacao": "APROVADA"})
    r = client.post(f"/api/comercial/formalizacoes/{f_id}/liberar-producao")
    assert r.status_code == 200 and r.json()["formalizacao"]["estado"] == "LIBERADA", r.text
    return f_id


def test_pedido_ao_fornecedor_no_erp_emite_oc_pelo_compras(client):
    f_id = _liberada(client)
    url = f"/api/comercial/formalizacoes/{f_id}/pedido-fornecedor"
    cond = next(c["id"] for c in client.get("/api/cadastros/condicoes-pagamento").json() if c["codigo"] == "003")
    previsao = str(HOJE + timedelta(days=40))
    # sem fornecedor ou sem condição, a OC não sai
    r = client.post(url, json={"item": 1, "quantidade": 1, "condicao_pagamento_id": cond})
    assert r.status_code == 422 and "fornecedor" in r.json()["detail"].lower()
    r = client.post(url, json={"item": 1, "quantidade": 1, "fornecedor_id": _fornecedor(client)})
    assert r.status_code == 422 and "condição de pagamento" in r.json()["detail"]
    # fora do ERP continua exigindo o número do pedido do outro sistema
    r = client.post(url, json={"item": 1, "quantidade": 1, "sistema_dono": "FOCCO"})
    assert r.status_code == 422 and "número do pedido" in r.json()["detail"]

    r = client.post(url, json={"item": 1, "quantidade": 1, "fornecedor_id": _fornecedor(client),
                               "condicao_pagamento_id": cond, "previsao": previsao})
    assert r.status_code == 200, r.text
    pedido = r.json()
    assert pedido["quantidade_comprada"] == 1 and pedido["ordem_compra_id"]

    oc = client.get(f"/api/compras/ordens/{pedido['ordem_compra_id']}").json()
    assert oc["fornecedor_id"] == _fornecedor(client) and oc["status"] == "EMITIDA"
    assert oc["valor_total"] == 22000 and oc["itens"][0]["quantidade"] == 1  # custo unitário do item
    assert oc["data_prometida"] == previsao
    req = client.get(f"/api/compras/requisicoes/{oc['requisicao_id']}").json()
    assert f"id {f_id}" in req["justificativa"] and req["aprovacoes"][0]["descricao"] == "Aprovada na origem"

    detalhe = client.get(f"/api/comercial/formalizacoes/{f_id}").json()
    assert detalhe["formalizacao"]["estado"] == "EM_SUPRIMENTOS"
    doc = next(d for d in detalhe["documentos"] if d["tipo"] == "PEDIDO_COMPRA")
    assert doc["sistema_dono"] == "ERP" and doc["registro_id"] == oc["id"] and doc["identificador"] == str(oc["numero"])
    # o item já foi todo pedido
    r = client.post(url, json={"item": 1, "quantidade": 1, "fornecedor_id": _fornecedor(client),
                               "condicao_pagamento_id": cond})
    assert r.status_code == 422 and "pendente de compra" in r.json()["detail"]

    # cancelada a venda, o Compras recebe a pendência de cancelar a OC
    cancelada = client.post(f"/api/comercial/formalizacoes/{f_id}/cancelar", json={
        "motivo": "Cliente desistiu da compra", "autorizacao": "Diretoria comercial"}).json()
    assert any(p["tipo"] == "CANCELAR_OC" and str(oc["numero"]) in p["descricao"] for p in cancelada["pendencias"])
