"""Conexão bancária por Open Finance via Pluggy (simulado com httpx.MockTransport): connect token → item →
contas → vínculo → sincronização do extrato; webhook com segredo; consentimento expirado; Pix iniciado pelo Open
Finance que baixa o título uma vez; desconexão."""
import json
from datetime import date, datetime, timedelta

import httpx

from app.modules.bancario import openfinance

HOJE = date.today()
SEGREDO = "of-webhook-segredo"


def _ok(r, status=200):
    assert r.status_code == status, r.text
    return r.json()


def _erro(r, trecho):
    assert r.status_code == 422, r.text
    assert trecho.lower() in str(r.json()["detail"]).lower(), r.json()["detail"]


def _pluggy(estado: dict, chamadas: list):
    def responder(req: httpx.Request) -> httpx.Response:
        corpo = json.loads(req.content) if req.content else None
        chamadas.append((req.method, req.url.path, corpo, req.headers.get("x-api-key")))
        p = req.url.path
        if p == "/auth":
            return httpx.Response(200, json={"apiKey": "api-key-1"})
        if req.headers.get("x-api-key") != "api-key-1":
            return httpx.Response(403, json={"message": "sem chave"})
        if p == "/connect_token":
            return httpx.Response(200, json={"accessToken": f"ct-{corpo.get('itemId') or 'novo'}"})
        if p == "/connectors":
            return httpx.Response(200, json={"results": [{"id": 201, "name": "Banco Sandbox OF", "type": "PERSONAL_BANK"}]})
        if p == "/items/item-1" and req.method == "GET":
            return httpx.Response(200, json={"id": "item-1", "status": estado["status"], "clientUserId": "erp-coligada-1",
                                             "connector": {"id": 201, "name": "Banco Sandbox OF",
                                                           "imageUrl": "https://cdn.pluggy.ai/assets/connector-icons/201.svg",
                                                           "primaryColor": "EF7D00"},
                                             "consentExpiresAt": estado["consentimento"]})
        if p == "/items/item-1" and req.method == "DELETE":
            return httpx.Response(200, json={"id": "item-1"})
        if p == "/items/item-x":
            return httpx.Response(200, json={"id": "item-x", "status": "UPDATED", "clientUserId": "erp-coligada-99",
                                             "connector": {"id": 9, "name": "Outro"}})
        if p == "/accounts":
            return httpx.Response(200, json={"results": [
                {"id": "acc-1", "name": "Conta corrente", "number": "1234-5", "subtype": "CHECKING_ACCOUNT", "balance": 1500},
                {"id": "acc-2", "name": "Poupança", "number": "1234-6", "subtype": "SAVINGS_ACCOUNT", "balance": 10}]})
        if p == "/transactions":
            return httpx.Response(200, json={"totalPages": 1, "results": [
                {"id": "tx-1", "date": f"{HOJE}T10:00:00Z", "amount": 250, "description": "PIX RECEBIDO", "type": "CREDIT"},
                {"id": "tx-2", "date": f"{HOJE}T11:00:00Z", "amount": 80, "description": "TARIFA", "type": "DEBIT"}]})
        if p == "/payments/recipients":
            return httpx.Response(201, json={"id": "rec-1"})
        if p == "/payments/requests" and req.method == "POST":
            return httpx.Response(201, json={"id": "pay-1", "paymentUrl": "https://pay.pluggy.ai/pay-1", "status": "CREATED"})
        if p == "/payments/requests/pay-1":
            return httpx.Response(200, json={"id": "pay-1", "status": estado["pagamento"]})
        return httpx.Response(404, json={"message": "rota desconhecida"})
    return httpx.MockTransport(responder)


def _contas(client):
    return {c["descricao"]: c["id"] for c in client.get("/api/financeiro/contas").json()}


