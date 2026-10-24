"""Tesouraria: índices, aplicações, pós-fixado, reajuste, câmbio, intercompany, pooling, recebíveis, garantias,
fechamentos, posição intradia, fluxo projetado e régua de cobrança."""
from datetime import date, timedelta
from decimal import Decimal

from app.modules.tesouraria import calculos as calc

HOJE = date.today()
MES_PASSADO = (HOJE.replace(day=1) - timedelta(days=1))
COMP_PASSADA = f"{MES_PASSADO:%Y-%m}"


def _outro(client, email="tesoureiro@erp.local"):
    client.post("/api/usuarios", json={"nome": "Tesoureiro", "email": email, "senha": "Teste@1234", "admin": True,
                                       "trocar_senha": False})
    t = client.post("/api/auth/login", data={"username": email, "password": "Teste@1234"}).json()
    return {"Authorization": f"Bearer {t['access_token']}"}


def _corrente(client):
    return next(c for c in client.get("/api/financeiro/contas").json() if c["tipo"] == "CONTA_CORRENTE")


def _nova_conta(client, descricao, tipo="CONTA_CORRENTE", **extra):
    banco = {} if tipo == "CAIXA" else {"codigo_banco": "341", "agencia": "1234", "conta": str(10000 + len(descricao))}
    r = client.post("/api/financeiro/contas", json={"descricao": descricao, "tipo": tipo, **banco, **extra})
    assert r.status_code == 201, r.text
    return r.json()


def _parceiro(client, tipo):
    filtro = "eh_cliente" if tipo == "RECEBER" else "eh_fornecedor"
    return client.get(f"/api/cadastros/parceiros?{filtro}=true").json()[0]


def _titulo(client, tipo="RECEBER", valor=1000, numero="TS-1", vencimento=None, headers=None, **extra):
    r = client.post("/api/financeiro/titulos", headers=headers, json={
        "tipo": tipo, "numero": numero, "parceiro_id": _parceiro(client, tipo)["id"],
        "vencimento": str(vencimento or HOJE + timedelta(days=30)), "valor": valor, **extra})
    assert r.status_code == 201, r.text
    return r.json()


def _deposito(client, conta_id, valor, data=None):
    r = client.post("/api/financeiro/movimentos", json={"conta_bancaria_id": conta_id, "tipo": "CREDITO", "valor": valor,
                                                        "historico": "Aporte", "data": str(data or HOJE)})
    assert r.status_code == 201, r.text


def _saldo(client, conta_id):
    return next(c for c in client.get("/api/financeiro/contas").json() if c["id"] == conta_id)


# ---- cálculos puros ------------------------------------------------------------------------------

def test_tabelas_de_ir_iof_desagio_e_acumulado():
    assert [calc.aliquota_ir(d) for d in (100, 200, 500, 800)] == [Decimal("22.5"), 20, Decimal("17.5"), 15]
    assert calc.aliquota_iof(1) == 96 and calc.aliquota_iof(29) == 3 and calc.aliquota_iof(30) == 0
    r = calc.resgate(Decimal(1100), Decimal(1000), Decimal(1100), 10, False)
    assert r["rendimento"] == 100 and r["iof"] == 66 and r["ir"] == Decimal("7.65") and r["valor_liquido"] == Decimal("1026.35")
    assert calc.desagio(Decimal(1000), Decimal(2), 30) == 20
    assert round(calc.acumular([Decimal("0.5")] * 12), 4) == Decimal("6.1678")
    assert calc.ler_sgs('[{"data": "01/03/2026", "valor": "0.85"}]') == [("2026-03", Decimal("0.85"))]


# ---- aplicações ------------------------------------------------------------------------------------

