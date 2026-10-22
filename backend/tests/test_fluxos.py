from datetime import date, datetime, timedelta

from app.common import feriados_nacionais
from app.modules.fiscal.nfe import montar_chave

HOJE = date.today()


def _id(client, path, campo, valor):
    return next(x["id"] for x in client.get(path).json() if x[campo] == valor)


def _tipo(client, codigo):
    return _id(client, "/api/movimentos/tipos", "codigo", codigo)


def _ids(client):
    return {
        "fornecedor": _id(client, "/api/cadastros/parceiros", "nome", "Distribuidora Beta Ltda"),
        "alfa": _id(client, "/api/cadastros/parceiros", "nome", "Construtora Alfa Ltda"),
        "maria": _id(client, "/api/cadastros/parceiros", "nome", "Maria da Silva"),
        "cimento": _id(client, "/api/cadastros/produtos", "codigo", "1001"),
        "tinta": _id(client, "/api/cadastros/produtos", "codigo", "2001"),
        "c30": _id(client, "/api/cadastros/condicoes-pagamento", "codigo", "003"),
        "c3x": _id(client, "/api/cadastros/condicoes-pagamento", "codigo", "004"),
        "avista": _id(client, "/api/cadastros/condicoes-pagamento", "codigo", "002"),
        "banco": _id(client, "/api/financeiro/contas", "descricao", "Banco do Brasil"),
    }


def _comprar(client, ids, numero=123, qtd=200, custo=30):
    """Pedido de compra -> aprovação -> recebimento da NF do fornecedor."""
    r = client.post("/api/movimentos", json={
        "tipo_id": _tipo(client, "1.1.01"), "parceiro_id": ids["fornecedor"], "condicao_pagamento_id": ids["c30"],
        "itens": [{"produto_id": ids["cimento"], "quantidade": qtd, "preco_unitario": custo}]})
    assert r.status_code == 201, r.text
    pedido = r.json()
    assert pedido["valor_icms"] == qtd * custo * 0.18  # prévia de impostos no pedido
    assert client.post(f"/api/movimentos/{pedido['id']}/faturar").status_code == 422  # exige aprovação
    assert client.post(f"/api/movimentos/{pedido['id']}/aprovar").json()["status"] == "APROVADO"
    chave = montar_chave("SP", datetime.now(), "12345678000195", "55", "1", numero)
    r = client.post(f"/api/movimentos/{pedido['id']}/faturar",
                    json={"numero": numero, "serie": "1", "chave_acesso": chave})
    assert r.status_code == 201, r.text
    return pedido, r.json(), chave


def test_compra_gera_estoque_custo_financeiro_e_contabil(client):
    ids = _ids(client)
    pedido, nota, chave = _comprar(client, ids)
    assert nota["status"] == "CONCLUIDO" and nota["valor_total"] == 6000
    # custo = (6000 - ICMS 1080 - PIS 81,18 - COFINS 373,92) / 200 (Lei 14.592/2023: sem ICMS na base)
    item = nota["itens"][0]
    assert item["credito_icms"] == 1080 and item["valor_pis"] == 81.18 and item["valor_cofins"] == 373.92
    assert item["custo_unitario"] == round((6000 - 1080 - 81.18 - 373.92) / 200, 4)
    assert client.get(f"/api/movimentos/{pedido['id']}").json()["status"] == "ATENDIDO"
    saldos = client.get("/api/estoque/saldos").json()
    assert saldos[0]["quantidade"] == 200 and saldos[0]["custo_medio"] == item["custo_unitario"]
    titulos = client.get(f"/api/movimentos/{nota['id']}/titulos").json()
    assert [(t["tipo"], t["valor"]) for t in titulos] == [("PAGAR", 6000)]
    lanc = client.get("/api/contabil/lancamentos?origem=MOVIMENTO").json()[0]
    assert sum(p["valor"] for p in lanc["partidas"] if p["tipo"] == "D") == 6000
    # mesma nota do fornecedor não pode entrar duas vezes; chave inconsistente é rejeitada
    novo = client.post("/api/movimentos", json={
        "tipo_id": _tipo(client, "1.2.01"), "parceiro_id": ids["fornecedor"], "condicao_pagamento_id": ids["c30"],
        "numero": 123, "serie": "1", "chave_acesso": chave,
        "itens": [{"produto_id": ids["cimento"], "quantidade": 1, "preco_unitario": 30}]})
    assert novo.status_code == 422 and "já foi lançada" in novo.json()["detail"]
    errada = client.post("/api/movimentos", json={
        "tipo_id": _tipo(client, "1.2.01"), "parceiro_id": ids["fornecedor"], "condicao_pagamento_id": ids["c30"],
        "numero": 124, "serie": "1", "chave_acesso": chave,
        "itens": [{"produto_id": ids["cimento"], "quantidade": 1, "preco_unitario": 30}]})
    assert errada.status_code == 422 and "chave" in errada.json()["detail"].lower()