def test_conexao_open_finance_do_consentimento_ao_extrato_e_ao_pix(client):
    estado = {"status": "UPDATED", "consentimento": (datetime.now() + timedelta(days=300)).isoformat() + "Z",
              "pagamento": "CREATED"}
    chamadas = []
    _erro(client.post("/api/bancario/open-finance/connect-token"), "configure o agregador")
    cfg = _ok(client.put("/api/bancario/open-finance/config", json={
        "client_id": "client-123", "client_secret": "secret-xyz", "segredo_webhook": SEGREDO,
        "connect_script_url": "https://cdn.pluggy.ai/pluggy-connect/v2/pluggy-connect.js"}))
    assert cfg["base_url"] == "https://api.pluggy.ai" and "secret-xyz" not in json.dumps(cfg)
    openfinance.TRANSPORTES_TESTE[cfg["id"]] = _pluggy(estado, chamadas)
    try:
        tok = _ok(client.post("/api/bancario/open-finance/connect-token"))
        assert tok["connect_token"] == "ct-novo" and tok["sandbox"] is True
        assert next(c for c in chamadas if c[1] == "/connect_token")[2]["options"]["clientUserId"] == "erp-coligada-1"
        assert _ok(client.get("/api/bancario/open-finance/conectores"))[0]["nome"] == "Banco Sandbox OF"

        # item de outra coligada é recusado; o nosso vira conexão com as contas do banco
        _erro(client.post("/api/bancario/open-finance/conexoes", json={"item_id": "item-x"}), "outra coligada")
        c = _ok(client.post("/api/bancario/open-finance/conexoes", json={"item_id": "item-1"}), 201)
        assert c["banco"] == "Banco Sandbox OF" and c["status"] == "CONECTADA" and c["consentimento_ate"]
        assert c["logo_url"].endswith("201.svg") and c["cor"] == "#EF7D00" and c["conectado_por"]
        acc1, acc2 = (next(x["id"] for x in c["contas"] if x["conta_externa"] == e) for e in ("acc-1", "acc-2"))
        bb = _contas(client)["Banco do Brasil"]
        _ok(client.post(f"/api/bancario/open-finance/contas/{acc1}/vincular", json={"conta_bancaria_id": bb}))
        _erro(client.post(f"/api/bancario/open-finance/contas/{acc2}/vincular", json={"conta_bancaria_id": bb}),
              "já está vinculada")

        r = _ok(client.post(f"/api/bancario/open-finance/conexoes/{c['id']}/sincronizar"))
        assert r["importadas"] == 2 and r["contas"] == 1

        # Pix pelo Open Finance: autoriza no banco; confirmado, baixa o título uma vez
        beta = next(p["id"] for p in client.get("/api/cadastros/parceiros?eh_fornecedor=true").json()
                    if p["cpf_cnpj"] == "12345678000195")
        tit = _ok(client.post("/api/financeiro/titulos", json={
            "tipo": "PAGAR", "numero": "OF-1", "parceiro_id": beta, "vencimento": str(HOJE + timedelta(days=5)),
            "valor": 300}), 201)
        pag = _ok(client.post("/api/bancario/open-finance/pagamentos", json={
            "conta_id": acc1, "titulo_id": tit["id"], "chave_pix": "12345678000195"}), 201)
        assert pag["url_autorizacao"] == "https://pay.pluggy.ai/pay-1" and pag["status"] == "PENDENTE"
        _erro(client.post("/api/bancario/open-finance/pagamentos", json={
            "conta_id": acc1, "titulo_id": tit["id"], "chave_pix": "12345678000195"}), "aguardando autorização")
        assert _ok(client.post(f"/api/bancario/open-finance/pagamentos/{pag['id']}/consultar"))["status"] == "PENDENTE"
        estado["pagamento"] = "COMPLETED"
        url_wh = f"/api/bancario/open-finance/webhook/{cfg['id']}"
        r = _ok(client.post(url_wh, headers={"X-Webhook-Secret": SEGREDO},
                            json={"event": "payment_request/updated", "paymentRequestId": "pay-1"}))
        assert r["status"] == "CONFIRMADO"
        assert _ok(client.get(f"/api/financeiro/titulos/{tit['id']}"))["status"] == "BAIXADO"
        assert _ok(client.post(f"/api/bancario/open-finance/pagamentos/{pag['id']}/consultar"))["status"] == "CONFIRMADO"
        assert _ok(client.get(f"/api/financeiro/titulos/{tit['id']}"))["valor_baixado"] == 300

        # webhook: segredo inválido não muda nada; erro de login e consentimento expirado bloqueiam a sincronização
        _erro(client.post(url_wh, headers={"X-Webhook-Secret": "errado"}, json={"event": "item/error", "itemId": "item-1"}),
              "segredo")
        r = _ok(client.post(url_wh, headers={"X-Webhook-Secret": SEGREDO},
                            json={"event": "item/error", "itemId": "item-1", "error": {"message": "Senha inválida"}}))
        assert r["status"] == "LOGIN_ERRO"
        _erro(client.post(f"/api/bancario/open-finance/conexoes/{c['id']}/sincronizar"), "reconecte")
        estado["consentimento"] = (datetime.now() - timedelta(days=1)).isoformat() + "Z"
        r = _ok(client.post(url_wh, headers={"X-Webhook-Secret": SEGREDO},
                            json={"event": "item/updated", "itemId": "item-1"}))
        assert r["status"] == "CONSENTIMENTO_EXPIRADO"
        _erro(client.post(f"/api/bancario/open-finance/conexoes/{c['id']}/sincronizar"), "expirado")
        # reconectar gera o token do mesmo item; desconectar apaga o item no agregador
        assert _ok(client.post(f"/api/bancario/open-finance/conexoes/{c['id']}/reconectar"))["connect_token"] == "ct-item-1"
        d = _ok(client.post(f"/api/bancario/open-finance/conexoes/{c['id']}/desconectar"))
        assert d["status"] == "DESCONECTADA" and not d["ativo"] and all(x["conta_bancaria_id"] is None for x in d["contas"])
        assert ("DELETE", "/items/item-1") in [(m, p) for m, p, *_ in chamadas]
    finally:
        openfinance.TRANSPORTES_TESTE.pop(cfg["id"], None)


