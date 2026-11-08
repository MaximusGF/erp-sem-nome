"""Gestão contábil: lotes, competência, conciliação, reabertura com trilha, DFC, DMPL, ECD, consolidação e fechamento."""
from datetime import date, timedelta

HOJE = date.today()


def _conta(client, codigo):
    return next(c["id"] for c in client.get("/api/contabil/contas").json() if c["codigo"] == codigo)


def _partidas(debito, credito, valor):
    return [{"conta_id": debito, "tipo": "D", "valor": valor}, {"conta_id": credito, "tipo": "C", "valor": valor}]


def test_lote_confere_efetiva_e_estorna_tudo_ou_nada(client):
    caixa, capital = _conta(client, "1.1.01.001"), _conta(client, "3.1.01")
    despesa = _conta(client, "6.1.01")
    lote = client.post("/api/contabil/lotes", json={"descricao": "Saldos de abertura", "itens": [
        {"data": str(HOJE), "historico": "Integralização de capital", "partidas": _partidas(caixa, capital, 1000)},
        {"data": str(HOJE), "historico": "Desbalanceado", "partidas": [
            {"conta_id": despesa, "tipo": "D", "valor": 50}, {"conta_id": caixa, "tipo": "C", "valor": 40}]}]})
    assert lote.status_code == 201, lote.text
    lote = lote.json()
    r = client.post(f"/api/contabil/lotes/{lote['id']}/conferir").json()
    assert r["conferido"] is False and r["erros"][0]["item"] == 2 and "desbalanceado" in r["erros"][0]["erro"]
    # nada entrou no razão
    assert client.post(f"/api/contabil/lotes/{lote['id']}/efetivar").status_code == 422
    assert client.post(f"/api/contabil/lotes/{lote['id']}/cancelar").json()["estado"] == "CANCELADO"

    bom = client.post("/api/contabil/lotes", json={"descricao": "Lote correto", "itens": [
        {"data": str(HOJE), "historico": "Integralização", "partidas": _partidas(caixa, capital, 1000)},
        {"data": str(HOJE), "historico": "Despesa", "partidas": _partidas(despesa, caixa, 50)}]}).json()
    assert client.post(f"/api/contabil/lotes/{bom['id']}/conferir").json()["conferido"] is True
    efetivado = client.post(f"/api/contabil/lotes/{bom['id']}/efetivar").json()
    assert efetivado["estado"] == "EFETIVADO" and all(i["lancamento_id"] for i in efetivado["itens"])
    assert client.post(f"/api/contabil/lotes/{bom['id']}/estornar").json()["estado"] == "ESTORNADO"


def test_competencia_apropria_uma_vez_por_mes(client):
    despesa, ativo = _conta(client, "6.1.01"), _conta(client, "1.1.05.001")
    comp = f"{HOJE:%Y-%m}"
    r = client.post("/api/contabil/competencia", json={
        "tipo": "APROPRIACAO", "descricao": "Seguro anual pago antecipado", "conta_debito_id": despesa,
        "conta_credito_id": ativo, "valor_total": 1200, "parcelas": 12, "competencia_inicial": comp})
    assert r.status_code == 201, r.text
    g = client.post("/api/contabil/competencia/gerar", json={"competencia": comp}).json()
    assert g["lancamentos"] == 1 and g["valor"] == 100
    assert client.post("/api/contabil/competencia/gerar", json={"competencia": comp}).json()["lancamentos"] == 0
    progs = client.get("/api/contabil/competencia").json()
    assert progs[0]["lancadas"] == 1 and progs[0]["valor_lancado"] == 100


