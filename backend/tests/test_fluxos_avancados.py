"""Fluxos que faltavam cobertura: acordo, adiantamento, baixa em lote, extrato, devolução de compra, 13º, orçamento."""
from datetime import date, datetime, timedelta

from app.modules.fiscal.nfe import montar_chave

HOJE = date.today()


def _ids(client):
    def um(path, campo, valor):
        return next(x["id"] for x in client.get(path).json() if x[campo] == valor)
    return {
        "cliente": um("/api/cadastros/parceiros?eh_cliente=true", "nome", "Maria da Silva"),
        "alfa": um("/api/cadastros/parceiros?eh_cliente=true", "nome", "Construtora Alfa Ltda"),
        "fornecedor": um("/api/cadastros/parceiros?eh_fornecedor=true", "nome", "Distribuidora Beta Ltda"),
        "conta": um("/api/financeiro/contas", "descricao", "Banco do Brasil"),
        "caixa": um("/api/financeiro/contas", "descricao", "Caixa"),
        "cimento": um("/api/cadastros/produtos", "codigo", "1001"),
        "c30": um("/api/cadastros/condicoes-pagamento", "codigo", "003"),
        "tipo_ped_compra": um("/api/movimentos/tipos", "codigo", "1.1.01"),
        "tipo_nf_compra": um("/api/movimentos/tipos", "codigo", "1.2.01"),
    }


def _titulo(client, ids, numero, valor, tipo="RECEBER", **extra):
    corpo = {"tipo": tipo, "numero": numero, "valor": valor,
             "parceiro_id": ids["cliente"] if tipo == "RECEBER" else ids["fornecedor"],
             "vencimento": str(HOJE), **extra}
    r = client.post("/api/financeiro/titulos", json=corpo)
    assert r.status_code == 201, r.text
    return r.json()


# ---- Acordo (renegociação) --------------------------------------------------

def test_acordo_baixa_originais_e_cria_parcelas(client):
    ids = _ids(client)
    a = _titulo(client, ids, "ACO-A", 300)
    b = _titulo(client, ids, "ACO-B", 200)
    vencs = [str(HOJE + timedelta(days=30)), str(HOJE + timedelta(days=60))]
    r = client.post("/api/financeiro/acordos", json={
        "titulos": [a["id"], b["id"]], "data": str(HOJE), "juros": 50, "desconto": 0,
        "vencimentos": vencs, "observacao": "Renegociação de teste"})
    assert r.status_code == 201, r.text
    acordo = r.json()
    assert acordo["valor_total"] == 550  # 500 originais + 50 de juros

    # originais ficam com status ACORDO e saldo zero
    for t in (a, b):
        atual = client.get(f"/api/financeiro/titulos/{t['id']}").json()
        assert atual["status"] == "ACORDO" and atual["saldo"] == 0

    # novas parcelas nascem em aberto, somando o total
    novas = [t for t in client.get("/api/financeiro/titulos?q=ACO").json() if t["origem"] == "ACORDO"]
    assert len(novas) == 2 and sum(t["valor"] for t in novas) == 550
    assert [t["vencimento"] for t in novas] == vencs

    # cancelar o acordo devolve os títulos originais e cancela as parcelas
    assert client.post(f"/api/financeiro/acordos/{acordo['id']}/cancelar?data={HOJE}").status_code == 200
    for t in (a, b):
        assert client.get(f"/api/financeiro/titulos/{t['id']}").json()["status"] == "ABERTO"
    assert all(t["status"] == "CANCELADO" for t in client.get("/api/financeiro/titulos?q=ACO").json()
               if t["origem"] == "ACORDO")


def test_acordo_recusa_titulos_de_parceiros_diferentes(client):
    ids = _ids(client)
    a = _titulo(client, ids, "MIX-A", 100)
    b = client.post("/api/financeiro/titulos", json={
        "tipo": "RECEBER", "numero": "MIX-B", "parceiro_id": ids["alfa"], "vencimento": str(HOJE), "valor": 100}).json()
    r = client.post("/api/financeiro/acordos", json={"titulos": [a["id"], b["id"]], "data": str(HOJE),
                                                     "vencimentos": [str(HOJE + timedelta(days=30))]})
    assert r.status_code == 422 and "mesmo parceiro" in r.json()["detail"]


