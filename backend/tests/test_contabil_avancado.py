"""Contabilidade avançada: dimensões livres, eventos de baixa e encargos, reconhecimento de receita (CPC 47),
espelhos intercompany na consolidação e drill-down do balancete até o documento."""
from datetime import date, timedelta
from decimal import Decimal

HOJE = date.today()
INICIO_MES = HOJE.replace(day=1)
ultimo_dia = (INICIO_MES + timedelta(days=32)).replace(day=1) - timedelta(days=1)


def _conta(client, codigo):
    return next(c["id"] for c in client.get("/api/contabil/contas").json() if c["codigo"] == codigo)


def _nova_conta(client, codigo, descricao, natureza, grupo):
    r = client.post("/api/contabil/contas", json={"codigo": codigo, "descricao": descricao, "tipo": "ANALITICA",
                                                   "natureza": natureza, "grupo": grupo})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _natureza(client, codigo):
    return next(n["id"] for n in client.get("/api/cadastros/naturezas").json() if n["codigo"] == codigo)


def test_dimensao_obrigatoria_na_conta_e_saldo_por_valor_com_drill(client):
    r = client.post("/api/contabil/dimensoes", json={"codigo": "proj", "descricao": "Projeto", "obrigatoria_em": "6.1"})
    assert r.status_code == 201, r.text
    dim = r.json()
    assert dim["codigo"] == "PROJ"
    p1 = client.post(f"/api/contabil/dimensoes/{dim['id']}/valores", json={"codigo": "OBRA-1", "descricao": "Obra Centro"}).json()
    p2 = client.post(f"/api/contabil/dimensoes/{dim['id']}/valores", json={"codigo": "OBRA-2", "descricao": "Obra Norte"}).json()
    assert client.post(f"/api/contabil/dimensoes/{dim['id']}/valores", json={"codigo": "OBRA-1", "descricao": "Dup"}).status_code == 422
    outra = client.post("/api/contabil/dimensoes", json={"codigo": "CANAL", "descricao": "Canal"}).json()
    loja = client.post(f"/api/contabil/dimensoes/{outra['id']}/valores", json={"codigo": "LOJA", "descricao": "Loja"}).json()
    desp, caixa = _conta(client, "6.1.05"), _conta(client, "1.1.01.001")

    def lancar(valor, dims):
        return client.post("/api/contabil/lancamentos", json={"data": str(HOJE), "historico": "Despesa de obra", "partidas": [
            {"conta_id": desp, "tipo": "D", "valor": valor, "dimensoes": dims},
            {"conta_id": caixa, "tipo": "C", "valor": valor}]})

    r = lancar(100, None)
    assert r.status_code == 422 and "exige a dimensão Projeto" in r.text
    assert lancar(100, {str(dim["id"]): loja["id"]}).status_code == 422  # valor de outra dimensão
    assert lancar(300, {str(dim["id"]): p1["id"]}).status_code == 201
    assert lancar(200, {str(dim["id"]): p2["id"], str(outra["id"]): loja["id"]}).status_code == 201
    assert lancar(50, {str(dim["id"]): p1["id"]}).status_code == 201
    s = client.get(f"/api/contabil/dimensoes/{dim['id']}/saldos?inicio={INICIO_MES}&fim={HOJE}&conta=6").json()
    por = {l["codigo"]: l for l in s["linhas"]}
    assert por["OBRA-1"]["saldo"] == 350 and por["OBRA-2"]["saldo"] == 200
    # valor inativo não recebe lançamento
    client.put(f"/api/contabil/dimensoes/{dim['id']}/valores/{p2['id']}", json={"codigo": "OBRA-2", "descricao": "Obra Norte", "ativo": False})
    assert lancar(10, {str(dim["id"]): p2["id"]}).status_code == 422

    d = client.get(f"/api/contabil/drill?conta_id={desp}&inicio={INICIO_MES}&fim={HOJE}").json()
    ultima = d["linhas"][-1]
    assert ultima["documento"]["descricao"] == "Lançamento manual" and ultima["debito"] == 50
    assert ultima["dimensoes"] == [{"dimensao": "PROJ", "valor": "OBRA-1", "descricao": "Obra Centro"}]
    assert ultima["contrapartidas"][0]["conta"].startswith("1.1.01.001")
    origem = client.get(f"/api/contabil/lancamentos/{ultima['lancamento_id']}/origem").json()
    assert len(origem["partidas"]) == 2
    sintetica = client.get(f"/api/contabil/drill?conta_id={_conta(client, '6.1')}&inicio={INICIO_MES}&fim={HOJE}").json()
    assert sintetica["sintetica"] is True and any(c["conta_id"] == desp for c in sintetica["contas"])


