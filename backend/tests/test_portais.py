"""Portais externos: portal do cliente e e-commerce (ERP-0290 a ERP-0301) e portal de fornecedores (ERP-0055 a
ERP-0062). Conta externa com escopo próprio, isolamento por parceiro e integração pelos serviços dos módulos."""
import base64
from datetime import date, datetime, timedelta

from app.modules.fiscal.nfe import montar_chave
from tests.apoio_segregacao import segundo_aprovador

HOJE = date.today()
SENHA = "Portal@2026x"


# ---- auxiliares -----------------------------------------------------------------------------------

def _ok(r, status=200):
    assert r.status_code == status, r.text
    return r.json()


def _erro(r, trecho, status=422):
    assert r.status_code == status, r.text
    assert trecho.lower() in str(r.json()["detail"]).lower(), r.json()["detail"]


def _id(client, path, campo, valor):
    return next(x["id"] for x in client.get(path).json() if x[campo] == valor)


def _parceiro(client, nome):
    return _id(client, "/api/cadastros/parceiros", "nome", nome)


def _filial(client):
    return client.get("/api/filiais").json()[0]["id"]


def _cnpj(base12: str) -> str:
    def dv(n):
        pesos = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2][-len(n):]
        r = sum(int(a) * b for a, b in zip(n, pesos)) % 11
        return "0" if r < 2 else str(11 - r)
    d1 = dv(base12)
    return base12 + d1 + dv(base12 + d1)


def _conta(client, tipo, parceiro_id, email, nome="Comprador Externo"):
    """Convite pela retaguarda → ativação pelo link → login; devolve (conta, cabeçalho do portal)."""
    conta = _ok(client.post("/api/portais/contas", json={"tipo": tipo, "parceiro_id": parceiro_id,
                                                         "filial_id": _filial(client), "nome": nome, "email": email}), 201)
    assert conta["status"] == "CONVIDADO" and conta["convite"]["link"].startswith(f"/portal-{tipo.lower()}/ativar")
    prefixo = f"/api/portal-{tipo.lower()}"
    _ok(client.post(f"{prefixo}/auth/ativar", json={"token": conta["convite"]["token"], "senha": SENHA,
                                                     "aceito_termos": True}))
    tok = _ok(client.post(f"{prefixo}/auth/login", data={"username": email, "password": SENHA}))["access_token"]
    return conta, {"Authorization": f"Bearer {tok}"}


def _tipo(client, codigo):
    return _id(client, "/api/movimentos/tipos", "codigo", codigo)


def _comprar(client, qtd=500):
    """Estoque para vender: pedido de compra aprovado e recebido pela NF do fornecedor."""
    forn = _parceiro(client, "Distribuidora Beta Ltda")
    cimento = _id(client, "/api/cadastros/produtos", "codigo", "1001")
    cond = _id(client, "/api/cadastros/condicoes-pagamento", "codigo", "003")
    pedido = _ok(client.post("/api/movimentos", json={
        "tipo_id": _tipo(client, "1.1.01"), "parceiro_id": forn, "condicao_pagamento_id": cond,
        "itens": [{"produto_id": cimento, "quantidade": qtd, "preco_unitario": 30}]}), 201)
    _ok(client.post(f"/api/movimentos/{pedido['id']}/aprovar"))
    chave = montar_chave("SP", datetime.now(), "12345678000195", "55", "1", 777)
    _ok(client.post(f"/api/movimentos/{pedido['id']}/faturar", json={"numero": 777, "serie": "1",
                                                                     "chave_acesso": chave}), 201)


# ---- identidade externa e isolamento ------------------------------------------------------------

