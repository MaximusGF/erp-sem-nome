"""Compras improdutivas: requisição -> alçadas de aprovação -> cotação -> ordem de compra -> título a pagar."""
from datetime import date
from tests.apoio_segregacao import segundo_aprovador

HOJE = date.today()


def _bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _coligada(client) -> int:
    return client.get("/api/coligadas").json()[0]["id"]


def _fornecedor(client) -> int:
    return next(p["id"] for p in client.get("/api/cadastros/parceiros?eh_fornecedor=true").json())


def _cond(client, codigo) -> int:
    return next(c["id"] for c in client.get("/api/cadastros/condicoes-pagamento").json() if c["codigo"] == codigo)


def _perfil(client, codigo) -> dict:
    return next(p for p in client.get("/api/perfis").json() if p["codigo"] == codigo)


def _usuario(client, coligada, email, codigo_perfil, senha="Zx9@klmn7"):
    perfil = _perfil(client, codigo_perfil)
    u = client.post("/api/usuarios", json={"nome": f"User {codigo_perfil}", "email": email, "senha": senha,
                                           "admin": False, "trocar_senha": False}).json()
    assert "id" in u, u
    r = client.put(f"/api/usuarios/{u['id']}/acessos", json={
        "acessos": [{"coligada_id": coligada, "sistema": perfil["sistema"], "perfil_id": perfil["id"],
                     "supervisor": False}], "filiais": []})
    assert r.status_code == 200, r.text
    return client.post("/api/auth/login", data={"username": email, "password": senha}).json()["access_token"]


REQUISICAO = {"titulo": "Material de escritório e EPI", "setor": "Administrativo", "categoria": "Improdutivo",
              "justificativa": "Reposição trimestral", "itens": [
                  {"descricao": "Resma de papel A4", "unidade": "CX", "quantidade": 100, "valor_estimado": 40},
                  {"descricao": "Capacete de segurança", "unidade": "UN", "quantidade": 20, "valor_estimado": 60}]}


def _nova_cotacao(req, fornecedor, cond, precos, frete=0):
    return {"fornecedor_id": fornecedor, "condicao_pagamento_id": cond, "prazo_entrega_dias": 7, "valor_frete": frete,
            "itens": [{"requisicao_item_id": it["id"], "preco_unitario": p}
                      for it, p in zip(req["itens"], precos)]}


# ---- Fluxo completo (admin) --------------------------------------------------

def test_fluxo_completo_gera_ordem_e_titulo(client):
    fornecedor, cond = _fornecedor(client), _cond(client, "003")
    req = client.post("/api/compras/requisicoes", json=REQUISICAO).json()
    assert req["status"] == "RASCUNHO" and req["valor_estimado"] == 5200  # 100*40 + 20*60

    sub = client.post(f"/api/compras/requisicoes/{req['id']}/submeter").json()
    # valor >= 5000 aciona as duas alçadas (gerência e diretoria)
    assert sub["status"] == "EM_APROVACAO" and [a["ordem"] for a in sub["aprovacoes"]] == [1, 2]
    assert sub["nivel_atual"] == 1

    ap1 = client.post(f"/api/compras/requisicoes/{req['id']}/aprovar", headers=segundo_aprovador(client), json={"observacao": "ok gerência"}).json()
    assert ap1["status"] == "EM_APROVACAO" and ap1["nivel_atual"] == 2
    ap2 = client.post(f"/api/compras/requisicoes/{req['id']}/aprovar", headers=segundo_aprovador(client), json={}).json()
    assert ap2["status"] == "APROVADA"

    # duas cotações; a mais barata vence
    client.post(f"/api/compras/requisicoes/{req['id']}/cotacoes",
                json=_nova_cotacao(req, fornecedor, cond, [38, 55], frete=100))
    det = client.post(f"/api/compras/requisicoes/{req['id']}/cotacoes",
                      json=_nova_cotacao(req, fornecedor, cond, [36, 50], frete=0)).json()
    assert det["status"] == "EM_COTACAO" and len(det["cotacoes"]) == 2
    barata = min(det["cotacoes"], key=lambda c: c["valor_total"])
    assert barata["valor_total"] == 100 * 36 + 20 * 50  # 4600

    venc = client.post(f"/api/compras/requisicoes/{req['id']}/cotacoes/{barata['id']}/vencedora").json()
    assert venc["status"] == "COTACAO_APROVADA" and venc["cotacao_vencedora_id"] == barata["id"]

    oc = client.post(f"/api/compras/requisicoes/{req['id']}/ordem",
                     json={"data_emissao": str(HOJE), "gerar_titulo": True}).json()
    assert oc["status"] == "ORDEM_EMITIDA" and oc["ordem_compra"]["valor_total"] == 4600

    # gerou um título a pagar no financeiro, vinculado à OC
    titulos = [t for t in client.get("/api/financeiro/titulos?tipo=PAGAR").json() if t["origem"] == "ORDEM_COMPRA"]
    assert len(titulos) == 1 and titulos[0]["valor"] == 4600 and titulos[0]["prefixo"] == "OC"

    # exportação da OC em PDF
    pdf = client.get(f"/api/compras/ordens/{oc['ordem_compra']['id']}/exportar?formato=pdf")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"


