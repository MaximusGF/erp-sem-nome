"""V10 pacote E2 — financeiro: atribuição da fila de cobrança (AUT-048) e defasagem de saldo (V10-FIN-05)."""
from datetime import date, timedelta

HOJE = date.today()


def _titulo(client, numero, valor=900, dias_atraso=6):
    p = client.get("/api/cadastros/parceiros?eh_cliente=true").json()[0]
    r = client.post("/api/financeiro/titulos", json={
        "tipo": "RECEBER", "numero": numero, "parceiro_id": p["id"],
        "vencimento": str(HOJE - timedelta(days=dias_atraso)), "emissao": str(HOJE - timedelta(days=40)),
        "valor": valor, "juros_mes": 3, "multa_percentual": 2})
    assert r.status_code == 201, r.text


def test_aut048_fila_manual_atribuida_ao_cobrador_e_concluida(client):
    r = client.post("/api/tesouraria/reguas", json={"descricao": "Régua manual E2", "etapas": [
        {"dias": 1, "acao": "LIGACAO", "mensagem": "Ligar para {cliente} sobre {documento}"}]})
    assert r.status_code == 201, r.text
    _titulo(client, "E2FM-1")
    assert client.post(f"/api/tesouraria/reguas/executar?data={HOJE}").json().get("LIGACAO", 0) >= 1
    fila = client.get("/api/tesouraria/reguas/fila-atribuida").json()
    item = next(f for f in fila if f["titulo"] == "E2FM-1/1")
    assert item["responsavel_id"] is None
    ex = item["execucao_id"]
    eu = client.get("/api/auth/me").json()["usuario"]["id"]
    assert client.post(f"/api/tesouraria/reguas/fila-manual/{ex}/atribuir",
                       json={"responsavel_id": eu, "prazo": str(HOJE - timedelta(days=1))}).status_code == 422
    assert client.post(f"/api/tesouraria/reguas/fila-manual/{ex}/concluir", json={"resultado": "cedo"}).status_code == 422
    r = client.post(f"/api/tesouraria/reguas/fila-manual/{ex}/atribuir",
                    json={"responsavel_id": eu, "prazo": str(HOJE + timedelta(days=2))})
    assert r.status_code == 200, r.text
    mine = client.get(f"/api/tesouraria/reguas/fila-atribuida?responsavel_id={eu}").json()
    assert [m["execucao_id"] for m in mine] == [ex] and mine[0]["tarefa_atrasada"] is False
    assert client.post(f"/api/tesouraria/reguas/fila-manual/{ex}/concluir", json={"resultado": "Cliente atendeu"}).status_code == 200
    assert client.post(f"/api/tesouraria/reguas/fila-manual/{ex}/concluir", json={"resultado": "de novo"}).status_code == 422
    assert all(f["execucao_id"] != ex for f in client.get("/api/tesouraria/reguas/fila-atribuida").json())
    assert any(f["execucao_id"] == ex for f in
               client.get("/api/tesouraria/reguas/fila-atribuida?incluir_concluidas=true").json())


def test_fin05_posicao_e_fluxo_marcam_conta_sem_extrato_recente_como_defasada(client):
    from tests.test_conciliacao import _banco, _importar, _ofx
    conta = _banco(client)
    p = client.get(f"/api/tesouraria/intradia?data={HOJE}").json()
    linha = next(c for c in p["contas"] if c["conta_id"] == conta["id"])
    assert linha["defasada"] is True and p["contas_defasadas"] >= 1 and p["avisos"]
    assert _importar(client, conta, _ofx([("FX1", HOJE, 10, "D", "Crédito")])).status_code == 201
    p = client.get(f"/api/tesouraria/intradia?data={HOJE}").json()
    linha = next(c for c in p["contas"] if c["conta_id"] == conta["id"])
    assert linha["defasada"] is False and linha["fonte"] == "EXTRATO" and linha["fonte_data"] == str(HOJE)
    futuro = HOJE + timedelta(days=14)
    p = client.get(f"/api/tesouraria/intradia?data={futuro}").json()
    assert next(c for c in p["contas"] if c["conta_id"] == conta["id"])["defasada"] is True
    f = client.get(f"/api/tesouraria/fluxo-projetado?de={HOJE}&ate={HOJE + timedelta(days=10)}").json()
    assert f["fonte_saldo_em"] == str(HOJE) and any(x["conta_id"] == conta["id"] for x in f["fontes"])
    assert client.get(f"/api/tesouraria/intradia?data={HOJE}&defasagem_dias_uteis=99").status_code == 422


def test_dias_uteis_pula_fim_de_semana():
    from app.modules.tesouraria.cobrador import dias_uteis_entre
    assert dias_uteis_entre(date(2026, 11, 6), date(2026, 11, 9)) == 1
    assert dias_uteis_entre(date(2026, 11, 6), date(2026, 11, 6)) == 0


def test_aut047_comprovante_do_celular_sugere_prestacao_e_titulo_e_so_o_humano_vincula(client):
    from tests.test_financeiro_gestao import _adiantamento_pago, _fornecedor, _titulo
    adto = _adiantamento_pago(client, 1000)
    p = client.post("/api/financeiro/prestacoes", json={"adiantamento_id": adto["id"]}).json()
    forn = client.get("/api/cadastros/parceiros?eh_fornecedor=true").json()[0]
    t = _titulo(client, valor=250, numero="CP-E2")  # título a pagar do fornecedor padrão do teste
    cnpj = next(x["cpf_cnpj"] for x in client.get("/api/cadastros/parceiros").json() if x["id"] == client.get(
        f"/api/financeiro/titulos/{t['id']}").json()["parceiro_id"])
    arq = {"arquivo": ("recibo.jpg", b"\xff\xd8\xff\xe0FAKEJPEG", "image/jpeg")}
    form = {"valor": "250", "data": str(HOJE), "cnpj": cnpj, "descricao": "Táxi cliente"}
    r = client.post("/api/financeiro/comprovantes", files=arq, data=form)
    assert r.status_code == 201, r.text
    c = r.json()
    tipos = {(s["tipo"], s["id"]) for s in c["sugestoes"]}
    assert ("PRESTACAO", p["id"]) in tipos and ("TITULO", t["id"]) in tipos
    assert c["sugestoes"][0]["tipo"] == "TITULO"  # CNPJ e valor batem: maior pontuação
    # nada foi lançado sozinho
    assert client.get(f"/api/financeiro/prestacoes/{p['id']}").json()["itens"] == []
    # duplicado e tipo inválido são recusados
    assert client.post("/api/financeiro/comprovantes", files=arq, data=form).status_code == 422
    assert client.post("/api/financeiro/comprovantes", files={"arquivo": ("x.exe", b"abc", "application/x-msdownload")},
                       data=form).status_code == 422
    v = client.post(f"/api/financeiro/comprovantes/{c['id']}/vincular", json={"prestacao_id": p["id"], "categoria": "TRANSPORTE"})
    assert v.status_code == 200 and v.json()["estado"] == "VINCULADO", v.text
    itens = client.get(f"/api/financeiro/prestacoes/{p['id']}").json()["itens"]
    assert len(itens) == 1 and itens[0]["comprovante"] == f"comprovante-recebido:{c['id']}"
    assert client.post(f"/api/financeiro/comprovantes/{c['id']}/vincular", json={"prestacao_id": p["id"]}).status_code == 422
    assert forn