def test_conciliacao_mostra_diferenca_e_aceita_justificativa(client):
    cliente = client.get("/api/cadastros/parceiros?eh_cliente=true").json()[0]
    # título sem natureza com conta: não provisiona, então o contábil fica abaixo do auxiliar
    client.post("/api/financeiro/titulos", json={"tipo": "RECEBER", "numero": "CNC-1", "parceiro_id": cliente["id"],
                                                 "vencimento": str(HOJE), "valor": 700})
    linhas = client.get(f"/api/contabil/conciliacao?data_base={HOJE}").json()
    clientes = next(l for l in linhas if "Clientes" in l["conta"])
    assert clientes["saldo_auxiliar"] >= 700 and clientes["diferenca"] != 0 and clientes["situacao"] == "PENDENTE"
    r = client.post("/api/contabil/conciliacao/justificar", json={
        "conta_id": clientes["conta_id"], "data_base": str(HOJE),
        "justificativa": "Título lançado no regime de caixa: contabiliza na baixa"})
    assert r.status_code == 200 and r.json()["situacao"] == "JUSTIFICADA"
    linhas = client.get(f"/api/contabil/conciliacao?data_base={HOJE}").json()
    assert next(l for l in linhas if l["conta_id"] == clientes["conta_id"])["situacao"] == "JUSTIFICADA"


def test_reabertura_registra_motivo_e_o_que_foi_lancado(client):
    caixa, capital = _conta(client, "1.1.01.001"), _conta(client, "3.1.01")
    mes = (HOJE.replace(day=1) - timedelta(days=1))
    data = mes.replace(day=10)
    client.post("/api/contabil/lancamentos", json={"data": str(data), "historico": "Aporte", "partidas":
                                                   _partidas(caixa, capital, 500)})
    # o fechamento é sequencial: fecha os meses anteriores da base de demonstração até o alvo
    a, m = mes.year - 2, mes.month
    while (a, m) <= (mes.year, mes.month):
        r = client.put("/api/contabil/periodos", json={"ano": a, "mes": m, "fechado": True})
        a, m = (a, m + 1) if m < 12 else (a + 1, 1)
    assert r.status_code == 200, r.text
    assert client.post("/api/contabil/periodos/reabrir", json={"ano": mes.year, "mes": mes.month,
                                                               "motivo": "curto"}).status_code == 422
    r = client.post("/api/contabil/periodos/reabrir", json={"ano": mes.year, "mes": mes.month,
                                                            "motivo": "Ajuste de provisão apontado pela auditoria"})
    assert r.status_code == 200, r.text
    lanc = client.post("/api/contabil/lancamentos", json={"data": str(data), "historico": "Ajuste pós-fechamento",
                                                          "partidas": _partidas(caixa, capital, 10)}).json()
    chk = client.get(f"/api/contabil/fechamento?ano={mes.year}&mes={mes.month}").json()
    assert any(p["codigo"] == "BALANCO" for p in chk["passos"])
    # v5 11-05: conciliação é obrigatória — sem justificativa formal o fechamento forçado é recusado
    r = client.post("/api/contabil/fechamento", json={"ano": mes.year, "mes": mes.month, "forcar": True,
                                                      "motivo": "Pendências de outras áreas aceitas pela controladoria"})
    if r.status_code == 422 and "Conciliação" in r.text:
        from calendar import monthrange
        base = mes.replace(day=monthrange(mes.year, mes.month)[1])
        for c in client.get(f"/api/contabil/conciliacao?data_base={base}").json():
            if c["situacao"] == "PENDENTE":
                assert client.post("/api/contabil/conciliacao/justificar", json={
                    "conta_id": c["conta_id"], "data_base": str(base),
                    "justificativa": "Diferença de saldo de abertura conferida pela controladoria"}).status_code == 200
    r = client.post("/api/contabil/fechamento", json={"ano": mes.year, "mes": mes.month, "forcar": True,
                                                      "motivo": "Pendências de outras áreas aceitas pela controladoria"})
    assert r.status_code == 200, r.text
    reab = client.get("/api/contabil/periodos/reaberturas").json()[0]
    assert reab["refechado_em"] and lanc["id"] in reab["lancamentos"]