def test_venda_faturamento_parcial_devolucao_e_cancelamento(client):
    ids = _ids(client)
    _comprar(client, ids)
    r = client.post("/api/movimentos", json={
        "tipo_id": _tipo(client, "2.1.01"), "parceiro_id": ids["alfa"], "condicao_pagamento_id": ids["c3x"],
        "valor_frete": 30, "itens": [{"produto_id": ids["cimento"], "quantidade": 100, "desconto_percentual": 5}]})
    assert r.status_code == 201, r.text
    pedido = r.json()
    assert pedido["valor_produtos"] == 4290 and pedido["valor_desconto"] == 214.5
    item_id = pedido["itens"][0]["id"]
    client.post(f"/api/movimentos/{pedido['id']}/aprovar")
    r = client.post(f"/api/movimentos/{pedido['id']}/faturar", json={"itens": [{"item_id": item_id, "quantidade": 60}]})
    assert r.status_code == 201, r.text
    nf = r.json()
    assert nf["numero"] == 1 and len(nf["chave_acesso"]) == 44 and nf["status"] == "CONCLUIDO"
    assert nf["itens"][0]["cfop"] == "5102" and nf["valor_frete"] == 18
    assert client.get(f"/api/movimentos/{pedido['id']}").json()["status"] == "ATENDIDO_PARCIAL"
    xml = client.get(f"/api/movimentos/{nf['id']}/xml").text
    assert nf["chave_acesso"] in xml and "<CFOP>5102</CFOP>" in xml and "<indIEDest>1</indIEDest>" in xml
    assert len(client.get(f"/api/movimentos/{nf['id']}/titulos").json()) == 3
    assert client.get("/api/estoque/saldos").json()[0]["quantidade"] == 140

    # faturar mais que o saldo do pedido -> erro
    r = client.post(f"/api/movimentos/{pedido['id']}/faturar", json={"itens": [{"item_id": item_id, "quantidade": 41}]})
    assert r.status_code == 422 and "saldo pendente" in r.json()["detail"]

    # devolução parcial: compensa o título em aberto e volta o estoque pelo custo da venda
    r = client.post(f"/api/movimentos/{nf['id']}/devolver",
                    json={"itens": [{"item_id": nf["itens"][0]["id"], "quantidade": 10}]})
    assert r.status_code == 201, r.text
    dev = r.json()
    assert dev["itens"][0]["cfop"] == "1202" and dev["valor_icms"] == round(nf["valor_icms"] / 6, 2)
    assert client.get("/api/estoque/saldos").json()[0]["quantidade"] == 150
    titulos = client.get(f"/api/movimentos/{nf['id']}/titulos").json()
    assert titulos[0]["status"] == "PARCIAL" and round(titulos[0]["valor"] - titulos[0]["saldo"], 2) == dev["valor_total"]

    # não cancela a NF com devolução ativa; cancela a devolução e depois a NF
    motivo = {"motivo": "Cancelamento solicitado pelo cliente para teste"}
    assert client.post(f"/api/movimentos/{nf['id']}/cancelar", json=motivo).status_code == 422
    assert client.post(f"/api/movimentos/{dev['id']}/cancelar", json={"motivo": "curto"}).status_code == 422
    assert client.post(f"/api/movimentos/{dev['id']}/cancelar", json=motivo).status_code == 200
    assert client.post(f"/api/movimentos/{nf['id']}/cancelar", json=motivo).status_code == 200
    assert client.get("/api/estoque/saldos").json()[0]["quantidade"] == 200
    assert {t["status"] for t in client.get(f"/api/movimentos/{nf['id']}/titulos").json()} == {"CANCELADO"}
    assert client.get(f"/api/movimentos/{pedido['id']}").json()["status"] == "APROVADO"
    estornos = client.get("/api/contabil/lancamentos?origem=MOVIMENTO").json()
    assert sum(1 for lanc in estornos if lanc["estorno_de_id"]) == 2  # NF de venda e devolução


