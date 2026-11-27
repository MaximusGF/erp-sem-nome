"""Canais com o banco: VAN/pasta (remessa e coleta de retorno), API com OAuth2 (Pix e boleto), consulta que liquida,
leitura de boleto, cobrança Pix dinâmica no PSP pelo padrão do Bacen e extrato pelo agregador de Open Finance."""
import json
from datetime import date, timedelta

import httpx

from app.modules.bancario import canais, integracao
from tests.test_bancario import ALVO, _convenio, _favorecido, _lote, _retorno_cnab, _titulo
from tests.apoio_segregacao import segundo_aprovador

HOJE = date.today()


def _credencial(client, **dados):
    r = client.post("/api/bancario/canais/credenciais", json=dados)
    assert r.status_code == 201, r.text
    return r.json()


def _area_da_empresa(client, tmp_path, monkeypatch):
    """BANCO_PASTA_RAIZ (TI) + subpasta da empresa atual: o único lugar onde o canal por pasta pode ler e gravar."""
    monkeypatch.setenv("BANCO_PASTA_RAIZ", str(tmp_path))
    return tmp_path / f"empresa-{client.get('/api/auth/me').json()['coligada']['id']}"


def test_canal_pasta_so_usa_a_area_da_propria_empresa(client, tmp_path, monkeypatch):
    """claude-2 — pentest (item 5): antes qualquer pasta do servidor era aceita (gravar remessa, ler e mover arquivos)."""
    conv = _convenio(client, codigo="PASTA5")
    base = {"convenio_id": conv["id"], "canal": "PASTA"}
    monkeypatch.delenv("BANCO_PASTA_RAIZ", raising=False)
    r = client.post("/api/bancario/canais/credenciais", json={**base, "diretorio_remessa": str(tmp_path / "s"),
                                                                 "diretorio_retorno": str(tmp_path / "e")})
    assert r.status_code == 422 and "BANCO_PASTA_RAIZ" in r.text  # sem a raiz da TI, o canal fica desligado
    area = _area_da_empresa(client, tmp_path, monkeypatch)
    for fora in (str(tmp_path / "empresa-999999" / "entrada"), str(area / ".." / "outra"), str(tmp_path.parent)):
        r = client.post("/api/bancario/canais/credenciais", json={**base, "diretorio_remessa": str(area / "saida"),
                                                                     "diretorio_retorno": fora})
        assert r.status_code == 422 and "área desta empresa" in r.text, (fora, r.text)
    r = client.post("/api/bancario/canais/credenciais", json={**base, "diretorio_remessa": "saida",
                                                                 "diretorio_retorno": str(area / "entrada")})
    assert r.status_code == 201, r.text  # relativo é entendido dentro da área da empresa


def test_canal_pasta_entrega_a_remessa_e_coleta_o_retorno_uma_vez(client, tmp_path, monkeypatch):
    conv = _convenio(client)
    area = _area_da_empresa(client, tmp_path, monkeypatch)
    saida, entrada = area / "saida", area / "entrada"
    cred = _credencial(client, convenio_id=conv["id"], canal="PASTA", diretorio_remessa=str(saida),
                       diretorio_retorno=str(entrada))
    assert client.post(f"/api/bancario/canais/credenciais/{cred['id']}/testar").json()["teste_ok"] is True
    titulo = _titulo(client, 300, "VAN-1")
    lote = _lote(client, conv, _favorecido(client), titulo)
    client.post(f"/api/bancario/lotes/{lote['id']}/autorizar", headers=segundo_aprovador(client))
    remessa = client.post(f"/api/bancario/lotes/{lote['id']}/remessa").json()
    t = client.post(f"/api/bancario/remessas/{remessa['id']}/transmitir").json()
    assert t["protocolo"].startswith("PASTA:"), t
    assert (saida / remessa["nome_arquivo"]).exists()

    entrada.mkdir()
    (entrada / "ret1.ret").write_bytes(_retorno_cnab(client, remessa["id"], "00").encode("latin-1"))
    r = client.post(f"/api/bancario/canais/credenciais/{cred['id']}/coletar-retornos").json()
    assert r["processados"] == ["ret1.ret"] and r["erros"] == [], r
    assert (entrada / "processados" / "ret1.ret").exists()
    assert client.get(f"/api/financeiro/titulos/{titulo['id']}").json()["status"] == "BAIXADO"
    # o mesmo arquivo de novo não processa outra vez
    (entrada / "ret1-copia.ret").write_bytes((entrada / "processados" / "ret1.ret").read_bytes())
    r = client.post(f"/api/bancario/canais/credenciais/{cred['id']}/coletar-retornos").json()
    assert r["processados"] == [] and "já processado" in r["erros"][0]["erro"]
    trilha = client.get(f"/api/bancario/canais/credenciais/{cred['id']}/trilha").json()
    assert [a["sentido"] for a in trilha["arquivos"]].count("ENVIO") == 1


