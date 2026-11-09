"""Domínio 05 — Portal de fornecedores (v5 IJPN-05-02, 05-03, 05-06 e 05-07): documento exigido pela categoria,
envelope fechado, contestação da NC de fornecimento e indicadores só do próprio fornecedor."""
import base64
from datetime import date, timedelta

from tests.test_portais import _cnpj, _conta, _erro, _id, _ok, _parceiro
from tests.apoio_segregacao import segundo_aprovador

HOJE = date.today()


def _rfq(client, beta, gama, categoria_id=None):
    produto = _id(client, "/api/cadastros/produtos", "codigo", "1001")
    req = _ok(client.post("/api/compras/requisicoes", json={
        "titulo": "Cimento para obra", "setor": "Obras", "data_necessidade": str(HOJE + timedelta(days=20)), "categoria_id": categoria_id,
        "itens": [{"produto_id": produto, "descricao": "Cimento CP II 50kg", "unidade": "SC", "quantidade": 100, "valor_estimado": 30}]}), 201)
    sub = _ok(client.post(f"/api/compras/requisicoes/{req['id']}/submeter"))
    while sub["status"] == "EM_APROVACAO":
        sub = _ok(client.post(f"/api/compras/requisicoes/{req['id']}/aprovar", headers=segundo_aprovador(client), json={"observacao": "ok"}))
    rfq = _ok(client.post("/api/compras/rfqs", json={
        "requisicao_id": sub["id"], "prazo_resposta": str(HOJE + timedelta(days=2)), "especificacao_tecnica": "Cimento CP II-E 32",
        "fornecedores": [beta, gama], "emails": {str(beta): "vendas@beta.com.br", str(gama): "vendas@gama.com.br"}}), 201)
    return rfq


def _proposta(client, rfq, h, cond):
    det = _ok(client.get(f"/api/portal-fornecedor/rfqs/{rfq['id']}", headers=h))
    return client.post(f"/api/portal-fornecedor/rfqs/{rfq['id']}/proposta", headers=h, json={
        "forma_pagamento": "Boleto", "prazo_entrega_dias": 7, "validade": str(HOJE + timedelta(days=30)), "condicao_pagamento_id": cond,
        "itens": [{"requisicao_item_id": det["itens_solicitados"][0]["requisicao_item_id"], "preco_unitario": 28}]})


def _fornecedores(client):
    beta = _parceiro(client, "Distribuidora Beta Ltda")
    gama = _ok(client.post("/api/cadastros/parceiros", json={"nome": "Fornecedor Gama Ltda", "cpf_cnpj": _cnpj("334455660001"), "tipo_pessoa": "J",
                                                             "uf": "SP", "eh_fornecedor": True, "eh_cliente": False}), 201)["id"]
    _, h = _conta(client, "FORNECEDOR", beta, "vendas@beta.com.br", "Vendas Beta")
    _, hg = _conta(client, "FORNECEDOR", gama, "vendas@gama.com.br", "Vendas Gama")
    return beta, gama, h, hg


def test_documento_exigido_pela_categoria_bloqueia_proposta(client):
    beta, gama, h, _ = _fornecedores(client)
    cond = _id(client, "/api/cadastros/condicoes-pagamento", "codigo", "003")
    cat = _ok(client.post("/api/compras/categorias", json={"codigo": "CIMENTO", "nome": "Cimento", "documentos_exigidos": "CND_FEDERAL"}), 201)
    rfq = _rfq(client, beta, gama, cat["id"])
    _ok(client.post(f"/api/compras/rfqs/{rfq['id']}/enviar"))
    _erro(_proposta(client, rfq, h, cond), "CND_FEDERAL")
    doc = _ok(client.post("/api/portal-fornecedor/documentos", headers=h, json={
        "tipo": "CND_FEDERAL", "validade": str(HOJE + timedelta(days=90)), "arquivo_nome": "cnd.pdf",
        "conteudo_base64": base64.b64encode(b"%PDF-1.4 cnd").decode()}), 201)
    _erro(_proposta(client, rfq, h, cond), "CND_FEDERAL")  # enviado mas ainda não aprovado
    _ok(client.post(f"/api/portais/fornecedores/documentos/{doc['id']}/decidir", json={"aprovar": True}))
    _ok(_proposta(client, rfq, h, cond), 201)


