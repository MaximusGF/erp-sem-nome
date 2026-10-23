"""Extrato OFX e conciliação lado a lado: importar, sugerir par, um-para-muitos, lançar tarifa e desconciliar."""
from datetime import date, timedelta

HOJE = date.today()


def _ofx(transacoes, saldo="0.00", conta="56789-0"):
    """OFX 1.x (SGML, tags sem fechamento), como a maioria dos bancos entrega."""
    itens = "".join(
        f"<STMTTRN>\n<TRNTYPE>{'CREDIT' if v > 0 else 'DEBIT'}\n<DTPOSTED>{d:%Y%m%d}120000[-3:BRT]\n"
        f"<TRNAMT>{v:.2f}\n<FITID>{fitid}\n<CHECKNUM>{doc}\n<MEMO>{memo}\n</STMTTRN>\n"
        for fitid, d, v, doc, memo in transacoes)
    return (
        "OFXHEADER:100\nDATA:OFXSGML\nVERSION:102\nENCODING:USASCII\nCHARSET:1252\n\n"
        "<OFX>\n<BANKMSGSRSV1>\n<STMTTRNRS>\n<STMTRS>\n<CURDEF>BRL\n"
        f"<BANKACCTFROM>\n<BANKID>001\n<BRANCHID>1234\n<ACCTID>{conta}\n<ACCTTYPE>CHECKING\n</BANKACCTFROM>\n"
        f"<BANKTRANLIST>\n<DTSTART>{HOJE - timedelta(days=5):%Y%m%d}\n<DTEND>{HOJE:%Y%m%d}\n{itens}</BANKTRANLIST>\n"
        f"<LEDGERBAL>\n<BALAMT>{saldo}\n<DTASOF>{HOJE:%Y%m%d}\n</LEDGERBAL>\n"
        "</STMTRS>\n</STMTTRNRS>\n</BANKMSGSRSV1>\n</OFX>\n")


def _banco(client):
    return next(c for c in client.get("/api/financeiro/contas").json() if c["tipo"] != "CAIXA")


def _receber(client, conta, valor, numero, documento):
    cliente = client.get("/api/cadastros/parceiros?eh_cliente=true").json()[0]
    t = client.post("/api/financeiro/titulos", json={"tipo": "RECEBER", "numero": numero, "parceiro_id": cliente["id"],
                                                     "vencimento": str(HOJE), "valor": valor}).json()
    r = client.post(f"/api/financeiro/titulos/{t['id']}/baixas", json={
        "conta_bancaria_id": conta["id"], "valor": valor, "numero_documento": documento})
    assert r.status_code in (200, 201), r.text


def _importar(client, conta, conteudo, nome="extrato.ofx"):
    return client.post("/api/bancario/extratos/ofx", data={"conta_id": str(conta["id"])},
                       files={"arquivo": (nome, conteudo.encode(), "application/x-ofx")})


def test_importa_ofx_sugere_e_concilia(client):
    conta = _banco(client)
    _receber(client, conta, 350, "OFX-1", "DOC350")
    _receber(client, conta, 100, "OFX-2", "A")
    _receber(client, conta, 50, "OFX-3", "B")
    ofx = _ofx([("F1", HOJE, 350, "DOC350", "Recebimento cliente"),
                ("F2", HOJE, 150, "DEP", "Depósito agrupado"),
                ("F3", HOJE, -12.9, "TAR", "Tarifa pacote de serviços")], saldo="25487.10")
    r = _importar(client, conta, ofx)
    assert r.status_code == 201, r.text
    assert r.json()["transacoes"] == 3
    # o mesmo arquivo não entra duas vezes
    assert _importar(client, conta, ofx).status_code == 422

    painel = client.get(f"/api/bancario/conciliacao?conta_id={conta['id']}&de={HOJE}&ate={HOJE}").json()
    linhas = {l["descricao"]: l for l in painel["banco"]}
    assert linhas["Recebimento cliente"]["sugestao_movimento_id"] is not None
    assert linhas["Depósito agrupado"]["sugestao_movimento_id"] is None  # 150 = 100 + 50: um-para-muitos

    r = client.post("/api/bancario/conciliacao/sugeridos", json={"conta_id": conta["id"], "de": str(HOJE),
                                                                 "ate": str(HOJE)})
    assert r.json()["conciliadas"] == 1

    movs = {m["valor"]: m for m in painel["erp"] if not m["conciliado"]}
    deposito = linhas["Depósito agrupado"]["id"]
    # soma errada é recusada
    r = client.post(f"/api/bancario/conciliacao/linhas/{deposito}/conciliar", json={"movimento_ids": [movs[100]["id"]]})
    assert r.status_code == 422 and "Soma" in r.json()["detail"]
    r = client.post(f"/api/bancario/conciliacao/linhas/{deposito}/conciliar",
                    json={"movimento_ids": [movs[100]["id"], movs[50]["id"]]})
    assert r.status_code == 200, r.text

    # tarifa só existe no banco: lança e concilia
    tarifa = linhas["Tarifa pacote de serviços"]["id"]
    r = client.post(f"/api/bancario/conciliacao/linhas/{tarifa}/lancar", json={"historico": "Tarifa bancária"})
    assert r.status_code == 200 and r.json()["estado"] == "CONCILIADA"

    painel = client.get(f"/api/bancario/conciliacao?conta_id={conta['id']}&de={HOJE}&ate={HOJE}").json()
    assert painel["pendentes_banco"] == 0
    assert painel["saldo_banco"] == 25487.10 and painel["diferenca_saldo"] is not None


def test_desconciliar_preserva_o_movimento(client):
    conta = _banco(client)
    _receber(client, conta, 75, "OFX-9", "DOC75")
    _importar(client, conta, _ofx([("G1", HOJE, 75, "DOC75", "Pix recebido")]))
    painel = client.get(f"/api/bancario/conciliacao?conta_id={conta['id']}&de={HOJE}&ate={HOJE}").json()
    linha = painel["banco"][0]
    client.post(f"/api/bancario/conciliacao/linhas/{linha['id']}/conciliar",
                json={"movimento_ids": [linha["sugestao_movimento_id"]]})
    r = client.post(f"/api/bancario/conciliacao/linhas/{linha['id']}/desconciliar", json={"motivo": "Par errado"})
    assert r.status_code == 200 and r.json()["estado"] == "PENDENTE"
    painel = client.get(f"/api/bancario/conciliacao?conta_id={conta['id']}&de={HOJE}&ate={HOJE}").json()
    assert any(m["id"] == linha["sugestao_movimento_id"] and not m["conciliado"] for m in painel["erp"])
    # o movimento conciliado não pode ser usado em duas linhas
    _importar(client, conta, _ofx([("G2", HOJE, 75, "X", "Outro crédito")]), nome="b.ofx")
    painel = client.get(f"/api/bancario/conciliacao?conta_id={conta['id']}&de={HOJE}&ate={HOJE}").json()
    l1, l2 = painel["banco"]
    mov = l1["sugestao_movimento_id"] or l2["sugestao_movimento_id"]
    assert client.post(f"/api/bancario/conciliacao/linhas/{l1['id']}/conciliar",
                       json={"movimento_ids": [mov]}).status_code == 200
    assert client.post(f"/api/bancario/conciliacao/linhas/{l2['id']}/conciliar",
                       json={"movimento_ids": [mov]}).status_code == 422


def test_extrato_de_outra_conta_e_recusado(client):
    conta = _banco(client)
    r = _importar(client, conta, _ofx([("H1", HOJE, 10, "", "x")], conta="99999-9"))
    assert r.status_code == 422 and "não corresponde" in r.json()["detail"]
