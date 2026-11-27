"""V10 pacote D: férias aprovadas no portal geram a programação (AUT-063, V10-MEU-06, MEU-T06)."""
from datetime import date, timedelta

from test_folha_apoio import funcionario, usuario


def _pedido(client, cab, inicio, dias, substituto=None):
    sub = substituto or funcionario(client, "0002")["id"]
    return client.post("/api/folha/portal/solicitacoes", headers=cab, json={
        "tipo": "FERIAS", "descricao": "Férias do período",
        "dados": {"inicio": str(inicio), "dias": dias, "substituto_id": sub}})


def test_aprovacao_de_ferias_programa_e_avisa_sobreposicao(client):
    carlos = funcionario(client, "0001")
    u, cab = usuario(client, "CARLOSFER", {"RH_PORTAL": ["consultar", "incluir"]})
    client.post("/api/folha/identidades", json={"funcionario_id": carlos["id"], "usuario_id": u["id"],
                                                "motivo": "Conta corporativa do colaborador"})
    inicio = date.today() + timedelta(days=60)
    inicio += timedelta(days=(7 - inicio.weekday()) % 7 + 7)  # uma segunda-feira (CLT art. 134 §3º)
    assert _pedido(client, cab, inicio, 3).status_code == 422  # mínimo 5 dias
    s = _pedido(client, cab, inicio, 10).json()
    r = client.post(f"/api/folha/solicitacoes/{s['id']}/atender", json={"aprovar": False, "resposta": "Período de pico"})
    assert r.status_code == 200 and r.json()["estado"] == "RECUSADA"
    assert client.get("/api/folha/ferias").json() == []  # recusa não gera nada
    s = _pedido(client, cab, inicio, 10).json()
    r = client.post(f"/api/folha/solicitacoes/{s['id']}/atender", json={"aprovar": True, "resposta": "Aprovado"})
    assert r.status_code == 200, r.text
    fer = client.get("/api/folha/ferias").json()
    assert len(fer) == 1 and fer[0]["dias"] == 10 and fer[0]["inicio_gozo"] == str(inicio)
    assert r.json()["dados"]["ferias_id"] == fer[0]["id"]


def _segunda(dias=60):
    d = date.today() + timedelta(days=dias)
    return d + timedelta(days=(7 - d.weekday()) % 7 + 7)


def _vincular(client, matricula, codigo, perms):
    f = funcionario(client, matricula)
    u, cab = usuario(client, codigo, perms)
    r = client.post("/api/folha/identidades", json={"funcionario_id": f["id"], "usuario_id": u["id"],
                                                    "motivo": "Conta corporativa do colaborador"})
    assert r.status_code in (200, 201), r.text
    return f, u, cab


def test_ferias_exigem_substituto_valido(client):
    _, _, cab = _vincular(client, "0001", "CARLOSSUB", {"RH_PORTAL": ["consultar", "incluir"]})
    carlos, ana = funcionario(client, "0001"), funcionario(client, "0002")
    corpo = {"tipo": "FERIAS", "descricao": "Férias do período"}
    assert client.post("/api/folha/portal/solicitacoes", headers=cab, json={
        **corpo, "dados": {"inicio": str(_segunda()), "dias": 10}}).status_code == 422
    assert client.post("/api/folha/portal/solicitacoes", headers=cab, json={
        **corpo, "dados": {"inicio": str(_segunda()), "dias": 10, "substituto_id": carlos["id"]}}).status_code == 422
    r = client.post("/api/folha/portal/solicitacoes", headers=cab, json={
        **corpo, "dados": {"inicio": str(_segunda()), "dias": 10, "substituto_id": ana["id"]}})
    assert r.status_code == 201 and r.json()["dados"]["substituto_nome"] == ana["nome"]


