"""Domínio 03 — Portal do solicitante (v5 IJPN-03-01 a 03-05): catálogo por perfil e local, formulário próprio
de cada serviço, visão do solicitante sem campos confidenciais, pendências presas à versão e aceite distinto da
resolução."""
SENHA = "Teste@1234"


def _ok(r, status=200):
    assert r.status_code == status, r.text
    return r.json()


def _erro(r, trecho, status=422):
    assert r.status_code == status, r.text
    assert trecho.lower() in str(r.json()["detail"]).lower(), r.json()["detail"]


def _usuario(client, email, nome, codigo, recursos=()):
    coligada = client.get("/api/coligadas").json()[0]["id"]
    perfil = _ok(client.post("/api/perfis", json={"sistema": "GLOBAIS", "codigo": codigo, "nome": f"Perfil {nome}",
                                                  "permissoes": [{"recurso": r, "acoes": a} for r, a in recursos]}), 201)
    u = _ok(client.post("/api/usuarios", json={"nome": nome, "email": email, "senha": SENHA, "admin": False, "trocar_senha": False}), 201)
    _ok(client.put(f"/api/usuarios/{u['id']}/acessos", json={"acessos": [
        {"coligada_id": coligada, "sistema": "GLOBAIS", "perfil_id": perfil["id"], "supervisor": False}], "filiais": []}))
    token = client.post("/api/auth/login", data={"username": email, "password": SENHA}).json()["access_token"]
    return u["id"], perfil["id"], {"Authorization": f"Bearer {token}"}


def _acao(client, c, acao, headers, **dados):
    return client.post(f"/api/portal/chamados/{c['id']}/{acao}", json={"versao": c["versao"], **dados}, headers=headers)