def test_estoque_insuficiente_e_credito(client):
    ids = _ids(client)
    r = client.post("/api/movimentos", json={
        "tipo_id": _tipo(client, "2.2.01"), "parceiro_id": ids["alfa"], "condicao_pagamento_id": ids["c30"],
        "itens": [{"produto_id": ids["cimento"], "quantidade": 5}]})
    assert r.status_code == 201
    r = client.post(f"/api/movimentos/{r.json()['id']}/concluir")
    assert r.status_code == 422 and "Estoque insuficiente" in r.json()["detail"]
    _comprar(client, ids, qtd=3000)
    r = client.post("/api/movimentos", json={
        "tipo_id": _tipo(client, "2.1.01"), "parceiro_id": ids["alfa"], "condicao_pagamento_id": ids["c30"],
        "itens": [{"produto_id": ids["cimento"], "quantidade": 2500}]})
    r = client.post(f"/api/movimentos/{r.json()['id']}/aprovar")
    assert r.status_code == 422 and "Limite de crédito" in r.json()["detail"]
    # desconto acima do permitido ao vendedor
    vendedor = client.get("/api/cadastros/vendedores").json()[0]["id"]
    r = client.post("/api/movimentos", json={
        "tipo_id": _tipo(client, "2.1.01"), "parceiro_id": ids["alfa"], "condicao_pagamento_id": ids["c30"],
        "vendedor_id": vendedor, "itens": [{"produto_id": ids["cimento"], "quantidade": 1, "desconto_percentual": 15}]})
    assert r.status_code == 422 and "desconto" in r.json()["detail"]


def test_difal_st_e_apuracao_icms(client):
    ids = _ids(client)
    _comprar(client, ids)
    # cliente não contribuinte em MG -> DIFAL (alíquota de MG cadastrada só para o teste)
    client.put("/api/fiscal/aliquotas-uf", json={"uf": "MG", "aliquota_interna": 18, "fcp": 2})
    cli = client.post("/api/cadastros/parceiros", json={
        "tipo_pessoa": "F", "cpf_cnpj": "123.456.789-09", "nome": "João de Minas", "uf": "MG", "cidade": "Belo Horizonte",
        "codigo_ibge": "3106200", "logradouro": "Av. Afonso Pena", "numero": "1", "cep": "30130000"}).json()
    r = client.post("/api/movimentos", json={
        "tipo_id": _tipo(client, "2.2.01"), "parceiro_id": cli["id"], "condicao_pagamento_id": ids["avista"],
        "itens": [{"produto_id": ids["cimento"], "quantidade": 10, "preco_unitario": 100}]})
    nf = client.post(f"/api/movimentos/{r.json()['id']}/concluir").json()
    item = nf["itens"][0]
    assert item["cfop"] == "6102" and item["aliq_icms"] == 12 and item["valor_icms"] == 120
    assert item["valor_difal"] == 73.17 and item["valor_fcp_destino"] == 21.46
    assert client.get(f"/api/fiscal/difal?ano={HOJE.year}&mes={HOJE.month}").json() == [
        {"uf": "MG", "difal": 73.17, "fcp": 21.46}]

    ap = client.get(f"/api/fiscal/apuracao/ICMS?ano={HOJE.year}&mes={HOJE.month}").json()
    assert ap["debitos"] == 120 and ap["creditos"] == 1080 and ap["saldo_credor_transportar"] == 960
    livro = client.get(f"/api/fiscal/livro/SAIDA?inicio={HOJE.replace(day=1)}&fim={HOJE}").json()
    assert livro["resumo_cfop"][0]["cfop"] == "6102" and livro["resumo_cfop"][0]["icms"] == 120
    # fechar a apuração bloqueia documentos fiscais do período
    assert client.post(f"/api/fiscal/apuracao/ICMS/fechar?ano={HOJE.year}&mes={HOJE.month}").status_code == 200
    r = client.post(f"/api/movimentos/{nf['id']}/cancelar", json={"motivo": "Teste de período fiscal fechado"})
    assert r.status_code == 422 and "fechada" in r.json()["detail"]
    assert client.post(f"/api/fiscal/apuracao/ICMS/reabrir?ano={HOJE.year}&mes={HOJE.month}").status_code == 200


