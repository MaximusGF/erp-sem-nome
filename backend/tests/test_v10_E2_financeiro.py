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