def test_aplicacao_rende_pelo_cdi_resgata_com_ir_e_respeita_garantia(client):
    corrente = _corrente(client)
    _deposito(client, corrente["id"], 50000, MES_PASSADO.replace(day=1))
    conta_ap = _nova_conta(client, "CDB Banco X", "APLICACAO")
    client.post("/api/tesouraria/indices", json={"codigo": "CDI", "competencia": COMP_PASSADA, "percentual": 1.0})
    r = client.post("/api/tesouraria/aplicacoes", json={
        "conta_origem_id": corrente["id"], "conta_aplicacao_id": conta_ap["id"], "produto": "CDB",
        "descricao": "CDB 110% CDI", "indexador": "CDI", "percentual_indexador": 110,
        "data_aplicacao": str(MES_PASSADO.replace(day=1)), "valor_aplicado": 10000})
    assert r.status_code == 201, r.text
    ap = r.json()
    rend = client.post(f"/api/tesouraria/aplicacoes/{ap['id']}/rendimento?competencia={COMP_PASSADA}")
    assert rend.status_code == 200, rend.text
    dias = (MES_PASSADO - MES_PASSADO.replace(day=1)).days
    esperado = round(10000 * 0.011 * dias / MES_PASSADO.day, 2)
    assert abs(rend.json()["valor"] - esperado) < 0.02
    assert client.post(f"/api/tesouraria/aplicacoes/{ap['id']}/rendimento?competencia={COMP_PASSADA}").status_code == 422

    g = client.post("/api/tesouraria/garantias", json={"tipo": "CDB_VINCULADO", "descricao": "Caução do aluguel",
                                                       "valor": 5000, "aplicacao_id": ap["id"], "inicio": str(HOJE)}).json()
    r = client.post(f"/api/tesouraria/aplicacoes/{ap['id']}/resgatar", json={"data": str(HOJE)})
    assert r.status_code == 422 and "garantia" in r.json()["detail"]
    client.put(f"/api/tesouraria/garantias/{g['id']}", json={"tipo": "CDB_VINCULADO", "descricao": "Caução do aluguel",
                                                            "valor": 5000, "aplicacao_id": ap["id"], "inicio": str(HOJE),
                                                            "estado": "LIBERADA"})
    antes = _saldo(client, corrente["id"])["saldo"]
    r = client.post(f"/api/tesouraria/aplicacoes/{ap['id']}/resgatar", json={"data": str(HOJE)})
    assert r.status_code == 200, r.text
    res = r.json()
    assert float(res["aliquota_ir"]) == 22.5 and float(res["ir"]) > 0
    assert abs(_saldo(client, corrente["id"])["saldo"] - antes - float(res["valor_liquido"])) < 0.01
    lista = client.get("/api/tesouraria/aplicacoes").json()
    assert lista[0]["estado"] == "RESGATADA"
    assert abs(_saldo(client, conta_ap["id"])["saldo"]) < 0.01  # a conta de aplicação zera


# ---- pós-fixado e reajuste -------------------------------------------------------------------------

def test_emprestimo_pos_fixado_corrige_saldo_e_parcelas_futuras(client):
    filial = client.get("/api/filiais").json()[0]
    r = client.post("/api/financeiro/emprestimos", json={
        "filial_id": filial["id"], "credor_id": _parceiro(client, "PAGAR")["id"], "contrato": "CDI-1",
        "descricao": "Capital de giro pós", "valor_principal": 12000, "taxa_mensal": 1, "parcelas": 12,
        "primeiro_vencimento": str(HOJE + timedelta(days=40))})
    assert r.status_code == 201, r.text
    emp = r.json()
    cron = client.put(f"/api/tesouraria/emprestimos/{emp['id']}/pos-fixado", json={"indice": "CDI", "percentual_indice": 100})
    assert cron.status_code == 200 and len(cron.json()) == 12, cron.text
    comp = f"{HOJE:%Y-%m}"
    assert client.post(f"/api/tesouraria/emprestimos/{emp['id']}/corrigir?competencia={comp}").status_code == 422  # sem índice
    client.post("/api/tesouraria/indices", json={"codigo": "CDI", "competencia": comp, "percentual": 1.0})
    c = client.post(f"/api/tesouraria/emprestimos/{emp['id']}/corrigir?competencia={comp}")
    assert c.status_code == 200, c.text
    c = c.json()
    assert float(c["saldo_antes"]) == 12000 and float(c["saldo_depois"]) == 12120 and c["parcelas_recalculadas"] == 12
    parcelas = client.get(f"/api/financeiro/titulos?tipo=PAGAR&q=CDI-1").json()
    total = sum(p["valor"] for p in parcelas)
    assert total > 12120  # principal corrigido + juros
    assert client.post(f"/api/tesouraria/emprestimos/{emp['id']}/corrigir?competencia={comp}").status_code == 422