def test_eventos_de_baixa_separam_multa_dos_juros_e_drill_leva_ao_titulo(client):
    banco = next(c for c in client.get("/api/financeiro/contas").json() if c["descricao"] == "Banco do Brasil")
    cliente = client.get("/api/cadastros/parceiros?eh_cliente=true").json()[0]
    natureza = _natureza(client, "1.02")

    def receber(numero):
        t = client.post("/api/financeiro/titulos", json={"tipo": "RECEBER", "numero": numero, "parceiro_id": cliente["id"],
                                                         "natureza_id": natureza, "vencimento": str(HOJE), "valor": 1000})
        assert t.status_code == 201, t.text
        b = client.post(f"/api/financeiro/titulos/{t.json()['id']}/baixas", json={
            "conta_bancaria_id": banco["id"], "valor": 1000, "juros": 10, "multa": 20, "forma_pagamento": "PIX"})
        assert b.status_code in (200, 201), b.text
        return t.json()

    juros = _conta(client, "4.3.01")
    receber("EVB-1")
    antes = client.get(f"/api/contabil/drill?conta_id={juros}&inicio={INICIO_MES}&fim={HOJE}").json()["linhas"]
    assert antes[-1]["credito"] == 30  # sem evento: juros e multa juntos no parâmetro
    multas = _nova_conta(client, "4.3.03", "Multas recebidas", "CREDORA", "RECEITA")
    assert client.post("/api/contabil/eventos-baixa", json={"tipo_titulo": "RECEBER", "campo": "MULTA", "conta_id": _conta(client, "4.3")}).status_code == 422
    r = client.post("/api/contabil/eventos-baixa", json={"tipo_titulo": "RECEBER", "campo": "MULTA", "conta_id": multas,
                                                          "historico": "Multa {titulo} - {parceiro}"})
    assert r.status_code == 201, r.text
    assert client.post("/api/contabil/eventos-baixa", json={"tipo_titulo": "RECEBER", "campo": "MULTA",
                                                             "conta_id": multas}).status_code == 422  # duplicado
    t = receber("EVB-2")
    d = client.get(f"/api/contabil/drill?conta_id={multas}&inicio={INICIO_MES}&fim={HOJE}").json()
    assert len(d["linhas"]) == 1 and d["linhas"][0]["credito"] == 20
    assert d["linhas"][0]["historico"].startswith("Multa EVB-2/1")
    doc = d["linhas"][0]["documento"]
    assert doc["titulo_id"] == t["id"] and doc["link"] == "/financeiro/receber" and doc["descricao"].startswith("Baixa do título")
    depois = client.get(f"/api/contabil/drill?conta_id={juros}&inicio={INICIO_MES}&fim={HOJE}").json()["linhas"]
    assert depois[-1]["credito"] == 10
    # evento por forma de pagamento é mais específico que o geral
    juros_pix = _nova_conta(client, "4.3.04", "Juros recebidos via Pix", "CREDORA", "RECEITA")
    client.post("/api/contabil/eventos-baixa", json={"tipo_titulo": "RECEBER", "campo": "JUROS", "conta_id": juros_pix,
                                                     "forma_pagamento": "PIX"})
    receber("EVB-3")
    assert client.get(f"/api/contabil/drill?conta_id={juros_pix}&inicio={INICIO_MES}&fim={HOJE}").json()["linhas"][0]["credito"] == 10


