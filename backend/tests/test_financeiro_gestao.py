"""Gestão financeira: programação de pagamentos, cobrança, aging, recorrentes, empréstimos e prestação de contas.

Tudo que mexe em saldo passa pelo Financeiro: aqui se confere que cada rotina gera ou baixa o título certo e
que as travas de negócio (saldo programado, segregação, cancelamento na origem) seguram.
"""
from datetime import date, timedelta

HOJE = date.today()


def _fornecedor(client):
    return client.get("/api/cadastros/parceiros?eh_fornecedor=true").json()[0]


def _cliente(client):
    return client.get("/api/cadastros/parceiros?eh_cliente=true").json()[0]


def _conta(client):
    return client.get("/api/financeiro/contas").json()[0]


def _filial(client):
    return client.get("/api/filiais").json()[0]


def _titulo(client, tipo="PAGAR", valor=1000, numero="FG-001", vencimento=None, **extra):
    parceiro = _fornecedor(client) if tipo == "PAGAR" else _cliente(client)
    r = client.post("/api/financeiro/titulos", json={
        "tipo": tipo, "numero": numero, "parceiro_id": parceiro["id"], "emissao": str(HOJE - timedelta(days=200)),
        "vencimento": str(vencimento or HOJE), "valor": valor, **extra})
    assert r.status_code == 201, r.text
    return r.json()


# ---- programação de pagamentos -------------------------------------------------------

def test_programacao_respeita_o_saldo_e_reprogramar_preserva_a_versao(client):
    titulo = _titulo(client, valor=1000)
    conta = _conta(client)
    r = client.post("/api/financeiro/programacoes", json={
        "titulo_id": titulo["id"], "conta_bancaria_id": conta["id"], "data_programada": str(HOJE), "valor": 600})
    assert r.status_code == 201, r.text
    primeira = r.json()
    # só sobram 400 sem programação
    r = client.post("/api/financeiro/programacoes", json={
        "titulo_id": titulo["id"], "conta_bancaria_id": conta["id"], "data_programada": str(HOJE), "valor": 500})
    assert r.status_code == 422 and "400" in r.json()["detail"]

    r = client.post(f"/api/financeiro/programacoes/{primeira['id']}/reprogramar", json={
        "data_programada": str(HOJE + timedelta(days=3)), "motivo": "Caixa apertado na semana"})
    assert r.status_code == 200, r.text
    nova = r.json()
    assert nova["versao"] == 2 and nova["valor"] == 600
    antiga = client.get(f"/api/financeiro/programacoes?titulo_id={titulo['id']}&estado=SUBSTITUIDA").json()
    assert antiga[0]["substituida_por_id"] == nova["id"]

    agenda = client.get(f"/api/financeiro/programacoes/agenda?de={HOJE}&ate={HOJE + timedelta(days=10)}").json()
    assert agenda[0]["data"] == str(HOJE + timedelta(days=3)) and agenda[0]["total"] == 600
    # ainda não chegou a data
    r = client.post(f"/api/financeiro/programacoes/{nova['id']}/executar", json={"data": str(HOJE)})
    assert r.status_code == 422


def test_executar_do_dia_paga_e_rejeita_o_que_mudou(client):
    conta = _conta(client)
    a = _titulo(client, valor=300, numero="FG-A")
    b = _titulo(client, valor=200, numero="FG-B")
    for t in (a, b):
        r = client.post("/api/financeiro/programacoes", json={
            "titulo_id": t["id"], "conta_bancaria_id": conta["id"], "data_programada": str(HOJE)})
        assert r.status_code == 201, r.text
    # B foi pago por fora antes da execução
    r = client.post(f"/api/financeiro/titulos/{b['id']}/baixas", json={
        "conta_bancaria_id": conta["id"], "valor": 200})
    assert r.status_code in (200, 201), r.text

    r = client.post("/api/financeiro/programacoes/executar-do-dia", json={"data": str(HOJE)})
    assert r.status_code == 200, r.text
    d = r.json()
    assert len(d["pagas"]) == 1 and len(d["rejeitadas"]) == 1
    assert "baixado" in d["rejeitadas"][0]["motivo"].lower()
    assert client.get(f"/api/financeiro/titulos/{a['id']}").json()["status"] == "BAIXADO"