def test_recorrente_reajusta_no_aniversario_pelo_indice_acumulado(client):
    filial = client.get("/api/filiais").json()[0]
    inicio = date(HOJE.year - 1, HOJE.month, 1)
    rec = client.post("/api/financeiro/recorrentes", json={
        "filial_id": filial["id"], "parceiro_id": _parceiro(client, "PAGAR")["id"], "descricao": "Aluguel da loja",
        "valor": 10000, "dia_vencimento": 10, "inicio": str(inicio), "regra_feriado": "MANTER"}).json()
    client.put(f"/api/tesouraria/recorrentes/{rec['id']}/reajuste", json={"indice": "IPCA", "mes_reajuste": HOJE.month})
    comp = f"{HOJE:%Y-%m}"
    r = client.post("/api/financeiro/recorrentes/gerar", json={"competencia": comp})
    assert r.status_code == 422 and "IPCA" in r.json()["detail"]  # faltam os 12 meses do índice
    for c in calc.competencias(calc.competencia_anterior(comp, 12), calc.competencia_anterior(comp)):
        client.post("/api/tesouraria/indices", json={"codigo": "IPCA", "competencia": c, "percentual": 0.5})
    r = client.post("/api/financeiro/recorrentes/gerar", json={"competencia": comp})
    assert r.status_code == 200, r.text
    t = client.get("/api/financeiro/titulos?tipo=PAGAR&q=Aluguel da loja").json()
    assert t[0]["valor"] == 10616.78
    ag = client.get(f"/api/tesouraria/recorrentes/{rec['id']}/agenda").json()
    assert ag["historico"][0]["valor_depois"] == 10616.78 and ag["agenda"][0]["situacao"] == "GERADO"


# ---- câmbio ------------------------------------------------------------------------------------------

def test_titulo_em_dolar_tem_variacao_no_mes_e_liquida_pelo_contrato(client):
    client.post("/api/corporativo/moedas", json={"codigo": "USD", "nome": "Dólar", "simbolo": "US$"})
    t = _titulo(client, "PAGAR", valor=5000, numero="IMP-1")
    assert client.post(f"/api/tesouraria/titulos/{t['id']}/moeda", json={"moeda": "USD", "valor_moeda": 1000,
                                                                         "taxa": 5}).status_code == 200
    client.post("/api/corporativo/cotacoes", json={"moeda_origem": "USD", "data": str(HOJE), "valor": 5.2})
    r = client.post("/api/tesouraria/cambio/ajuste-mensal", json={"data": str(HOJE)})
    assert r.json()["ajustados"] == 1, r.text
    ab = client.get("/api/tesouraria/cambio/titulos").json()[0]
    assert ab["saldo_reais"] == 5200 and ab["variacao_acumulada"] == 200 and ab["saldo_moeda"] == 1000
    conta = _corrente(client)
    _deposito(client, conta["id"], 20000)
    c = client.post("/api/tesouraria/cambio/contratos", json={
        "numero": "ACC-9", "tipo": "IMPORTACAO", "titulo_id": t["id"], "conta_bancaria_id": conta["id"], "moeda": "USD",
        "valor_moeda": 1000, "taxa": 5.1, "data_contratacao": str(HOJE), "data_liquidacao_prevista": str(HOJE), "iof": 3.8})
    assert c.status_code == 201, c.text
    r = client.post(f"/api/tesouraria/cambio/contratos/{c.json()['id']}/liquidar", json={"data": str(HOJE)})
    assert r.status_code == 200 and r.json()["estado"] == "LIQUIDADO", r.text
    final = client.get(f"/api/financeiro/titulos/{t['id']}").json()
    assert final["status"] == "BAIXADO" and final["valor_baixado"] == 5100