def test_regra_fiscal_invalida(client):
    r = client.post("/api/fiscal/regras", json={"descricao": "Regra teste", "operacao": "SAIDA", "cfop_interno": "1102",
                                                "cfop_interestadual": "6102", "cst_icms": "00"})
    assert r.status_code == 422
    r = client.post("/api/fiscal/regras", json={"descricao": "Regra teste", "operacao": "SAIDA", "cfop_interno": "5102",
                                                "cfop_interestadual": "6102", "cst_icms": "20"})
    assert r.status_code == 422 and "redução" in str(r.json())


def test_financeiro_baixa_contabil_e_relatorios(client):
    ids = _ids(client)
    _comprar(client, ids)
    titulo = client.get("/api/financeiro/titulos?tipo=PAGAR").json()[0]
    r = client.post(f"/api/financeiro/titulos/{titulo['id']}/baixas",
                    json={"conta_bancaria_id": ids["banco"], "valor": 1000, "juros": 10})
    assert r.status_code == 201, r.text
    lanc = client.get("/api/contabil/lancamentos?origem=BAIXA").json()[0]
    assert {(p["conta_codigo"], p["tipo"], p["valor"]) for p in lanc["partidas"]} == {
        ("2.1.01.001", "D", 1000), ("6.2.01", "D", 10), ("1.1.01.002", "C", 1010)}
    inicio = HOJE.replace(month=1, day=1)
    balancete = client.get(f"/api/contabil/balancete?inicio={inicio}&fim={HOJE}").json()
    raiz = {l["codigo"]: l for l in balancete if l["nivel"] == 1}
    assert round(sum(l["saldo_atual"] for l in raiz.values()), 2) == 0  # partidas dobradas
    assert client.get(f"/api/contabil/balanco?data={HOJE}").json()["fechado"] is True
    dre = client.get(f"/api/contabil/dre?inicio={inicio}&fim={HOJE}").json()
    assert dre["resultado"] == -10
    # estorno da baixa devolve saldo e estorna o lançamento
    assert client.post(f"/api/financeiro/baixas/{r.json()['id']}/estornar",
                       json={"data": str(HOJE), "motivo": "Pagamento lançado em duplicidade"}).status_code == 200
    assert client.get(f"/api/financeiro/titulos/{titulo['id']}").json()["saldo"] == 6000
    # título manual com natureza de despesa: provisão contábil
    r = client.post("/api/financeiro/titulos", json={
        "tipo": "PAGAR", "numero": "ALUGUEL", "parceiro_id": ids["fornecedor"], "vencimento": str(HOJE),
        "valor": 2500, "natureza_id": _id(client, "/api/cadastros/naturezas", "codigo", "2.02")})
    assert r.status_code == 201
    r = client.post("/api/financeiro/titulos", json={
        "tipo": "PAGAR", "numero": "X1", "parceiro_id": ids["fornecedor"], "vencimento": str(HOJE), "valor": 10,
        "natureza_id": _id(client, "/api/cadastros/naturezas", "codigo", "1.01")})
    assert r.status_code == 422 and "natureza" in r.json()["detail"].lower()


