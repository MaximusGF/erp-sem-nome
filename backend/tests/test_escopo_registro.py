"""Escopo por registro: o vendedor só vê as próprias vendas e os clientes da carteira dele, o usuário só vê os
títulos dos centros de custo permitidos; fora do escopo é 404; o administrador não é filtrado."""
from datetime import date, timedelta

HOJE = date.today()
SENHA = "Zx9@klmn7"


def _ok(r, status=200):
    assert r.status_code == status, r.text
    return r.json()


def _erro(r, trecho):
    assert r.status_code == 422, r.text
    assert trecho.lower() in str(r.json()["detail"]).lower(), r.json()["detail"]


def _id(client, path, campo, valor):
    return next(x["id"] for x in client.get(path).json() if x[campo] == valor)


def _perfil(client, sistema, codigo, permissoes):
    return _ok(client.post("/api/perfis", json={"sistema": sistema, "codigo": codigo, "nome": f"Perfil {codigo}",
                                                "permissoes": permissoes}), 201)["id"]


def _usuario(client, email, perfis: dict):
    coligada = client.get("/api/coligadas").json()[0]["id"]
    u = _ok(client.post("/api/usuarios", json={"nome": "Vendedor Externo", "email": email, "senha": SENHA,
                                               "admin": False, "trocar_senha": False}), 201)
    _ok(client.put(f"/api/usuarios/{u['id']}/acessos", json={"acessos": [
        {"coligada_id": coligada, "sistema": s, "perfil_id": p, "supervisor": False} for s, p in perfis.items()],
        "filiais": []}))
    tok = client.post("/api/auth/login", data={"username": email, "password": SENHA}).json()["access_token"]
    return u, {"Authorization": f"Bearer {tok}"}


def _pedido(client, vendedor_id, cliente_id):
    tipo = _id(client, "/api/movimentos/tipos", "codigo", "2.1.01")
    produto = _id(client, "/api/cadastros/produtos", "codigo", "1001")
    cond = _id(client, "/api/cadastros/condicoes-pagamento", "codigo", "003")
    return _ok(client.post("/api/movimentos", json={
        "tipo_id": tipo, "parceiro_id": cliente_id, "vendedor_id": vendedor_id, "condicao_pagamento_id": cond,
        "itens": [{"produto_id": produto, "quantidade": 1, "preco_unitario": 50}]}), 201)