# ---- Adiantamento ----------------------------------------------------------

def test_adiantamento_recebido_compensa_titulo(client):
    ids = _ids(client)
    adto = _titulo(client, ids, "ADTO-1", 400, adiantamento=True)
    assert adto["adiantamento"] is True
    # recebe o adiantamento (entra dinheiro, vira crédito do cliente)
    b = client.post(f"/api/financeiro/titulos/{adto['id']}/baixas", json={
        "conta_bancaria_id": ids["conta"], "data": str(HOJE), "valor": 400, "forma_pagamento": "PIX"})
    assert b.status_code == 201, b.text

    titulo = _titulo(client, ids, "VEN-1", 1000)
    disponiveis = client.get(f"/api/financeiro/titulos/{titulo['id']}/adiantamentos").json()
    assert any(d["id"] == adto["id"] and d["disponivel"] == 400 for d in disponiveis), disponiveis

    r = client.post(f"/api/financeiro/titulos/{titulo['id']}/compensar-adiantamento"
                    f"?adiantamento_id={adto['id']}&valor=400&data={HOJE}")
    assert r.status_code == 201, r.text
    atual = client.get(f"/api/financeiro/titulos/{titulo['id']}").json()
    assert atual["status"] == "PARCIAL" and atual["saldo"] == 600
    # não sobra saldo de adiantamento para usar de novo
    assert client.get(f"/api/financeiro/titulos/{titulo['id']}/adiantamentos").json() == []


def test_adiantamento_nao_compensa_acima_do_saldo(client):
    ids = _ids(client)
    adto = _titulo(client, ids, "ADTO-2", 100, adiantamento=True)
    client.post(f"/api/financeiro/titulos/{adto['id']}/baixas", json={
        "conta_bancaria_id": ids["conta"], "data": str(HOJE), "valor": 100})
    titulo = _titulo(client, ids, "VEN-2", 500)
    r = client.post(f"/api/financeiro/titulos/{titulo['id']}/compensar-adiantamento"
                    f"?adiantamento_id={adto['id']}&valor=200&data={HOJE}")
    assert r.status_code == 422 and "disponível" in r.json()["detail"]


# ---- Baixa em lote ---------------------------------------------------------

def test_baixa_em_lote_agrupando_extrato(client):
    ids = _ids(client)
    titulos = [_titulo(client, ids, f"LOTE-{n}", 100 * n) for n in (1, 2, 3)]
    r = client.post("/api/financeiro/baixas-lote", json={
        "conta_bancaria_id": ids["conta"], "data": str(HOJE), "forma_pagamento": "BOLETO",
        "agrupar_extrato": True, "itens": [{"titulo_id": t["id"]} for t in titulos]})
    assert r.status_code == 200, r.text
    lote = r.json()
    assert lote["quantidade"] == 3 and lote["valor_total"] == 600
    for t in titulos:
        assert client.get(f"/api/financeiro/titulos/{t['id']}").json()["status"] == "BAIXADO"
    # um único lançamento no extrato, com o total do lote
    movs = [m for m in client.get(f"/api/financeiro/movimentos?conta_id={ids['conta']}").json()
            if m["lote_id"] == lote["lote_id"]]
    assert len(movs) == 1 and movs[0]["valor"] == 600


def test_lote_recusa_mistura_de_pagar_e_receber(client):
    ids = _ids(client)
    r1 = _titulo(client, ids, "MIS-1", 100)
    p1 = _titulo(client, ids, "MIS-2", 100, tipo="PAGAR")
    r = client.post("/api/financeiro/baixas-lote", json={
        "conta_bancaria_id": ids["conta"], "data": str(HOJE),
        "itens": [{"titulo_id": r1["id"]}, {"titulo_id": p1["id"]}]})
    assert r.status_code == 422 and "apenas títulos" in r.json()["detail"]


# ---- Extrato de caixa ------------------------------------------------------