def _banco_falso(chamadas: list):
    def responder(req: httpx.Request) -> httpx.Response:
        corpo = None
        if req.content and req.headers.get("content-type", "").startswith("application/json"):
            corpo = json.loads(req.content)
        chamadas.append((req.method, req.url.path, corpo, req.headers.get("authorization")))
        if req.url.path == "/oauth/token":
            return httpx.Response(200, json={"access_token": "tok-123", "expires_in": 600})
        if req.url.path == "/pagamentos/pix":
            return httpx.Response(201, json={"id": "PIX-77", "endToEndId": "E00000000202610240000ABC", "status": "CONCLUIDO"})
        if req.url.path == "/pagamentos/boletos":
            return httpx.Response(201, json={"id": "BOL-9", "status": "AGENDADO"})
        if req.url.path == "/pagamentos/boletos/BOL-9":
            return httpx.Response(200, json={"status": "LIQUIDADO", "autenticacao": "AUT1"})
        return httpx.Response(404, json={"erro": "rota desconhecida"})
    return httpx.MockTransport(responder)


def test_api_paga_pix_instantaneo_e_boleto_liquida_na_consulta(client):
    conv = _convenio(client, codigo="API01")
    cred = _credencial(client, convenio_id=conv["id"], canal="API", base_url="https://banco.exemplo",
                       token_url="https://banco.exemplo/oauth/token", client_id="erp", client_secret="s3cr3t-valor")
    assert "client_secret" in cred["segredos_cadastrados"] and "s3cr3t-valor" not in json.dumps(cred)
    chamadas = []
    integracao.TRANSPORTES_TESTE[cred["id"]] = _banco_falso(chamadas)
    try:
        fav = _favorecido(client, tipo_chave_pix="CNPJ", chave_pix="19131243000197")
        tpix = _titulo(client, 250, "API-PIX")
        lote = _lote(client, conv, fav, tpix, meio="PIX")
        client.post(f"/api/bancario/lotes/{lote['id']}/autorizar", headers=segundo_aprovador(client))
        r = client.post(f"/api/bancario/canais/lotes/{lote['id']}/transmitir-api").json()
        assert r["enviadas"] == 1 and r["falhas"] == [], r
        assert client.get(f"/api/financeiro/titulos/{tpix['id']}").json()["status"] == "BAIXADO"  # Pix instantâneo
        metodo, caminho, corpo, auth = chamadas[1]
        assert caminho == "/pagamentos/pix" and corpo["valor"] == "250.00" and auth == "Bearer tok-123"

        from app.modules.cobranca import boleto as calc
        livre, _ = calc.campo_livre("001", convenio="1234567", agencia="1", conta="1", carteira="17", sequencial=9)
        barras = calc.codigo_barras("001", __import__("decimal").Decimal("180.00"), ALVO, livre)
        tbol = _titulo(client, 180, "API-BOL")
        client.put(f"/api/financeiro/titulos/{tbol['id']}/complemento", json={"codigo_barras": barras})
        lote2 = client.post("/api/bancario/lotes", json={"convenio_id": conv["id"], "data_alvo": str(ALVO), "itens": [
            {"titulo_id": tbol["id"], "favorecido_id": fav["id"], "meio": "BOLETO"}]})
        assert lote2.status_code == 201, lote2.text
        ordem = lote2.json()["ordens"][0]
        assert ordem["codigo_barras"] == barras  # veio da ficha do título, sem digitar
        client.post(f"/api/bancario/lotes/{lote2.json()['id']}/autorizar", headers=segundo_aprovador(client))
        client.post(f"/api/bancario/canais/lotes/{lote2.json()['id']}/transmitir-api")
        assert client.get(f"/api/financeiro/titulos/{tbol['id']}").json()["status"] == "ABERTO"  # agendado ≠ pago
        c = client.post(f"/api/bancario/canais/ordens/{ordem['id']}/consultar").json()
        assert c["estado"] == "LIQUIDADA" and c["baixa_id"], c
        assert client.get(f"/api/financeiro/titulos/{tbol['id']}").json()["status"] == "BAIXADO"
    finally:
        integracao.TRANSPORTES_TESTE.pop(cred["id"], None)