def test_escopo_por_registro_em_vendas_clientes_e_titulos(client):
    meu = _ok(client.post("/api/cadastros/vendedores", json={"nome": "Ana Vendas", "email": "ana@erp.local"}), 201)
    outro = _ok(client.post("/api/cadastros/vendedores", json={"nome": "Bruno Vendas", "email": "bruno@erp.local"}),
                201)
    parceiros = client.get("/api/cadastros/parceiros?eh_cliente=true").json()
    alfa, maria = parceiros[0]["id"], parceiros[1]["id"]
    p_meu, p_outro = _pedido(client, meu["id"], alfa), _pedido(client, outro["id"], maria)
    _ok(client.post("/api/crm/carteira", json={"vendedor_id": meu["id"], "cliente_id": alfa}), 201)
    _ok(client.post("/api/crm/carteira", json={"vendedor_id": outro["id"], "cliente_id": maria}), 201)
    cc_a = _ok(client.post("/api/contabil/centros-custo", json={"codigo": "CCA", "descricao": "Centro A"}), 201)["id"]
    cc_b = _ok(client.post("/api/contabil/centros-custo", json={"codigo": "CCB", "descricao": "Centro B"}), 201)["id"]
    tit = {}
    for cc, num in ((cc_a, "ESC-A"), (cc_b, "ESC-B")):
        tit[cc] = _ok(client.post("/api/financeiro/titulos", json={
            "tipo": "RECEBER", "numero": num, "parceiro_id": alfa, "centro_custo_id": cc,
            "vencimento": str(HOJE + timedelta(days=10)), "valor": 100}), 201)["id"]

    comercial = _perfil(client, "COMERCIAL", "VEND", [{"recurso": "MOV_VENDA", "acoes": ["consultar", "alterar"]},
                                                      {"recurso": "CRM_CARTEIRA", "acoes": ["consultar"]}])
    cadastros = _perfil(client, "CADASTROS", "VENDCAD", [{"recurso": "CAD_PARCEIROS", "acoes": ["consultar"]}])
    financeiro = _perfil(client, "FINANCEIRO", "FINCC", [{"recurso": "FIN_TITULOS", "acoes": ["consultar"]}])
    u, h = _usuario(client, "ana@erp.local", {"COMERCIAL": comercial, "CADASTROS": cadastros,
                                             "FINANCEIRO": financeiro})

    # sem regra, nada muda
    assert {m["id"] for m in client.get("/api/movimentos?classe=VENDA", headers=h).json()} >= {p_meu["id"], p_outro["id"]}

    # regras inválidas
    _erro(client.post("/api/seguranca/escopos", json={"recurso": "MOV_VENDA", "campo": "filial_id",
                                                      "perfil_id": comercial, "proprio_usuario": True}), "campo inválido")
    _erro(client.post("/api/seguranca/escopos", json={"recurso": "TITULOS", "campo": "centro_custo_id",
                                                      "perfil_id": financeiro, "proprio_usuario": True}),
          "não tem vínculo com o usuário")
    admin = client.get("/api/auth/me").json()["usuario"]["id"]
    _erro(client.post("/api/seguranca/escopos", json={"recurso": "MOV_VENDA", "campo": "vendedor_id",
                                                      "usuario_id": admin, "valores": [meu["id"]]}),
          "administrador não é filtrado")

    # o vendedor (pelo e-mail do usuário) só vê as vendas e os clientes dele
    _ok(client.post("/api/seguranca/escopos", json={"recurso": "MOV_VENDA", "campo": "vendedor_id",
                                                    "perfil_id": comercial, "proprio_usuario": True}), 201)
    _ok(client.post("/api/seguranca/escopos", json={"recurso": "CLIENTES", "campo": "vendedor_id",
                                                    "perfil_id": comercial, "proprio_usuario": True}), 201)
    vendas = [m["id"] for m in _ok(client.get("/api/movimentos?classe=VENDA", headers=h))]
    assert p_meu["id"] in vendas and p_outro["id"] not in vendas
    assert client.get(f"/api/movimentos/{p_outro['id']}", headers=h).status_code == 404
    assert client.get(f"/api/movimentos/{p_meu['id']}", headers=h).status_code == 200
    r = client.put(f"/api/movimentos/{p_outro['id']}", headers=h, json={
        "tipo_id": p_outro["tipo_id"], "parceiro_id": maria, "itens": [
            {"produto_id": p_outro["itens"][0]["produto_id"], "quantidade": 2, "preco_unitario": 50}]})
    assert r.status_code == 404
    clientes = {p["id"] for p in _ok(client.get("/api/cadastros/parceiros?eh_cliente=true", headers=h))}
    assert alfa in clientes and maria not in clientes
    assert client.get(f"/api/cadastros/parceiros/{maria}", headers=h).status_code == 404
    fornecedores = _ok(client.get("/api/cadastros/parceiros?eh_fornecedor=true", headers=h))
    assert fornecedores  # quem não é cliente não é filtrado
    carteira = _ok(client.get("/api/crm/carteira/vinculos", headers=h))
    assert {k["cliente_id"] for k in carteira} == {alfa}

    # títulos só do centro de custo A (regra por usuário com valores)
    _ok(client.post("/api/seguranca/escopos", json={"recurso": "TITULOS", "campo": "centro_custo_id",
                                                    "usuario_id": u["id"], "valores": [cc_a]}), 201)
    ids = {t["id"] for t in _ok(client.get("/api/financeiro/titulos?tipo=RECEBER", headers=h))}
    assert tit[cc_a] in ids and tit[cc_b] not in ids
    assert client.get(f"/api/financeiro/titulos/{tit[cc_b]}", headers=h).status_code == 404

    # o administrador não é filtrado
    assert {tit[cc_a], tit[cc_b]} <= {t["id"] for t in client.get("/api/financeiro/titulos?tipo=RECEBER").json()}
    assert client.get(f"/api/movimentos/{p_outro['id']}").status_code == 200
    regras = _ok(client.get("/api/seguranca/escopos"))
    assert len(regras) == 3 and _ok(client.get("/api/seguranca/escopos/catalogo"))