def test_reconhecimento_de_receita_cpc47_linear_ponto_e_percentual(client):
    diferida = _nova_conta(client, "2.1.04.002", "Receita diferida (passivo de contrato)", "CREDORA", "PASSIVO")
    ativo_ct = _nova_conta(client, "1.1.02.002", "Ativo de contrato", "DEVEDORA", "ATIVO")
    receita = _conta(client, "4.1.01")
    cliente = client.get("/api/cadastros/parceiros?eh_cliente=true").json()[0]
    fim = INICIO_MES + timedelta(days=364)
    base = {"parceiro_id": cliente["id"], "numero": "CT-100", "descricao": "Licença + suporte anual", "valor_total": 12000,
            "data_contrato": str(INICIO_MES), "conta_receita_id": receita, "conta_diferida_id": diferida,
            "conta_ativo_contrato_id": ativo_ct}
    assert client.post("/api/contabil/receitas", json={**base, "obrigacoes": [
        {"descricao": "Suporte", "preco_individual": 9000, "metodo": "LINEAR"}]}).status_code == 422  # linear sem período
    r = client.post("/api/contabil/receitas", json={**base, "obrigacoes": [
        {"descricao": "Licença", "preco_individual": 6000, "metodo": "PONTO"},
        {"descricao": "Suporte 12 meses", "preco_individual": 9000, "metodo": "LINEAR", "inicio": str(INICIO_MES),
         "fim": str(fim)}]})
    assert r.status_code == 201, r.text
    c = r.json()
    licenca, suporte = c["obrigacoes"]
    assert licenca["preco_alocado"] == 4800 and suporte["preco_alocado"] == 7200  # alocação pelo preço isolado
    # fatura tudo antecipado: título a receber e passivo de contrato
    c = client.post(f"/api/contabil/receitas/{c['id']}/faturar", json={"valor": 12000, "data": str(INICIO_MES),
                                                                       "vencimento": str(INICIO_MES + timedelta(days=30))}).json()
    assert c["faturado"] == 12000 and c["passivo_contrato"] == 12000
    titulo_id = c["movimentos"][0]["titulo_id"]
    titulo = client.get(f"/api/financeiro/titulos/{titulo_id}").json()
    assert titulo["valor"] == 12000 and titulo["origem"] == "CONTRATO_RECEITA"
    assert client.post(f"/api/contabil/receitas/{c['id']}/faturar", json={"valor": 1, "data": str(HOJE),
                                                                           "vencimento": str(HOJE)}).status_code == 422
    # reconhecimento linear pro rata dia; a licença só quando entregue
    c = client.post(f"/api/contabil/receitas/{c['id']}/reconhecer", json={"ate": str(HOJE)}).json()
    dias = (HOJE - INICIO_MES).days + 1
    esperado = float((Decimal(7200) * dias / 365).quantize(Decimal("0.01")))
    assert c["reconhecido"] == esperado
    assert client.post(f"/api/contabil/receitas/{c['id']}/obrigacoes/{licenca['id']}",
                       json={"percentual_concluido": 50}).status_code == 422  # método errado
    client.post(f"/api/contabil/receitas/{c['id']}/obrigacoes/{licenca['id']}", json={"concluida_em": str(HOJE)})
    c = client.post(f"/api/contabil/receitas/{c['id']}/reconhecer", json={"ate": str(HOJE)}).json()
    assert c["reconhecido"] == esperado + 4800
    assert abs(c["passivo_contrato"] - (12000 - esperado - 4800)) < 0.01
    # reconhecer de novo na mesma data não duplica
    c2 = client.post(f"/api/contabil/receitas/{c['id']}/reconhecer", json={"ate": str(HOJE)}).json()
    assert c2["reconhecido"] == c["reconhecido"]
    drill = client.get(f"/api/contabil/drill?conta_id={receita}&inicio={INICIO_MES}&fim={HOJE}").json()
    assert any(l["documento"]["link"] == "/contabil/receitas" for l in drill["linhas"])
    assert client.post(f"/api/contabil/receitas/{c['id']}/cancelar").status_code == 422

    # percentual sem faturamento: receita antes da fatura vai ao ativo de contrato (exige a conta)
    sem_ativo = client.post("/api/contabil/receitas", json={**base, "numero": "CT-200", "conta_ativo_contrato_id": None,
                                                             "obrigacoes": [{"descricao": "Implantação", "preco_individual": 5000,
                                                                             "metodo": "PERCENTUAL"}]}).json()
    client.post(f"/api/contabil/receitas/{sem_ativo['id']}/obrigacoes/{sem_ativo['obrigacoes'][0]['id']}",
                json={"percentual_concluido": 40})
    r = client.post(f"/api/contabil/receitas/{sem_ativo['id']}/reconhecer", json={"ate": str(HOJE)})
    assert r.status_code == 422 and "ativo de contrato" in r.text
    com_ativo = client.post("/api/contabil/receitas", json={**base, "numero": "CT-300", "obrigacoes": [
        {"descricao": "Implantação", "preco_individual": 5000, "metodo": "PERCENTUAL"}]}).json()
    client.post(f"/api/contabil/receitas/{com_ativo['id']}/obrigacoes/{com_ativo['obrigacoes'][0]['id']}",
                json={"percentual_concluido": 40})
    r = client.post("/api/contabil/receitas/reconhecer-competencia", json={"competencia": f"{HOJE:%Y-%m}"})
    assert r.status_code == 200, r.text
    r = r.json()
    # CT-300: 40% de 12000; CT-100: o suporte linear corre até o fim do mês
    assert r["contratos"] == (2 if HOJE != ultimo_dia else 1) and r["reconhecido"] >= 4800
    assert [f["numero"] for f in r["falhas"]] == ["CT-200"]  # sem conta de ativo: não trava os outros
    ct = client.get(f"/api/contabil/receitas/{com_ativo['id']}").json()
    assert ct["ativo_contrato"] == 4800 and ct["passivo_contrato"] == 0
    # percentual revisto para baixo estorna receita
    client.post(f"/api/contabil/receitas/{com_ativo['id']}/obrigacoes/{com_ativo['obrigacoes'][0]['id']}",
                json={"percentual_concluido": 25})
    ct = client.post(f"/api/contabil/receitas/{com_ativo['id']}/reconhecer", json={"ate": str(HOJE)}).json()
    assert ct["reconhecido"] == 3000 and any(m["tipo"] == "ESTORNO" and m["valor"] == -1800 for m in ct["movimentos"])
    # faturar depois consome primeiro o ativo de contrato
    ct = client.post(f"/api/contabil/receitas/{com_ativo['id']}/faturar", json={"valor": 5000, "data": str(HOJE),
                                                                                 "vencimento": str(HOJE)}).json()
    assert ct["ativo_contrato"] == 0 and ct["passivo_contrato"] == 2000
    assert client.post(f"/api/contabil/receitas/{sem_ativo['id']}/cancelar").json()["estado"] == "CANCELADO"