def test_conta_externa_tem_escopo_proprio_e_isolado(client):
    alfa, maria = _parceiro(client, "Construtora Alfa Ltda"), _parceiro(client, "Maria da Silva")
    conta = _ok(client.post("/api/portais/contas", json={
        "tipo": "CLIENTE", "parceiro_id": alfa, "filial_id": _filial(client), "nome": "Compras Alfa",
        "email": "Obras@Alfa.com.br"}), 201)
    token = conta["convite"]["token"]
    # senha fraca e termos não aceitos são recusados; convite vale uma vez
    _erro(client.post("/api/portal-cliente/auth/ativar", json={"token": token, "senha": "fraca", "aceito_termos": True}),
          "a senha deve ter")
    _erro(client.post("/api/portal-cliente/auth/ativar", json={"token": token, "senha": SENHA}), "termos")
    _ok(client.post("/api/portal-cliente/auth/ativar", json={"token": token, "senha": SENHA, "aceito_termos": True}))
    _erro(client.post("/api/portal-cliente/auth/ativar", json={"token": token, "senha": SENHA, "aceito_termos": True}),
          "convite inválido")
    # e-mail duplicado no mesmo tipo
    _erro(client.post("/api/portais/contas", json={"tipo": "CLIENTE", "parceiro_id": maria, "filial_id": _filial(client),
                                                   "nome": "Outra", "email": "obras@alfa.com.br"}), "já existe conta")
    # fornecedor não vira conta de cliente
    _erro(client.post("/api/portais/contas", json={
        "tipo": "CLIENTE", "parceiro_id": _parceiro(client, "Distribuidora Beta Ltda"), "filial_id": _filial(client),
        "nome": "Beta", "email": "x@beta.com.br"}), "não é cliente")

    login = _ok(client.post("/api/portal-cliente/auth/login", data={"username": "obras@alfa.com.br", "password": SENHA}))
    h = {"Authorization": f"Bearer {login['access_token']}"}
    me = _ok(client.get("/api/portal-cliente/auth/me", headers=h))
    assert me["parceiro"]["id"] == alfa

    # credencial externa não entra na API interna, nem no outro portal; a interna não entra no portal
    _erro(client.get("/api/cadastros/parceiros", headers=h), "portal externo", 403)
    assert client.get("/api/movimentos", headers=h).status_code == 403
    assert client.get("/api/auth/me", headers=h).status_code == 403
    assert client.get("/api/portal-fornecedor/painel", headers=h).status_code == 403
    assert client.get("/api/portal-cliente/area").status_code == 403  # token do admin
    assert client.get("/api/portal-cliente/area", headers={"Authorization": "Bearer lixo"}).status_code == 401

    # outro cliente não vê o chamado da Alfa
    _, hm = _conta(client, "CLIENTE", maria, "maria.silva@email.com", "Maria")
    ch = _ok(client.post("/api/portal-cliente/chamados", headers=h, json={
        "assunto": "Cimento empedrado", "descricao": "Sacos chegaram úmidos", "prioridade": "ALTA"}), 201)
    assert client.get(f"/api/portal-cliente/chamados/{ch['id']}", headers=hm).status_code == 404
    assert _ok(client.get("/api/portal-cliente/chamados", headers=hm)) == []

    # bloqueio derruba a sessão; desbloqueio e redefinição pedem nova senha pelo link
    _ok(client.post(f"/api/portais/contas/{conta['id']}/bloquear", json={"motivo": "Suspeita de fraude"}))
    assert client.get("/api/portal-cliente/area", headers=h).status_code == 401
    assert client.post("/api/portal-cliente/auth/login",
                       data={"username": "obras@alfa.com.br", "password": SENHA}).status_code == 401
    _erro(client.post(f"/api/portais/contas/{conta['id']}/redefinir"), "desbloqueie")
    _ok(client.post(f"/api/portais/contas/{conta['id']}/desbloquear"))
    novo = _ok(client.post(f"/api/portais/contas/{conta['id']}/redefinir"))
    assert novo["status"] == "CONVIDADO"
    assert client.post("/api/portal-cliente/auth/login",
                       data={"username": "obras@alfa.com.br", "password": SENHA}).status_code == 401
    _ok(client.post("/api/portal-cliente/auth/ativar", json={"token": novo["convite"]["token"], "senha": "Outra@2026x",
                                                             "aceito_termos": True}))
    assert client.post("/api/portal-cliente/auth/login",
                       data={"username": "obras@alfa.com.br", "password": "Outra@2026x"}).status_code == 200


def test_senha_errada_bloqueia_temporariamente_e_retaguarda_exige_permissao(client):
    _conta(client, "CLIENTE", _parceiro(client, "Maria da Silva"), "maria@email.com", "Maria")
    for _ in range(10):
        client.post("/api/portal-cliente/auth/login", data={"username": "maria@email.com", "password": "errada"})
    # bloqueada: pela conta (401) ou, antes, pelo limite de tentativas por IP (429)
    assert client.post("/api/portal-cliente/auth/login",
                       data={"username": "maria@email.com", "password": SENHA}).status_code in (401, 429)
    from app.limite_login import limitador
    limitador.zerar()  # a parte abaixo testa permissão, não o limite de tentativas do IP
    # usuário interno sem o recurso PTL_CONTAS não administra contas
    _ok(client.post("/api/usuarios", json={"nome": "Sem Acesso", "email": "sem.acesso@erp.local",
                                           "senha": "Teste@1234", "admin": False, "trocar_senha": False}), 201)
    tok = client.post("/api/auth/login", data={"username": "sem.acesso@erp.local", "password": "Teste@1234"}).json()
    assert client.get("/api/portais/contas", headers={"Authorization": f"Bearer {tok['access_token']}"}).status_code == 403


# ---- e-commerce: catálogo → carrinho → checkout → pedido → NF → pagamentos ------------------------

