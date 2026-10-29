"""Checkout do portal do cliente (ERP-0296): Pix e boleto pela cobrança bancária, cartão no gateway (Mercado Pago e
Asaas) com webhook idempotente, e compensação do adiantamento nos títulos da NF quando o pedido é faturado."""
import hashlib
import hmac
import json

import httpx

from app.modules.portal_cliente import gateway as gw
from tests.test_portais import _comprar, _conta, _erro, _filial, _id, _ok, _parceiro

SEGREDO = "whsec-portal-123"


def _cliente(client):
    _comprar(client)
    alfa = _parceiro(client, "Construtora Alfa Ltda")
    _, h = _conta(client, "CLIENTE", alfa, "obras@alfa.com.br", "Compras Alfa")
    cimento = _id(client, "/api/cadastros/produtos", "codigo", "1001")
    _ok(client.post("/api/portal-cliente/carrinho/itens", headers=h, json={"produto_id": cimento, "quantidade": 10}), 201)
    return h


def _avista(client):
    return _id(client, "/api/cadastros/condicoes-pagamento", "codigo", "002")


def _banco(client):
    return _id(client, "/api/financeiro/contas", "descricao", "Banco do Brasil")


def _convenio(client, chave_pix="11222333000181"):
    return _ok(client.post("/api/cobranca/convenios", json={
        "filial_id": _filial(client), "conta_bancaria_id": _banco(client), "codigo": "BB-WEB", "descricao": "BB web",
        "codigo_banco": "001", "agencia": "1234", "conta": "56789", "carteira": "17", "convenio_banco": "1234567",
        "chave_pix": chave_pix, "nome_recebedor": "EMPRESA DEMO", "cidade_recebedor": "SAO PAULO"}), 201)


def test_pix_no_checkout_baixa_o_adiantamento_e_compensa_a_nf(client):
    h = _cliente(client)
    meios = _ok(client.get("/api/portal-cliente/checkout/meios", headers=h))
    assert meios["cartao"] is False and meios["pix_imediato"] is False  # sem gateway nem convênio
    _erro(client.post("/api/portal-cliente/checkout", headers=h, json={
        "condicao_pagamento_id": _avista(client), "forma_pagamento": "CARTAO", "token_pagamento": "tok_abc123",
        "termos_aceitos": True}), "cartão indisponível")
    _convenio(client)
    assert _ok(client.get("/api/portal-cliente/checkout/meios", headers=h))["pix_imediato"] is True

    ped = _ok(client.post("/api/portal-cliente/checkout", headers=h, json={
        "condicao_pagamento_id": _avista(client), "forma_pagamento": "PIX", "termos_aceitos": True}), 201)
    pag = ped["pagamento"]
    assert pag["status"] == "PENDENTE" and pag["pix_copia_cola"].startswith("000201") and pag["valor"] == ped["valor_final"]
    tit = _ok(client.get(f"/api/financeiro/titulos/{pag['titulo_id']}"))
    assert tit["adiantamento"] is True and tit["prefixo"] == "PTL" and tit["valor"] == ped["valor_final"]
    assert any(t["id"] == tit["id"] for t in _ok(client.get("/api/portal-cliente/titulos", headers=h))["titulos"])
    assert _ok(client.get(f"/api/portal-cliente/pedidos/{ped['movimento_id']}", headers=h))["status_pagamento"] == \
        "AGUARDANDO_PAGAMENTO"

    # o PSP confirma o Pix (mesmo caminho do webhook): o adiantamento é baixado
    cob = _ok(client.get(f"/api/cobranca/pix?titulo_id={tit['id']}"))[0]
    _ok(client.post(f"/api/cobranca/pix/{cob['id']}/confirmar", json={"e2e_id": "E00000000202610290000PTL1",
                                                                       "valor": ped["valor_final"]}))
    assert _ok(client.get(f"/api/financeiro/titulos/{tit['id']}"))["status"] == "BAIXADO"
    assert _ok(client.get(f"/api/portal-cliente/pedidos/{ped['movimento_id']}", headers=h))["status_pagamento"] == "PAGO"
    # pedido pago não se cancela pelo portal
    _erro(client.post(f"/api/portal-cliente/pedidos/{ped['movimento_id']}/cancelar", headers=h,
                      json={"motivo": "Desisti da compra"}), "já pago")

    # faturado, o adiantamento compensa o título da NF
    _ok(client.post(f"/api/movimentos/{ped['movimento_id']}/aprovar"))
    nf = _ok(client.post(f"/api/movimentos/{ped['movimento_id']}/faturar"), 201)
    r = _ok(client.post(f"/api/portais/pagamentos/{pag['id']}/sincronizar"))
    assert r["status"] == "CONFIRMADO" and r["compensado_agora"] == nf["valor_total"]
    titulos_nf = [t for t in _ok(client.get("/api/portal-cliente/titulos?situacao=TODOS", headers=h))["titulos"]
                  if not t["adiantamento"]]
    assert titulos_nf and all(t["status"] == "BAIXADO" for t in titulos_nf)
    # de novo não compensa duas vezes
    assert _ok(client.post(f"/api/portais/pagamentos/{pag['id']}/sincronizar"))["compensado_agora"] == 0