def test_leitura_de_linha_digitavel_em_texto():
    from decimal import Decimal

    from app.modules.cobranca import boleto as calc
    livre, _ = calc.campo_livre("001", convenio="1234567", agencia="1", conta="1", carteira="17", sequencial=42)
    linha = calc.linha_digitavel(calc.codigo_barras("001", Decimal("99.90"), ALVO, livre))
    texto = f"Pague até o vencimento\nLinha: {linha[:5]}.{linha[5:10]} {linha[10:]}\nObrigado"
    assert canais.extrair_linhas_digitaveis(texto) == ["".join(c for c in linha if c.isdigit())]
    lidos = integracao.ler_boleto_arquivo(texto.encode(), "text/plain")
    assert lidos[0]["valor"] == Decimal("99.90")


def test_pix_dinamico_no_psp_pelo_padrao_bacen_e_baixa_pela_consulta(client):
    from tests.test_cobranca import _convenio as conv_cob, _titulo as tit_cob
    conv = conv_cob(client)
    cred = _credencial(client, convenio_cobranca_id=conv["id"], canal="API", base_url="https://psp.exemplo")
    estado = {"pago": False}

    def psp(req: httpx.Request) -> httpx.Response:
        txid = req.url.path.rsplit("/", 1)[-1]
        if req.method == "PUT":
            corpo = json.loads(req.content)
            assert corpo["valor"]["original"] == "320.00" and corpo["chave"] == "19131243000197"
            return httpx.Response(201, json={"txid": txid, "status": "ATIVA", "pixCopiaECola": "000201PSP...6304ABCD",
                                             "location": "psp.exemplo/qr/v2/1"})
        if estado["pago"]:
            return httpx.Response(200, json={"txid": txid, "status": "CONCLUIDA", "pix": [
                {"endToEndId": "E99999999202610240000XYZ", "valor": "320.00", "horario": f"{date.today()}T10:00:00Z"}]})
        return httpx.Response(200, json={"txid": txid, "status": "ATIVA"})
    integracao.TRANSPORTES_TESTE[cred["id"]] = httpx.MockTransport(psp)
    try:
        t = tit_cob(client, valor=320)
        cob = client.post("/api/cobranca/pix", json={"convenio_id": conv["id"], "titulo_id": t["id"]})
        assert cob.status_code == 201, cob.text
        cob = cob.json()
        assert cob["copia_cola"].startswith("000201PSP")  # o copia-e-cola é o do PSP
        assert client.post(f"/api/bancario/canais/pix/{cob['id']}/consultar-psp").json()["estado_erp"] == "ATIVA"
        estado["pago"] = True
        r = client.post(f"/api/bancario/canais/pix/{cob['id']}/consultar-psp").json()
        assert r["estado_erp"] == "CONCLUIDA"
        assert client.get(f"/api/financeiro/titulos/{t['id']}").json()["status"] == "BAIXADO"
        # consultar de novo não baixa outra vez
        client.post(f"/api/bancario/canais/pix/{cob['id']}/consultar-psp")
        assert len([b for b in client.get(f"/api/financeiro/titulos/{t['id']}").json()["baixas"] if not b["estornada"]]) == 1
    finally:
        integracao.TRANSPORTES_TESTE.pop(cred["id"], None)