def test_contabil_lancamento_periodo_e_apuracao(client):
    contas = {c["codigo"]: c["id"] for c in client.get("/api/contabil/contas").json()}
    ruim = client.post("/api/contabil/lancamentos", json={"data": str(HOJE), "historico": "X", "partidas": [
        {"conta_id": contas["6.1.05"], "tipo": "D", "valor": 100},
        {"conta_id": contas["1.1.01.001"], "tipo": "C", "valor": 90}]})
    assert ruim.status_code == 422 and "desbalanceado" in ruim.json()["detail"]
    sintetica = client.post("/api/contabil/lancamentos", json={"data": str(HOJE), "historico": "X", "partidas": [
        {"conta_id": contas["6.1"], "tipo": "D", "valor": 100},
        {"conta_id": contas["1.1.01.001"], "tipo": "C", "valor": 100}]})
    assert sintetica.status_code == 422 and "sintética" in sintetica.json()["detail"]
    ok = client.post("/api/contabil/lancamentos", json={"data": str(HOJE), "historico": "Material de escritório",
                                                        "partidas": [
        {"conta_id": contas["6.1.05"], "tipo": "D", "valor": 100},
        {"conta_id": contas["1.1.01.001"], "tipo": "C", "valor": 100}]})
    assert ok.status_code == 201
    # conta filha de conta analítica é rejeitada
    r = client.post("/api/contabil/contas", json={"codigo": "6.1.05.001", "descricao": "Sub", "tipo": "ANALITICA",
                                                   "natureza": "DEVEDORA", "grupo": "DESPESA"})
    assert r.status_code == 422
    apur = client.post("/api/contabil/apuracao-resultado", json={"data": str(HOJE)})
    assert apur.status_code == 200
    assert client.get(f"/api/contabil/balanco?data={HOJE}").json()["resultado_nao_apurado"] == 0
    client.put("/api/contabil/periodos", json={"ano": HOJE.year, "mes": HOJE.month, "fechado": False})
    if HOJE.month > 1:  # fechamento sequencial: meses anteriores com lançamentos precisam fechar antes
        r = client.put("/api/contabil/periodos", json={"ano": HOJE.year, "mes": HOJE.month, "fechado": True})
        assert r.status_code == 422
        for mes in range(1, HOJE.month):
            client.put("/api/contabil/periodos", json={"ano": HOJE.year, "mes": mes, "fechado": True})
    assert client.put("/api/contabil/periodos", json={"ano": HOJE.year, "mes": HOJE.month,
                                                      "fechado": True}).status_code == 200
    r = client.post("/api/contabil/lancamentos", json={"data": str(HOJE), "historico": "Y", "partidas": [
        {"conta_id": contas["6.1.05"], "tipo": "D", "valor": 1}, {"conta_id": contas["1.1.01.001"], "tipo": "C",
                                                                  "valor": 1}]})
    assert r.status_code == 422 and "fechado" in r.json()["detail"]


def test_patrimonio_depreciacao(client):
    grupo = _id(client, "/api/patrimonio/grupos", "codigo", "01")
    aquisicao = (HOJE.replace(day=1) - timedelta(days=1)).replace(day=1)  # 1º dia do mês anterior
    r = client.post("/api/patrimonio/bens", json={"plaqueta": "PAT-001", "descricao": "Balcão", "grupo_id": grupo,
                                                   "data_aquisicao": str(aquisicao), "valor_aquisicao": 12000})
    assert r.status_code == 201
    bem = r.json()["id"]
    r = client.post("/api/patrimonio/calculos", json={"ano": aquisicao.year, "mes": aquisicao.month})
    assert r.json()["valor_total"] == 100  # 12.000 x 10% / 12
    r = client.post("/api/patrimonio/calculos", json={"ano": HOJE.year + 1, "mes": 1})
    assert r.status_code == 422 and "sequencial" in r.json()["detail"]
    r = client.post(f"/api/patrimonio/bens/{bem}/baixar", json={"data": str(HOJE), "valor_venda": 11000,
                                                                "motivo": "Venda"})
    assert r.json() == {"valor_contabil": 11900, "depreciacao_acumulada": 100, "resultado": -900}
    lanc = client.get("/api/contabil/lancamentos?origem=BAIXA_BEM").json()[0]
    assert lanc["valor"] == 12000