def test_extrato_lancamento_manual_compensacao_conciliacao_e_estorno(client):
    ids = _ids(client)
    natureza = next(n["id"] for n in client.get("/api/cadastros/naturezas").json() if n["tipo"] == "RECEITA")
    # lançamento que NÃO é financeiro (não tem título), ainda não compensado
    m = client.post("/api/financeiro/movimentos", json={
        "conta_bancaria_id": ids["caixa"], "data": str(HOJE), "tipo": "CREDITO", "valor": 250,
        "historico": "Sobra de caixa", "natureza_id": natureza, "compensado": False})
    assert m.status_code == 201, m.text
    mov = m.json()
    assert mov["compensado"] is False and mov["origem"] == "MANUAL"

    # não compensado não pode ser conciliado
    assert client.post(f"/api/financeiro/movimentos/{mov['id']}/conciliar").status_code == 422
    # compensa e concilia
    assert client.post(f"/api/financeiro/movimentos/{mov['id']}/compensar",
                       json={"compensado": True, "data_compensacao": str(HOJE)}).json()["compensado"] is True
    assert client.post(f"/api/financeiro/movimentos/{mov['id']}/conciliar").json()["conciliado"] is True

    extrato = client.get(f"/api/financeiro/extrato?conta_id={ids['caixa']}&de={HOJE}&ate={HOJE}").json()
    assert extrato["creditos"] == 250
    assert extrato["saldo_final"] == extrato["saldo_anterior"] + 250

    # estorno em data escolhida
    futuro = HOJE + timedelta(days=4)
    r = client.post(f"/api/financeiro/movimentos/{mov['id']}/estornar",
                    json={"data": str(futuro), "motivo": "Conferência de caixa apontou erro"})
    assert r.status_code == 200 and r.json()["estornado"] is True
    estornos = [x for x in client.get(f"/api/financeiro/movimentos?conta_id={ids['caixa']}").json()
                if x["origem"] == "ESTORNO"]
    assert estornos and estornos[-1]["data"] == str(futuro)


def test_transferencia_entre_contas(client):
    ids = _ids(client)
    antes = {c["id"]: c["saldo"] for c in client.get("/api/financeiro/contas").json()}
    r = client.post("/api/financeiro/transferencias", json={
        "conta_origem_id": ids["conta"], "conta_destino_id": ids["caixa"], "data": str(HOJE), "valor": 1000})
    assert r.status_code == 201, r.text
    assert len(r.json()) == 2
    depois = {c["id"]: c["saldo"] for c in client.get("/api/financeiro/contas").json()}
    assert depois[ids["conta"]] == antes[ids["conta"]] - 1000
    assert depois[ids["caixa"]] == antes[ids["caixa"]] + 1000
    # mesma conta é recusado
    assert client.post("/api/financeiro/transferencias", json={
        "conta_origem_id": ids["conta"], "conta_destino_id": ids["conta"], "data": str(HOJE),
        "valor": 10}).status_code == 422


# ---- Devolução de compra ---------------------------------------------------

def _comprar(client, ids, numero=7001, qtd=100, custo=30):
    ped = client.post("/api/movimentos", json={
        "tipo_id": ids["tipo_ped_compra"], "parceiro_id": ids["fornecedor"], "condicao_pagamento_id": ids["c30"],
        "itens": [{"produto_id": ids["cimento"], "quantidade": qtd, "preco_unitario": custo}]}).json()
    client.post(f"/api/movimentos/{ped['id']}/aprovar")
    chave = montar_chave("SP", datetime.now(), "12345678000195", "55", "1", numero)
    nf = client.post(f"/api/movimentos/{ped['id']}/faturar",
                     json={"numero": numero, "serie": "1", "chave_acesso": chave})
    assert nf.status_code == 201, nf.text
    return nf.json()


def test_devolucao_de_compra_sai_estoque_e_abate_titulo(client):
    ids = _ids(client)
    nf = _comprar(client, ids)
    saldo_antes = client.get("/api/estoque/saldos").json()[0]["quantidade"]
    r = client.post(f"/api/movimentos/{nf['id']}/devolver",
                    json={"itens": [{"item_id": nf["itens"][0]["id"], "quantidade": 10}]})
    assert r.status_code == 201, r.text
    dev = r.json()
    assert dev["itens"][0]["cfop"] == "5202"  # devolução de compra = saída
    assert client.get("/api/estoque/saldos").json()[0]["quantidade"] == saldo_antes - 10
    # o título a pagar foi abatido pela devolução
    titulos = client.get(f"/api/movimentos/{nf['id']}/titulos").json()
    assert round(sum(t["valor"] - t["saldo"] for t in titulos), 2) == dev["valor_total"]