def test_boleto_a_vista_sai_no_checkout_e_cancelar_retira_a_cobranca(client):
    h = _cliente(client)
    _convenio(client)
    ped = _ok(client.post("/api/portal-cliente/checkout", headers=h, json={
        "condicao_pagamento_id": _avista(client), "forma_pagamento": "BOLETO", "termos_aceitos": True}), 201)
    assert sum(c.isdigit() for c in ped["pagamento"]["linha_digitavel"]) == 47
    _ok(client.post(f"/api/portal-cliente/pedidos/{ped['movimento_id']}/cancelar", headers=h,
                    json={"motivo": "Comprei em duplicidade"}))
    pags = _ok(client.get("/api/portais/pagamentos"))
    assert pags[0]["status"] == "CANCELADO"
    assert _ok(client.get(f"/api/financeiro/titulos/{pags[0]['titulo_id']}"))["status"] == "CANCELADO"


def _mercado_pago(chamadas: list, status_criacao="in_process", status_consulta="approved"):
    def responder(req: httpx.Request) -> httpx.Response:
        corpo = json.loads(req.content) if req.content else None
        chamadas.append((req.method, req.url.path, corpo, req.headers.get("authorization"),
                         req.headers.get("x-idempotency-key")))
        if req.method == "POST" and req.url.path == "/v1/payments":
            return httpx.Response(201, json={"id": 991, "status": status_criacao, "status_detail": "pending_contingency",
                                             "transaction_amount": corpo["transaction_amount"],
                                             "payment_method_id": "visa", "card": {"last_four_digits": "4242"}})
        if req.method == "GET" and req.url.path == "/v1/payments/991":
            return httpx.Response(200, json={"id": 991, "status": status_consulta, "status_detail": "accredited",
                                             "authorization_code": "AUT77", "payment_method_id": "visa",
                                             "card": {"last_four_digits": "4242"}})
        return httpx.Response(404, json={"message": "not found"})
    return httpx.MockTransport(responder)


def _gateway(client, provedor, **extra):
    g = _ok(client.put("/api/portais/gateway", json={
        "provedor": provedor, "access_token": "TEST-token-secreto", "segredo_webhook": SEGREDO,
        "conta_bancaria_id": _banco(client), "chave_publica": "TEST-public", "parcelas_maximas": 6, **extra}))
    assert "TEST-token-secreto" not in json.dumps(g) and g["gateway"]["segredos_cadastrados"] == [
        "access_token", "segredo_webhook"]
    return g["gateway"]


def _assinatura(data_id: str, request_id: str, ts: str = "1730200000") -> str:
    manifesto = f"id:{data_id};request-id:{request_id};ts:{ts};"
    return f"ts={ts},v1=" + hmac.new(SEGREDO.encode(), manifesto.encode(), hashlib.sha256).hexdigest()


def test_cartao_mercado_pago_confirma_pelo_webhook_uma_vez(client):
    h = _cliente(client)
    g = _gateway(client, "MERCADO_PAGO")
    assert g["base_url"] == "https://api.mercadopago.com"
    chamadas = []
    gw.TRANSPORTES_TESTE[g["id"]] = _mercado_pago(chamadas)
    try:
        meios = _ok(client.get("/api/portal-cliente/checkout/meios", headers=h))
        assert meios["cartao"] is True and meios["chave_publica"] == "TEST-public"
        _erro(client.post("/api/portal-cliente/checkout", headers=h, json={
            "condicao_pagamento_id": _avista(client), "forma_pagamento": "CARTAO", "token_pagamento": "card_tok_1",
            "parcelas": 10, "termos_aceitos": True}), "parcelamento máximo")
        ped = _ok(client.post("/api/portal-cliente/checkout", headers=h, json={
            "condicao_pagamento_id": _avista(client), "forma_pagamento": "CARTAO", "token_pagamento": "card_tok_1",
            "bandeira": "visa", "parcelas": 3, "termos_aceitos": True}), 201)
        pag = ped["pagamento"]
        assert pag["status"] == "PENDENTE" and pag["cartao"]["id_externo"] == "991" and pag["cartao"]["final"] == "4242"
        metodo, caminho, corpo, auth, idem = chamadas[0]
        assert (metodo, caminho, auth) == ("POST", "/v1/payments", "Bearer TEST-token-secreto")
        assert corpo["token"] == "card_tok_1" and corpo["installments"] == 3 and idem == f"PTL-{ped['id']}"

        url = f"/api/portal-cliente/pagamentos/webhook/{g['id']}?data.id=991&type=payment"
        aviso = {"action": "payment.updated", "type": "payment", "data": {"id": "991"}}
        _erro(client.post(url, json=aviso, headers={"x-signature": "ts=1,v1=ruim", "x-request-id": "req-1"}),
              "assinatura do webhook inválida")
        assert _ok(client.get(f"/api/financeiro/titulos/{pag['titulo_id']}"))["status"] == "ABERTO"
        ok = {"x-signature": _assinatura("991", "req-1"), "x-request-id": "req-1"}
        r = _ok(client.post(url, json=aviso, headers=ok))
        assert r["resultado"] == "processado" and r["status"] == "CONFIRMADO"
        tit = _ok(client.get(f"/api/financeiro/titulos/{pag['titulo_id']}"))
        assert tit["status"] == "BAIXADO"
        # o mesmo aviso de novo não baixa outra vez
        assert _ok(client.post(url, json=aviso, headers=ok))["resultado"] == "já processado"
        assert _ok(client.get(f"/api/financeiro/titulos/{pag['titulo_id']}"))["valor_baixado"] == tit["valor"]
        assert _ok(client.get(f"/api/portal-cliente/pedidos/{ped['movimento_id']}", headers=h))["status_pagamento"] == "PAGO"
    finally:
        gw.TRANSPORTES_TESTE.pop(g["id"], None)


