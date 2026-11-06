"""Chat interno: menção por @email, acesso e aviso só para mencionados, saída com motivo no histórico."""
SENHA = "Zx9@klmn7"


def _usuario(client, email, nome, recursos=(("CHAT_INTERNO", ["consultar", "incluir"]),)):
    coligada = client.get("/api/coligadas").json()[0]["id"]
    perfil = client.post("/api/perfis", json={
        "sistema": "GLOBAIS", "codigo": f"CH{email[:4].upper()}", "nome": f"Chat {nome}",
        "permissoes": [{"recurso": r, "acoes": a} for r, a in recursos]}).json()
    u = client.post("/api/usuarios", json={"nome": nome, "email": email, "senha": SENHA, "admin": False,
                                           "trocar_senha": False}).json()
    r = client.put(f"/api/usuarios/{u['id']}/acessos", json={"acessos": [
        {"coligada_id": coligada, "sistema": "GLOBAIS", "perfil_id": perfil["id"], "supervisor": False}], "filiais": []})
    assert r.status_code == 200, r.text
    token = client.post("/api/auth/login", data={"username": email, "password": SENHA}).json()["access_token"]
    return u["id"], {"Authorization": f"Bearer {token}"}


def test_mencao_da_acesso_e_aviso_so_aos_mencionados(client):
    _, maria = _usuario(client, "maria@ijp.local", "Maria Conferência")
    _, joao = _usuario(client, "joao@ijp.local", "João Consultor")
    _, ana = _usuario(client, "ana@ijp.local", "Ana Projetos")

    r = client.post("/api/chat/conversas", json={"titulo": "Medição Ponta Negra", "mensagem": "Sem menção"})
    assert r.status_code == 422 and "Mencione" in r.text
    r = client.post("/api/chat/conversas", json={"titulo": "Medição Ponta Negra",
                                                 "mensagem": "Olá @inexistente@ijp.local"})
    assert r.status_code == 422 and "não é um usuário ativo" in r.text

    r = client.post("/api/chat/conversas", json={"titulo": "Medição Ponta Negra",
                                                 "mensagem": "@maria@ijp.local o lavabo ficou pendente."})
    assert r.status_code == 201, r.text
    cid = r.json()["id"]
    assert cid in {c["id"] for c in client.get("/api/chat/conversas", headers=maria).json()}
    assert cid not in {c["id"] for c in client.get("/api/chat/conversas", headers=joao).json()}
    assert client.get(f"/api/chat/conversas/{cid}/mensagens", headers=joao).status_code == 403
    assert client.post(f"/api/chat/conversas/{cid}/mensagens", headers=joao, json={"texto": "oi"}).status_code == 403

    avisos = client.get("/api/workflow/notificacoes", headers=maria).json()["itens"]
    assert any("mencionou você" in a["titulo"] for a in avisos)
    assert not any("Medição Ponta Negra" in a["titulo"] for a in client.get("/api/workflow/notificacoes", headers=ana).json()["itens"])

    # Maria menciona João: só João recebe o aviso dessa mensagem
    r = client.post(f"/api/chat/conversas/{cid}/mensagens", headers=maria,
                    json={"texto": "Vou reagendar, @joao@ijp.local confirma com o cliente?"})
    assert r.status_code == 201
    msgs = client.get(f"/api/chat/conversas/{cid}/mensagens", headers=joao).json()
    assert any(m["tipo"] == "ENTRADA" and "João Consultor" in m["texto"] for m in msgs)
    assert msgs[-1]["mencoes"] == ["joao@ijp.local"]
    avisos_admin = [a for a in client.get("/api/workflow/notificacoes").json()["itens"] if "Medição Ponta Negra" in a["titulo"]]
    assert avisos_admin == []


def test_sair_exige_motivo_que_fica_no_historico(client):
    _, maria = _usuario(client, "maria2@ijp.local", "Maria Saída")
    cid = client.post("/api/chat/conversas", json={"titulo": "Revisão Rev. 1",
                                                   "mensagem": "@maria2@ijp.local veja a revisão"}).json()["id"]
    r = client.post(f"/api/chat/conversas/{cid}/sair", headers=maria, json={"motivo": ""})
    assert r.status_code == 422
    r = client.post(f"/api/chat/conversas/{cid}/sair", headers=maria, json={"motivo": "Assunto não é da minha área"})
    assert r.status_code == 204
    assert client.get(f"/api/chat/conversas/{cid}/mensagens", headers=maria).status_code == 403
    msgs = client.get(f"/api/chat/conversas/{cid}/mensagens").json()
    assert msgs[-1]["tipo"] == "SAIDA" and "Assunto não é da minha área" in msgs[-1]["texto"]
    parts = {p["email"]: p for p in client.get(f"/api/chat/conversas/{cid}/participantes").json()}
    assert parts["maria2@ijp.local"]["ativo"] is False
    assert parts["maria2@ijp.local"]["motivo_saida"] == "Assunto não é da minha área"
    # mencionada de novo, volta à conversa
    client.post(f"/api/chat/conversas/{cid}/mensagens", json={"texto": "@maria2@ijp.local precisamos de você"})
    assert client.get(f"/api/chat/conversas/{cid}/mensagens", headers=maria).status_code == 200


def test_mencao_a_usuario_sem_acesso_ao_chat_e_recusada(client):
    _usuario(client, "sem@ijp.local", "Sem Chat", recursos=(("CONSULTAS_SQL", ["consultar"]),))
    r = client.post("/api/chat/conversas", json={"titulo": "Teste", "mensagem": "@sem@ijp.local oi"})
    assert r.status_code == 422 and "não tem acesso ao chat" in r.text