def test_dfc_dmpl_e_diario(client):
    caixa, capital, despesa = _conta(client, "1.1.01.001"), _conta(client, "3.1.01"), _conta(client, "6.1.01")
    client.post("/api/contabil/lancamentos", json={"data": str(HOJE), "historico": "Aporte de capital",
                                                   "partidas": _partidas(caixa, capital, 3000)})
    client.post("/api/contabil/lancamentos", json={"data": str(HOJE), "historico": "Despesa paga",
                                                   "partidas": _partidas(despesa, caixa, 400)})
    inicio = HOJE.replace(day=1)
    d = client.get(f"/api/contabil/dfc?de={inicio}&ate={HOJE}").json()
    assert d["atividades"]["FINANCIAMENTO"]["total"] >= 3000 and d["atividades"]["OPERACIONAL"]["total"] <= -400
    assert d["confere"] is True
    m = client.get(f"/api/contabil/dmpl?de={inicio}&ate={HOJE}").json()
    assert m["saldo_final"] - m["saldo_inicial"] >= 3000
    diario = client.get(f"/api/contabil/diario?de={inicio}&ate={HOJE}").json()
    assert any(l["historico"] == "Aporte de capital" and len(l["partidas"]) == 2 for l in diario)


def test_ecd_fecha_bloco_9_e_preenche_termos(client):
    caixa, capital = _conta(client, "1.1.01.001"), _conta(client, "3.1.01")
    client.post("/api/contabil/lancamentos", json={"data": str(HOJE), "historico": "Aporte",
                                                   "partidas": _partidas(caixa, capital, 100)})
    corpo = {"ano": HOJE.year, "contador": {"nome": "Contador", "cpf": "11144477735", "crc": "SP1"},
             "responsavel": {"nome": "Diretor", "cpf": "52998224725"}}
    r = client.post("/api/contabil/ecd?conferir=true", json=corpo)
    assert r.status_code == 200, r.text
    assert r.json()["valido"] is True, r.json()["erros"]
    texto = client.post("/api/contabil/ecd", json=corpo).content.decode("latin-1")
    linhas = [l for l in texto.split("\r\n") if l]
    assert linhas[0].startswith("|0000|LECD|") and "{QTD_LIN}" not in texto
    i030 = next(l for l in linhas if l.startswith("|I030|")).split("|")
    assert int(i030[5]) == len(linhas)
    assert any(l.startswith("|I200|") for l in linhas) and any(l.startswith("|J900|") for l in linhas)


def test_consolidacao_elimina_saldo_entre_empresas(client):
    assert client.post("/api/contabil/consolidacao", json={"coligadas": [1], "data_base": str(HOJE)}).status_code == 422
    r = client.post("/api/coligadas", json={"codigo": 2, "razao_social": "Coligada Dois Ltda", "cnpj": "45678123000114"})
    assert r.status_code == 201, r.text
    col2 = r.json()
    r = client.post(f"/api/coligadas/{col2['id']}/filiais", json={
        "coligada_id": col2["id"], "codigo": "01", "razao_social": "Coligada Dois Ltda", "cnpj": "45678123000203",
        "cidade": "Manaus", "uf": "AM", "codigo_ibge": "1302603"})
    assert r.status_code == 201, r.text
    # a coligada 1 vende para a filial da coligada 2: saldo intercompany
    r = client.post("/api/cadastros/parceiros", json={"nome": "Coligada Dois Ltda", "cpf_cnpj": "45678123000203",
                                                      "tipo_pessoa": "J", "uf": "AM", "eh_cliente": True})
    assert r.status_code == 201, r.text
    client.post("/api/financeiro/titulos", json={"tipo": "RECEBER", "numero": "IC-1", "parceiro_id": r.json()["id"],
                                                 "vencimento": str(HOJE), "valor": 1000})
    d = client.post("/api/contabil/consolidacao", json={"coligadas": [1, col2["id"]], "data_base": str(HOJE)})
    assert d.status_code == 200, d.text
    d = d.json()
    inter = [e for e in d["eliminacoes"] if e["origem"] == "INTERCOMPANY"]
    assert len(inter) == 1 and inter[0]["valor"] == 1000 and d["total_eliminado"] == 1000


def test_painel_contabil(client):
    d = client.get(f"/api/contabil/painel?ano={HOJE.year}&mes={HOJE.month}").json()
    assert {"resultado_mes", "ativo", "lotes_pendentes", "conciliacoes_pendentes"} <= set(d)