def test_ecommerce_do_catalogo_ao_pedido_de_venda(client):
    _comprar(client)
    alfa = _parceiro(client, "Construtora Alfa Ltda")
    cimento = _id(client, "/api/cadastros/produtos", "codigo", "1001")
    _, h = _conta(client, "CLIENTE", alfa, "obras@alfa.com.br", "Compras Alfa")

    cat = _ok(client.get("/api/portal-cliente/catalogo", headers=h))
    item = next(i for i in cat["itens"] if i["sku"] == "1001")
    assert item["preco"] == 42.9 and item["estoque"] == 500 and cat["politica_preco"] == "Preço de venda do produto"
    # política de preço: a tabela configurada no portal passa a valer
    tabela = _ok(client.post("/api/movimentos/tabelas-preco", json={
        "codigo": "WEB", "descricao": "Tabela e-commerce", "itens": [{"produto_id": cimento, "preco": 40}]}), 201)
    cfg = _ok(client.get("/api/portais/config"))
    cfg.update({"tabela_preco_id": tabela["id"]})
    cfg.pop("coligada_id")
    _ok(client.put("/api/portais/config", json=cfg))
    assert next(i for i in _ok(client.get("/api/portal-cliente/catalogo?busca=cimento", headers=h))["itens"])["preco"] == 40
    det = _ok(client.get(f"/api/portal-cliente/catalogo/{cimento}", headers=h))
    assert det["preco"] == 40 and det["disponibilidade"] == 500

    _ok(client.post("/api/portais/cupons", json={"codigo": "obra10", "percentual": 10}), 201)
    _ok(client.post("/api/portal-cliente/carrinho/itens", headers=h, json={"produto_id": cimento, "quantidade": 10}), 201)
    car = _ok(client.post("/api/portal-cliente/carrinho/itens", headers=h, json={"produto_id": cimento, "quantidade": 5}), 201)
    assert car["itens"][0]["quantidade"] == 15 and car["subtotal"] == 600
    _erro(client.post("/api/portal-cliente/carrinho/cupom", headers=h, json={"codigo": "NAOEXISTE"}), "cupom inválido")
    car = _ok(client.post("/api/portal-cliente/carrinho/cupom", headers=h, json={"codigo": "OBRA10"}))
    assert car["desconto"] == 60 and car["total"] == 540 and car["tributos_estimados"]["icms"] > 0

    cond = _ok(client.get("/api/portal-cliente/checkout/condicoes", headers=h))
    c30 = next(c["id"] for c in cond if c["codigo"] == "003")
    base = {"condicao_pagamento_id": c30, "forma_pagamento": "BOLETO", "termos_aceitos": True}
    _erro(client.post("/api/portal-cliente/checkout", headers=h, json={**base, "termos_aceitos": False}), "termos")
    _erro(client.post("/api/portal-cliente/checkout", headers=h,
                      json={**base, "forma_pagamento": "CARTAO", "token_pagamento": "4111111111111111"}),
          "nunca o número do cartão")
    ped = _ok(client.post("/api/portal-cliente/checkout", headers=h, json=base), 201)
    assert ped["antifraude"] == "APROVADO" and ped["valor_final"] > 0
    assert _ok(client.get("/api/portal-cliente/carrinho", headers=h))["itens"] == []  # carrinho convertido

    mov = _ok(client.get(f"/api/movimentos/{ped['movimento_id']}"))
    assert mov["parceiro_id"] == alfa and mov["status"] == "ABERTO" and mov["valor_desconto"] == 60
    assert mov["itens"][0]["preco_unitario"] == 40
    meus = _ok(client.get("/api/portal-cliente/pedidos", headers=h))
    assert meus[0]["id"] == ped["movimento_id"] and meus[0]["origem"] == "PORTAL" and meus[0]["pode_cancelar"]
    assert any(p["movimento_id"] == ped["movimento_id"] for p in _ok(client.get("/api/portais/pedidos")))

    # a empresa aprova e fatura: o cliente vê NF (DANFE e XML), títulos e o pedido atendido
    _ok(client.post(f"/api/movimentos/{ped['movimento_id']}/aprovar"))
    _erro(client.post(f"/api/portal-cliente/pedidos/{ped['movimento_id']}/cancelar", headers=h,
                      json={"motivo": "Desisti da compra"}), "já aprovado")
    nf = _ok(client.post(f"/api/movimentos/{ped['movimento_id']}/faturar"), 201)
    pedido = _ok(client.get(f"/api/portal-cliente/pedidos/{ped['movimento_id']}", headers=h))
    assert pedido["status_comercial"] == "ATENDIDO" and pedido["nfe_vinculada"][0]["id"] == nf["id"]
    assert pedido["status_pagamento"] == "EM_ABERTO" and pedido["status_entrega"] == "AGUARDANDO_EXPEDICAO"
    notas = _ok(client.get("/api/portal-cliente/notas", headers=h))
    assert notas[0]["id"] == nf["id"]
    r = client.get(f"/api/portal-cliente/notas/{nf['id']}/danfe", headers=h)
    assert r.status_code == 200 and r.content[:4] == b"%PDF"
    assert nf["chave_acesso"] in client.get(f"/api/portal-cliente/notas/{nf['id']}/xml", headers=h).text
    tit = _ok(client.get("/api/portal-cliente/titulos", headers=h))["titulos"]
    assert len(tit) == 1 and tit[0]["saldo"] == nf["valor_total"]
    # sem convênio de cobrança a 2ª via não sai; com convênio, sai o boleto
    _erro(client.post(f"/api/portal-cliente/titulos/{tit[0]['id']}/segunda-via", headers=h), "convênio de cobrança")
    banco = _id(client, "/api/financeiro/contas", "descricao", "Banco do Brasil")
    _ok(client.post("/api/cobranca/convenios", json={
        "filial_id": _filial(client), "conta_bancaria_id": banco, "codigo": "BB-PORTAL", "descricao": "BB cobrança",
        "codigo_banco": "001", "agencia": "1234", "conta": "56789", "carteira": "17", "convenio_banco": "1234567"}), 201)
    via = _ok(client.post(f"/api/portal-cliente/titulos/{tit[0]['id']}/segunda-via", headers=h))
    assert len(via["codigo_barras"]) == 44 and via["codigo_boleto"]

    # outro cliente não acessa a nota nem o título da Alfa
    _, hm = _conta(client, "CLIENTE", _parceiro(client, "Maria da Silva"), "maria@email.com", "Maria")
    assert client.get(f"/api/portal-cliente/notas/{nf['id']}/danfe", headers=hm).status_code == 404
    assert client.post(f"/api/portal-cliente/titulos/{tit[0]['id']}/segunda-via", headers=hm).status_code == 404
    assert client.get(f"/api/portal-cliente/pedidos/{ped['movimento_id']}", headers=hm).status_code == 404

    # devolução: pedido, inspeção e devolução de venda pelo Movimentos
    item_nf = nf["itens"][0]["id"]
    dev_base = {"movimento_id": nf["id"], "condicao_produto": "AVARIADO", "forma_reembolso": "CREDITO",
                "motivo": "Sacos rasgados no transporte"}
    _erro(client.post("/api/portal-cliente/devolucoes", headers=h, json={
        **dev_base, "itens": [{"movimento_item_id": item_nf, "quantidade": 16}]}), "maior que o saldo")
    dev = _ok(client.post("/api/portal-cliente/devolucoes", headers=h, json={
        **dev_base, "itens": [{"movimento_item_id": item_nf, "quantidade": 3, "motivo": "rasgado"}]}), 201)
    _erro(client.post("/api/portal-cliente/devolucoes", headers=h, json={
        **dev_base, "itens": [{"movimento_item_id": item_nf, "quantidade": 13}]}), "maior que o saldo")  # 3 em análise
    dec = _ok(client.post(f"/api/portais/devolucoes/{dev['id']}/decidir", json={
        "itens": [{"item_id": dev["itens"][0]["id"], "aprovado": True, "resultado_inspecao": "Avaria confirmada"}],
        "parecer": "Procedente"}))
    assert dec["status"] == "APROVADA" and dec["devolucao_movimento_id"]
    assert _ok(client.get(f"/api/movimentos/{dec['devolucao_movimento_id']}"))["movimento_origem_id"] == nf["id"]

    # avaliação ruim abre chamado; nota baixa exige comentário
    _erro(client.post("/api/portal-cliente/avaliacoes", headers=h, json={
        "movimento_id": ped["movimento_id"], "nota": 1}), "conte o que aconteceu")
    av = _ok(client.post("/api/portal-cliente/avaliacoes", headers=h, json={
        "movimento_id": ped["movimento_id"], "nota": 2, "comentario": "Entrega atrasou dois dias",
        "categoria_problema": "ENTREGA", "contato_preferido": "WHATSAPP"}), 201)
    assert av["chamado_gerado_id"]
    _erro(client.post("/api/portal-cliente/avaliacoes", headers=h, json={
        "movimento_id": ped["movimento_id"], "nota": 5}), "já avaliou")
    resp = _ok(client.post(f"/api/portais/avaliacoes/{av['id']}/responder",
                           json={"mensagem": "Pedimos desculpas, já tratamos com a transportadora"}), 201)
    assert resp["status"] == "RESPONDIDA" and resp["respostas"][0]["autor"] == "EMPRESA"

    area = _ok(client.get("/api/portal-cliente/area", headers=h))
    assert area["faturas_em_aberto"]["quantidade"] == 1 and area["pedidos_recentes"][0]["id"] == ped["movimento_id"]
    assert area["contexto"]["politica_preco"] == "Tabela e-commerce"