def test_etapa_do_gestor_antes_do_dp(client, monkeypatch):
    from app.modules.folha import v10_meu
    monkeypatch.setattr(v10_meu, "conflito_ferias", lambda *args: {
        "colegas_ausentes": 2, "equipe": 4, "conflito": True, "nomes": ["Dado privado"]})
    carlos, _, cab = _vincular(client, "0001", "CARLOSGES", {"RH_PORTAL": ["consultar", "incluir"]})
    ana = funcionario(client, "0002")
    dep = client.get("/api/folha/departamentos").json()[0]["id"]
    # Ana, gestora do departamento, entra no sistema com perfil de aprovador de tarefas
    perfil = client.post("/api/perfis", json={"sistema": "GLOBAIS", "codigo": "APGEST", "nome": "Aprovador", "permissoes": [
        {"recurso": "WKF_TAREFAS", "acoes": ["consultar", "aprovar"]}]}).json()["id"]
    ua = client.post("/api/usuarios", json={"nome": "Ana Gestora", "email": "anagestora@teste.local",
                                            "senha": "Teste@5678", "trocar_senha": False}).json()
    coligada = client.get("/api/auth/me").json()["coligada"]["id"]
    r = client.put(f"/api/usuarios/{ua['id']}/acessos", json={"acessos": [
        {"coligada_id": coligada, "sistema": "GLOBAIS", "perfil_id": perfil, "supervisor": False}], "filiais": []})
    assert r.status_code == 200, r.text
    assert client.post("/api/folha/identidades", json={"funcionario_id": ana["id"], "usuario_id": ua["id"],
                                                       "motivo": "Conta corporativa da gestora"}).status_code in (200, 201)
    assert client.put(f"/api/folha/organograma/{dep}", json={"responsavel_id": ana["id"]}).status_code == 200
    s = _pedido(client, cab, _segunda(), 10, ana["id"]).json()
    assert s["dados"]["etapa_gestor"] == "AGUARDANDO"
    assert s["dados"]["conflito_equipe"] == {"colegas_ausentes": 2, "equipe": 4, "conflito": True}
    avisos = client.get("/api/workflow/notificacoes", headers=_login(client, "anagestora@teste.local")).json()["itens"]
    assert any(n["tipo"] == "FERIAS_EQUIPE" and "2 colega" in n["mensagem"] for n in avisos)
    assert "Dado privado" not in str(avisos)
    r = client.post(f"/api/folha/solicitacoes/{s['id']}/atender", json={"aprovar": True, "resposta": "Aprovado"})
    assert r.status_code == 422 and "gestor" in r.text.lower()
    tarefa = client.get("/api/workflow/tarefas", headers=_login(client, "anagestora@teste.local")).json()
    assert any(t["documento_numero"] == str(s["id"]) for t in tarefa), (tarefa)
    t = next(t for t in tarefa if t["documento_numero"] == str(s["id"]))
    r = client.post(f"/api/workflow/tarefas/{t['tarefa_id']}/decidir", json={"decisao": "APROVAR", "comentario": "ok"},
                    headers=_login(client, "anagestora@teste.local"))
    assert r.status_code == 200, r.text
    r = client.post(f"/api/folha/solicitacoes/{s['id']}/atender", json={"aprovar": True, "resposta": "Aprovado"})
    assert r.status_code == 200 and len(client.get("/api/folha/ferias").json()) == 1


def _login(client, email):
    r = client.post("/api/auth/login", data={"username": email, "password": "Teste@5678"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_troca_de_escala_aplica_na_aprovacao(client):
    from test_folha_apoio import escala_comercial
    _, _, cab = _vincular(client, "0001", "CARLOSESC", {"RH_PORTAL": ["consultar", "incluir"]})
    esc = escala_comercial(client)
    base = {"tipo": "TROCA_ESCALA", "descricao": "Preciso trocar o turno"}
    assert client.post("/api/folha/portal/solicitacoes", headers=cab, json={
        **base, "dados": {"escala_id": esc["id"], "inicio": str(date.today())}}).status_code == 422
    s = client.post("/api/folha/portal/solicitacoes", headers=cab, json={
        **base, "dados": {"escala_id": esc["id"], "inicio": str(_segunda(30))}})
    assert s.status_code == 201, s.text
    r = client.post(f"/api/folha/solicitacoes/{s.json()['id']}/atender", json={"aprovar": True, "resposta": "Aprovado"})
    assert r.status_code == 200, r.text
    assert any(v["funcionario_id"] == funcionario(client, "0001")["id"]
               for v in client.get(f"/api/folha/escalas/{esc['id']}").json().get("funcionarios", [])), "escala não atribuída"
