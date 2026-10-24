"""Ficha completa do título: versões, aprovação, duplicidade, duplicar/desmembrar/agrupar, remessa e abas."""
from datetime import date, timedelta

HOJE = date.today()


def _outro(client):
    client.post("/api/usuarios", json={"nome": "Aprovador Títulos", "email": "aprov.tit@erp.local", "senha": "Teste@1234",
                                       "admin": True, "trocar_senha": False})
    t = client.post("/api/auth/login", data={"username": "aprov.tit@erp.local", "password": "Teste@1234"}).json()
    return {"Authorization": f"Bearer {t['access_token']}"}


def _parceiro(client, tipo):
    filtro = "eh_cliente" if tipo == "RECEBER" else "eh_fornecedor"
    return client.get(f"/api/cadastros/parceiros?{filtro}=true").json()[0]


def _titulo(client, tipo="RECEBER", valor=1000, numero="FT-1", vencimento=None, **extra):
    r = client.post("/api/financeiro/titulos", json={"tipo": tipo, "numero": numero, "parceiro_id": _parceiro(client, tipo)["id"],
                                                     "vencimento": str(vencimento or HOJE + timedelta(days=30)),
                                                     "valor": valor, **extra})
    assert r.status_code == 201, r.text
    return r.json()


def _params(client, **valores):
    p = client.get("/api/financeiro/parametros").json()
    r = client.put("/api/financeiro/parametros", json={**p, **valores})
    assert r.status_code == 200, r.text


def test_versoes_registram_alteracao_e_prorrogacao_com_motivo(client):
    t = _titulo(client)
    corpo = {"tipo": "RECEBER", "numero": "FT-1", "parceiro_id": t["parceiro_id"], "vencimento": t["vencimento"], "valor": 1200}
    assert client.put(f"/api/financeiro/titulos/{t['id']}?motivo=Reajuste contratual", json=corpo).status_code == 200
    novo = str(HOJE + timedelta(days=45))
    client.patch(f"/api/financeiro/titulos/{t['id']}/datas?vencimento={novo}&motivo=Pedido do cliente")
    f = client.get(f"/api/financeiro/titulos/{t['id']}/ficha").json()
    v = f["versoes"]
    assert [x["operacao"] for x in v] == ["ALTERACAO", "DATAS"]
    assert v[0]["motivo"] == "Reajuste contratual" and v[0]["dados"]["valor"] == "1000.00"
    assert v[0]["alteracoes_seguintes"]["valor"] == {"de": "1000.00", "para": "1200.00"}
    assert v[1]["motivo"] == "Pedido do cliente"
    assert {"parcelas", "cobranca", "contabil", "anexos", "auditoria", "relacionamentos", "baixas", "rateios"} <= set(f)


def test_titulo_avulso_acima_do_limite_espera_aprovacao_de_outro_usuario(client):
    _params(client, aprova_titulo_acima=5000)
    pequeno = _titulo(client, "PAGAR", valor=100, numero="AP-1")
    assert pequeno["status"] == "ABERTO"
    t = _titulo(client, "PAGAR", valor=9000, numero="AP-2")
    assert t["status"] == "APROVACAO"
    conta = client.get("/api/financeiro/contas").json()[0]
    r = client.post(f"/api/financeiro/titulos/{t['id']}/baixas", json={"conta_bancaria_id": conta["id"], "valor": 10})
    assert r.status_code == 422  # não baixa antes de aprovar
    assert client.post(f"/api/financeiro/titulos/{t['id']}/aprovar").status_code == 422  # quem incluiu não aprova
    outro = _outro(client)
    r = client.post(f"/api/financeiro/titulos/{t['id']}/aprovar", headers=outro)
    assert r.status_code == 200 and r.json()["status"] == "ABERTO", r.text
    t3 = _titulo(client, "PAGAR", valor=7000, numero="AP-3")
    assert client.post(f"/api/financeiro/titulos/{t3['id']}/reprovar", json={"motivo": "Sem contrato"},
                       headers=outro).json()["status"] == "CANCELADO"


def test_detector_de_duplicidade_alerta_ou_bloqueia(client):
    a = _titulo(client, numero="DUP-1", valor=777)
    b = _titulo(client, numero="DUP-2", valor=777)  # mesmo parceiro, valor e vencimento
    f = client.get(f"/api/financeiro/titulos/{b['id']}/ficha").json()
    assert f["alertas_duplicidade"][0]["semelhante"]["id"] == a["id"]
    pend = client.get("/api/financeiro/titulos/duplicidades").json()
    assert [p["titulo"]["id"] for p in pend] == [b["id"]]
    client.post(f"/api/financeiro/titulos/duplicidades/{pend[0]['id']}/resolver", json={"motivo": "São parcelas distintas"})
    assert client.get("/api/financeiro/titulos/duplicidades").json() == []

    _params(client, bloquear_duplicidade=True)
    corpo = {"tipo": "RECEBER", "numero": "DUP-3", "parceiro_id": a["parceiro_id"], "vencimento": a["vencimento"], "valor": 777}
    r = client.post("/api/financeiro/titulos", json=corpo)
    assert r.status_code == 422 and "duplicidade" in r.json()["detail"]
    assert client.post("/api/financeiro/titulos", json={**corpo, "confirmar_duplicidade": True}).status_code == 201