def test_pedido_em_aberto_pode_ser_cancelado_pelo_cliente(client):
    alfa = _parceiro(client, "Construtora Alfa Ltda")
    _, h = _conta(client, "CLIENTE", alfa, "obras@alfa.com.br")
    cimento = _id(client, "/api/cadastros/produtos", "codigo", "1001")
    _erro(client.post("/api/portal-cliente/checkout", headers=h, json={
        "condicao_pagamento_id": 1, "forma_pagamento": "PIX", "termos_aceitos": True}), "carrinho vazio")
    _ok(client.post("/api/portal-cliente/carrinho/itens", headers=h, json={"produto_id": cimento, "quantidade": 2}), 201)
    avista = _id(client, "/api/cadastros/condicoes-pagamento", "codigo", "002")
    ped = _ok(client.post("/api/portal-cliente/checkout", headers=h, json={
        "condicao_pagamento_id": avista, "forma_pagamento": "PIX", "termos_aceitos": True}), 201)
    r = _ok(client.post(f"/api/portal-cliente/pedidos/{ped['movimento_id']}/cancelar", headers=h,
                        json={"motivo": "Comprei em duplicidade"}))
    assert r["status_comercial"] == "CANCELADO"


# ---- chamados pelo portal (ERP-0290) -----------------------------------------------------------