def test_configurar_so_com_client_id_e_secret_usa_o_widget_oficial(client):
    """Para conectar como no app do banco basta o clientId e o clientSecret: o widget oficial vem preenchido e o
    webhook é opcional (sem ele os avisos são recusados e o status vem da sincronização)."""
    cfg = _ok(client.put("/api/bancario/open-finance/config", json={
        "ambiente": "SANDBOX", "client_id": "client-123", "client_secret": "secret-xyz", "ativo": True}))
    assert cfg["connect_script_url"] == openfinance.SCRIPT_CONNECT_PADRAO
    assert cfg["segredos_cadastrados"] == ["client_secret"]
    r = client.post(f"/api/bancario/open-finance/webhook/{cfg['id']}", json={"event": "item/updated", "itemId": "x"},
                    headers={"Authorization": "", "X-Webhook-Secret": ""})
    assert r.status_code in (401, 403, 422)


def test_conectar_banco_sem_preencher_nada(client, monkeypatch):
    """Conta Pluggy definida no servidor: a tela só tem "Conectar banco". O token leva a volta para o ERP depois do
    banco e o endereço do aviso; quando o banco confirma, o aviso registra a conexão sozinho."""
    from app.config import settings
    monkeypatch.setattr(settings, "pluggy_client_id", "client-env", raising=False)
    monkeypatch.setattr(settings, "pluggy_client_secret", "secret-env", raising=False)
    monkeypatch.setattr(settings, "pluggy_ambiente", "SANDBOX", raising=False)
    monkeypatch.setattr(settings, "url_publica", "https://erp.exemplo.com.br", raising=False)
    cfg = _ok(client.get("/api/bancario/open-finance/config"))
    assert cfg and cfg["ativo"] and cfg["origem"] == "AMBIENTE" and cfg["connect_script_url"] == openfinance.SCRIPT_CONNECT_PADRAO
    estado = {"status": "UPDATED", "consentimento": (datetime.now() + timedelta(days=300)).isoformat() + "Z", "pagamento": "CREATED"}
    chamadas = []
    openfinance.TRANSPORTES_TESTE[cfg["id"]] = _pluggy(estado, chamadas)
    try:
        tok = _ok(client.post("/api/bancario/open-finance/connect-token",
                              json={"retorno_url": "https://erp.exemplo.com.br/bancario/open-finance"}))
        opcoes = next(c for c in chamadas if c[1] == "/connect_token")[2]["options"]
        assert opcoes["oauthRedirectUri"] == "https://erp.exemplo.com.br/bancario/open-finance"
        assert opcoes["avoidDuplicates"] is True and tok["script_url"] == openfinance.SCRIPT_CONNECT_PADRAO
        aviso = opcoes["webhookUrl"]
        assert aviso.startswith(f"https://erp.exemplo.com.br/api/bancario/open-finance/webhook/{cfg['id']}?chave=")
        chave = aviso.split("chave=")[1]
        # chave errada não registra nada
        r = client.post(f"/api/bancario/open-finance/webhook/{cfg['id']}?chave=errada", json={"event": "item/created", "itemId": "item-1"})
        assert r.status_code == 422 and not _ok(client.get("/api/bancario/open-finance/conexoes"))
        # o banco confirmou: o aviso grava a conexão com as contas, sem a tela
        r = _ok(client.post(f"/api/bancario/open-finance/webhook/{cfg['id']}?chave={chave}", json={"event": "item/created", "itemId": "item-1"}))
        assert r["resultado"] == "conexão registrada"
        conexoes = _ok(client.get("/api/bancario/open-finance/conexoes"))
        assert conexoes[0]["banco"] == "Banco Sandbox OF" and conexoes[0]["status"] == "CONECTADA" and len(conexoes[0]["contas"]) == 2
        # a tela que volta do banco com o itemId não duplica
        assert _ok(client.post("/api/bancario/open-finance/conexoes", json={"item_id": "item-1"}), 201)["id"] == conexoes[0]["id"]
    finally:
        openfinance.TRANSPORTES_TESTE.pop(cfg["id"], None)
