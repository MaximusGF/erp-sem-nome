"""Cobrança bancária: boleto (código de barras, CNAB 400 e retorno), Pix cobrança e cartões.

Regra central: registrar boleto, gerar Pix ou passar cartão não é receber. O título só baixa com a liquidação
(retorno do banco, Pix confirmado pelo PSP, repasse da adquirente) — e nunca duas vezes.
"""
from datetime import date, datetime, timedelta
from decimal import Decimal

from app.modules.cobranca import boleto as calc
from app.modules.cobranca import pix

HOJE = date.today()


def _cliente(client):
    return client.get("/api/cadastros/parceiros?eh_cliente=true").json()[0]


def _conta(client):
    return next(c for c in client.get("/api/financeiro/contas").json() if c["tipo"] != "CAIXA")


def _titulo(client, valor=500, numero="COB-1", vencimento=None, parceiro=None):
    parceiro = parceiro or _cliente(client)
    r = client.post("/api/financeiro/titulos", json={
        "tipo": "RECEBER", "numero": numero, "parceiro_id": parceiro["id"],
        "vencimento": str(vencimento or HOJE + timedelta(days=20)), "valor": valor})
    assert r.status_code == 201, r.text
    return r.json()


def _convenio(client, banco="237", **extra):
    corpo = {"filial_id": client.get("/api/filiais").json()[0]["id"], "conta_bancaria_id": _conta(client)["id"],
             "codigo": f"COB{banco}", "descricao": "Cobrança registrada", "codigo_banco": banco,
             "nome_banco": "BRADESCO" if banco == "237" else "BANCO DO BRASIL", "agencia": "1234", "conta": "1234567",
             "conta_dv": "0", "carteira": "09" if banco == "237" else "17",
             "convenio_banco": "4567890" if banco == "001" else "123456", "juros_mes": 2, "multa_percentual": 2,
             "chave_pix": "19131243000197", "nome_recebedor": "Empresa Demo", "cidade_recebedor": "Sao Paulo"}
    corpo.update(extra)
    r = client.post("/api/cobranca/convenios", json=corpo)
    assert r.status_code == 201, r.text
    return r.json()


# ---- cálculos puros --------------------------------------------------------------------

def test_codigo_de_barras_e_linha_digitavel_conferem():
    livre, nosso = calc.campo_livre("001", convenio="1234567", agencia="1", conta="1", carteira="17", sequencial=42)
    assert nosso == "12345670000000042" and livre == "000000" + nosso + "17"
    barras = calc.codigo_barras("001", Decimal("1234.56"), date(2026, 11, 30), livre)
    assert len(barras) == 44 and barras[5:9] == "1646"  # fator reiniciado em 22/02/2025
    linha = calc.linha_digitavel(barras)
    lido = calc.ler_linha_digitavel(linha, date(2026, 10, 22))
    assert lido.codigo_barras == barras and lido.valor == Decimal("1234.56") and lido.vencimento == date(2026, 11, 30)
    # um dígito trocado é recusado
    errada = linha.replace(linha[0], "9", 1)
    try:
        calc.ler_linha_digitavel(errada)
        assert False, "linha com DV errado foi aceita"
    except Exception as e:
        assert "verificador" in str(e)


def test_br_code_pix_tem_crc_valido():
    assert pix.crc16("123456789") == "29B1"  # valor de referência do CRC16-CCITT
    payload = pix.br_code("19131243000197", Decimal("10.50"), "Empresa Demonstração", "São Paulo", "ERP0001")
    assert pix.conferir(payload) and "br.gov.bcb.pix" in payload and "5405" + "10.50" in payload


# ---- boleto ---------------------------------------------------------------------------------

def test_boleto_registro_e_liquidacao_pelo_retorno_baixa_uma_vez(client):
    conv = _convenio(client)
    titulo = _titulo(client, valor=500)
    r = client.post("/api/cobranca/boletos", json={"convenio_id": conv["id"], "titulo_id": titulo["id"]})
    assert r.status_code == 201, r.text
    bol = r.json()
    assert bol["estado"] == "EMITIDO" and len(bol["codigo_barras"]) == 44
    # um boleto ativo por título
    assert client.post("/api/cobranca/boletos", json={"convenio_id": conv["id"],
                                                      "titulo_id": titulo["id"]}).status_code == 422

    rem = client.post(f"/api/cobranca/convenios/{conv['id']}/remessa")
    assert rem.status_code == 201, rem.text
    arquivo = client.get(f"/api/cobranca/remessas/{rem.json()['id']}/arquivo").content.decode("latin-1")
    linhas = [l for l in arquivo.split("\r\n") if l]
    assert all(len(l) == 400 for l in linhas) and linhas[1][108:110] == "01"

    # entrada confirmada
    r = client.post(f"/api/cobranca/convenios/{conv['id']}/retorno-simulado", json=[
        {"boleto_id": bol["id"], "ocorrencia": "02"}])
    assert r.status_code == 201, r.text
    bol = client.get(f"/api/cobranca/boletos?titulo_id={titulo['id']}").json()[0]
    assert bol["estado"] == "REGISTRADO"
    # registrar não é receber
    assert client.get(f"/api/financeiro/titulos/{titulo['id']}").json()["saldo"] == 500

    # liquidação com juros e tarifa
    r = client.post(f"/api/cobranca/convenios/{conv['id']}/retorno-simulado", json=[
        {"boleto_id": bol["id"], "ocorrencia": "06", "juros": 3.5, "tarifa": 2.9}])
    assert r.status_code == 201, r.text
    assert r.json()["liquidados"] == 1
    t = client.get(f"/api/financeiro/titulos/{titulo['id']}").json()
    assert t["status"] == "BAIXADO" and t["juros_baixados"] == 3.5
    # a mesma liquidação de novo (outro arquivo) não baixa outra vez
    r = client.post(f"/api/cobranca/convenios/{conv['id']}/retorno-simulado", json=[
        {"boleto_id": bol["id"], "ocorrencia": "06"}])
    assert r.status_code == 201 and r.json()["liquidados"] == 0
    assert "ignorado" in r.json()["detalhes"]