def test_cliente_abre_e_acompanha_o_proprio_chamado(client):
    _, h = _conta(client, "CLIENTE", _parceiro(client, "Construtora Alfa Ltda"), "obras@alfa.com.br")
    _erro(client.post("/api/portal-cliente/chamados", headers=h, json={
        "assunto": "Produto", "descricao": "Defeito no produto", "produto_id": 999999}), "não disponível")
    ch = _ok(client.post("/api/portal-cliente/chamados", headers=h, json={
        "assunto": "Tinta descascando", "descricao": "Parede pintada há 20 dias está descascando"}), 201)
    assert ch["status"] == "ABERTO" and ch["eventos"][0]["tipo"] == "ABERTURA"
    interno = _ok(client.get(f"/api/servicos/chamados/{ch['id']}"))
    assert interno["canal"] == "PORTAL" and interno["prazo_resolucao"]
    for estado in ("EM_TRIAGEM", "AGUARDANDO_CLIENTE"):
        _ok(client.post(f"/api/servicos/chamados/{ch['id']}/mover", json={"estado": estado, "observacao": "Envie fotos"}))
    assert _ok(client.get("/api/portal-cliente/chamados", headers=h))[0]["aguardando_voce"]
    r = _ok(client.post(f"/api/portal-cliente/chamados/{ch['id']}/mensagens", headers=h,
                        json={"texto": "Fotos enviadas por e-mail"}), 201)
    assert r["status"] == "EM_ATENDIMENTO" and any("(cliente)" in (e["responsavel"] or "") for e in r["eventos"])
    _erro(client.post(f"/api/portal-cliente/chamados/{ch['id']}/solucao", headers=h, json={"aceita": True}),
          "só chamado resolvido")
    _ok(client.post(f"/api/servicos/chamados/{ch['id']}/mover",
                    json={"estado": "RESOLVIDO", "observacao": "Repintura feita"}))
    r = _ok(client.post(f"/api/portal-cliente/chamados/{ch['id']}/solucao", headers=h, json={"aceita": True}))
    assert r["status"] == "ENCERRADO"
    _erro(client.post(f"/api/portal-cliente/chamados/{ch['id']}/mensagens", headers=h, json={"texto": "Obrigado"}),
          "encerrado")


# ---- onboarding do cliente (ERP-0292) ------------------------------------------------------------

def test_autocadastro_vira_parceiro_e_conta_apos_analise(client):
    base = {"tipo_pessoa": "F", "nome": "Carlos Pereira", "email": "carlos@email.com", "logradouro": "Rua A",
            "numero": "10", "cidade": "São Paulo", "uf": "sp", "termos_aceitos": True}
    _erro(client.post("/api/portal-cliente/auth/cadastro", json={**base, "cpf_cnpj": "11111111111"}), "cpf/cnpj inválido")
    _erro(client.post("/api/portal-cliente/auth/cadastro", json={**base, "cpf_cnpj": "39053344705",
                                                                  "termos_aceitos": False}), "termos")
    pc = _ok(client.post("/api/portal-cliente/auth/cadastro", json={**base, "cpf_cnpj": "390.533.447-05"}), 201)
    _erro(client.post("/api/portal-cliente/auth/cadastro", json={**base, "cpf_cnpj": "39053344705"}), "em análise")
    pend = _ok(client.get("/api/portais/pre-cadastros"))
    assert pend[0]["cpf_cnpj"] == "39053344705" and pend[0]["uf"] == "SP"
    r = _ok(client.post(f"/api/portais/pre-cadastros/{pc['id']}/decidir", json={"aprovar": True}))
    assert r["status"] == "APROVADO"
    token = r["conta"]["convite"]["token"]
    _ok(client.post("/api/portal-cliente/auth/ativar", json={"token": token, "senha": SENHA, "aceito_termos": True}))
    h = {"Authorization": "Bearer " + _ok(client.post("/api/portal-cliente/auth/login", data={
        "username": "carlos@email.com", "password": SENHA}))["access_token"]}
    cad = _ok(client.get("/api/portal-cliente/cadastro", headers=h))
    assert cad["cpf_cnpj"] == "39053344705" and cad["consentimentos"]["termos_aceitos_em"]
    # endereço de entrega pelo portal; mudança fiscal fica para análise
    _ok(client.post("/api/portal-cliente/cadastro/enderecos", headers=h, json={
        "tipo": "ENTREGA", "logradouro": "Rua da Obra", "numero": "5", "cidade": "Campinas", "uf": "SP",
        "principal": True}), 201)
    alt = _ok(client.post("/api/portal-cliente/cadastro/alteracoes", headers=h, json={"nome": "Carlos A. Pereira"}), 201)
    _erro(client.post("/api/portal-cliente/cadastro/alteracoes", headers=h, json={"nome": "Outro"}), "aguardando análise")
    _ok(client.post(f"/api/portais/alteracoes-cadastro/{alt['id']}/decidir", json={"aprovar": True}))
    cad = _ok(client.get("/api/portal-cliente/cadastro", headers=h))
    assert cad["nome_completo_razao"] == "Carlos A. Pereira" and cad["enderecos"][0]["rua"] == "Rua da Obra"