# ---- 13º salário -----------------------------------------------------------

def test_decimo_terceiro_primeira_e_segunda_parcela(client):
    ano = HOJE.year
    p1 = client.post("/api/folha/folhas", json={"ano": ano, "mes": 11, "tipo": "DECIMO_1"})
    assert p1.status_code == 200, p1.text
    folha1 = p1.json()
    hs1 = client.get(f"/api/folha/folhas/{folha1['id']}/holerites").json()
    assert hs1 and all(h["proventos"] > 0 for h in hs1)
    # 2ª parcela exige a 1ª fechada
    r = client.post("/api/folha/folhas", json={"ano": ano, "mes": 12, "tipo": "DECIMO_2"})
    assert r.status_code == 422 and "1ª parcela" in r.json()["detail"]
    client.post(f"/api/folha/folhas/{folha1['id']}/fechar")
    p2 = client.post("/api/folha/folhas", json={"ano": ano, "mes": 12, "tipo": "DECIMO_2"})
    assert p2.status_code == 200, p2.text
    hs2 = client.get(f"/api/folha/folhas/{p2.json()['id']}/holerites").json()
    # a 2ª parcela desconta a 1ª e retém INSS/IRRF
    for h in hs2:
        codigos = {i["codigo"] for i in h["itens"]}
        assert "081" in codigos and "082" in codigos and "083" in codigos


def test_decimo_primeira_parcela_fora_do_prazo(client):
    r = client.post("/api/folha/folhas", json={"ano": HOJE.year, "mes": 12, "tipo": "DECIMO_1"})
    assert r.status_code == 422 and "fevereiro e novembro" in r.json()["detail"]


# ---- Orçamento contábil ----------------------------------------------------

def test_orcado_realizado(client):
    conta = next(c["id"] for c in client.get("/api/contabil/contas?analiticas=true").json()
                 if c["codigo"] == "6.1.05")
    r = client.put("/api/contabil/orcamentos", json={"conta_id": conta, "ano": HOJE.year, "mes": HOJE.month,
                                                     "valor": 1000})
    assert r.status_code == 200, r.text
    # lança 250 de despesa real na conta orçada
    caixa = next(c["id"] for c in client.get("/api/contabil/contas?analiticas=true").json()
                 if c["codigo"] == "1.1.01.001")
    client.post("/api/contabil/lancamentos", json={"data": str(HOJE), "historico": "Material de escritório",
                                                   "partidas": [{"conta_id": conta, "tipo": "D", "valor": 250},
                                                                {"conta_id": caixa, "tipo": "C", "valor": 250}]})
    linhas = client.get(f"/api/contabil/orcado-realizado?ano={HOJE.year}").json()
    linha = next(l for l in linhas if l["mes"] == HOJE.month)
    assert linha["orcado"] == 1000 and linha["realizado"] == 250 and linha["variacao"] == -750


# ---- Acessos de usuário (bug do filiais corrigido) -------------------------

def test_salvar_acessos_com_filiais(client):
    coligada = client.get("/api/coligadas").json()[0]["id"]
    filial = client.get("/api/filiais").json()[0]["id"]
    perfil = client.post("/api/perfis", json={"sistema": "FINANCEIRO", "codigo": "OPX", "nome": "Operador",
                                              "permissoes": [{"recurso": "FIN_TITULOS", "acoes": ["consultar"]}]}).json()
    u = client.post("/api/usuarios", json={"nome": "Teste Acessos", "email": "acessos@erp.local",
                                           "senha": "Qw8@rtyu1", "trocar_senha": False}).json()
    r = client.put(f"/api/usuarios/{u['id']}/acessos", json={
        "acessos": [{"coligada_id": coligada, "sistema": "FINANCEIRO", "perfil_id": perfil["id"], "supervisor": False}],
        "filiais": [filial]})
    assert r.status_code == 200, r.text
    assert r.json()["filiais"] == [filial]
    # filial de outra coligada é recusada
    assert client.put(f"/api/usuarios/{u['id']}/acessos", json={
        "acessos": [{"coligada_id": coligada, "sistema": "FINANCEIRO", "perfil_id": perfil["id"], "supervisor": False}],
        "filiais": [99999]}).status_code == 422