def test_titulo_a_receber_nao_entra_na_programacao(client):
    titulo = _titulo(client, tipo="RECEBER", numero="FG-R")
    r = client.post("/api/financeiro/programacoes", json={
        "titulo_id": titulo["id"], "conta_bancaria_id": _conta(client)["id"], "data_programada": str(HOJE)})
    assert r.status_code == 422


# ---- cobrança e aging ---------------------------------------------------------------------

def test_carteira_de_cobranca_e_promessa_vencida(client):
    vencido = _titulo(client, tipo="RECEBER", valor=500, numero="FG-V", vencimento=HOJE - timedelta(days=45),
                      juros_mes=3, multa_percentual=2)
    _titulo(client, tipo="RECEBER", valor=100, numero="FG-AV", vencimento=HOJE + timedelta(days=10))
    r = client.post("/api/financeiro/cobranca/ocorrencias", json={
        "titulo_id": vencido["id"], "tipo": "PROMESSA", "descricao": "Cliente prometeu pagar",
        "data": str(HOJE - timedelta(days=10)), "valor_prometido": 500,
        "data_promessa": str(HOJE - timedelta(days=2))})
    assert r.status_code == 201, r.text
    # promessa sem valor é recusada
    r = client.post("/api/financeiro/cobranca/ocorrencias", json={
        "titulo_id": vencido["id"], "tipo": "PROMESSA", "descricao": "Sem valor"})
    assert r.status_code == 422

    carteira = client.get("/api/financeiro/cobranca/carteira").json()
    assert [c["titulo_id"] for c in carteira] == [vencido["id"]]
    linha = carteira[0]
    assert linha["dias_atraso"] == 45 and linha["promessa_vencida"] is True
    assert linha["saldo_atualizado"] > 500
    agenda = client.get(f"/api/financeiro/cobranca/ocorrencias?pendentes_ate={HOJE}").json()
    assert agenda and agenda[0]["titulo_id"] == vencido["id"]


def test_aging_distribui_por_faixa(client):
    _titulo(client, tipo="RECEBER", valor=100, numero="AG-1", vencimento=HOJE + timedelta(days=5))
    _titulo(client, tipo="RECEBER", valor=200, numero="AG-2", vencimento=HOJE - timedelta(days=20))
    _titulo(client, tipo="RECEBER", valor=300, numero="AG-3", vencimento=HOJE - timedelta(days=100))
    d = client.get("/api/financeiro/aging?tipo=RECEBER").json()
    total = d["total"]
    assert total["a_vencer"] >= 100 and total["1_30"] >= 200 and total["91_180"] >= 300
    assert total["total"] == sum(total[f] for f in d["faixas"])
    assert 0 < d["percentual_vencido"] < 100
    com_pdd = client.get("/api/financeiro/aging?tipo=RECEBER&pdd=0;10;20;30;50;100").json()
    assert com_pdd["total"]["provisao_perdas"] >= 200 * 0.10 + 300 * 0.50
    assert client.get("/api/financeiro/aging?tipo=RECEBER&pdd=10;20").status_code == 422


# ---- recorrentes ----------------------------------------------------------------------------

def test_recorrente_gera_uma_vez_por_competencia(client):
    filial = _filial(client)
    r = client.post("/api/financeiro/recorrentes", json={
        "filial_id": filial["id"], "parceiro_id": _fornecedor(client)["id"], "descricao": "Aluguel do galpão",
        "valor": 4500, "dia_vencimento": 31, "inicio": "2026-01-01"})
    assert r.status_code == 201, r.text
    # trimestral começando em janeiro: abril sim, fevereiro não
    r = client.post("/api/financeiro/recorrentes", json={
        "filial_id": filial["id"], "parceiro_id": _fornecedor(client)["id"], "descricao": "Manutenção do ar",
        "valor": 900, "dia_vencimento": 10, "inicio": "2026-01-01", "periodicidade": "TRIMESTRAL",
        "regra_feriado": "MANTER"})
    assert r.status_code == 201, r.text
    r = client.post("/api/financeiro/recorrentes/gerar", json={"competencia": "2026-02"})
    assert r.status_code == 200, r.text
    d = r.json()
    # 28/02/2026 é sábado: a regra padrão posterga para o próximo dia útil
    assert d["gerados"] == 1 and d["titulos"][0]["vencimento"] == "2026-03-02"
    abril = client.post("/api/financeiro/recorrentes/gerar", json={"competencia": "2026-04"}).json()
    assert {t["valor"] for t in abril["titulos"]} == {4500, 900}
    # 21/04 é Tiradentes; 30/04/2026 é quinta (dia útil) — o aluguel vence no dia 30
    assert {t["vencimento"] for t in abril["titulos"]} == {"2026-04-30", "2026-04-10"}
    # gerar de novo a mesma competência não duplica
    assert client.post("/api/financeiro/recorrentes/gerar", json={"competencia": "2026-02"}).json()["gerados"] == 0
    titulo = client.get(f"/api/financeiro/titulos/{d['titulos'][0]['id']}").json()
    assert titulo["origem"] == "RECORRENTE"
    # gerado por recorrência só se cancela/altera pela origem
    r = client.put(f"/api/financeiro/titulos/{titulo['id']}", json={
        "tipo": "PAGAR", "numero": "X", "parceiro_id": titulo["parceiro_id"], "vencimento": str(HOJE), "valor": 1})
    assert r.status_code == 422