def test_boleto_rejeitado_e_pedido_de_baixa(client):
    conv = _convenio(client, banco="001")
    titulo = _titulo(client, numero="COB-2")
    bol = client.post("/api/cobranca/boletos", json={"convenio_id": conv["id"], "titulo_id": titulo["id"],
                                                     "com_pix": True}).json()
    assert pix.conferir(bol["pix_copia_cola"])  # boleto híbrido
    client.post(f"/api/cobranca/convenios/{conv['id']}/remessa")
    r = client.post(f"/api/cobranca/convenios/{conv['id']}/retorno-simulado", json=[
        {"boleto_id": bol["id"], "ocorrencia": "03", "motivos": "16"}])
    assert r.json()["rejeitados"] == 1
    # rejeitado não está em cobrança: outro boleto pode ser emitido
    bol2 = client.post("/api/cobranca/boletos", json={"convenio_id": conv["id"], "titulo_id": titulo["id"]}).json()
    client.post(f"/api/cobranca/convenios/{conv['id']}/remessa")
    client.post(f"/api/cobranca/convenios/{conv['id']}/retorno-simulado", json=[
        {"boleto_id": bol2["id"], "ocorrencia": "02"}])
    r = client.post(f"/api/cobranca/boletos/{bol2['id']}/baixa")
    assert r.status_code == 200 and r.json()["estado"] == "BAIXA_SOLIC"
    rem = client.post(f"/api/cobranca/convenios/{conv['id']}/remessa").json()
    arquivo = client.get(f"/api/cobranca/remessas/{rem['id']}/arquivo").content.decode("latin-1")
    assert [l for l in arquivo.split("\r\n") if l][1][108:110] == "02"  # pedido de baixa


def test_ler_boleto_de_fornecedor(client):
    livre, _ = calc.campo_livre("237", convenio="", agencia="1234", conta="7654321", carteira="09", sequencial=7)
    linha = calc.linha_digitavel(calc.codigo_barras("237", Decimal("89.90"), HOJE + timedelta(days=5), livre))
    r = client.post("/api/cobranca/ler-boleto", json={"linha": linha})
    assert r.status_code == 200, r.text
    assert r.json()["banco"] == "237" and r.json()["valor"] == 89.9
    assert client.post("/api/cobranca/ler-boleto", json={"linha": "1" * 47}).status_code == 422


# ---- Pix --------------------------------------------------------------------------------------

def test_pix_webhook_baixa_uma_vez_por_end_to_end(client):
    conv = _convenio(client)
    titulo = _titulo(client, valor=320, numero="PIX-1")
    r = client.post("/api/cobranca/pix", json={"convenio_id": conv["id"], "titulo_id": titulo["id"]})
    assert r.status_code == 201, r.text
    cob = r.json()
    assert pix.conferir(cob["copia_cola"])

    sistema = client.post("/api/integracoes/sistemas", json={"codigo": "PSP", "nome": "PSP Pix", "tipo": "OUTRO",
                                                             "responsavel": "Tesouraria"}).json()
    chave = client.post("/api/integracoes/chaves", json={"sistema_id": sistema["id"], "nome": "webhook pix",
                                                         "escopos": ["cobranca.pix"]}).json()["credencial"]
    corpo = {"pix": [{"endToEndId": "E00000000202610221200abcdef12345", "txid": cob["txid"], "valor": "320.00",
                      "horario": datetime.now().isoformat()}]}
    r = client.post("/api/v1/cobranca/pix/webhook", json=corpo, headers={"X-API-Key": chave})
    assert r.status_code == 200, r.text
    assert r.json()["processados"][0]["resultado"] == "baixado"
    assert client.get(f"/api/financeiro/titulos/{titulo['id']}").json()["status"] == "BAIXADO"
    # o PSP reenviou a notificação
    r = client.post("/api/v1/cobranca/pix/webhook", json=corpo, headers={"X-API-Key": chave})
    assert r.json()["processados"][0]["resultado"] == "já processado"
    # sem credencial não entra
    r = client.post("/api/v1/cobranca/pix/webhook", json=corpo)
    assert r.status_code == 422 and "X-API-Key" in r.json()["detail"]


