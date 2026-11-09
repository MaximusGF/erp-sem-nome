"""Ciclo P2P de compras (Atlas ERP-0037 a ERP-0054): triagem, RFQ, mapa, negociação, aprovação paralela, OC com
follow-up, recebimento físico, nota em três vias, divergências, devolução, contratos, emergenciais, homologação,
avaliação, savings, painel e visão P2P."""
from datetime import date, timedelta

from app.common import mod11_chave
from tests.apoio_segregacao import segundo_aprovador

HOJE = date.today()
AMANHA = HOJE + timedelta(days=1)


# ---- auxiliares -----------------------------------------------------------------------

def _cnpj(base12: str) -> str:
    def dv(n):
        pesos = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2][-len(n):]
        r = sum(int(a) * b for a, b in zip(n, pesos)) % 11
        return "0" if r < 2 else str(11 - r)
    d1 = dv(base12)
    return base12 + d1 + dv(base12 + d1)


def _ok(r, status=200):
    assert r.status_code == status, r.text
    return r.json()


def _erro(r, trecho):
    assert r.status_code == 422, r.text
    detalhe = str(r.json()["detail"])
    assert trecho.lower() in detalhe.lower(), detalhe


def _fornecedor(client) -> int:
    return next(p["id"] for p in client.get("/api/cadastros/parceiros?eh_fornecedor=true").json()
                if p["cpf_cnpj"] == "12345678000195")


def _novo_fornecedor(client, base12="334455660001", nome="Fornecedor Gama Ltda") -> int:
    return _ok(client.post("/api/cadastros/parceiros", json={
        "nome": nome, "cpf_cnpj": _cnpj(base12), "tipo_pessoa": "J", "uf": "SP", "eh_fornecedor": True,
        "eh_cliente": False, "email": "vendas@gama.com.br"}), 201)["id"]


def _produto(client, codigo="1001") -> int:
    return next(p["id"] for p in client.get("/api/cadastros/produtos").json() if p["codigo"] == codigo)


def _local(client) -> int:
    return next(l["id"] for l in client.get("/api/estoque/locais").json() if l["codigo"] == "01")


def _cond(client, codigo="003") -> int:
    return next(c["id"] for c in client.get("/api/cadastros/condicoes-pagamento").json() if c["codigo"] == codigo)


def _saldo(client, produto, local) -> float:
    linhas = client.get("/api/estoque/saldos").json()
    linhas = linhas if isinstance(linhas, list) else linhas.get("linhas", [])
    return sum(float(l["quantidade"]) for l in linhas if l["produto_id"] == produto and l["local_id"] == local)