def _asaas(chamadas: list, status="CONFIRMED", recusar=False):
    def responder(req: httpx.Request) -> httpx.Response:
        corpo = json.loads(req.content) if req.content else None
        chamadas.append((req.method, req.url.path, corpo, req.headers.get("access_token")))
        if req.url.path.endswith("/customers") and req.method == "GET":
            return httpx.Response(200, json={"data": []})
        if req.url.path.endswith("/customers"):
            return httpx.Response(200, json={"id": "cus_000001"})
        if req.url.path.endswith("/payments") and req.method == "POST":
            if recusar:
                return httpx.Response(400, json={"errors": [{"code": "invalid_creditCard",
                                                             "description": "Transação não autorizada"}]})
            return httpx.Response(200, json={"id": "pay_123", "status": status, "value": corpo.get("value"),
                                             "creditCard": {"creditCardNumber": "1111", "creditCardBrand": "MASTERCARD"}})
        if req.url.path.endswith("/payments/pay_123"):
            return httpx.Response(200, json={"id": "pay_123", "status": "CONFIRMED"})
        return httpx.Response(404, json={})
    return httpx.MockTransport(responder)


def test_cartao_asaas_aprovado_na_hora_e_recusado_nao_gera_pedido(client):
    h = _cliente(client)
    g = _gateway(client, "ASAAS", base_url="https://api-sandbox.asaas.com/v3")
    chamadas = []
    gw.TRANSPORTES_TESTE[g["id"]] = _asaas(chamadas, recusar=True)
    try:
        base = {"condicao_pagamento_id": _avista(client), "forma_pagamento": "CARTAO", "token_pagamento": "tok-asaas",
                "termos_aceitos": True}
        _erro(client.post("/api/portal-cliente/checkout", headers=h, json=base), "Transação não autorizada")
        assert _ok(client.get("/api/portal-cliente/carrinho", headers=h))["itens"]  # nada foi gravado
        assert _ok(client.get("/api/portais/pagamentos")) == []

        gw.TRANSPORTES_TESTE[g["id"]] = _asaas(chamadas)
        ped = _ok(client.post("/api/portal-cliente/checkout", headers=h, json=base), 201)
        assert ped["pagamento"]["status"] == "CONFIRMADO" and ped["status_pagamento"] == "PAGO"
        criacao = next(c for c in chamadas if c[0] == "POST" and c[1].endswith("/payments") and c[2].get("value"))
        assert criacao[2]["billingType"] == "CREDIT_CARD" and criacao[2]["creditCardToken"] == "tok-asaas"
        assert criacao[3] == "TEST-token-secreto"
        assert _ok(client.get(f"/api/financeiro/titulos/{ped['pagamento']['titulo_id']}"))["status"] == "BAIXADO"
        # webhook do Asaas: token errado é recusado; certo, mas já confirmado, não repete a baixa
        url = f"/api/portal-cliente/pagamentos/webhook/{g['id']}"
        aviso = {"event": "PAYMENT_CONFIRMED", "payment": {"id": "pay_123"}}
        _erro(client.post(url, json=aviso, headers={"asaas-access-token": "outro"}), "token do webhook")
        assert _ok(client.post(url, json=aviso, headers={"asaas-access-token": SEGREDO}))["resultado"] == "já processado"
        _erro(client.post(url, json={"event": "PAYMENT_CONFIRMED", "payment": {"id": "pay_999"}},
                          headers={"asaas-access-token": SEGREDO}), "desconhecido")
    finally:
        gw.TRANSPORTES_TESTE.pop(g["id"], None)