def test_pix_confirmacao_manual_e_excedente(client):
    conv = _convenio(client)
    titulo = _titulo(client, valor=100, numero="PIX-2")
    cob = client.post("/api/cobranca/pix", json={"convenio_id": conv["id"], "titulo_id": titulo["id"]}).json()
    r = client.post(f"/api/cobranca/pix/{cob['id']}/confirmar", json={
        "e2e_id": "E1234567890123456789012345678901", "valor": 110})
    assert r.status_code == 200, r.text
    assert "Excedente" in r.json()["observacao"]
    assert client.get(f"/api/financeiro/titulos/{titulo['id']}").json()["status"] == "BAIXADO"


# ---- cartões -------------------------------------------------------------------------------

def test_venda_no_cartao_vira_recebivel_e_liquida_com_taxa(client):
    conta = _conta(client)
    adquirente_parceiro = client.get("/api/cadastros/parceiros?eh_cliente=true").json()[-1]
    adq = client.post("/api/cobranca/adquirentes", json={
        "parceiro_id": adquirente_parceiro["id"], "conta_bancaria_id": conta["id"], "nome": "Rede Teste",
        "taxa_debito": 1.5, "taxa_credito": 3, "taxa_parcelado": 4, "prazo_debito": 1, "prazo_credito": 30})
    assert adq.status_code == 201, adq.text
    adq = adq.json()
    titulo = _titulo(client, valor=1000, numero="CRT-1", parceiro=_cliente(client))
    r = client.post("/api/cobranca/cartoes/vendas", json={
        "adquirente_id": adq["id"], "titulo_id": titulo["id"], "modalidade": "CREDITO", "bandeira": "VISA",
        "parcelas": 2, "nsu": "778899", "autorizacao": "A1B2C3", "data_venda": str(HOJE)})
    assert r.status_code == 201, r.text
    venda = r.json()
    assert venda["valor_taxa"] == 40 and venda["valor_liquido"] == 960
    # o título do cliente foi substituído; o caixa ainda não recebeu nada
    assert client.get(f"/api/financeiro/titulos/{titulo['id']}").json()["status"] == "BAIXADO"
    # mesmo NSU não entra de novo
    assert client.post("/api/cobranca/cartoes/vendas", json={
        "adquirente_id": adq["id"], "titulo_id": titulo["id"], "modalidade": "CREDITO", "bandeira": "VISA",
        "nsu": "778899", "autorizacao": "X"}).status_code == 422

    agenda = client.get(f"/api/cobranca/cartoes/agenda?de={HOJE}&ate={HOJE + timedelta(days=90)}").json()
    primeira = min(agenda, key=lambda a: a["data"])
    assert primeira["bruto"] == 500 and primeira["liquido"] == 480
    # crédito que não confere é recusado
    r = client.post("/api/cobranca/cartoes/liquidar", json={
        "adquirente_id": adq["id"], "data_vencimento": primeira["data"], "valor_creditado": 400})
    assert r.status_code == 422 and "não confere" in r.json()["detail"]
    r = client.post("/api/cobranca/cartoes/liquidar", json={
        "adquirente_id": adq["id"], "data_vencimento": primeira["data"], "valor_creditado": 480})
    assert r.status_code == 200, r.text
    assert r.json()["baixado"] == 480
    # com parcela repassada, cancelamento vira chargeback
    r = client.post(f"/api/cobranca/cartoes/vendas/{venda['id']}/cancelar", json={"motivo": "Cliente desistiu"})
    assert r.status_code == 422


def test_cancelar_venda_no_cartao_restaura_o_titulo(client):
    conta = _conta(client)
    adq = client.post("/api/cobranca/adquirentes", json={
        "parceiro_id": _cliente(client)["id"], "conta_bancaria_id": conta["id"], "nome": "Cielo Teste",
        "taxa_debito": 1}).json()
    titulo = _titulo(client, valor=200, numero="CRT-2")
    venda = client.post("/api/cobranca/cartoes/vendas", json={
        "adquirente_id": adq["id"], "titulo_id": titulo["id"], "modalidade": "DEBITO", "bandeira": "ELO",
        "nsu": "1001", "autorizacao": "OK"}).json()
    r = client.post(f"/api/cobranca/cartoes/vendas/{venda['id']}/cancelar", json={"motivo": "Estorno na maquininha"})
    assert r.status_code == 200, r.text
    t = client.get(f"/api/financeiro/titulos/{titulo['id']}").json()
    assert t["status"] == "ABERTO" and t["saldo"] == 200
