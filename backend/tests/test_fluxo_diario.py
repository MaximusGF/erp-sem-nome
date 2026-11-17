"""Fluxo de caixa diário (claude-2): a mesa do diretor financeiro vira baixa, título e movimento de verdade."""
from datetime import timedelta

from pentest_v10 import _usuario as usuario_perfil
from test_tesouraria import HOJE, _coligada2, _corrente, _deposito, _nova_conta, _parceiro, _titulo

F = "/api/financeiro/fluxo-diario"
D = str(HOJE)


def _natureza(client):
    return next(n for n in client.get("/api/cadastros/naturezas").json() if n["tipo"] == "DESPESA")


def _abrir(client, data=D, headers=None):
    r = client.post(f"{F}/dias/{data}/abrir", headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def _item_do_titulo(visao, titulo_id):
    return next(i for i in visao["itens"] if i["titulo_id"] == titulo_id)


def test_dia_traz_titulos_que_vencem_e_atrasados_uma_vez_so(client):
    hoje = _titulo(client, "PAGAR", valor=300, numero="FX-HOJE", vencimento=HOJE)
    atrasado = _titulo(client, "PAGAR", valor=200, numero="FX-ATR", vencimento=HOJE - timedelta(days=5),
                       emissao=str(HOJE - timedelta(days=30)))
    futuro = _titulo(client, "PAGAR", valor=999, numero="FX-FUT", vencimento=HOJE + timedelta(days=10))
    v = _abrir(client)
    ids = {i["titulo_id"] for i in v["itens"]}
    assert {hoje["id"], atrasado["id"]} <= ids and futuro["id"] not in ids
    assert _item_do_titulo(v, atrasado["id"])["atrasado"] is True
    assert len(_abrir(client)["itens"]) == len(v["itens"])  # reabrir não duplica
    assert v["categorias"] and v["empresas"] and v["contas"]


def test_pagar_titulo_vira_baixa_na_conta_escolhida(client):
    conta = _corrente(client)
    _deposito(client, conta["id"], 5000)
    t = _titulo(client, "PAGAR", valor=700, numero="FX-PG", vencimento=HOJE)
    item = _item_do_titulo(_abrir(client), t["id"])
    assert client.put(f"{F}/itens/{item['id']}", json={"conta_bancaria_id": conta["id"]}).status_code == 200
    assert client.post(f"{F}/itens/{item['id']}/autorizar").json()["situacao"] == "AUTORIZADO"
    r = client.post(f"{F}/itens/{item['id']}/pagar")
    assert r.status_code == 200, r.text
    assert r.json()["situacao"] == "PAGO" and r.json()["resultado"]["baixa"]
    assert client.get(f"/api/financeiro/titulos/{t['id']}").json()["status"] == "BAIXADO"


def test_pagamento_nao_lancado_vira_titulo_e_baixa(client):
    conta = _corrente(client)
    _deposito(client, conta["id"], 5000)
    _abrir(client)
    filial = client.get("/api/filiais").json()[0]["id"]
    base = {"filial_id": filial, "descricao": "Frete fábrica (boleto chegou hoje)", "valor": 450,
            "conta_bancaria_id": conta["id"]}
    sem_dados = client.post(f"{F}/dias/{D}/itens", json=base).json()
    r = client.post(f"{F}/itens/{sem_dados['id']}/pagar")
    assert r.status_code == 422 and "fornecedor" in r.text  # sem fornecedor/categoria não vira lançamento
    item = client.post(f"{F}/dias/{D}/itens", json={**base, "parceiro_id": _parceiro(client, "PAGAR")["id"],
                                                     "natureza_id": _natureza(client)["id"]}).json()
    assert item["situacao"] == "PENDENTE" and item["tipo"] == "AVULSO"
    pago = client.post(f"{F}/itens/{item['id']}/pagar")
    assert pago.status_code == 200, pago.text
    titulo = client.get(f"/api/financeiro/titulos/{pago.json()['resultado']['titulo_criado']}").json()
    assert titulo["status"] == "BAIXADO" and titulo["valor"] == 450 and titulo["tipo"] == "PAGAR"


def test_so_quem_aprova_paga_autoriza_e_fecha(client):
    t = _titulo(client, "PAGAR", valor=100, numero="FX-PERM", vencimento=HOJE)
    _abrir(client)
    coligada = client.get("/api/auth/me").json()["coligada"]["id"]
    _, h, _ = usuario_perfil(client, "PTFLUXO", coligada, {"FIN_FLUXO_DIARIO": ["consultar", "incluir", "alterar"]},
                             sistema="FINANCEIRO")
    v = client.get(f"{F}/dias/{D}", headers=h).json()
    item = _item_do_titulo(v, t["id"])
    for acao in ("autorizar", "pagar"):
        assert client.post(f"{F}/itens/{item['id']}/{acao}", headers=h).status_code == 403
    assert client.post(f"{F}/dias/{D}/fechar", json={}, headers=h).status_code == 403
    filial = client.get("/api/filiais").json()[0]["id"]
    ok = client.post(f"{F}/dias/{D}/itens", headers=h, json={"filial_id": filial, "descricao": "Consórcio", "valor": 80})
    assert ok.status_code == 201  # a equipe monta o dia
    sem = usuario_perfil(client, "PTSEMFLUXO", coligada, {"FIN_TITULOS": ["consultar"]}, sistema="FINANCEIRO")[1]
    assert client.get(f"{F}/dias/{D}", headers=sem).status_code == 403


def test_transferencia_mesma_empresa_e_entre_empresas_nas_duas_modalidades(client):
    origem = _corrente(client)
    _deposito(client, origem["id"], 10000)
    destino = _nova_conta(client, "Conta destino mesma empresa")
    _abrir(client)
    r = client.post(f"{F}/dias/{D}/transferencias", json={"conta_origem_id": origem["id"], "conta_destino_id": destino["id"],
                                                          "valor": 1000})
    assert r.status_code == 201, r.text
    assert r.json()["modalidade"] is None and r.json()["resultado"]["entrada"]
    col2, fil2 = _coligada2(client)
    h2 = {"X-Coligada-Id": str(col2), "X-Filial-Id": str(fil2)}
    outra = client.post("/api/financeiro/contas", headers=h2, json={"descricao": "Conta coligada 2", "tipo": "CONTA_CORRENTE",
                                                                    "codigo_banco": "237", "agencia": "1", "conta": "777"}).json()
    base = {"conta_origem_id": origem["id"], "conta_destino_id": outra["id"], "valor": 500}
    sem = client.post(f"{F}/dias/{D}/transferencias", json=base)
    assert sem.status_code == 422 and "empréstimo" in sem.text  # entre empresas precisa escolher
    emp = client.post(f"{F}/dias/{D}/transferencias", json={**base, "modalidade": "EMPRESTIMO"})
    assert emp.status_code == 201, emp.text
    res = emp.json()["resultado"]
    assert res["titulo_receber"] and res["titulo_pagar"]  # mútuo: a receber numa, a pagar na outra
    assert client.get(f"/api/financeiro/titulos/{res['titulo_pagar']}", headers=h2).json()["origem"] == "INTERCOMPANY"
    caixa = client.post(f"{F}/dias/{D}/transferencias", json={**base, "modalidade": "CAIXA"})
    if caixa.status_code == 422:  # contas com contabilidade exigem a conta de transferências entre coligadas
        assert "TRANSFERENCIAS_COLIGADAS" in caixa.text
        conta_ctb = client.get("/api/contabil/contas").json()
        transitoria = next(c for c in conta_ctb if c["tipo"] == "ANALITICA" and c["grupo"] == "ATIVO"
                           and c["codigo"] != "1.1.01.001")
        ok = client.put("/api/contabil/parametros", json={"chave": "TRANSFERENCIAS_COLIGADAS", "conta_id": transitoria["id"]})
        assert ok.status_code == 200, ok.text  # a coligada nova do teste não tem plano: a conta dela não contabiliza
        caixa = client.post(f"{F}/dias/{D}/transferencias", json={**base, "modalidade": "CAIXA"})
    assert caixa.status_code == 201, caixa.text
    assert caixa.json()["modalidade"] == "CAIXA" and "titulo_pagar" not in caixa.json()["resultado"]


def test_fechar_o_dia_exige_decidir_os_autorizados_e_trava_o_dia(client):
    conta = _corrente(client)
    _deposito(client, conta["id"], 5000)
    t = _titulo(client, "PAGAR", valor=250, numero="FX-FECH", vencimento=HOJE, conta_prevista_id=conta["id"])
    item = _item_do_titulo(_abrir(client), t["id"])
    client.post(f"{F}/itens/{item['id']}/autorizar")
    r = client.post(f"{F}/dias/{D}/fechar", json={})
    assert r.status_code == 422 and "autorizado" in r.text
    assert client.post(f"{F}/itens/{item['id']}/pagar").status_code == 200
    fechado = client.post(f"{F}/dias/{D}/fechar", json={"observacao": "Dia tranquilo"})
    assert fechado.status_code == 200, fechado.text
    v = fechado.json()
    assert v["estado"] == "FECHADO" and v["resumo"]["pago_total"] >= 250 and v["resumo"]["pagamentos"]
    filial = client.get("/api/filiais").json()[0]["id"]
    assert client.post(f"{F}/dias/{D}/itens", json={"filial_id": filial, "descricao": "Tarde demais", "valor": 1}).status_code == 422
    hist = client.get(f"{F}/historico").json()
    assert any(h["data"] == D and h["estado"] == "FECHADO" for h in hist)


def test_adiar_e_copiar_pagamento_nao_lancado(client):
    _abrir(client)
    filial = client.get("/api/filiais").json()[0]["id"]
    item = client.post(f"{F}/dias/{D}/itens", json={"filial_id": filial, "descricao": "Consórcio mensal", "valor": 90}).json()
    amanha = HOJE + timedelta(days=1)
    r = client.post(f"{F}/itens/{item['id']}/adiar", json={"para": str(amanha), "motivo": "Caixa apertado hoje"})
    assert r.status_code == 200 and r.json()["situacao"] == "ADIADO"
    dia2 = client.get(f"{F}/dias/{amanha}").json()
    assert any(i["descricao"] == "Consórcio mensal" and i["situacao"] == "PENDENTE" for i in dia2["itens"])
    depois = HOJE + timedelta(days=2)
    _abrir(client, str(depois))
    assert client.post(f"{F}/dias/{depois}/copiar", json={"origem": str(amanha)}).json()["copiados"] == 1


def test_conversa_do_dia_com_mencao_avisa(client):
    _abrir(client)
    coligada = client.get("/api/auth/me").json()["coligada"]["id"]
    u, h, _ = usuario_perfil(client, "PTCONVERSA", coligada, {"FIN_FLUXO_DIARIO": ["consultar", "incluir"]},
                             sistema="FINANCEIRO")
    r = client.post(f"{F}/dias/{D}/mensagens", json={"texto": f"@{u['email']} confirma o boleto da fábrica?"})
    assert r.status_code == 201 and r.json()[-1]["texto"].startswith("@")
    avisos = client.get("/api/workflow/notificacoes", headers=h).json()["itens"]
    assert any("fluxo" in a["titulo"].lower() for a in avisos)
    assert client.get(f"{F}/dias/{D}/mensagens", headers=h).json()  # a equipe vê a conversa