def _segunda_util(apos: date) -> date:
    d = apos
    while True:
        feriados = feriados_nacionais(d.year) | feriados_nacionais(d.year + 1)
        if d.weekday() == 0 and not any((d + timedelta(days=k)) in feriados for k in range(3)):
            return d
        d += timedelta(days=1)


def test_folha_mensal_adiantamento_ferias(client):
    funcs = {f["matricula"]: f for f in client.get("/api/folha/funcionarios").json()}
    carlos = funcs["0001"]
    he = _id(client, "/api/folha/eventos", "codigo", "002")
    assert client.post("/api/folha/lancamentos", json={"funcionario_id": carlos["id"], "ano": HOJE.year,
                                                       "mes": HOJE.month, "evento_id": he, "referencia": 10}
                       ).status_code == 201
    adiant = client.post("/api/folha/folhas", json={"ano": HOJE.year, "mes": HOJE.month, "tipo": "ADIANTAMENTO"}).json()
    r = client.post("/api/folha/folhas", json={"ano": HOJE.year, "mes": HOJE.month, "tipo": "MENSAL"})
    assert r.status_code == 422  # adiantamento aberto na competência precisa ser fechado antes
    client.post(f"/api/folha/folhas/{adiant['id']}/fechar")
    folha = client.post("/api/folha/folhas", json={"ano": HOJE.year, "mes": HOJE.month, "tipo": "MENSAL"}).json()
    hs = {h["matricula"]: h for h in client.get(f"/api/folha/folhas/{folha['id']}/holerites").json()}
    h = {i["codigo"]: i["valor"] for i in hs["0001"]["itens"]}
    valor_he = round(3000 / 220 * 1.5 * 10, 2)
    assert h["001"] == 3000 and h["002"] == valor_he and "005" in h  # DSR sobre horas extras
    assert h["060"] == 1200 and h["061"] == 180  # adiantamento 40% e VT limitado a 6% do salário
    assert hs["0001"]["fgts"] == round(hs["0001"]["base_fgts"] * 0.08, 2)
    assert hs["0002"]["irrf"] > 0 and hs["0002"]["inss"] == 711.51  # 6.500: faixas progressivas
    resumo = client.get(f"/api/folha/folhas/{folha['id']}/resumo").json()
    assert resumo["inss_patronal"] > 0
    assert client.post(f"/api/folha/folhas/{folha['id']}/fechar").json()["status"] == "FECHADA"
    lanc = client.get("/api/contabil/lancamentos?origem=FOLHA").json()
    assert len(lanc) == 1  # só a mensal reconhece despesa (adiantamento é antecipação)

    sexta = _segunda_util(HOJE + timedelta(days=40)) + timedelta(days=4)
    r = client.post("/api/folha/ferias", json={"funcionario_id": carlos["id"], "inicio_gozo": str(sexta), "dias": 30})
    assert r.status_code == 422 and "134" in r.json()["detail"]
    segunda = _segunda_util(HOJE + timedelta(days=40))
    r = client.post("/api/folha/ferias", json={"funcionario_id": carlos["id"], "inicio_gozo": str(segunda),
                                               "dias": 10, "abono_dias": 10})
    assert r.status_code == 422 and "14 dias" in r.json()["detail"]
    r = client.post("/api/folha/ferias", json={"funcionario_id": carlos["id"], "inicio_gozo": str(segunda),
                                               "dias": 20, "abono_dias": 10})
    assert r.status_code == 201, r.text
    ferias = r.json()
    assert ferias["aquisitivo_inicio"] == "2024-03-01" and ferias["data_pagamento"] == str(segunda - timedelta(days=2))
    recibo = {i["codigo"]: i["valor"] for i in client.get(f"/api/folha/ferias/{ferias['id']}/recibo").json()["itens"]}
    assert recibo["090"] > 2000 and abs(recibo["091"] - recibo["090"] / 3) <= 0.01 and recibo["092"] > 0