def test_catalogo_formulario_proprio_pendencia_e_aceite(client):
    sol_id, perfil_sol, hs = _usuario(client, "colab@erp.local", "Colaboradora Ana", "POR_COLAB", (("POR_SOLICITACOES", ["consultar"]),))
    exe_id, _, he = _usuario(client, "ti.suporte@erp.local", "Técnico Bruno", "POR_TI", (("POR_SERVICOS", ["consultar", "atender"]),))
    _, _, ho = _usuario(client, "outro@erp.local", "Outro Carlos", "POR_OUTRO", (("POR_SOLICITACOES", ["consultar"]),))
    acesso = _ok(client.post("/api/portal/servicos", json={
        "codigo": "TI-ACESSO", "nome": "Acesso a sistema", "area": "TI", "descricao": "Liberação de acesso a sistemas corporativos",
        "perfis_permitidos": [perfil_sol], "executores": [exe_id], "sla_horas": 8,
        "campos": [{"nome": "sistema", "rotulo": "Sistema", "tipo": "opcao", "opcoes": ["ERP", "BI", "E-mail"], "obrigatorio": True},
                   {"nome": "justificativa", "rotulo": "Justificativa", "tipo": "texto_longo", "obrigatorio": True},
                   {"nome": "risco", "rotulo": "Avaliação de risco (TI)", "tipo": "texto", "confidencial": True}]}), 201)
    _erro(client.post("/api/portal/servicos", json={"codigo": "XX", "nome": "Ruim", "area": "TI", "descricao": "Opção sem opções",
                                                    "campos": [{"nome": "a", "tipo": "opcao"}]}), "opções")
    # catálogo pessoal: só quem tem o perfil vê e abre
    assert [s["codigo"] for s in _ok(client.get("/api/portal/servicos/catalogo", headers=hs))] == ["TI-ACESSO"]
    assert all(c["nome"] != "risco" for c in _ok(client.get("/api/portal/servicos/catalogo", headers=hs))[0]["campos"])
    assert _ok(client.get("/api/portal/servicos/catalogo", headers=ho)) == []
    _erro(client.post("/api/portal/chamados", json={"servico_id": acesso["id"], "titulo": "Quero acesso", "respostas": {}}, headers=ho), "não disponível", 403)
    # formulário do serviço, não universal
    _erro(client.post("/api/portal/chamados", json={"servico_id": acesso["id"], "titulo": "Acesso ao BI", "respostas": {"sistema": "SAP"}}, headers=hs), "opções")
    _erro(client.post("/api/portal/chamados", json={"servico_id": acesso["id"], "titulo": "Acesso ao BI",
                                                    "respostas": {"sistema": "BI", "justificativa": "Relatórios", "cor": "azul"}}, headers=hs), "não pertencem")
    c = _ok(client.post("/api/portal/chamados", json={"servico_id": acesso["id"], "titulo": "Acesso ao BI",
                                                      "respostas": {"sistema": "BI", "justificativa": "Acompanhar os relatórios de vendas"}}, headers=hs), 201)
    assert c["estado"] == "TRIAGEM" and c["prazo"]
    _erro(_acao(client, c, "assumir", hs), "área executora", 403)
    c = _ok(_acao(client, c, "assumir", he))
    c = _ok(_acao(client, c, "anotar", he, texto="Perfil de BI exige aprovação do gestor"))
    c = _ok(_acao(client, c, "perguntar", he, texto="Qual o painel de vendas que você precisa?"))
    assert c["estado"] == "AGUARDANDO_SOLICITANTE"
    visto = _ok(client.get(f"/api/portal/chamados/{c['id']}", headers=hs))
    assert "anotacoes_internas" not in visto and all(not h.get("interno") for h in visto["historico"])
    pend = visto["pendencias"][0]
    assert pend["versao_chamado"] == visto["versao"]
    _erro(_acao(client, visto, "responder", he, pendencia_id=pend["id"], texto="x"), "solicitante", 403)
    c = _ok(_acao(client, visto, "responder", hs, pendencia_id=pend["id"], texto="Painel de vendas por loja"))
    assert c["estado"] == "ATENDIMENTO"
    _erro(_acao(client, c, "resolver", he, texto="ok"), "15+")
    c = _ok(_acao(client, c, "resolver", he, texto="Acesso liberado ao painel de vendas por loja"))
    assert c["estado"] == "RESOLVIDA"
    _erro(_acao(client, c, "aceitar", he, nota=5), "solicitante", 403)  # resolver não é aceitar
    c = _ok(_acao(client, c, "reabrir", hs, texto="O painel abre sem os dados da loja Centro"))
    assert c["estado"] == "ATENDIMENTO" and c["reaberturas"] == 1
    c = _ok(_acao(client, c, "resolver", he, texto="Incluída a loja Centro no perfil de acesso"))
    _erro(_acao(client, c, "aceitar", hs, nota=9), "1 a 5")
    c = _ok(_acao(client, c, "aceitar", hs, nota=4, texto="Resolvido"))
    assert c["estado"] == "ACEITA"
    assert [x["numero"] for x in _ok(client.get("/api/portal/chamados/meus", headers=hs))] == [c["numero"]]
    assert _ok(client.get("/api/portal/chamados/fila", headers=he))[0]["respostas"]["sistema"] == "BI"


def test_mudanca_de_formulario_nao_invalida_chamado_antigo(client):
    s = _ok(client.post("/api/portal/servicos", json={"codigo": "RH-DECL", "nome": "Declaração", "area": "RH", "descricao": "Emissão de declaração",
                                                      "campos": [{"nome": "tipo", "tipo": "opcao", "opcoes": ["Vínculo", "Renda"], "obrigatorio": True}]}), 201)
    c = _ok(client.post("/api/portal/chamados", json={"servico_id": s["id"], "titulo": "Declaração de vínculo", "respostas": {"tipo": "Vínculo"}}), 201)
    s2 = _ok(client.put(f"/api/portal/servicos/{s['id']}", json={**{k: s[k] for k in ("codigo", "nome", "area", "descricao")},
                                                                 "campos": [{"nome": "finalidade", "tipo": "texto", "obrigatorio": True}]}))
    assert s2["versao_formulario"] == 2
    antigo = _ok(client.get(f"/api/portal/chamados/{c['id']}"))
    assert antigo["servico_versao"] == 1 and antigo["campos"][0]["nome"] == "tipo" and antigo["respostas"] == {"tipo": "Vínculo"}