def test_espelho_intercompany_elimina_os_dois_lados_e_aponta_divergencia(client):
    from app.database import SessionLocal
    from app.modules.contabil.models import ParametroContabil, PlanoConta
    from app.modules.financeiro.models import Titulo
    col2 = client.post("/api/coligadas", json={"codigo": 2, "razao_social": "Coligada Dois Ltda", "cnpj": "45678123000114"}).json()
    fil2 = client.post(f"/api/coligadas/{col2['id']}/filiais", json={
        "coligada_id": col2["id"], "codigo": "01", "razao_social": "Coligada Dois Ltda", "cnpj": "45678123000203",
        "cidade": "Manaus", "uf": "AM", "codigo_ibge": "1302603"}).json()
    dois = client.post("/api/cadastros/parceiros", json={"nome": "Coligada Dois Ltda", "cpf_cnpj": "45678123000203",
                                                         "tipo_pessoa": "J", "uf": "AM", "eh_cliente": True}).json()
    um = client.post("/api/cadastros/parceiros", json={"nome": "Empresa Demonstração Ltda", "cpf_cnpj": "11222333000181",
                                                       "tipo_pessoa": "J", "uf": "SP", "eh_fornecedor": True}).json()
    client.post("/api/financeiro/titulos", json={"tipo": "RECEBER", "numero": "IC-1", "parceiro_id": dois["id"],
                                                 "vencimento": str(HOJE), "valor": 1000})
    with SessionLocal() as db:
        contas = {}
        for codigo, nome, nat, grupo in (("1.1.02.001", "Clientes", "DEVEDORA", "ATIVO"),
                                         ("2.1.01.001", "Fornecedores", "CREDORA", "PASSIVO")):
            c = PlanoConta(coligada_id=col2["id"], codigo=codigo, descricao=nome, tipo="ANALITICA", natureza=nat, grupo=grupo)
            db.add(c)
            db.flush()
            contas[codigo] = c.id
        db.add(ParametroContabil(coligada_id=col2["id"], chave="CLIENTES", conta_id=contas["1.1.02.001"]))
        db.add(ParametroContabil(coligada_id=col2["id"], chave="FORNECEDORES", conta_id=contas["2.1.01.001"]))
        db.add(Titulo(filial_id=fil2["id"], tipo="PAGAR", prefixo="", numero="IC-1", parcela=1, parceiro_id=um["id"],
                      emissao=HOJE, vencimento=HOJE, data_previsao_baixa=HOJE, valor=Decimal(900), saldo=Decimal(900),
                      status="ABERTO", origem="MANUAL"))
        db.commit()
    corpo = {"coligadas": [1, col2["id"]], "data_base": str(HOJE)}
    esp = client.post("/api/contabil/consolidacao/espelhos", json=corpo)
    assert esp.status_code == 200, esp.text
    esp = esp.json()
    assert len(esp) == 1
    e = esp[0]
    assert e["coligada_credora_id"] == 1 and e["saldo_receber"] == 1000 and e["saldo_pagar"] == 900
    assert e["eliminado"] == 900 and e["diferenca"] == 100 and e["situacao"] == "DIVERGENTE" and len(e["titulos"]) == 2
    assert client.post(f"/api/contabil/consolidacao/espelhos/{e['id']}/justificar", json={"justificativa": "x"}).status_code == 422
    assert client.post(f"/api/contabil/consolidacao/espelhos/{e['id']}/justificar",
                       json={"justificativa": "Nota de 100 em trânsito"}).json()["justificativa"] == "Nota de 100 em trânsito"
    d = client.post("/api/contabil/consolidacao", json=corpo).json()
    espelhadas = [x for x in d["eliminacoes"] if x["origem"] == "ESPELHO"]
    assert {x["codigo_conta"]: x["valor"] for x in espelhadas} == {"1.1.02.001": 900, "2.1.01.001": -900}
    assert not [x for x in d["eliminacoes"] if x["origem"] == "INTERCOMPANY"]  # espelho substitui o título a título
    assert len(client.get(f"/api/contabil/consolidacao/espelhos?data_base={HOJE}").json()) == 1
    # regerar substitui os espelhos da data
    assert len(client.post("/api/contabil/consolidacao/espelhos", json=corpo).json()) == 1
    assert len(client.get(f"/api/contabil/consolidacao/espelhos?data_base={HOJE}").json()) == 1