def test_envelope_fechado_esconde_precos_ate_abertura(client):
    beta, gama, h, hg = _fornecedores(client)
    cond = _id(client, "/api/cadastros/condicoes-pagamento", "codigo", "003")
    rfq = _rfq(client, beta, gama)
    _ok(client.post(f"/api/compras/rfqs/{rfq['id']}/envelope-fechado"))
    _ok(client.post(f"/api/compras/rfqs/{rfq['id']}/enviar"))
    p = _ok(_proposta(client, rfq, h, cond), 201)
    m = _ok(client.get(f"/api/compras/rfqs/{rfq['id']}/mapa"))
    assert m["envelope_fechado"] and m["propostas"][0]["preco_liquido"] is None and m["melhor_cotacao_id"] is None
    outro = _ok(client.get(f"/api/portal-fornecedor/rfqs/{rfq['id']}", headers=hg))
    assert outro["minha_proposta"] is None  # o concorrente não vê nada da proposta da Beta
    _erro(client.post(f"/api/compras/rfqs/{rfq['id']}/adjudicar", json={"cotacao_id": p["minha_proposta"]["id"],
                                                                        "justificativa": "Única proposta recebida"}), "envelope fechado")
    _erro(client.post(f"/api/compras/rfqs/{rfq['id']}/abrir-envelope", json={}), "justificativa")
    _ok(client.post(f"/api/compras/rfqs/{rfq['id']}/abrir-envelope", json={"justificativa": "Gama declinou por falta de estoque; só há uma proposta"}))
    assert _ok(client.get(f"/api/compras/rfqs/{rfq['id']}/mapa"))["propostas"][0]["preco_liquido"] is not None


def test_fornecedor_contesta_nc_e_ve_so_seus_indicadores(client):
    from tests.test_compras_p2p import _oc_simples, _produto
    _, oc = _oc_simples(client, _produto(client), quantidade=10, preco=28)
    forn = oc["fornecedor_id"]
    _, h = _conta(client, "FORNECEDOR", forn, "contato@fornecedor-oc.com.br", "Contato OC")
    outro = _parceiro(client, "Distribuidora Beta Ltda")
    if outro == forn:
        outro = _ok(client.post("/api/cadastros/parceiros", json={"nome": "Fornecedor Gama Ltda", "cpf_cnpj": _cnpj("334455660001"),
                                                                  "tipo_pessoa": "J", "uf": "SP", "eh_fornecedor": True, "eh_cliente": False}), 201)["id"]
    _, ho = _conta(client, "FORNECEDOR", outro, "vendas@outro.com.br", "Vendas Outro")
    n = _ok(client.post("/api/compras/nc-fornecimento", json={"ordem_id": oc["id"], "tipo": "FALTA", "descricao": "Faltaram duas caixas no recebimento",
                                                              "quantidade": 2}), 201)
    assert _ok(client.get("/api/portal-fornecedor/nao-conformidades", headers=ho)) == []
    minhas = _ok(client.get("/api/portal-fornecedor/nao-conformidades", headers=h))
    assert minhas[0]["id"] == n["id"] and "historico" not in minhas[0]
    _erro(client.post(f"/api/portal-fornecedor/nao-conformidades/{n['id']}/encerrar", headers=h,
                      json={"versao": minhas[0]["versao"], "texto": "Encerrando por conta própria"}), "não permitida", 403)
    c = _ok(client.post(f"/api/portal-fornecedor/nao-conformidades/{n['id']}/contestar", headers=h,
                        json={"versao": minhas[0]["versao"], "texto": "Romaneio assinado mostra todas as caixas entregues"}))
    assert c["estado"] == "CONTESTADA"
    assert client.post(f"/api/compras/nc-fornecimento/{n['id']}/contestar", json={"versao": c["versao"], "texto": "x" * 20}).status_code == 403
    ind = _ok(client.get("/api/portal-fornecedor/indicadores", headers=h))
    assert ind["nao_conformidades_abertas"] == 1 and ind["scorecards"] == []
