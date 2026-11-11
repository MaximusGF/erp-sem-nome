"""V10 pacote C: orçamento do CRM (AUT-007) e demais itens comerciais/serviços."""
from datetime import timedelta

from tests.test_comercial_crm import API, HOJE, _cliente, _cond, _politica, _produto, _vendedor


def _corpo(client, desconto, preco_tabela=None):
    item = {"produto_id": _produto(client), "quantidade": 20, "desconto_percentual": desconto}
    if preco_tabela is not None:
        item["preco_tabela"] = preco_tabela
    return {"cliente_id": _cliente(client), "vendedor_id": _vendedor(client), "condicao_pagamento_id": _cond(client),
            "validade": str(HOJE + timedelta(days=10)), "itens": [item]}


def test_preco_tabela_do_corpo_e_ignorado(client):
    _politica(client)
    r = client.post(f"{API}/orcamentos", json=_corpo(client, 12, preco_tabela=1))
    assert r.status_code == 201, r.text
    o = r.json()
    it = o["itens"][0]
    assert float(it["preco_tabela"]) == 42.9           # preço vigente, não o 1 enviado
    assert o["nivel_alcada"] == 1 and it["situacao_desconto"] == "ALCADA"
    assert o["valor_total"] == round(20 * round(42.90 * 0.88, 4), 2)


def test_desconto_acima_do_maximo_continua_bloqueado_com_preco_rebaixado(client):
    _politica(client)
    r = client.post(f"{API}/orcamentos", json=_corpo(client, 25, preco_tabela=0.01))
    assert r.status_code == 422


def test_aceitar_e_converter_recusam_preco_adulterado(client):
    _politica(client)
    o = client.post(f"{API}/orcamentos", json=_corpo(client, 3)).json()
    assert client.post(f"{API}/orcamentos/{o['id']}/enviar").json()["estado"] == "ENVIADO"
    from app.database import SessionLocal
    from app.modules.comercial.models import OrcamentoItem
    with SessionLocal() as db:
        db.query(OrcamentoItem).filter(OrcamentoItem.orcamento_id == o["id"]).update({"preco_tabela": 1})
        db.commit()
    r = client.post(f"{API}/orcamentos/{o['id']}/aceitar")
    assert r.status_code == 422 and "vigente" in r.json()["detail"]