# ---- portal de fornecedores -------------------------------------------------------------------------

def _requisicao(client, produto, quantidade=100):
    req = _ok(client.post("/api/compras/requisicoes", json={
        "titulo": "Cimento para obra", "setor": "Obras", "data_necessidade": str(HOJE + timedelta(days=20)),
        "itens": [{"produto_id": produto, "descricao": "Cimento CP II 50kg", "unidade": "SC",
                   "quantidade": quantidade, "valor_estimado": 30}]}), 201)
    sub = _ok(client.post(f"/api/compras/requisicoes/{req['id']}/submeter"))
    while sub["status"] == "EM_APROVACAO":
        sub = _ok(client.post(f"/api/compras/requisicoes/{req['id']}/aprovar", headers=segundo_aprovador(client), json={"observacao": "ok"}))
    return sub


def _oc(client, produto, beta, cond, local):
    req = _requisicao(client, produto)
    det = _ok(client.post(f"/api/compras/requisicoes/{req['id']}/cotacoes", json={
        "fornecedor_id": beta, "condicao_pagamento_id": cond, "prazo_entrega_dias": 5,
        "itens": [{"requisicao_item_id": req["itens"][0]["id"], "preco_unitario": 28}]}), 201)
    _ok(client.post(f"/api/compras/requisicoes/{req['id']}/cotacoes/{det['cotacoes'][0]['id']}/vencedora"))
    return _ok(client.post(f"/api/compras/requisicoes/{req['id']}/ordem",
                           json={"gerar_titulo": False, "local_id": local}), 201)["ordem_compra"]