def test_requisicao_pequena_usa_so_a_primeira_alcada(client):
    req = client.post("/api/compras/requisicoes", json={
        "titulo": "Pequena compra", "itens": [
            {"descricao": "Cabos de rede", "unidade": "UN", "quantidade": 10, "valor_estimado": 30}]}).json()
    assert req["valor_estimado"] == 300  # abaixo de 5000
    sub = client.post(f"/api/compras/requisicoes/{req['id']}/submeter").json()
    assert [a["ordem"] for a in sub["aprovacoes"]] == [1]  # só a gerência
    ap = client.post(f"/api/compras/requisicoes/{req['id']}/aprovar", headers=segundo_aprovador(client), json={}).json()
    assert ap["status"] == "APROVADA"


def test_reprovacao_encerra_o_fluxo(client):
    req = client.post("/api/compras/requisicoes", json=REQUISICAO).json()
    client.post(f"/api/compras/requisicoes/{req['id']}/submeter")
    rep = client.post(f"/api/compras/requisicoes/{req['id']}/reprovar", headers=segundo_aprovador(client),
                      json={"observacao": "Sem orçamento neste trimestre"}).json()
    assert rep["status"] == "REPROVADA" and "orçamento" in rep["motivo_reprovacao"]
    # reprovada pode voltar para rascunho e ser corrigida
    reaberta = client.post(f"/api/compras/requisicoes/{req['id']}/reabrir").json()
    assert reaberta["status"] == "RASCUNHO" and reaberta["aprovacoes"] == []


def test_nao_cota_antes_de_aprovar(client):
    fornecedor, cond = _fornecedor(client), _cond(client, "003")
    req = client.post("/api/compras/requisicoes", json=REQUISICAO).json()
    client.post(f"/api/compras/requisicoes/{req['id']}/submeter")
    r = client.post(f"/api/compras/requisicoes/{req['id']}/cotacoes",
                    json=_nova_cotacao(req, fornecedor, cond, [36, 50]))
    assert r.status_code == 422 and "aprovada" in r.json()["detail"].lower()