def test_agregador_de_open_finance_vira_extrato_para_conciliar(client):
    conta = client.get("/api/financeiro/contas").json()[0]
    cred = _credencial(client, conta_bancaria_id=conta["id"], canal="AGREGADOR", base_url="https://api.agregador.exemplo",
                       client_id="cid", client_secret="csec", conta_externa="acc-1")

    def agregador(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/auth":
            return httpx.Response(200, json={"apiKey": "chave-xyz"})
        assert req.headers.get("x-api-key") == "chave-xyz"
        return httpx.Response(200, json={"results": [
            {"id": "t1", "date": f"{HOJE - timedelta(days=2)}T12:00:00Z", "amount": 150.0, "type": "CREDIT", "description": "PIX RECEBIDO"},
            {"id": "t2", "date": f"{HOJE - timedelta(days=1)}T12:00:00Z", "amount": 40.5, "type": "DEBIT", "description": "TARIFA"}]})
    integracao.TRANSPORTES_TESTE[cred["id"]] = httpx.MockTransport(agregador)
    try:
        r = client.post(f"/api/bancario/canais/credenciais/{cred['id']}/sincronizar").json()
        assert r["importadas"] == 2, r
        painel = client.get(f"/api/bancario/conciliacao?conta_id={conta['id']}&de={HOJE - timedelta(days=5)}&ate={HOJE}").json()
        valores = sorted(float(l["valor"]) for l in painel["banco"])
        assert valores == [-40.5, 150.0]
        # sincronizar de novo não duplica
        assert client.post(f"/api/bancario/canais/credenciais/{cred['id']}/sincronizar").json()["importadas"] == 0
    finally:
        integracao.TRANSPORTES_TESTE.pop(cred["id"], None)


def test_cnab240_boleto_vai_no_segmento_j_e_o_retorno_le_o_j():
    from datetime import datetime
    from decimal import Decimal

    from app.modules.bancario import cnab240
    e = cnab240.Empresa("19131243000197", "EMPRESA DEMO", "001", "BANCO DO BRASIL", "1234", "5", "123456", "0", "7654321")
    barras = "0019" + "1" + "1234" + "0000018000" + "0" * 25
    item = cnab240.ItemPagamento("ORD0000100", "FORNECEDOR", "12345678000199", "BOLETO", ALVO, Decimal("180.00"),
                                 codigo_barras=barras, vencimento=ALVO, valor_titulo=Decimal("180.00"))
    conteudo, meta = cnab240.gerar(e, [item], sequencial=1, geracao=datetime(2026, 10, 24, 9, 0))
    linhas = [l for l in conteudo.split("\r\n") if l]
    j = next(l for l in linhas if l[13] == "J")
    assert len(j) == 240 and j[17:61] == barras and j[182:202].strip() == "ORD0000100"
    retorno = "\r\n".join(l if l[13:14] != "J" else l[:230] + "00".ljust(10) for l in linhas)
    lido = cnab240.ler_retorno(retorno)
    assert lido[0]["seu_numero"] == "ORD0000100" and lido[0]["estado"] == "LIQUIDADA" and lido[0]["valor"] == Decimal("180.00")