# ---- intercompany e pooling -------------------------------------------------------------------------

def _coligada2(client):
    col = client.post("/api/coligadas", json={"codigo": 2, "razao_social": "Coligada Dois Ltda", "cnpj": "45678123000114"}).json()
    fil = client.post(f"/api/coligadas/{col['id']}/filiais", json={
        "coligada_id": col["id"], "codigo": "01", "razao_social": "Coligada Dois Ltda", "cnpj": "45678123000203",
        "cidade": "Manaus", "uf": "AM", "codigo_ibge": "1302603"}).json()
    return col["id"], fil["id"]


def test_coligada_paga_conta_de_outra_e_nasce_o_mutuo(client):
    col2, fil2 = _coligada2(client)
    h2 = {"X-Coligada-Id": str(col2), "X-Filial-Id": str(fil2)}
    t = _titulo(client, "PAGAR", valor=800, numero="IC-T1", headers=h2)
    conta = _corrente(client)
    _deposito(client, conta["id"], 5000)
    r = client.post("/api/tesouraria/intercompany/pagar", json={"conta_bancaria_id": conta["id"], "titulo_id": t["id"],
                                                                "data": str(HOJE)})
    assert r.status_code == 201, r.text
    op = r.json()
    assert client.get(f"/api/financeiro/titulos/{t['id']}", headers=h2).json()["status"] == "BAIXADO"
    divida = client.get(f"/api/financeiro/titulos/{op['titulo_pagar_id']}", headers=h2).json()
    credito = client.get(f"/api/financeiro/titulos/{op['titulo_receber_id']}").json()
    assert divida["valor"] == 800 and divida["tipo"] == "PAGAR" and divida["origem"] == "INTERCOMPANY"
    assert credito["valor"] == 800 and credito["tipo"] == "RECEBER"


def test_cash_pooling_concentra_o_excedente_uma_vez_por_dia(client):
    master = _corrente(client)
    loja = _nova_conta(client, "Conta da loja")
    _deposito(client, loja["id"], 1000)
    r = client.post("/api/tesouraria/pooling", json={"descricao": "Varredura diária", "conta_master_id": master["id"],
                                                     "participantes": [{"conta_id": loja["id"], "saldo_alvo": 100}]})
    assert r.status_code == 201, r.text
    ex = client.post(f"/api/tesouraria/pooling/{r.json()['id']}/executar?data={HOJE}")
    assert ex.status_code == 200 and float(ex.json()["total_concentrado"]) == 900, ex.text
    assert _saldo(client, loja["id"])["saldo"] == 100
    assert client.post(f"/api/tesouraria/pooling/{r.json()['id']}/executar?data={HOJE}").status_code == 422


# ---- recebíveis ------------------------------------------------------------------------------------