def _segundo_admin(client, email="controller.compras@erp.local"):
    _ok(client.post("/api/usuarios", json={"nome": "Controller Compras", "email": email, "senha": "Teste@1234",
                                          "admin": True, "trocar_senha": False}), 201)
    token = client.post("/api/auth/login", data={"username": email, "password": "Teste@1234"}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _requisicao(client, produto, quantidade=100, estimado=30, **extra):
    req = _ok(client.post("/api/compras/requisicoes", json={
        "titulo": "Cimento para obra", "setor": "Obras", "data_necessidade": str(HOJE + timedelta(days=20)),
        "itens": [{"produto_id": produto, "descricao": "Cimento CP II 50kg", "unidade": "SC",
                   "quantidade": quantidade, "valor_estimado": estimado}], **extra}), 201)
    sub = _ok(client.post(f"/api/compras/requisicoes/{req['id']}/submeter"))
    while sub["status"] == "EM_APROVACAO":
        sub = _ok(client.post(f"/api/compras/requisicoes/{req['id']}/aprovar", headers=segundo_aprovador(client), json={"observacao": "ok"}))
    assert sub["status"] == "APROVADA"
    return sub


CHECKLIST = [{"criterio": "Especificação completa", "resultado": "OK"},
             {"criterio": "Centro de custo correto", "resultado": "OK"}]


def _oc_simples(client, produto, quantidade=100, preco=28, ipi=0, data=None, moeda="BRL", taxa=None, local=None):
    """Requisição aprovada → cotação → vencedora → OC sem título na emissão (três vias)."""
    req = _requisicao(client, produto, quantidade)
    cot = {"fornecedor_id": _fornecedor(client), "condicao_pagamento_id": _cond(client), "prazo_entrega_dias": 5,
           "moeda": moeda, "itens": [{"requisicao_item_id": req["itens"][0]["id"], "preco_unitario": preco,
                                      "aliquota_ipi": ipi}]}
    det = _ok(client.post(f"/api/compras/requisicoes/{req['id']}/cotacoes", json=cot), 201)
    _ok(client.post(f"/api/compras/requisicoes/{req['id']}/cotacoes/{det['cotacoes'][0]['id']}/vencedora"))
    corpo = {"gerar_titulo": False, "local_id": local or _local(client)}
    if data:
        corpo["data_emissao"] = str(data)
    if taxa:
        corpo["taxa_cambio"] = taxa
    det = _ok(client.post(f"/api/compras/requisicoes/{req['id']}/ordem", json=corpo), 201)
    return req, det["ordem_compra"]


def _receber(client, oc, aceita, entregue=None, enviada=None, **extra):
    item = oc["itens"][0]
    corpo = {"ordem_id": oc["id"], "nota_fiscal": "123", "itens": [{
        "oc_item_id": item["id"], "quantidade_entregue": entregue or aceita, "quantidade_aceita": aceita,
        **({"quantidade_enviada": enviada} if enviada is not None else {}), **extra}]}
    rec = _ok(client.post("/api/compras/recebimentos", json=corpo), 201)
    return _ok(client.post(f"/api/compras/recebimentos/{rec['id']}/aceitar"))


# ---- ciclo completo: triagem → RFQ → mapa → negociação → OC → recebimento → nota → título → saving ----

def test_ciclo_p2p_completo(client):
    produto, local, cond = _produto(client), _local(client), _cond(client)
    beta, gama = _fornecedor(client), _novo_fornecedor(client)
    cat = _ok(client.post("/api/compras/categorias", json={
        "codigo": "obra", "nome": "Materiais de obra", "minimo_fornecedores": 2}), 201)
    assert cat["codigo"] == "OBRA"
    req = _requisicao(client, produto, categoria_id=cat["id"])
    assert req["categoria"] == "Materiais de obra"

    # fila e triagem
    fila = _ok(client.get("/api/compras/fila"))
    linha = next(l for l in fila if l["id"] == req["id"])
    assert linha["pendencia"] == "Aguardando triagem do comprador" and linha["quantidade_itens"] == 1
    analise = _ok(client.get(f"/api/compras/triagem/{req['id']}"))
    assert analise["necessidade_elegivel"] and analise["orcamento"]["situacao"] == "SEM_NATUREZA"
    tri = _ok(client.post(f"/api/compras/triagem/{req['id']}", json={"decisao": "COMPRAR", "checklist": CHECKLIST}))
    assert tri["triagem"] == "TRIADA" and len(tri["checklist"]) == 2

    # RFQ com dois convidados
    rfq = _ok(client.post("/api/compras/rfqs", json={
        "requisicao_id": req["id"], "prazo_resposta": str(AMANHA), "especificacao_tecnica": "Cimento CP II-E 32",
        "fornecedores": [beta, gama], "emails": {str(beta): "compras@beta.com.br"}}), 201)
    assert rfq["status"] == "RASCUNHO" and len(rfq["convidados"]) == 2
    rfq = _ok(client.post(f"/api/compras/rfqs/{rfq['id']}/enviar"))
    assert rfq["status"] == "ENVIADA" and all(c["data_convite"] for c in rfq["convidados"])
    item = rfq["itens"][0]["id"]

    def proposta(fornecedor, preco, ipi=0, icms=0, prazo=7, frete=0, cond_id=cond):
        return _ok(client.post(f"/api/compras/rfqs/{rfq['id']}/propostas", json={
            "fornecedor_id": fornecedor, "condicao_pagamento_id": cond_id, "forma_pagamento": "Boleto",
            "prazo_entrega_dias": prazo, "valor_frete": frete, "validade": str(HOJE + timedelta(days=30)),
            "itens": [{"requisicao_item_id": item, "preco_unitario": preco, "aliquota_ipi": ipi,
                       "aliquota_icms": icms}]}), 201)

    p_beta = proposta(beta, 27, ipi=10, icms=18, prazo=10)  # 2700 + 270 IPI − 486 crédito ICMS
    p_gama = proposta(gama, 28, prazo=8, frete=50)  # 2800 + 50 frete, sem crédito
    _erro(client.post(f"/api/compras/rfqs/{rfq['id']}/propostas", json={
        "fornecedor_id": gama, "forma_pagamento": "Boleto", "prazo_entrega_dias": 5,
        "validade": str(AMANHA), "itens": [{"requisicao_item_id": item, "preco_unitario": 20}]}), "já tem proposta")

    m = _ok(client.get(f"/api/compras/rfqs/{rfq['id']}/mapa"))
    beta_l = next(l for l in m["propostas"] if l["fornecedor_id"] == beta)
    assert beta_l["preco_liquido"] == 2700 + 270 - 486 and beta_l["credito_icms"] == 486
    assert beta_l["preco_liquido_comparado"] < beta_l["preco_liquido"]  # trazido a valor presente (30 dias)
    assert m["melhor_cotacao_id"] == p_beta["id"] and m["economia_potencial"] > 0

    # negociação: nova rodada só com a Gama, que baixa o preço
    _ok(client.post(f"/api/compras/rfqs/{rfq['id']}/rodadas", json={"fornecedores": [gama],
                                                                     "prazo_resposta": str(AMANHA)}))
    _erro(client.post(f"/api/compras/rfqs/{rfq['id']}/contrapropostas", json={
        "fornecedor_id": gama, "itens": [{"requisicao_item_id": item, "preco_unitario": 30}], "novo_prazo_dias": 5,
        "observacao": "subiu"}), "acima da proposta anterior")
    neg = _ok(client.post(f"/api/compras/rfqs/{rfq['id']}/contrapropostas", json={
        "fornecedor_id": gama, "itens": [{"requisicao_item_id": item, "preco_unitario": 24}], "novo_prazo_dias": 4,
        "concessoes": "frete CIF", "observacao": "fechou com volume"}), 201)
    assert neg["preco_inicial"] == 2850 and neg["preco_atual"] == 2450 and neg["reducao"] == 400
    hist = _ok(client.get(f"/api/compras/rfqs/{rfq['id']}/negociacoes"))
    assert len(hist["negociacoes"]) == 1 and any(c["situacao"] == "SUBSTITUIDA" for c in hist["historico"])

    m = _ok(client.get(f"/api/compras/rfqs/{rfq['id']}/mapa"))
    nova_gama = next(l for l in m["propostas"] if l["fornecedor_id"] == gama)
    assert nova_gama["rodada"] == 2
    _erro(client.post(f"/api/compras/rfqs/{rfq['id']}/adjudicar", json={"justificativa": "curta"}), "")
    adj = _ok(client.post(f"/api/compras/rfqs/{rfq['id']}/adjudicar", json={
        "cotacao_id": nova_gama["cotacao_id"], "justificativa": "Melhor preço após negociação e menor prazo"}))
    assert adj["status"] == "ADJUDICADA"
    # source-to-contract: a RFQ adjudicada vira contrato em rascunho
    ctr = _ok(client.post(f"/api/compras/rfqs/{rfq['id']}/contrato", json={
        "vigencia_inicio": str(HOJE), "vigencia_fim": str(HOJE + timedelta(days=365)), "multiplicador": 12}), 201)
    assert ctr["status"] == "RASCUNHO" and ctr["itens"][0]["quantidade_contratada"] == 1200
    assert ctr["itens"][0]["preco_negociado"] == 24

    # OC sem título na emissão (o título sai da nota conferida)
    det = _ok(client.post(f"/api/compras/requisicoes/{req['id']}/ordem",
                          json={"gerar_titulo": False, "local_id": local}), 201)
    oc = det["ordem_compra"]
    assert oc["fornecedor_id"] == gama and oc["valor_total"] == 2450 and oc["itens"][0]["saldo_pendente"] == 100
    oc = _ok(client.post(f"/api/compras/ordens/{oc['id']}/confirmar", json={
        "confirmada": True, "data_prometida": str(HOJE + timedelta(days=4))}))
    assert oc["status"] == "CONFIRMADA" and oc["confirmacao"] == "CONFIRMADA"
    oc = _ok(client.post(f"/api/compras/ordens/{oc['id']}/custos", json={
        "tipo": "FRETE", "descricao": "Frete da transportadora", "valor": 100}), 201)
    assert oc["itens"][0]["custo_entrada"]["custo_unitario"] == 25.5  # 24 + (50 de frete da proposta + 100)/100

    # recebimento físico: chegaram 62, 2 avariados; 60 aceitos entram no estoque
    antes = _saldo(client, produto, local)
    rec = _ok(client.post("/api/compras/recebimentos", json={
        "ordem_id": oc["id"], "nota_fiscal": "555", "chave_idempotencia": "REC-OC-1", "itens": [{
            "oc_item_id": oc["itens"][0]["id"], "quantidade_enviada": 62, "quantidade_entregue": 62,
            "quantidade_aceita": 60, "lote": "L01", "motivo_avaria": "Sacos rasgados"}]}), 201)
    assert rec["status"] == "EM_CONFERENCIA" and _saldo(client, produto, local) == antes  # nada no estoque ainda
    repetido = _ok(client.post("/api/compras/recebimentos", json={
        "ordem_id": oc["id"], "chave_idempotencia": "REC-OC-1", "itens": [{
            "oc_item_id": oc["itens"][0]["id"], "quantidade_entregue": 1, "quantidade_aceita": 1}]}), 201)
    assert repetido["id"] == rec["id"]  # mesma chave devolve o mesmo pré-recebimento
    rec = _ok(client.post(f"/api/compras/recebimentos/{rec['id']}/aceitar"))
    assert rec["status"] == "ACEITO" and rec["itens"][0]["custo_unitario"] == 25.5
    assert _saldo(client, produto, local) == antes + 60
    _erro(client.post(f"/api/compras/recebimentos/{rec['id']}/aceitar"), "duas vezes")
    assert _saldo(client, produto, local) == antes + 60
    divs = _ok(client.get(f"/api/compras/divergencias?ordem_id={oc['id']}"))
    assert {d["tipo"] for d in divs} == {"AVARIA"}

    oc = _ok(client.get(f"/api/compras/ordens/{oc['id']}"))
    assert oc["status"] == "PARCIAL" and oc["saldo_pendente"] == 40
    # excesso além do saldo é recusado
    _erro(client.post("/api/compras/recebimentos", json={"ordem_id": oc["id"], "local_id": local, "itens": [{
        "oc_item_id": oc["itens"][0]["id"], "quantidade_entregue": 41, "quantidade_aceita": 41}]}), "excede")
    # encerramento parcial do saldo, sem recebimento fictício
    oc = _ok(client.post(f"/api/compras/ordens/{oc['id']}/encerrar-saldo",
                         json={"justificativa": "Fornecedor sem estoque, obra replanejada"}))
    assert oc["status"] == "ENCERRADA" and oc["itens"][0]["quantidade_encerrada"] == 40

    # nota do fornecedor: três vias (pedido × recebimento × nota)
    nota = _ok(client.post("/api/compras/notas", json={
        "ordem_id": oc["id"], "numero": 9001, "emissao": str(HOJE), "condicao_pagamento_id": cond,
        "itens": [{"oc_item_id": oc["itens"][0]["id"], "quantidade": 60, "preco_unitario": 24}]}), 201)
    assert nota["status"] == "CONFERIDA" and nota["valor_total"] == 1440
    nota = _ok(client.post(f"/api/compras/notas/{nota['id']}/liberar"))
    assert nota["status"] == "LIBERADA"
    titulos = [t for t in client.get("/api/financeiro/titulos?tipo=PAGAR").json() if t["origem"] == "NOTA_COMPRA"]
    assert len(titulos) == 1 and titulos[0]["valor"] == 1440
    oc = _ok(client.get(f"/api/compras/ordens/{oc['id']}"))
    assert oc["quantidade_faturada"] == 60

    # saving: referência = 1ª proposta da Gama (28); acordado 24
    s = _ok(client.post("/api/compras/savings", json={"ordem_id": oc["id"]}), 201)
    assert s["saving_negociado"] == 400 and s["saving_realizado"] == 240  # (28−24)×60 faturados
    _erro(client.post(f"/api/compras/savings/{s['id']}/validar", json={"aprovar": True}), "não emitiu")
    outro = _segundo_admin(client)
    s = _ok(client.post(f"/api/compras/savings/{s['id']}/validar", json={"aprovar": True}, headers=outro))
    assert s["status"] == "VALIDADO"

    # visão P2P única
    p2p = _ok(client.get(f"/api/compras/p2p/{req['id']}"))
    d = p2p["dimensoes"][0]
    assert (d["solicitado"], d["pedido"], d["recebido"], d["aceito"], d["faturado"], d["encerrado"], d["pendente"]) \
        == (100, 100, 62, 60, 60, 40, 0)
    assert p2p["rfqs"][0]["status"] == "ADJUDICADA" and p2p["notas"][0]["status"] == "LIBERADA"
    assert any(e["acao"] == "Aceito" for e in p2p["eventos"]) and p2p["a_pagar"] == 1440

    painel = _ok(client.get("/api/compras/painel"))
    assert painel["indicadores"]["SAVINGS_REALIZADOS"] == 240


# ---- RFQ: mínimo de convidados, validade e fornecedor bloqueado revalidado ---------------

def test_rfq_minimo_validade_e_fornecedor_bloqueado(client):
    produto, beta, cond = _produto(client), _fornecedor(client), _cond(client)
    gama = _novo_fornecedor(client)
    cat = _ok(client.post("/api/compras/categorias", json={"codigo": "TINTA", "nome": "Tintas",
                                                          "minimo_fornecedores": 2}), 201)
    req = _requisicao(client, produto, categoria_id=cat["id"])
    rfq = _ok(client.post("/api/compras/rfqs", json={
        "requisicao_id": req["id"], "prazo_resposta": str(AMANHA), "especificacao_tecnica": "Conforme norma",
        "fornecedores": [gama]}), 201)
    _erro(client.post(f"/api/compras/rfqs/{rfq['id']}/enviar"), "ao menos 2 fornecedores")
    _erro(client.post("/api/compras/rfqs", json={
        "requisicao_id": req["id"], "prazo_resposta": str(AMANHA), "especificacao_tecnica": "x" * 6,
        "fornecedores": [gama], "peso_preco": 50}), "já tem a RFQ")
    rfq = _ok(client.put(f"/api/compras/rfqs/{rfq['id']}", json={
        "requisicao_id": req["id"], "prazo_resposta": str(AMANHA), "especificacao_tecnica": "Conforme norma",
        "fornecedores": [gama, beta], "emails": {str(beta): "compras@beta.com.br"}}))
    _ok(client.post(f"/api/compras/rfqs/{rfq['id']}/enviar"))
    item = rfq["itens"][0]["id"]
    _erro(client.post(f"/api/compras/rfqs/{rfq['id']}/propostas", json={
        "fornecedor_id": beta, "forma_pagamento": "Boleto", "prazo_entrega_dias": 5,
        "validade": str(HOJE - timedelta(days=1)), "itens": [{"requisicao_item_id": item, "preco_unitario": 20}]}),
        "validade vencida")
    p = _ok(client.post(f"/api/compras/rfqs/{rfq['id']}/propostas", json={
        "fornecedor_id": beta, "condicao_pagamento_id": cond, "forma_pagamento": "Boleto", "prazo_entrega_dias": 5,
        "validade": str(AMANHA), "itens": [{"requisicao_item_id": item, "preco_unitario": 25}]}), 201)
    # fornecedor bloqueado para compra depois da proposta: a escolha revalida e recusa
    _ok(client.put(f"/api/cadastros/fornecedores/{beta}/homologacao", json={
        "bloqueio_compra": True, "motivo_bloqueio": "Pendência de qualidade"}))
    m = _ok(client.get(f"/api/compras/rfqs/{rfq['id']}/mapa"))
    assert m["propostas"][0]["bloqueio"] and m["melhor_cotacao_id"] is None
    _erro(client.post(f"/api/compras/rfqs/{rfq['id']}/adjudicar", json={
        "cotacao_id": p["id"], "justificativa": "Única proposta recebida dentro do prazo"}), "bloqueadas")


# ---- aprovação paralela (quórum) e substituto ------------------------------------------

def test_aprovacao_paralela_e_substituto(client):
    alcadas = _ok(client.get("/api/compras/alcadas"))
    n1 = next(a for a in alcadas if a["ordem"] == 1)
    _ok(client.put(f"/api/compras/alcadas/{n1['id']}", json={**{k: n1[k] for k in (
        "ordem", "descricao", "valor_minimo", "perfil_id", "aprovador_id", "ativo")}, "quorum": 2}))
    produto = _produto(client)
    req = _ok(client.post("/api/compras/requisicoes", json={"titulo": "Compra paralela", "itens": [
        {"produto_id": produto, "descricao": "Cimento", "quantidade": 10, "valor_estimado": 30}]}), 201)
    _ok(client.post(f"/api/compras/requisicoes/{req['id']}/submeter"))
    um = _ok(client.post(f"/api/compras/requisicoes/{req['id']}/aprovar", headers=segundo_aprovador(client), json={"observacao": "de acordo"}))
    assert um["status"] == "EM_APROVACAO" and len(um["votos"]) == 1
    _erro(client.post(f"/api/compras/requisicoes/{req['id']}/aprovar", headers=segundo_aprovador(client), json={}), "já registrou")
    fila = _ok(client.get("/api/compras/aprovacoes"))
    linha = next(l for l in fila if l["id"] == req["id"])
    assert linha["quorum"] == 2 and linha["votos_nivel"] == 1
    outro = _segundo_admin(client)
    dois = _ok(client.post(f"/api/compras/requisicoes/{req['id']}/aprovar", json={}, headers=outro))
    assert dois["status"] == "APROVADA" and "quórum 2" in dois["aprovacoes"][0]["observacao"]

    # substituto do aprovador dentro do prazo
    usuarios = client.get("/api/usuarios").json()
    titular = next(u for u in usuarios if u["email"] == "controller.compras@erp.local")
    sub = _ok(client.post("/api/usuarios", json={"nome": "Substituto", "email": "substituto@erp.local",
                                                "senha": "Zx9@klmn7", "admin": False, "trocar_senha": False}), 201)
    perfil = next(p for p in client.get("/api/perfis").json() if p["codigo"] == "APROVADOR_N1")
    coligada = client.get("/api/coligadas").json()[0]["id"]
    _ok(client.put(f"/api/usuarios/{sub['id']}/acessos", json={"acessos": [
        {"coligada_id": coligada, "sistema": "COMPRAS", "perfil_id": next(
            p for p in client.get("/api/perfis").json() if p["codigo"] == "COMPRADOR")["id"],
         "supervisor": False}], "filiais": []}))
    _ok(client.put(f"/api/compras/alcadas/{n1['id']}", json={
        "ordem": 1, "descricao": n1["descricao"], "valor_minimo": 0, "perfil_id": None, "aprovador_id": titular["id"],
        "quorum": 1, "substituto_id": sub["id"], "substituto_ate": str(HOJE)}))
    # o substituto precisa da ação 'aprovar': dá ao perfil comprador nesta coligada via perfil aprovador
    _ok(client.put(f"/api/usuarios/{sub['id']}/acessos", json={"acessos": [
        {"coligada_id": coligada, "sistema": "COMPRAS", "perfil_id": perfil["id"], "supervisor": False}],
        "filiais": []}))
    tok = client.post("/api/auth/login", data={"username": "substituto@erp.local", "password": "Zx9@klmn7"}).json()
    req2 = _ok(client.post("/api/compras/requisicoes", json={"titulo": "Compra com substituto", "itens": [
        {"descricao": "Luvas", "quantidade": 10, "valor_estimado": 5}]}), 201)
    _ok(client.post(f"/api/compras/requisicoes/{req2['id']}/submeter"))
    ap = _ok(client.post(f"/api/compras/requisicoes/{req2['id']}/aprovar", json={},
                         headers={"Authorization": f"Bearer {tok['access_token']}"}))
    assert ap["status"] == "APROVADA" and ap["votos"][0]["substituindo_id"] == titular["id"]
    _erro(client.post(f"/api/compras/requisicoes/{req2['id']}/reprovar", headers=segundo_aprovador(client), json={}), "")


# ---- triagem: atender pelo estoque, devolver e consolidar ---------------------------------

def test_triagem_estoque_devolucao_e_consolidacao(client):
    produto, local = _produto(client), _local(client)
    _, oc = _oc_simples(client, produto, quantidade=50)
    _receber(client, oc, 50)
    req = _requisicao(client, produto, quantidade=20)
    _erro(client.post(f"/api/compras/triagem/{req['id']}", json={"decisao": "DEVOLVER", "checklist": CHECKLIST}),
          "motivo da devolução")
    antes = _saldo(client, produto, local)
    tri = _ok(client.post(f"/api/compras/triagem/{req['id']}", json={
        "decisao": "ATENDER_ESTOQUE", "checklist": CHECKLIST, "local_id": local}))
    assert tri["status"] == "ATENDIDA" and _saldo(client, produto, local) == antes - 20

    dev = _requisicao(client, produto, quantidade=5)
    out = _ok(client.post(f"/api/compras/triagem/{dev['id']}", json={
        "decisao": "DEVOLVER", "motivo_devolucao": "Especifique a marca", "checklist": [
            {"criterio": "Especificação completa", "resultado": "NOK", "observacao": "sem marca"}]}))
    assert out["status"] == "RASCUNHO" and out["triagem"] == "DEVOLVIDA"

    a = _requisicao(client, produto, quantidade=10, estimado=30)
    b = _requisicao(client, produto, quantidade=15, estimado=32)
    nova = _ok(client.post("/api/compras/fila/consolidar", json={"requisicoes": [a["id"], b["id"]],
                                                                 "titulo": "Cimento consolidado"}), 201)
    assert nova["status"] == "APROVADA" and nova["itens"][0]["quantidade"] == 25
    assert _ok(client.get(f"/api/compras/requisicoes/{a['id']}"))["status"] == "CONSOLIDADA"
    _erro(client.post("/api/compras/fila/consolidar", json={"requisicoes": [a["id"], b["id"]],
                                                            "titulo": "De novo"}), "não está aprovada")


# ---- nota com divergência de preço, tributo e quantidade; duplicidade e chave -------------

def test_tres_vias_divergencias(client):
    produto, cond = _produto(client), _cond(client)
    _, oc = _oc_simples(client, produto, quantidade=10, preco=30, ipi=5)
    _receber(client, oc, 10)
    item = oc["itens"][0]["id"]
    nota = _ok(client.post("/api/compras/notas", json={
        "ordem_id": oc["id"], "numero": 77, "emissao": str(HOJE), "condicao_pagamento_id": cond,
        "itens": [{"oc_item_id": item, "quantidade": 12, "preco_unitario": 31, "aliquota_ipi": 10}]}), 201)
    assert nota["status"] == "DIVERGENTE"
    assert {(d["tipo"], d["campo"]) for d in nota["divergencias"]} == {
        ("QUANTIDADE", "Quantidade faturada"), ("PRECO", "Preço unitário"), ("TRIBUTO", "Alíquota IPI")}
    _erro(client.post(f"/api/compras/notas/{nota['id']}/liberar"), "divergência")
    qtd = next(d for d in nota["divergencias"] if d["tipo"] == "QUANTIDADE")
    _erro(client.post(f"/api/compras/divergencias/{qtd['id']}/decidir", json={
        "decisao": "ACEITAR", "observacao": "aceitar assim mesmo"}), "acima do recebido")
    _ok(client.post(f"/api/compras/notas/{nota['id']}/cancelar", json={"motivo": "Quantidade errada na nota"}))
    _erro(client.post("/api/compras/notas", json={
        "ordem_id": oc["id"], "numero": 78, "emissao": str(HOJE), "valor_total": 999,
        "itens": [{"oc_item_id": item, "quantidade": 10, "preco_unitario": 30, "aliquota_ipi": 5}]}), "não fecha")
    # chave de outro CNPJ é recusada
    corpo = f"35{HOJE:%y%m}11222333000181550010000000791{'12345678'}"
    _erro(client.post("/api/compras/notas", json={
        "ordem_id": oc["id"], "numero": 79, "emissao": str(HOJE), "chave": corpo + str(mod11_chave(corpo)),
        "itens": [{"oc_item_id": item, "quantidade": 10, "preco_unitario": 30, "aliquota_ipi": 5}]}), "não pertence")
    nota = _ok(client.post("/api/compras/notas", json={
        "ordem_id": oc["id"], "numero": 80, "emissao": str(HOJE), "condicao_pagamento_id": cond,
        "itens": [{"oc_item_id": item, "quantidade": 10, "preco_unitario": 31, "aliquota_ipi": 5}]}), 201)
    assert nota["status"] == "DIVERGENTE" and [d["tipo"] for d in nota["divergencias"]] == ["PRECO"]
    _erro(client.post("/api/compras/notas", json={
        "ordem_id": oc["id"], "numero": 80, "emissao": str(HOJE),
        "itens": [{"oc_item_id": item, "quantidade": 1, "preco_unitario": 30, "aliquota_ipi": 5}]}), "duplicidade")
    d = nota["divergencias"][0]
    _ok(client.post(f"/api/compras/divergencias/{d['id']}/decidir", json={
        "decisao": "ACEITAR", "observacao": "Reajuste de tabela aceito pelo comprador"}))
    nota = _ok(client.post(f"/api/compras/notas/{nota['id']}/liberar"))
    assert nota["status"] == "LIBERADA" and nota["valor_total"] == 325.5  # 310 + 15,50 IPI


# ---- devolução com inspeção e autorização ---------------------------------------------------

def test_devolucao_inspecao_autorizacao(client):
    produto, local = _produto(client), _local(client)
    _, oc = _oc_simples(client, produto, quantidade=20, preco=30)
    rec = _receber(client, oc, 20)
    ri = rec["itens"][0]["id"]
    _erro(client.post("/api/compras/devolucoes", json={"recebimento_id": rec["id"], "motivo": "Lote com defeito",
                                                       "itens": [{"recebimento_item_id": ri, "quantidade": 21}]}),
          "acima do aceito")
    dev = _ok(client.post("/api/compras/devolucoes", json={
        "recebimento_id": rec["id"], "motivo": "Lote com defeito de fabricação",
        "itens": [{"recebimento_item_id": ri, "quantidade": 5}]}), 201)
    assert dev["credito_esperado"] == 150
    _erro(client.post(f"/api/compras/devolucoes/{dev['id']}/expedir", json={"documento_fiscal_retorno": "NF 10"}),
          "autorizada")
    _erro(client.post(f"/api/compras/devolucoes/{dev['id']}/autorizar", json={"autorizacao": "RMA-1"}), "inspeção")
    _ok(client.post(f"/api/compras/devolucoes/{dev['id']}/inspecionar", headers=segundo_aprovador(client), json={
        "procedente": True, "resultado": "Sacos empedrados confirmados"}))
    _ok(client.post(f"/api/compras/devolucoes/{dev['id']}/autorizar", json={"autorizacao": "RMA-2026-01"}))
    antes = _saldo(client, produto, local)
    dev = _ok(client.post(f"/api/compras/devolucoes/{dev['id']}/expedir", json={"documento_fiscal_retorno": "4455"}))
    assert dev["status"] == "EXPEDIDA" and _saldo(client, produto, local) == antes - 5
    credito = [t for t in client.get("/api/financeiro/titulos?tipo=RECEBER").json()
               if t["origem"] == "DEVOLUCAO_COMPRA"]
    assert len(credito) == 1 and credito[0]["valor"] == 150
    _erro(client.post(f"/api/compras/recebimentos/{rec['id']}/estornar", json={"motivo": "lançado errado"}),
          "devolução")


# ---- contratos, catálogo e liberação ---------------------------------------------------------

def test_contrato_catalogo_e_liberacao(client):
    produto, beta, cond = _produto(client), _fornecedor(client), _cond(client)
    ctr = _ok(client.post("/api/compras/contratos", json={
        "fornecedor_id": beta, "objeto": "Fornecimento anual de cimento", "vigencia_inicio": str(HOJE),
        "vigencia_fim": str(HOJE + timedelta(days=365)), "indice_reajuste": "IPCA", "tolerancia_consumo": 10,
        "condicao_pagamento_id": cond, "prazo_entrega_dias": 3,
        "itens": [{"produto_id": produto, "descricao": "Cimento CP II", "unidade": "SC",
                   "quantidade_contratada": 100, "preco_negociado": 26}]}), 201)
    req = _requisicao(client, produto, quantidade=60, estimado=30)
    _erro(client.post(f"/api/compras/contratos/{ctr['id']}/liberar", json={"requisicao_id": req["id"]}),
          "não está vigente")
    _ok(client.post(f"/api/compras/contratos/{ctr['id']}/ativar"))
    cat = _ok(client.get("/api/compras/catalogo"))
    assert cat[0]["preco"] == 26 and cat[0]["saldo"] == 110  # 100 + 10% de tolerância
    lib = _ok(client.post(f"/api/compras/contratos/{ctr['id']}/liberar", json={"requisicao_id": req["id"]}), 201)
    assert lib["valor"] == 1560 and lib["contrato"]["itens"][0]["quantidade_consumida"] == 60
    det = _ok(client.get(f"/api/compras/requisicoes/{req['id']}"))
    assert det["status"] == "ORDEM_EMITIDA" and det["ordem_compra"]["modalidade"] == "CONTRATO"
    req2 = _requisicao(client, produto, quantidade=51, estimado=30)
    _erro(client.post(f"/api/compras/contratos/{ctr['id']}/liberar", json={"requisicao_id": req2["id"]}),
          "acima do saldo")
    ctr = _ok(client.post(f"/api/compras/contratos/{ctr['id']}/reajustar", json={"percentual": 5,
                                                                                  "motivo": "IPCA acumulado"}))
    assert ctr["itens"][0]["preco_negociado"] == 27.3 and len(ctr["reajustes"]) == 1


# ---- compra emergencial com aprovação extraordinária ---------------------------------------

def test_compra_emergencial(client):
    produto, beta, cond = _produto(client), _fornecedor(client), _cond(client)
    base = {"requisicao": {"titulo": "Reparo de bomba d'água", "itens": [
        {"produto_id": produto, "descricao": "Cimento", "unidade": "SC", "quantidade": 10, "valor_estimado": 35}]},
        "risco_interrupcao": "Parada da obra", "fornecedor_id": beta, "cotacao_dispensada": True,
        "motivo_dispensa": "Único fornecedor com estoque imediato", "condicao_pagamento_id": cond}
    _erro(client.post("/api/compras/emergenciais", json={**base, "justificativa": "Urgente demais"}), "30 caracteres")
    e = _ok(client.post("/api/compras/emergenciais", json={
        **base, "justificativa": "Rompimento de tubulação parou a concretagem da laje"}), 201)
    assert e["requisicao"]["modalidade"] == "EMERGENCIAL" and e["status"] == "SOLICITADA"
    _erro(client.post(f"/api/compras/requisicoes/{e['requisicao_id']}/submeter"), "extraordinária")
    _erro(client.post(f"/api/compras/emergenciais/{e['id']}/decidir", json={"aprovar": True}), "diferente do solicitante")
    outro = _segundo_admin(client)
    _erro(client.post(f"/api/compras/emergenciais/{e['id']}/decidir", json={"aprovar": True}, headers=outro),
          "evidência")
    _ok(client.put(f"/api/compras/emergenciais/{e['id']}", json={
        **base, "justificativa": "Rompimento de tubulação parou a concretagem da laje",
        "evidencias": [{"documento": "foto-tubulacao.jpg", "motivo": "Registro do dano", "responsavel": "Mestre"}]}))
    e = _ok(client.post(f"/api/compras/emergenciais/{e['id']}/decidir", json={"aprovar": True, "parecer": "ok"},
                        headers=outro))
    assert e["status"] == "APROVADA"
    item = e["requisicao"]["itens"][0]["id"]
    e = _ok(client.post(f"/api/compras/emergenciais/{e['id']}/emitir", json={
        "itens": [{"requisicao_item_id": item, "preco_unitario": 34}], "local_id": _local(client)}))
    assert e["status"] == "OC_EMITIDA" and e["ordens"][0]["valor_total"] == 340
    assert len(e["trilha_de_auditoria"]) >= 4


# ---- homologação por categoria e avaliação --------------------------------------------------

def test_homologacao_e_avaliacao(client):
    produto, beta = _produto(client), _fornecedor(client)
    cat = _ok(client.post("/api/compras/categorias", json={
        "codigo": "EPI", "nome": "EPI", "exige_homologacao": True, "documentos_exigidos": "CND_FEDERAL, FGTS"}), 201)
    h = _ok(client.post("/api/compras/homologacoes", json={"fornecedor_id": beta, "categoria_id": cat["id"]}), 201)
    assert [d["tipo"] for d in h["documentos"]] == ["CND_FEDERAL", "FGTS"]
    _erro(client.post(f"/api/compras/homologacoes/{h['id']}/aprovar", json={}), "documentação exigida")
    _erro(client.post("/api/compras/homologacoes", json={"fornecedor_id": beta, "categoria_id": cat["id"]}),
          "já há homologação")
    # RFQ de categoria que exige homologação recusa fornecedor ainda não homologado
    req = _requisicao(client, produto, categoria_id=cat["id"])
    rfq = _ok(client.post("/api/compras/rfqs", json={
        "requisicao_id": req["id"], "prazo_resposta": str(AMANHA), "especificacao_tecnica": "Conforme NR-6",
        "fornecedores": [beta], "emails": {str(beta): "compras@beta.com.br"}}), 201)
    _erro(client.post(f"/api/compras/rfqs/{rfq['id']}/enviar"), "não está homologado")
    validade = str(HOJE + timedelta(days=90))
    h = _ok(client.put(f"/api/compras/homologacoes/{h['id']}", json={
        "fornecedor_id": beta, "categoria_id": cat["id"], "dados_bancarios_confirmados": True,
        "avaliacao_qualidade": 85, "documentos": [
            {"tipo": "CND_FEDERAL", "validade": validade, "arquivo_nome": "cnd.pdf"},
            {"tipo": "FGTS", "validade": validade, "arquivo_nome": "crf.pdf"}]}))
    h = _ok(client.post(f"/api/compras/homologacoes/{h['id']}/aprovar", json={}))
    assert h["status"] == "APROVADA" and h["validade"] == validade
    assert _ok(client.post(f"/api/compras/rfqs/{rfq['id']}/enviar"))["status"] == "ENVIADA"

    # avaliação com métricas apuradas de recebimentos e divergências do período
    _erro(client.post("/api/compras/avaliacoes", json={"fornecedor_id": beta, "inicio": str(HOJE),
                                                      "fim": str(HOJE)}), "sem recebimentos")
    _, oc = _oc_simples(client, produto, quantidade=10)
    _receber(client, oc, 8, entregue=10, motivo_avaria="Embalagem violada")
    a = _ok(client.post("/api/compras/avaliacoes", json={"fornecedor_id": beta, "inicio": str(HOJE),
                                                         "fim": str(HOJE)}), 201)
    assert a["qualidade"] == 80 and a["entrega_no_prazo"] == 100 and a["reincidencias"] == 1
    if a["nota_final"] < 70:
        _erro(client.post(f"/api/compras/avaliacoes/{a['id']}/concluir", json={}), "plano de ação")
    a = _ok(client.put(f"/api/compras/avaliacoes/{a['id']}", json={
        "metricas": [{"metrica": m["metrica"], "peso": m["peso"], "nota": m["nota"]} for m in a["metricas"]],
        "plano_de_acao": "Reforçar embalagem e inspeção na expedição"}))
    a = _ok(client.post(f"/api/compras/avaliacoes/{a['id']}/concluir", json={}))
    assert a["status"] == "CONCLUIDA" and a["avaliacao_cadastro_id"]


# ---- acompanhamento: atraso, reprogramação, recusa; compra internacional; painel e metas -----

def test_acompanhamento_internacional_e_painel(client):
    produto, local = _produto(client), _local(client)
    _, oc = _oc_simples(client, produto, quantidade=10, preco=6, data=HOJE - timedelta(days=10), moeda="USD",
                        taxa=5)
    assert oc["moeda"] == "USD" and float(oc["taxa_cambio"]) == 5
    lista = _ok(client.get("/api/compras/ordens?atrasadas=true"))
    assert [o["id"] for o in lista] == [oc["id"]]
    _erro(client.post(f"/api/compras/ordens/{oc['id']}/followups", json={
        "tipo": "REPROGRAMACAO", "ocorrencia": "Fornecedor pediu mais prazo"}), "nova previsão")
    oc = _ok(client.post(f"/api/compras/ordens/{oc['id']}/followups", json={
        "tipo": "REPROGRAMACAO", "ocorrencia": "Navio atrasado", "nova_previsao": str(HOJE + timedelta(days=5))}),
        201)
    assert not oc["atrasada"] and len(oc["followups"]) == 1
    oc = _ok(client.post(f"/api/compras/ordens/{oc['id']}/custos", json={
        "tipo": "IMPOSTO_IMPORTACAO", "descricao": "II da DI", "valor": 50, "criterio": "QUANTIDADE"}), 201)
    rec = _receber(client, oc, 10)
    assert rec["itens"][0]["custo_unitario"] == 35  # 6 USD × 5 + 50/10
    _erro(client.post(f"/api/compras/ordens/{oc['id']}/custos", json={
        "tipo": "FRETE", "descricao": "tarde", "valor": 10}), "")

    _, recusada = _oc_simples(client, produto, quantidade=5)
    _erro(client.post(f"/api/compras/ordens/{recusada['id']}/confirmar", json={"confirmada": False}), "motivo")
    r = _ok(client.post(f"/api/compras/ordens/{recusada['id']}/confirmar", json={
        "confirmada": False, "observacao": "Sem capacidade de entrega"}))
    assert r["status"] == "RECUSADA"
    _erro(client.post("/api/compras/recebimentos", json={"ordem_id": recusada["id"], "local_id": local, "itens": [{
        "oc_item_id": recusada["itens"][0]["id"], "quantidade_entregue": 1, "quantidade_aceita": 1}]}), "recusada")

    # claude-2 — o painel é do mês da ordem (emitida há 10 dias): nos 10 primeiros dias do mês ela cai no mês anterior
    periodo = f"{HOJE - timedelta(days=10):%Y-%m}"
    _ok(client.put("/api/compras/metas", json=[{"indicador": "ENTREGAS_ATRASADAS", "periodo": periodo, "meta": 0}]))
    _erro(client.put("/api/compras/metas", json=[{"indicador": "INEXISTENTE", "periodo": periodo, "meta": 1}]),
          "desconhecido")
    p = _ok(client.get(f"/api/compras/painel?periodo={periodo}"))
    kpi = next(k for k in p["kpis"] if k["indicador"] == "ENTREGAS_ATRASADAS")
    assert kpi["meta"] == 0 and kpi["atingida"] is True
    assert p["indicadores"]["VALOR_COMPRADO"] >= 300


def test_nfe_nao_entra_em_dobro_pelo_compras_e_pelo_fiscal(client):
    from tests.test_apuracao_fiscal import _xml_fornecedor
    produto = _produto(client)
    tipo = next(t["id"] for t in client.get("/api/movimentos/tipos").json() if t["codigo"] == "1.2.01")
    _ok(client.post("/api/fiscal/regras-entrada", json={"descricao": "Beta: insumos", "parceiro_id": _fornecedor(client),
                                                        "tipo_movimento_id": tipo, "condicao_id": _cond(client)}))

    def fila(numero):
        _, xml = _xml_fornecedor(numero, cprod="CIM-OC")
        e = _ok(client.post("/api/fiscal/entradas-xml", files={"arquivo": ("n.xml", xml, "application/xml")}))["recebidas"][0]
        return _ok(client.post(f"/api/fiscal/entradas-xml/{e['id']}/amarrar",
                               json={"codigo_fornecedor": "CIM-OC", "produto_id": produto}))

    # registrada na OC: a fila não escritura com tipo que movimenta estoque
    _, oc = _oc_simples(client, produto, quantidade=10, preco=30)
    e = fila(7001)
    _ok(client.post("/api/compras/notas", json={"ordem_id": oc["id"], "entrada_xml_id": e["id"]}), 201)
    _erro(client.post(f"/api/fiscal/entradas-xml/{e['id']}/escriturar"), "Compras")

    # escriturada no Fiscal: a OC não aceita a mesma chave
    _, oc2 = _oc_simples(client, produto, quantidade=10, preco=30)
    e2 = fila(7002)
    _ok(client.post(f"/api/fiscal/entradas-xml/{e2['id']}/escriturar"))
    _erro(client.post("/api/compras/notas", json={"ordem_id": oc2["id"], "entrada_xml_id": e2["id"]}), "já escriturada")