def test_cancelar_ordem_estorna_titulo(client):
    fornecedor, cond = _fornecedor(client), _cond(client, "003")
    req = client.post("/api/compras/requisicoes", json=REQUISICAO).json()
    client.post(f"/api/compras/requisicoes/{req['id']}/submeter")
    client.post(f"/api/compras/requisicoes/{req['id']}/aprovar", headers=segundo_aprovador(client), json={})
    client.post(f"/api/compras/requisicoes/{req['id']}/aprovar", headers=segundo_aprovador(client), json={})
    det = client.post(f"/api/compras/requisicoes/{req['id']}/cotacoes",
                      json=_nova_cotacao(req, fornecedor, cond, [36, 50])).json()
    cot = det["cotacoes"][0]
    client.post(f"/api/compras/requisicoes/{req['id']}/cotacoes/{cot['id']}/vencedora")
    oc = client.post(f"/api/compras/requisicoes/{req['id']}/ordem", json={"gerar_titulo": True}).json()
    oc_id = oc["ordem_compra"]["id"]

    cancel = client.post(f"/api/compras/requisicoes/{req['id']}/cancelar",
                         json={"motivo": "Fornecedor não entregou"}).json()
    assert cancel["status"] == "CANCELADA"
    # o título a pagar da OC foi cancelado
    titulos = [t for t in client.get("/api/financeiro/titulos?tipo=PAGAR").json() if t["origem"] == "ORDEM_COMPRA"]
    assert all(t["status"] == "CANCELADO" for t in titulos) and titulos


# ---- Aprovação por alçada com usuários reais (não-admin) ---------------------

def test_alcadas_respeitam_perfil_e_solicitante(client):
    coligada = _coligada(client)
    comprador = _usuario(client, coligada, "comprador@erp.local", "COMPRADOR")
    n1 = _usuario(client, coligada, "gerente@erp.local", "APROVADOR_N1")
    n2 = _usuario(client, coligada, "diretor@erp.local", "APROVADOR_N2")

    req = client.post("/api/compras/requisicoes", headers=_bearer(comprador), json=REQUISICAO).json()
    assert "id" in req, req
    client.post(f"/api/compras/requisicoes/{req['id']}/submeter", headers=_bearer(comprador))

    # comprador não tem a ação 'aprovar'
    assert client.post(f"/api/compras/requisicoes/{req['id']}/aprovar", headers=_bearer(comprador),
                       json={}).status_code == 403
    # a diretoria (nível 2) não pode liberar enquanto o nível 1 está pendente
    cedo = client.post(f"/api/compras/requisicoes/{req['id']}/aprovar", headers=_bearer(n2), json={})
    assert cedo.status_code == 422 and "alçada" in cedo.json()["detail"].lower()
    # a gerência (nível 1) libera; passa ao nível 2
    assert client.post(f"/api/compras/requisicoes/{req['id']}/aprovar", headers=_bearer(n1),
                       json={}).json()["nivel_atual"] == 2
    # agora a gerência não tem alçada para o nível 2
    assert client.post(f"/api/compras/requisicoes/{req['id']}/aprovar", headers=_bearer(n1),
                       json={}).status_code == 422
    # a diretoria conclui a aprovação
    assert client.post(f"/api/compras/requisicoes/{req['id']}/aprovar", headers=_bearer(n2),
                       json={}).json()["status"] == "APROVADA"


# ---- Alçadas (parametrização) ------------------------------------------------

def test_cadastro_de_alcada_valida_ordem_duplicada(client):
    perfil = _perfil(client, "APROVADOR_N1")
    dup = client.post("/api/compras/alcadas", json={"ordem": 1, "descricao": "Outra", "valor_minimo": 0,
                                                    "perfil_id": perfil["id"]})
    assert dup.status_code == 422 and "ordem" in dup.json()["detail"].lower()
    # ordem nova é aceita
    ok = client.post("/api/compras/alcadas", json={"ordem": 3, "descricao": "Conselho", "valor_minimo": 50000,
                                                   "perfil_id": perfil["id"]})
    assert ok.status_code == 201 and ok.json()["coligada_id"] == _coligada(client)
    # alçada sem perfil nem aprovador é recusada
    ruim = client.post("/api/compras/alcadas", json={"ordem": 4, "descricao": "X", "valor_minimo": 0})
    assert ruim.status_code == 422