def test_fornecedor_responde_rfq_confirma_oc_avisa_embarque_e_envia_nota(client):
    beta = _parceiro(client, "Distribuidora Beta Ltda")
    produto = _id(client, "/api/cadastros/produtos", "codigo", "1001")
    cond = _id(client, "/api/cadastros/condicoes-pagamento", "codigo", "003")
    local = next(l["id"] for l in client.get("/api/estoque/locais").json() if l["codigo"] == "01")
    gama = _ok(client.post("/api/cadastros/parceiros", json={
        "nome": "Fornecedor Gama Ltda", "cpf_cnpj": _cnpj("334455660001"), "tipo_pessoa": "J", "uf": "SP",
        "eh_fornecedor": True, "eh_cliente": False}), 201)["id"]
    _, h = _conta(client, "FORNECEDOR", beta, "vendas@beta.com.br", "Vendas Beta")
    _, hg = _conta(client, "FORNECEDOR", gama, "vendas@gama.com.br", "Vendas Gama")
    assert client.get("/api/portal-cliente/area", headers=h).status_code == 403  # escopo de fornecedor

    # RFQ recebida e proposta registrada no Compras
    req = _requisicao(client, produto)
    rfq = _ok(client.post("/api/compras/rfqs", json={
        "requisicao_id": req["id"], "prazo_resposta": str(HOJE + timedelta(days=2)),
        "especificacao_tecnica": "Cimento CP II-E 32", "fornecedores": [beta, gama],
        "emails": {str(beta): "vendas@beta.com.br", str(gama): "vendas@gama.com.br"}}), 201)
    _ok(client.post(f"/api/compras/rfqs/{rfq['id']}/enviar"))
    lista = _ok(client.get("/api/portal-fornecedor/rfqs", headers=h))
    assert lista[0]["id"] == rfq["id"] and lista[0]["pode_responder"]
    det = _ok(client.get(f"/api/portal-fornecedor/rfqs/{rfq['id']}", headers=h))
    item = det["itens_solicitados"][0]
    assert item["sku"] == "1001" and item["qtd"] == 100
    proposta = {"forma_pagamento": "Boleto", "prazo_entrega_dias": 7, "validade": str(HOJE + timedelta(days=30)),
                "condicao_pagamento_id": cond, "desconto_percentual": 10,
                "itens": [{"requisicao_item_id": item["requisicao_item_id"], "preco_unitario": 30, "aliquota_ipi": 5}]}
    r = _ok(client.post(f"/api/portal-fornecedor/rfqs/{rfq['id']}/proposta", headers=h, json=proposta), 201)
    assert r["status_resposta"] == "RESPONDIDA" and r["minha_proposta"]["valor_total"] == 2700  # 100 × 27
    _erro(client.post(f"/api/portal-fornecedor/rfqs/{rfq['id']}/proposta", headers=h, json=proposta), "já tem proposta")
    mapa = _ok(client.get(f"/api/compras/rfqs/{rfq['id']}/mapa"))
    assert any(p["fornecedor_id"] == beta for p in mapa["propostas"])
    _ok(client.post(f"/api/portal-fornecedor/rfqs/{rfq['id']}/esclarecimentos", headers=hg,
                    json={"conteudo": "Aceita CP II-F?"}), 201)
    pend = _ok(client.get("/api/portais/fornecedores/mensagens"))
    assert pend[0]["aguardando_resposta"] and pend[0]["parceiro_id"] == gama
    _ok(client.post(f"/api/portais/fornecedores/rfqs/{rfq['id']}/esclarecimentos",
                    json={"parceiro_id": gama, "conteudo": "Somente CP II-E"}), 201)
    r = _ok(client.post(f"/api/portal-fornecedor/rfqs/{rfq['id']}/declinar", headers=hg, json={"motivo": "Sem estoque"}))
    assert r["status_resposta"] == "DECLINOU"

    # OC recebida: confirmação pelo Compras (execucao.confirmar), aviso de embarque vira follow-up
    oc = _oc(client, produto, beta, cond, local)
    assert client.get(f"/api/portal-fornecedor/pedidos/{oc['id']}", headers=hg).status_code == 404  # é da Beta
    ped = _ok(client.get(f"/api/portal-fornecedor/pedidos/{oc['id']}", headers=h))
    assert ped["pode_confirmar"] and ped["itens_contratados"][0]["sku"] == "1001"
    _erro(client.post(f"/api/portal-fornecedor/pedidos/{oc['id']}/embarques", headers=h, json={
        "data_expedicao": str(HOJE), "previsao_chegada": str(HOJE), "transportadora": "Rápido", "volumes": 1,
        "peso_bruto": 50}), "confirme o pedido")
    _erro(client.post(f"/api/portal-fornecedor/pedidos/{oc['id']}/confirmar", headers=h, json={"confirmada": True}),
          "data prometida")
    ped = _ok(client.post(f"/api/portal-fornecedor/pedidos/{oc['id']}/confirmar", headers=h, json={
        "confirmada": True, "data_prometida": str(HOJE + timedelta(days=5)), "responsavel": "Ana"}))
    assert ped["status"] == "CONFIRMADA" and ped["pode_avisar_embarque"]
    aviso = {"data_expedicao": str(HOJE), "previsao_chegada": str(HOJE + timedelta(days=3)), "transportadora": "Rápido",
             "volumes": 2, "peso_bruto": 5000, "numero_rastreio": "BR123",
             "itens_volume": [{"identificador": "V1", "peso": 2500}]}
    _erro(client.post(f"/api/portal-fornecedor/pedidos/{oc['id']}/embarques", headers=h, json=aviso), "volumes")
    aviso["itens_volume"].append({"identificador": "V2", "peso": 2500})
    _ok(client.post(f"/api/portal-fornecedor/pedidos/{oc['id']}/embarques", headers=h, json=aviso), 201)
    det_oc = _ok(client.get(f"/api/compras/ordens/{oc['id']}"))
    assert any("Aviso de embarque" in f["ocorrencia"] and f["tipo"] == "REPROGRAMACAO" for f in det_oc["followups"])
    assert det_oc["data_prometida"] == str(HOJE + timedelta(days=3))

    # NF-e do fornecedor entra na conferência em três vias do Compras
    oc_item = ped["itens_contratados"][0]["id"]
    chave = montar_chave("SP", datetime.now(), "12345678000195", "55", "1", 4321)
    nota = {"ordem_id": oc["id"], "numero": 4321, "serie": "1", "chave": chave, "emissao": str(HOJE),
            "valor_total": 2800, "xml": f"<nfeProc>{chave}</nfeProc>",
            "danfe_nome": "danfe.pdf", "danfe_base64": base64.b64encode(b"%PDF-1.4 teste").decode(),
            "itens": [{"oc_item_id": oc_item, "quantidade": 100, "preco_unitario": 28}]}
    _erro(client.post("/api/portal-fornecedor/notas", headers=h, json={**nota, "valor_total": 2000}), "não fecha")
    n = _ok(client.post("/api/portal-fornecedor/notas", headers=h, json=nota), 201)
    assert n["oc_referenciada"] == oc["numero"] and n["status_integracao"] in ("EM_CONFERENCIA", "DIVERGENTE", "CONFERIDA")
    assert any(x["id"] == n["id"] for x in _ok(client.get(f"/api/compras/ordens/{oc['id']}"))["notas"])
    assert chave in client.get(f"/api/portal-fornecedor/notas/{n['id']}/xml", headers=h).text
    assert client.get(f"/api/portal-fornecedor/notas/{n['id']}/danfe", headers=hg).status_code == 404
    _erro(client.post("/api/portal-fornecedor/notas", headers=h, json=nota), "já registrada")

    # ocorrência de fornecimento com resposta da empresa
    _erro(client.post("/api/portal-fornecedor/ocorrencias", headers=h, json={
        "ordem_id": oc["id"], "tipo": "ATRASO", "descricao": "Caminhão quebrou na estrada",
        "data_ocorrencia": str(HOJE)}), "nova data")
    oco = _ok(client.post("/api/portal-fornecedor/ocorrencias", headers=h, json={
        "ordem_id": oc["id"], "tipo": "ATRASO", "descricao": "Caminhão quebrou na estrada",
        "data_ocorrencia": str(HOJE), "prazo": str(HOJE + timedelta(days=4))}), 201)
    _ok(client.post(f"/api/portais/fornecedores/ocorrencias/{oco['id']}/mensagens",
                    json={"conteudo": "Ciente, aguardamos"}), 201)
    r = _ok(client.post(f"/api/portais/fornecedores/ocorrencias/{oco['id']}/resolver",
                        json={"solucao": "Entrega reprogramada"}))
    assert r["status"] == "RESOLVIDA" and r["mensagens"][0]["autor"] == "EMPRESA"
    assert _ok(client.get("/api/portal-fornecedor/ocorrencias", headers=hg)) == []
    assert isinstance(_ok(client.get("/api/portal-fornecedor/pagamentos", headers=h)), list)
    assert _ok(client.get("/api/portal-fornecedor/painel", headers=h))["ocs_em_aberto"] == 1