def test_rescisao_sem_justa_causa(client):
    ana = next(f for f in client.get("/api/folha/funcionarios").json() if f["matricula"] == "0002")
    r = client.post("/api/folha/rescisoes", json={"funcionario_id": ana["id"], "data_desligamento": str(HOJE),
                                                   "tipo": "SEM_JUSTA_CAUSA", "aviso": "INDENIZADO"})
    assert r.status_code == 201, r.text
    resc = r.json()
    anos = HOJE.year - 2025 - ((HOJE.month, HOJE.day) < (2, 10))
    assert resc["dias_aviso"] == 30 + 3 * anos
    assert resc["multa_fgts"] == round(resc["saldo_fgts"] * 0.4, 2)
    recibo = {i["codigo"] for i in client.get(f"/api/folha/rescisoes/{resc['id']}/recibo").json()["itens"]}
    assert {"100", "101", "102", "105", "107"} <= recibo
    assert client.get("/api/folha/funcionarios?situacao=DEMITIDO").json()[0]["id"] == ana["id"]


def test_funcionario_validacoes(client):
    cargo = client.get("/api/folha/cargos").json()[0]["id"]
    dep = client.get("/api/folha/departamentos").json()[0]["id"]
    base = {"matricula": "0009", "nome": "Teste da Silva", "cpf": "529.982.247-25", "pis": "120.52235.67-3",
            "data_nascimento": "2000-01-01", "sexo": "M", "data_admissao": str(HOJE), "cargo_id": cargo,
            "departamento_id": dep, "salario": 2000}
    assert client.post("/api/folha/funcionarios", json={**base, "pis": "12052235674"}).status_code == 422
    assert client.post("/api/folha/funcionarios", json={**base, "salario": 1000}).status_code == 422
    assert client.post("/api/folha/funcionarios", json={**base, "data_nascimento": str(HOJE.replace(year=HOJE.year - 15))}
                       ).status_code == 422
    assert client.post("/api/folha/funcionarios", json={**base, "insalubridade_grau": 20, "periculosidade": True}
                       ).status_code == 422
    assert client.post("/api/folha/funcionarios", json={**base, "tipo_contrato": "EXPERIENCIA",
                                                        "data_fim_experiencia": str(HOJE + timedelta(days=95))}
                       ).status_code == 422
    assert client.post("/api/folha/funcionarios", json=base).status_code == 201


def test_cadastro_parceiro_ie(client):
    base = {"tipo_pessoa": "J", "cpf_cnpj": "12.ABC.345/01DE-35", "nome": "Nova Empresa", "uf": "SP",
            "contribuinte_icms": 1}
    assert client.post("/api/cadastros/parceiros", json=base).status_code == 422  # contribuinte sem IE
    assert client.post("/api/cadastros/parceiros", json={**base, "inscricao_estadual": "110.042.490.115"}
                       ).status_code == 422
    r = client.post("/api/cadastros/parceiros", json={**base, "inscricao_estadual": "110.042.490.114"})
    assert r.status_code == 201 and r.json()["cpf_cnpj"] == "12ABC34501DE35"
    assert client.post("/api/cadastros/produtos", json={"codigo": "X", "descricao": "Sem NCM"}).status_code == 422
    assert client.post("/api/cadastros/produtos", json={"codigo": "X", "descricao": "EAN ruim", "ncm": "25232910",
                                                        "gtin": "7891000315508"}).status_code == 422