def test_cessao_baixa_os_titulos_e_antecipacao_mantem_ate_o_cliente_pagar(client):
    conta = _corrente(client)
    banco = _parceiro(client, "PAGAR")
    a = _titulo(client, valor=1000, numero="CS-1", vencimento=HOJE + timedelta(days=30))
    b = _titulo(client, valor=2000, numero="CS-2", vencimento=HOJE + timedelta(days=60))
    corpo = {"tipo": "CESSAO", "contraparte_id": banco["id"], "conta_bancaria_id": conta["id"], "data": str(HOJE),
             "taxa_mensal": 2, "tarifas": 10, "titulos": [a["id"], b["id"]]}
    sim = client.post("/api/tesouraria/recebiveis/simular", json=corpo).json()
    assert float(sim["valor_face"]) == 3000 and float(sim["desagio"]) == 20 + 80.8
    r = client.post("/api/tesouraria/recebiveis", json=corpo)
    assert r.status_code == 201 and float(r.json()["valor_liquido"]) == 3000 - 100.8 - 10, r.text
    assert client.get(f"/api/financeiro/titulos/{a['id']}").json()["status"] == "BAIXADO"
    assert client.post("/api/tesouraria/recebiveis", json=corpo).status_code == 422  # já cedidos

    c = _titulo(client, valor=1500, numero="AN-1", vencimento=HOJE + timedelta(days=30))
    r = client.post("/api/tesouraria/recebiveis", json={**corpo, "tipo": "ANTECIPACAO", "titulos": [c["id"]], "tarifas": 0})
    assert r.status_code == 201, r.text
    op = r.json()
    assert client.get(f"/api/financeiro/titulos/{c['id']}").json()["status"] == "ABERTO"
    passivo = client.get(f"/api/financeiro/titulos/{op['titulo_passivo_id']}").json()
    assert passivo["valor"] == 1500 and passivo["tipo"] == "PAGAR"
    item = client.get("/api/tesouraria/recebiveis").json()[0]["itens"][0]
    assert client.post(f"/api/tesouraria/recebiveis/itens/{item['id']}/liquidar", json={"data": str(HOJE)}).status_code == 200
    assert client.get(f"/api/financeiro/titulos/{c['id']}").json()["status"] == "BAIXADO"
    assert client.get(f"/api/financeiro/titulos/{op['titulo_passivo_id']}").json()["status"] == "BAIXADO"


def test_recompra_de_titulo_cedido_com_coobrigacao(client):
    conta, banco = _corrente(client), _parceiro(client, "PAGAR")
    t = _titulo(client, valor=1000, numero="CO-1")
    op = client.post("/api/tesouraria/recebiveis", json={
        "tipo": "CESSAO", "contraparte_id": banco["id"], "conta_bancaria_id": conta["id"], "data": str(HOJE),
        "taxa_mensal": 1.5, "coobrigacao": True, "titulos": [t["id"]]}).json()
    item = next(o for o in client.get("/api/tesouraria/recebiveis").json() if o["id"] == op["id"])["itens"][0]
    r = client.post(f"/api/tesouraria/recebiveis/itens/{item['id']}/recomprar", json={"data": str(HOJE)})
    assert r.status_code == 200, r.text
    assert client.get(f"/api/financeiro/titulos/{t['id']}").json()["status"] == "ABERTO"
    assert client.get(f"/api/financeiro/titulos/{r.json()['titulo_pagar_id']}").json()["valor"] == 1000


# ---- fechamentos -------------------------------------------------------------------------------------

def test_fechamento_do_periodo_trava_lancamentos_e_reabre_com_outro_usuario(client):
    ontem = HOJE - timedelta(days=1)
    ck = client.get(f"/api/tesouraria/fechamento/checklist?data_ate={ontem}").json()
    assert {"itens", "bloqueantes"} <= set(ck)
    corpo = {"data_ate": str(ontem), "justificativa": "Pendências conhecidas e tratadas no mês seguinte"}
    f = client.post("/api/tesouraria/fechamentos", json=corpo)
    assert f.status_code == 201, f.text
    conta = _corrente(client)
    r = client.post("/api/financeiro/movimentos", json={"conta_bancaria_id": conta["id"], "tipo": "CREDITO", "valor": 10,
                                                        "historico": "Retroativo", "data": str(ontem)})
    assert r.status_code == 422 and "período financeiro fechado" in r.json()["detail"]
    r = client.post("/api/financeiro/titulos", json={"tipo": "RECEBER", "numero": "RT-1", "valor": 10, "emissao": str(ontem),
                                                     "parceiro_id": _parceiro(client, "RECEBER")["id"], "vencimento": str(HOJE)})
    assert r.status_code == 422
    assert client.post(f"/api/tesouraria/fechamentos/{f.json()['id']}/reabrir", json={
        "motivo": "Lançamento esquecido do dia"}).status_code == 422  # quem fechou não reabre
    r = client.post(f"/api/tesouraria/fechamentos/{f.json()['id']}/reabrir", headers=_outro(client),
                    json={"motivo": "Lançamento esquecido do dia"})
    assert r.status_code == 200 and r.json()["estado"] == "REABERTO", r.text