# ---- empréstimos ----------------------------------------------------------------------------

def test_emprestimo_price_gera_parcelas_e_entrada_no_caixa(client):
    conta = _conta(client)
    sim = client.post("/api/financeiro/emprestimos/simular", json={
        "valor_principal": 12000, "taxa_mensal": 1.5, "parcelas": 12, "sistema": "PRICE",
        "primeiro_vencimento": str(HOJE + timedelta(days=30))}).json()
    valores = {p["valor"] for p in sim["parcelas"][:-1]}
    assert len(valores) == 1  # Price: parcela constante
    assert abs(sum(p["amortizacao"] for p in sim["parcelas"]) - 12000) < 0.001
    assert sim["parcelas"][-1]["saldo_devedor"] == 0

    r = client.post("/api/financeiro/emprestimos", json={
        "filial_id": _filial(client)["id"], "credor_id": _fornecedor(client)["id"], "contrato": "CCB-778",
        "descricao": "Capital de giro", "valor_principal": 12000, "taxa_mensal": 1.5, "parcelas": 12,
        "primeiro_vencimento": str(HOJE + timedelta(days=30)), "conta_bancaria_id": conta["id"]})
    assert r.status_code == 201, r.text
    emp = r.json()
    assert emp["saldo_devedor"] == round(sim["total_pago"], 2)
    detalhe = client.get(f"/api/financeiro/emprestimos/{emp['id']}").json()
    assert len(detalhe["parcelas"]) == 12
    # mesmo contrato do mesmo credor não entra duas vezes
    r = client.post("/api/financeiro/emprestimos", json={
        "filial_id": _filial(client)["id"], "credor_id": _fornecedor(client)["id"], "contrato": "CCB-778",
        "descricao": "Duplicado", "valor_principal": 100, "taxa_mensal": 1, "parcelas": 1,
        "primeiro_vencimento": str(HOJE + timedelta(days=30))})
    assert r.status_code == 422

    # parcela paga impede cancelar
    primeira = detalhe["parcelas"][0]
    client.post(f"/api/financeiro/titulos/{primeira['titulo_id']}/baixas", json={
        "conta_bancaria_id": conta["id"], "valor": primeira["valor"]})
    r = client.post(f"/api/financeiro/emprestimos/{emp['id']}/cancelar", json={"motivo": "Contrato desfeito"})
    assert r.status_code == 422


def test_cancelar_emprestimo_sem_pagamento_cancela_parcelas_e_estorna_entrada(client):
    conta = _conta(client)
    r = client.post("/api/financeiro/emprestimos", json={
        "filial_id": _filial(client)["id"], "credor_id": _fornecedor(client)["id"], "contrato": "SAC-1",
        "descricao": "Financiamento de máquina", "valor_principal": 6000, "taxa_mensal": 1, "parcelas": 3,
        "sistema": "SAC", "primeiro_vencimento": str(HOJE + timedelta(days=30)),
        "conta_bancaria_id": conta["id"]})
    assert r.status_code == 201, r.text
    emp = r.json()
    parcelas = client.get(f"/api/financeiro/emprestimos/{emp['id']}").json()["parcelas"]
    assert parcelas[0]["valor"] > parcelas[1]["valor"] > parcelas[2]["valor"]  # SAC: decrescente
    r = client.post(f"/api/financeiro/emprestimos/{emp['id']}/cancelar", json={"motivo": "Desistência"})
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "CANCELADO" and r.json()["saldo_devedor"] == 0
    extrato = client.get(f"/api/financeiro/extrato?conta_id={conta['id']}&de={HOJE}&ate={HOJE}")
    assert extrato.status_code == 200, extrato.text
    historicos = str(extrato.json())
    assert "Entrada do empréstimo SAC-1" in historicos
    assert "Estorno da entrada do empréstimo SAC-1" in historicos


