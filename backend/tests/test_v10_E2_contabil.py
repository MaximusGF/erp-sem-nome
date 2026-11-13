"""V10 pacote E2 — contabilidade: calendário de fechamento com tarefas manuais (V10-CONT-03)."""
from datetime import date, timedelta

HOJE = date.today()
COMP = f"{HOJE.year}-{HOJE.month:02d}"


def _eu(client):
    return client.get("/api/auth/me").json()["usuario"]["id"]


def _tarefa(client, nome, **extra):
    r = client.post("/api/contabil/fechamento/tarefas", json={
        "competencia": COMP, "tarefa": nome, "responsavel_id": _eu(client),
        "prazo": str(HOJE + timedelta(days=5)), **extra})
    assert r.status_code == 201, r.text
    return r.json()


def test_tarefa_com_dependencia_aberta_nao_conclui_e_entra_no_checklist(client):
    a = _tarefa(client, "Provisão externa de férias")
    b = _tarefa(client, "Laudo de impairment", depende_de_id=a["id"])
    assert client.post(f"/api/contabil/fechamento/tarefas/{b['id']}/concluir", json={"evidencia": "laudo-2026.pdf"}).status_code == 422
    assert client.post(f"/api/contabil/fechamento/tarefas/{a['id']}/concluir", json={"evidencia": "x"}).status_code == 422
    r = client.post(f"/api/contabil/fechamento/tarefas/{a['id']}/concluir", json={"evidencia": "planilha-ferias.xlsx"})
    assert r.status_code == 200 and r.json()["estado"] == "CONCLUIDA"
    assert client.post(f"/api/contabil/fechamento/tarefas/{b['id']}/concluir", json={"evidencia": "laudo-2026.pdf"}).status_code == 200
    # dependência de outra competência é recusada
    r = client.post("/api/contabil/fechamento/tarefas", json={
        "competencia": "2020-01", "tarefa": "Outra competência", "responsavel_id": _eu(client),
        "prazo": "2020-02-10", "depende_de_id": a["id"]})
    assert r.status_code == 422


def test_fechamento_exige_tarefas_obrigatorias_e_painel_mostra_atraso(client):
    t = _tarefa(client, "Conferência de contrato de leasing", prazo=str(HOJE - timedelta(days=2)))
    chk = client.get(f"/api/contabil/fechamento?ano={HOJE.year}&mes={HOJE.month}").json()
    passo = next(p for p in chk["passos"] if p["codigo"] == f"TAREFA_{t['id']}")
    assert passo["ok"] is False and chk["pronto"] is False
    painel = client.get(f"/api/contabil/fechamento/painel-tarefas?competencia={COMP}").json()
    assert painel["atrasadas"] == 1 and painel["percentual"] == 0
    # nem forçando com motivo o fechamento passa com tarefa obrigatória aberta
    r = client.post("/api/contabil/fechamento", json={"ano": HOJE.year, "mes": HOJE.month, "forcar": True,
                                                       "motivo": "Fechamento forçado para teste do calendário"})
    assert r.status_code == 422 and "Tarefas obrigatórias" in r.text
    client.post(f"/api/contabil/fechamento/tarefas/{t['id']}/concluir", json={"evidencia": "contrato conferido"})
    painel = client.get(f"/api/contabil/fechamento/painel-tarefas?competencia={COMP}").json()
    assert painel["atrasadas"] == 0 and painel["percentual"] == 100


def test_rotina_avisa_responsavel_da_tarefa_atrasada_uma_vez(client):
    from app.database import SessionLocal
    from app.modules.contabil.tarefas_fechamento import avisar_atrasos
    _tarefa(client, "Tarefa vencida", prazo=str(HOJE - timedelta(days=1)))
    with SessionLocal() as db:
        assert avisar_atrasos(db) >= 1
        db.commit()
        assert avisar_atrasos(db) == 0