def test_fechamento_diario_exige_justificar_diferenca_e_trava_a_conta(client):
    caixa = _nova_conta(client, "Caixa da loja", "CAIXA")
    ontem = HOJE - timedelta(days=1)
    _deposito(client, caixa["id"], 300, ontem)
    assert client.post(f"/api/tesouraria/fechamento-diario/{caixa['id']}", json={"data": str(ontem)}).status_code == 422
    r = client.post(f"/api/tesouraria/fechamento-diario/{caixa['id']}", json={"data": str(ontem), "saldo_informado": 290})
    assert r.status_code == 422 and "justifique" in r.json()["detail"]
    r = client.post(f"/api/tesouraria/fechamento-diario/{caixa['id']}", json={
        "data": str(ontem), "saldo_informado": 290, "justificativa": "Troco faltando, apurado com o operador"})
    assert r.status_code == 201 and float(r.json()["diferenca"]) == -10, r.text
    r = client.post("/api/financeiro/movimentos", json={"conta_bancaria_id": caixa["id"], "tipo": "CREDITO", "valor": 5,
                                                        "historico": "Atrasado", "data": str(ontem)})
    assert r.status_code == 422


# ---- posição, fluxo e régua --------------------------------------------------------------------

def test_posicao_intradia_e_fluxo_projetado(client):
    conta = _corrente(client)
    _titulo(client, valor=700, numero="ID-1", vencimento=HOJE, conta_prevista_id=conta["id"])
    _titulo(client, "PAGAR", valor=200, numero="ID-2", vencimento=HOJE)
    p = client.get(f"/api/tesouraria/intradia?data={HOJE}").json()
    linha = next(c for c in p["contas"] if c["conta_id"] == conta["id"])
    assert float(linha["entradas_previstas"]) >= 700
    assert float(p["previstos_sem_conta"]["saidas"]) >= 200
    f = client.get(f"/api/tesouraria/fluxo-projetado?de={HOJE}&ate={HOJE + timedelta(days=60)}").json()
    dia = next(d for d in f["dias"] if d["data"] == str(HOJE))
    assert float(dia["origens"]["TITULOS_ENTRADA"]) >= 700 and {"saldo_final", "menor_saldo"} <= set(f)


def test_regua_de_cobranca_executa_etapas_uma_vez_e_bloqueia_credito(client):
    cliente = _parceiro(client, "RECEBER")
    t = _titulo(client, valor=900, numero="RG-1", vencimento=HOJE - timedelta(days=6), emissao=str(HOJE - timedelta(days=40)))
    r = client.post("/api/tesouraria/reguas", json={"descricao": "Régua padrão", "etapas": [
        {"dias": -3, "acao": "LEMBRETE", "mensagem": "Olá {cliente}, {documento} vence em {vencimento}"},
        {"dias": 1, "acao": "EMAIL", "mensagem": "{cliente}, o título {documento} de {valor} venceu"},
        {"dias": 5, "acao": "BLOQUEIO_CREDITO", "mensagem": "Crédito bloqueado por {documento} ({dias} dias)"}]})
    assert r.status_code == 201, r.text
    assert client.post("/api/tesouraria/reguas", json={"descricao": "Errada", "etapas": [
        {"dias": -1, "acao": "PROTESTO", "mensagem": "Protesto antes de vencer"}]}).status_code == 422
    ex = client.post(f"/api/tesouraria/reguas/executar?data={HOJE}").json()
    assert ex == {"EMAIL": 1, "BLOQUEIO_CREDITO": 1}, ex
    assert client.post(f"/api/tesouraria/reguas/executar?data={HOJE}").json() == {}
    cred = client.get(f"/api/cadastros/clientes/{cliente['id']}/credito").json()
    assert any("Régua" in b["motivo"] for b in cred["bloqueios"])
    ficha = client.get(f"/api/financeiro/titulos/{t['id']}/ficha").json()
    assert len([o for o in ficha["cobranca"]["ocorrencias"] if o["descricao"].startswith("[Régua]")]) == 2