def test_duplicar_desmembrar_e_agrupar_com_relacionamentos(client):
    t = _titulo(client, numero="DM-1", valor=900)
    dup = client.post(f"/api/financeiro/titulos/{t['id']}/duplicar", json={"vencimento": str(HOJE + timedelta(days=60))})
    assert dup.status_code == 201 and dup.json()["parcela"] == 2 and dup.json()["valor"] == 900

    r = client.post(f"/api/financeiro/titulos/{t['id']}/desmembrar", json={"parcelas": [
        {"vencimento": str(HOJE + timedelta(days=30)), "valor": 500}, {"vencimento": str(HOJE + timedelta(days=60)), "valor": 300}]})
    assert r.status_code == 422 and "somam" in r.json()["detail"]
    r = client.post(f"/api/financeiro/titulos/{t['id']}/desmembrar", json={"parcelas": [
        {"vencimento": str(HOJE + timedelta(days=30)), "valor": 600}, {"vencimento": str(HOJE + timedelta(days=60)), "valor": 300}]})
    assert r.status_code == 201, r.text
    partes = r.json()
    assert [p["parcela"] for p in partes] == [3, 4] and [p["origem"] for p in partes] == ["DESMEMBRAMENTO"] * 2
    orig = client.get(f"/api/financeiro/titulos/{t['id']}").json()
    assert orig["status"] == "BAIXADO" and orig["saldo"] == 0
    irmas = client.get(f"/api/financeiro/titulos/{t['id']}/ficha").json()["parcelas"]
    assert [p["parcela"] for p in irmas] == [1, 2, 3, 4]

    g = client.post("/api/financeiro/titulos/agrupar", json={"titulos": [p["id"] for p in partes], "numero": "AG-1",
                                                             "vencimento": str(HOJE + timedelta(days=90))})
    assert g.status_code == 201, g.text
    assert g.json()["valor"] == 900 and g.json()["origem"] == "AGRUPAMENTO"
    rel = client.get(f"/api/financeiro/titulos/{g.json()['id']}/ficha").json()["relacionamentos"]
    assert sorted(r["tipo"] for r in rel) == ["AGRUPADO", "AGRUPADO"] and all(r["sentido"] == "ORIGEM" for r in rel)

    # o agrupado herda a provisão: o recebimento credita clientes, não a receita de novo
    conta = client.get("/api/financeiro/contas").json()[0]
    b = client.post(f"/api/financeiro/titulos/{g.json()['id']}/baixas", json={"conta_bancaria_id": conta["id"], "valor": 900})
    assert b.status_code == 201, b.text


def test_complemento_anexo_com_hash_e_aba_contabil(client):
    t = _titulo(client, numero="CP-1")
    r = client.put(f"/api/financeiro/titulos/{t['id']}/complemento", json={
        "linha_digitavel": "23790.12345 60000.123456 78901.234567 8 90000000010000", "contrato": "CT-77",
        "lcdpr_tipo_lancamento": "1", "competencia": f"{HOJE:%Y-%m}", "reembolsavel": True})
    assert r.status_code == 200 and r.json()["contrato"] == "CT-77", r.text
    up = client.post(f"/api/financeiro/titulos/{t['id']}/anexos", data={"tipo": "NOTA"},
                     files={"arquivo": ("nota.pdf", b"%PDF nota fiscal", "application/pdf")})
    assert up.status_code == 201 and len(up.json()["hash_sha256"]) == 64
    assert client.post(f"/api/financeiro/titulos/{t['id']}/anexos",
                       files={"arquivo": ("copia.pdf", b"%PDF nota fiscal", "application/pdf")}).status_code == 422
    assert client.get(f"/api/financeiro/titulos/anexos/{up.json()['id']}").content == b"%PDF nota fiscal"
    f = client.get(f"/api/financeiro/titulos/{t['id']}/ficha").json()
    assert f["complemento"]["reembolsavel"] is True and f["anexos"][0]["tipo"] == "NOTA"
    assert isinstance(f["contabil"], list) and isinstance(f["auditoria"], list)


def test_titulo_com_boleto_no_banco_nao_muda_sem_instrucao(client):
    from tests.test_cobranca import _convenio
    t = _titulo(client, numero="RM-1", valor=500)
    conv = _convenio(client)
    bol = client.post("/api/cobranca/boletos", json={"convenio_id": conv["id"], "titulo_id": t["id"]}).json()
    client.post(f"/api/cobranca/convenios/{conv['id']}/remessa")
    corpo = {"tipo": "RECEBER", "numero": "RM-1", "parceiro_id": t["parceiro_id"], "vencimento": t["vencimento"], "valor": 600}
    r = client.put(f"/api/financeiro/titulos/{t['id']}", json=corpo)
    assert r.status_code == 422 and "boleto" in r.json()["detail"], r.text
    r = client.post(f"/api/financeiro/titulos/{t['id']}/cancelar", json={"motivo": "Lançado em duplicidade", "data": str(HOJE)})
    assert r.status_code == 422 and "instrução" in r.json()["detail"]
    f = client.get(f"/api/financeiro/titulos/{t['id']}/ficha").json()
    assert f["remessa_enviada"] and f["cobranca"]["boletos"][0]["id"] == bol["id"]