def test_fornecedor_atualiza_cadastro_e_envia_documentos(client):
    beta = _parceiro(client, "Distribuidora Beta Ltda")
    _, h = _conta(client, "FORNECEDOR", beta, "vendas@beta.com.br", "Vendas Beta")
    _erro(client.put("/api/portal-fornecedor/cadastro", headers=h, json={"sem_conflito_interesse": False}),
          "descreva o conflito")
    cad = _ok(client.put("/api/portal-fornecedor/cadastro", headers=h, json={
        "telefone": "1133334444", "segmento_atuacao": "Cimento", "sem_conflito_interesse": True, "aceito_nda": True}))
    assert cad["telefone"] == "1133334444" and cad["nda_aceito_em"]
    # dados bancários só mudam com aprovação
    _erro(client.post("/api/portal-fornecedor/cadastro/alteracoes", headers=h, json={"banco": "001"}), "banco, agência")
    alt = _ok(client.post("/api/portal-fornecedor/cadastro/alteracoes", headers=h, json={
        "banco": "341", "agencia": "1234", "conta": "998877"}), 201)
    assert _ok(client.get("/api/portal-fornecedor/cadastro", headers=h))["dados_bancarios"]["conta"] is None
    _erro(client.post(f"/api/portais/alteracoes-cadastro/{alt['id']}/decidir", json={"aprovar": False}), "motivo")
    _ok(client.post(f"/api/portais/alteracoes-cadastro/{alt['id']}/decidir", json={"aprovar": True}))
    assert _ok(client.get("/api/portal-fornecedor/cadastro", headers=h))["dados_bancarios"]["conta"] == "••8877"

    arquivo = base64.b64encode(b"%PDF-1.4 certidao").decode()
    _erro(client.post("/api/portal-fornecedor/documentos", headers=h, json={
        "tipo": "CND_FEDERAL", "arquivo_nome": "cnd.pdf", "validade": str(HOJE - timedelta(days=1)),
        "conteudo_base64": arquivo}), "vencido")
    doc = _ok(client.post("/api/portal-fornecedor/documentos", headers=h, json={
        "tipo": "CND_FEDERAL", "numero": "ABC123", "arquivo_nome": "cnd.pdf", "arquivo_tipo": "application/pdf",
        "emissao": str(HOJE), "validade": str(HOJE + timedelta(days=180)), "conteudo_base64": arquivo}), 201)
    assert doc["status"] == "PENDENTE"
    assert _ok(client.get("/api/portais/fornecedores/documentos"))[0]["id"] == doc["id"]
    assert client.get(f"/api/portais/fornecedores/documentos/{doc['id']}/arquivo").content == b"%PDF-1.4 certidao"
    _ok(client.post(f"/api/portais/fornecedores/documentos/{doc['id']}/decidir", json={"aprovar": True}))
    cad = _ok(client.get("/api/portal-fornecedor/cadastro", headers=h))
    assert cad["certidoes"][0]["tipo"] == "CND_FEDERAL" and cad["certidoes"][0]["situacao"] == "VIGENTE"
    assert cad["documentos_enviados"][0]["status"] == "APROVADO"