# ---- prestação de contas ------------------------------------------------------------------

def _adiantamento_pago(client, valor=1000):
    conta = _conta(client)
    adto = _titulo(client, valor=valor, numero="ADTO-1", adiantamento=True)
    r = client.post(f"/api/financeiro/titulos/{adto['id']}/baixas", json={
        "conta_bancaria_id": conta["id"], "valor": valor})
    assert r.status_code in (200, 201), r.text
    return adto


def _outro_aprovador(client):
    r = client.post("/api/usuarios", json={"nome": "Aprovador Financeiro", "email": "aprovador.fg@erp.local",
                                           "senha": "Teste@1234", "admin": True, "trocar_senha": False})
    assert r.status_code == 201, r.text
    r = client.post("/api/auth/login", data={"username": "aprovador.fg@erp.local", "password": "Teste@1234"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_prestacao_com_sobra_exige_segregacao_e_devolucao(client):
    adto = _adiantamento_pago(client, 1000)
    r = client.post("/api/financeiro/prestacoes", json={"adiantamento_id": adto["id"]})
    assert r.status_code == 201, r.text
    p = r.json()
    assert p["valor_adiantado"] == 1000
    # enviar sem despesa não pode
    assert client.post(f"/api/financeiro/prestacoes/{p['id']}/enviar").status_code == 422
    for desc, valor in (("Passagem aérea", 450), ("Hotel duas diárias", 380)):
        r = client.post(f"/api/financeiro/prestacoes/{p['id']}/itens", json={
            "data": str(HOJE), "descricao": desc, "categoria": "TRANSPORTE", "valor": valor,
            "comprovante": "NF 1234"})
        assert r.status_code == 200, r.text
    assert r.json()["valor_gasto"] == 830
    assert client.post(f"/api/financeiro/prestacoes/{p['id']}/enviar").status_code == 200
    # quem prestou contas não aprova a própria
    r = client.post(f"/api/financeiro/prestacoes/{p['id']}/aprovar", json={})
    assert r.status_code == 422 and "própria" in r.json()["detail"]

    aprovador = _outro_aprovador(client)
    r = client.post(f"/api/financeiro/prestacoes/{p['id']}/aprovar", json={}, headers=aprovador)
    assert r.status_code == 200, r.text
    p = r.json()
    assert p["estado"] == "APROVADA" and p["saldo_devolver"] == 170 and p["valor_compensado"] == 830
    despesa = client.get(f"/api/financeiro/titulos/{p['titulo_despesa_id']}").json()
    assert despesa["status"] == "BAIXADO" and despesa["origem"] == "PRESTACAO"

    r = client.post(f"/api/financeiro/prestacoes/{p['id']}/devolucao", json={
        "conta_bancaria_id": _conta(client)["id"]}, headers=aprovador)
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "ENCERRADA"
    # adiantamento consumido: não dá para abrir outra prestação
    assert client.post("/api/financeiro/prestacoes", json={"adiantamento_id": adto["id"]}).status_code == 422


def test_prestacao_com_gasto_maior_deixa_reembolso_em_aberto(client):
    adto = _adiantamento_pago(client, 500)
    p = client.post("/api/financeiro/prestacoes", json={"adiantamento_id": adto["id"]}).json()
    client.post(f"/api/financeiro/prestacoes/{p['id']}/itens", json={
        "data": str(HOJE), "descricao": "Combustível da viagem", "categoria": "COMBUSTIVEL", "valor": 650,
        "comprovante": "Cupom 998"})
    client.post(f"/api/financeiro/prestacoes/{p['id']}/enviar")
    r = client.post(f"/api/financeiro/prestacoes/{p['id']}/aprovar", json={}, headers=_outro_aprovador(client))
    assert r.status_code == 200, r.text
    p = r.json()
    assert p["estado"] == "ENCERRADA" and p["saldo_reembolsar"] == 150
    despesa = client.get(f"/api/financeiro/titulos/{p['titulo_despesa_id']}").json()
    assert despesa["saldo"] == 150 and despesa["status"] == "PARCIAL"


# ---- bloco 2: encontro de contas, alocação, adiantamento, renegociação, caixa, painel -----------

def _cliente_fornecedor(client):
    cliente = _cliente(client)
    dados = client.get(f"/api/cadastros/parceiros/{cliente['id']}").json()
    dados["eh_fornecedor"] = True
    r = client.put(f"/api/cadastros/parceiros/{cliente['id']}", json=dados)
    assert r.status_code == 200, r.text
    return r.json()


def _titulo_de(client, parceiro, tipo, valor, numero, vencimento=None, **extra):
    r = client.post("/api/financeiro/titulos", json={
        "tipo": tipo, "numero": numero, "parceiro_id": parceiro["id"], "emissao": str(HOJE - timedelta(days=60)),
        "vencimento": str(vencimento or HOJE), "valor": valor, **extra})
    assert r.status_code == 201, r.text
    return r.json()


def test_encontro_de_contas_baixa_as_duas_pontas_e_estorna_junto(client):
    parceiro = _cliente_fornecedor(client)
    rec = _titulo_de(client, parceiro, "RECEBER", 800, "ENC-R")
    pag = _titulo_de(client, parceiro, "PAGAR", 500, "ENC-P")
    sugeridos = client.get("/api/financeiro/encontros/sugeridos").json()
    assert any(s["parceiro_id"] == parceiro["id"] and s["compensavel"] == 500 for s in sugeridos)

    r = client.post("/api/financeiro/encontros", json={"receber_id": rec["id"], "pagar_id": pag["id"]})
    assert r.status_code == 201, r.text
    enc = r.json()
    assert enc["valor"] == 500
    assert client.get(f"/api/financeiro/titulos/{pag['id']}").json()["status"] == "BAIXADO"
    receber = client.get(f"/api/financeiro/titulos/{rec['id']}").json()
    assert receber["saldo"] == 300 and receber["status"] == "PARCIAL"
    # a baixa de encontro não se estorna sozinha
    baixa = next(b for b in receber["baixas"] if b["tipo"] == "ENCONTRO")
    r = client.post(f"/api/financeiro/baixas/{baixa['id']}/estornar", json={"data": str(HOJE), "motivo": "Teste"})
    assert r.status_code == 422 and "encontro" in r.json()["detail"].lower()

    r = client.post(f"/api/financeiro/encontros/{enc['id']}/estornar", json={"motivo": "Lançado errado"})
    assert r.status_code == 200, r.text
    assert client.get(f"/api/financeiro/titulos/{rec['id']}").json()["saldo"] == 800
    assert client.get(f"/api/financeiro/titulos/{pag['id']}").json()["saldo"] == 500


def test_encontro_exige_mesmo_parceiro(client):
    rec = _titulo(client, tipo="RECEBER", valor=100, numero="ENC-X")
    pag = _titulo(client, tipo="PAGAR", valor=100, numero="ENC-Y")
    r = client.post("/api/financeiro/encontros", json={"receber_id": rec["id"], "pagar_id": pag["id"]})
    assert r.status_code == 422


def test_recebimento_alocado_quita_o_mais_antigo_primeiro(client):
    cliente = _cliente(client)
    antigo = _titulo_de(client, cliente, "RECEBER", 300, "AL-1", vencimento=HOJE - timedelta(days=10))
    novo = _titulo_de(client, cliente, "RECEBER", 500, "AL-2", vencimento=HOJE + timedelta(days=10))
    corpo = {"titulos": [novo["id"], antigo["id"]], "valor": 450, "conta_bancaria_id": _conta(client)["id"]}
    sim = client.post("/api/financeiro/alocacoes/simular", json=corpo).json()
    assert [i["titulo_id"] for i in sim["itens"]] == [antigo["id"], novo["id"]]
    assert sim["itens"][0]["valor"] == 300 and sim["sobra"] == 0
    r = client.post("/api/financeiro/alocacoes", json=corpo)
    assert r.status_code == 200, r.text
    assert client.get(f"/api/financeiro/titulos/{antigo['id']}").json()["status"] == "BAIXADO"
    # o atrasado leva juros e multa junto; o restante abate o principal do novo
    restante = 450 - sim["itens"][0]["total"]
    assert sim["itens"][1]["valor"] == restante
    assert client.get(f"/api/financeiro/titulos/{novo['id']}").json()["saldo"] == round(500 - restante, 2)
    # valor maior que a dívida: a sobra precisa de destino
    r = client.post("/api/financeiro/alocacoes", json={**corpo, "titulos": [novo["id"]], "valor": 900})
    assert r.status_code == 422 and "sobram" in r.json()["detail"].lower()


def test_devolucao_de_adiantamento_reduz_o_nao_alocado(client):
    conta = _conta(client)
    adto = _titulo(client, valor=1000, numero="ADT-DEV", adiantamento=True)
    client.post(f"/api/financeiro/titulos/{adto['id']}/baixas", json={"conta_bancaria_id": conta["id"], "valor": 1000})
    abertos = client.get("/api/financeiro/adiantamentos?tipo=PAGAR").json()
    assert next(a for a in abertos if a["titulo_id"] == adto["id"])["nao_alocado"] == 1000
    r = client.post(f"/api/financeiro/adiantamentos/{adto['id']}/devolucao", json={
        "valor": 400, "conta_bancaria_id": conta["id"]})
    assert r.status_code == 200, r.text
    abertos = client.get("/api/financeiro/adiantamentos?tipo=PAGAR").json()
    assert next(a for a in abertos if a["titulo_id"] == adto["id"])["nao_alocado"] == 600
    r = client.post(f"/api/financeiro/adiantamentos/{adto['id']}/devolucao", json={
        "valor": 700, "conta_bancaria_id": conta["id"]})
    assert r.status_code == 422


def test_simulacao_de_renegociacao_gera_acordo_pronto(client):
    cliente = _cliente(client)
    a = _titulo_de(client, cliente, "RECEBER", 600, "RN-1", vencimento=HOJE - timedelta(days=30),
                   juros_mes=2, multa_percentual=2)
    b = _titulo_de(client, cliente, "RECEBER", 400, "RN-2", vencimento=HOJE - timedelta(days=15))
    sim = client.post("/api/financeiro/renegociacoes/simular", json={
        "titulos": [a["id"], b["id"]], "juros_mes": 1.5, "desconto": 50, "parcelas": 3,
        "primeiro_vencimento": str(HOJE + timedelta(days=30))})
    assert sim.status_code == 200, sim.text
    d = sim.json()
    assert d["saldo_original"] == 1000 and d["encargos_atraso"] > 0
    assert len(d["parcelas"]) == 3 and abs(sum(p["valor"] for p in d["parcelas"]) - d["total"]) < 0.001
    # a simulação não grava nada; o acordo sai do corpo pronto
    assert client.get(f"/api/financeiro/titulos/{a['id']}").json()["status"] == "ABERTO"
    r = client.post("/api/financeiro/acordos", json=d["acordo_in"])
    assert r.status_code == 201, r.text
    assert abs(r.json()["valor_total"] - d["total"]) < 0.001


def test_suprimento_sangria_e_fechamento_por_operador(client):
    contas = client.get("/api/financeiro/contas").json()
    caixa = next(c for c in contas if c["tipo"] == "CAIXA")
    banco = next(c for c in contas if c["tipo"] != "CAIXA")
    r = client.post("/api/financeiro/caixa/operacoes", json={
        "operacao": "SUPRIMENTO", "caixa_id": caixa["id"], "conta_id": banco["id"], "valor": 300})
    assert r.status_code == 201, r.text
    r = client.post("/api/financeiro/caixa/operacoes", json={
        "operacao": "SANGRIA", "caixa_id": caixa["id"], "conta_id": banco["id"], "valor": 100000})
    assert r.status_code == 422
    r = client.post("/api/financeiro/caixa/operacoes", json={
        "operacao": "SANGRIA", "caixa_id": caixa["id"], "conta_id": banco["id"], "valor": 200})
    assert r.status_code == 201, r.text
    # banco não é caixa
    r = client.post("/api/financeiro/caixa/operacoes", json={
        "operacao": "SUPRIMENTO", "caixa_id": banco["id"], "conta_id": caixa["id"], "valor": 10})
    assert r.status_code == 422
    fechamento = client.get(f"/api/financeiro/caixa/{caixa['id']}/fechamento").json()
    operador = fechamento[0]
    assert operador["suprimentos"] == 300 and operador["sangrias"] == 200 and operador["saldo_operacao"] == 100


def test_painel_financeiro(client):
    _titulo(client, tipo="RECEBER", valor=1000, numero="PN-1", vencimento=HOJE - timedelta(days=5))
    _titulo(client, tipo="PAGAR", valor=400, numero="PN-2", vencimento=HOJE + timedelta(days=3))
    d = client.get("/api/financeiro/painel").json()
    assert d["receber"]["vencido"] >= 1000 and d["pagar"]["proximos_7_dias"] >= 400
    assert d["saldo_disponivel"] == sum(c["saldo"] for c in d["contas"])
    assert 0 < d["inadimplencia_percentual"] <= 100


# ---- aprovação de estorno, acordo e baixa em lote --------------------------------------

def _exigir_aprovacao(client, **chaves):
    params = client.get("/api/financeiro/parametros").json()
    params.update(chaves)
    r = client.put("/api/financeiro/parametros", json=params)
    assert r.status_code == 200, r.text


def test_estorno_com_aprovacao_exige_outro_usuario(client):
    conta = _conta(client)
    titulo = _titulo(client, tipo="RECEBER", valor=250, numero="APR-1")
    baixa = client.post(f"/api/financeiro/titulos/{titulo['id']}/baixas", json={
        "conta_bancaria_id": conta["id"], "valor": 250}).json()
    _exigir_aprovacao(client, aprova_estorno=True)
    # caminho direto fechado
    r = client.post(f"/api/financeiro/baixas/{baixa['id']}/estornar", json={"data": str(HOJE), "motivo": "Erro de digitação"})
    assert r.status_code == 422 and "aprovação" in r.json()["detail"]

    r = client.post("/api/financeiro/aprovacoes", json={
        "tipo": "ESTORNO", "justificativa": "Cliente pagou na conta errada",
        "dados": {"baixa_id": baixa["id"], "data": str(HOJE), "motivo": "Depósito identificado errado"}})
    assert r.status_code == 201, r.text
    sol = r.json()
    assert sol["valor"] == 250 and sol["estado"] == "PENDENTE"
    # pedido duplicado para a mesma baixa
    r = client.post("/api/financeiro/aprovacoes", json={
        "tipo": "ESTORNO", "justificativa": "Outra vez",
        "dados": {"baixa_id": baixa["id"], "data": str(HOJE), "motivo": "Duplicado"}})
    assert r.status_code == 422
    # quem pediu não executa
    r = client.post(f"/api/financeiro/aprovacoes/{sol['id']}/executar")
    assert r.status_code == 422 and "própria" in r.json()["detail"]

    outro = _outro_aprovador(client)
    r = client.post(f"/api/financeiro/aprovacoes/{sol['id']}/executar", headers=outro)
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "EXECUTADA"
    assert client.get(f"/api/financeiro/titulos/{titulo['id']}").json()["saldo"] == 250


def test_acordo_com_aprovacao_e_reprovacao(client):
    cliente = _cliente(client)
    t = _titulo_de(client, cliente, "RECEBER", 900, "APR-A", vencimento=HOJE - timedelta(days=20))
    _exigir_aprovacao(client, aprova_acordo=True)
    corpo = {"titulos": [t["id"]], "vencimentos": [str(HOJE + timedelta(days=30)), str(HOJE + timedelta(days=60))]}
    assert client.post("/api/financeiro/acordos", json=corpo).status_code == 422
    sol = client.post("/api/financeiro/aprovacoes", json={
        "tipo": "ACORDO", "justificativa": "Cliente em recuperação", "dados": corpo}).json()
    outro = _outro_aprovador(client)
    r = client.post(f"/api/financeiro/aprovacoes/{sol['id']}/reprovar", json={"motivo": "Cliente com protesto"},
                    headers=outro)
    assert r.status_code == 200 and r.json()["estado"] == "REPROVADA"
    assert client.post(f"/api/financeiro/aprovacoes/{sol['id']}/executar", headers=outro).status_code == 422
    # novo pedido aprovado
    sol = client.post("/api/financeiro/aprovacoes", json={
        "tipo": "ACORDO", "justificativa": "Proposta revista", "dados": corpo}).json()
    r = client.post(f"/api/financeiro/aprovacoes/{sol['id']}/executar", headers=outro)
    assert r.status_code == 200, r.text
    assert client.get(f"/api/financeiro/titulos/{t['id']}").json()["status"] == "ACORDO"
