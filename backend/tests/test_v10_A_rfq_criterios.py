"""V10 pacote A — V10-CPR-01: versão de critérios da RFQ e plano da categoria."""
from datetime import timedelta

from app.database import SessionLocal
from app.modules.compras.models_p2p import CategoriaCompra
from tests.test_compras_p2p import (AMANHA, HOJE, _cond, _erro, _fornecedor, _novo_fornecedor, _ok, _produto,
                                    _requisicao)


def test_alterar_especificacao_versiona_e_invalida_propostas(client):
    produto, beta, cond = _produto(client), _fornecedor(client), _cond(client)
    gama = _novo_fornecedor(client)
    req = _requisicao(client, produto)
    rfq = _ok(client.post("/api/compras/rfqs", json={
        "requisicao_id": req["id"], "prazo_resposta": str(AMANHA), "especificacao_tecnica": "Conforme norma",
        "fornecedores": [beta, gama], "emails": {str(beta): "a@beta.com.br", str(gama): "a@gama.com.br"}}), 201)
    _erro(client.post(f"/api/compras/rfqs/{rfq['id']}/criterios", json={
        "motivo": "Mudou a norma aplicável", "especificacao_tecnica": "Norma nova"}), "enviada")
    _ok(client.post(f"/api/compras/rfqs/{rfq['id']}/enviar"))
    _ok(client.post(f"/api/compras/rfqs/{rfq['id']}/propostas", json={
        "fornecedor_id": beta, "condicao_pagamento_id": cond, "forma_pagamento": "Boleto", "prazo_entrega_dias": 5,
        "validade": str(AMANHA), "itens": [{"requisicao_item_id": rfq["itens"][0]["id"], "preco_unitario": 25}]}), 201)
    _erro(client.post(f"/api/compras/rfqs/{rfq['id']}/criterios", json={
        "motivo": "Pesos errados", "peso_preco": 50}), "somar 100")
    r = _ok(client.post(f"/api/compras/rfqs/{rfq['id']}/criterios", json={
        "motivo": "Mudou a norma aplicável", "especificacao_tecnica": "Norma nova"}))
    assert r["criteria_version"] == 2
    h = _ok(client.get(f"/api/compras/rfqs/{rfq['id']}/criterios"))
    assert h["atual"] == 2 and h["historico"][0]["propostas_invalidadas"] == 1
    m = _ok(client.get(f"/api/compras/rfqs/{rfq['id']}/mapa"))
    assert not m["propostas"]


def test_categoria_com_revisao_vencida_aparece_no_painel(client):
    cat = _ok(client.post("/api/compras/categorias", json={"codigo": "REV", "nome": "Revisão"}), 201)
    _erro(client.post(f"/api/compras/categorias/{cat['id']}/revisar"), "plano")
    p = _ok(client.put(f"/api/compras/categorias/{cat['id']}/plano", json={
        "risco": "ALTO", "tipo_estrategia": "GARGALO", "revisao_dias": 90}))
    assert not p["vencida"]
    with SessionLocal() as db:
        db.get(CategoriaCompra, cat["id"]).ultima_revisao = HOJE - timedelta(days=200)
        db.commit()
    assert [c["id"] for c in _ok(client.get("/api/compras/categorias-revisoes-vencidas"))] == [cat["id"]]
    assert not _ok(client.post(f"/api/compras/categorias/{cat['id']}/revisar"))["vencida"]
