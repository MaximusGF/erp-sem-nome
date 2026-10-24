"""Cadastros mestres: fornecedor homologado, crédito do cliente, contatos e endereços, marcas, unidades e NCM."""
from datetime import date, timedelta

HOJE = date.today()


def _outro(client):
    r = client.post("/api/usuarios", json={"nome": "Analista de Crédito", "email": "credito@erp.local",
                                           "senha": "Teste@1234", "admin": True, "trocar_senha": False})
    token = client.post("/api/auth/login", data={"username": "credito@erp.local", "password": "Teste@1234"}).json()
    return {"Authorization": f"Bearer {token['access_token']}"}


def _fornecedor(client):
    return client.get("/api/cadastros/parceiros?eh_fornecedor=true").json()[0]


def _cliente(client):
    return client.get("/api/cadastros/parceiros?eh_cliente=true").json()[0]


def test_fornecedor_homologado_com_certidao_e_bloqueio_de_pagamento(client):
    f = _fornecedor(client)
    r = client.post(f"/api/cadastros/fornecedores/{f['id']}/homologacao/situacao", json={"situacao": "HOMOLOGADO"})
    assert r.status_code == 422 and "documento obrigatório" in r.json()["detail"]
    vencida = client.post(f"/api/cadastros/fornecedores/{f['id']}/documentos", data={
        "tipo": "CND_FEDERAL", "numero": "123", "validade": str(HOJE - timedelta(days=1))},
        files={"arquivo": ("cnd.pdf", b"%PDF certidao", "application/pdf")})
    assert vencida.status_code == 201, vencida.text
    assert vencida.json()["situacao"] == "VENCIDO" and vencida.json()["tem_arquivo"]
    r = client.post(f"/api/cadastros/fornecedores/{f['id']}/homologacao/situacao", json={"situacao": "HOMOLOGADO"})
    assert r.status_code == 422 and "CND_FEDERAL" in r.json()["detail"]
    client.delete(f"/api/cadastros/fornecedores/documentos/{vencida.json()['id']}")
    client.post(f"/api/cadastros/fornecedores/{f['id']}/documentos", data={
        "tipo": "CND_FEDERAL", "numero": "124", "validade": str(HOJE + timedelta(days=10))})
    h = client.post(f"/api/cadastros/fornecedores/{f['id']}/homologacao/situacao", json={"situacao": "HOMOLOGADO"}).json()
    assert h["situacao"] == "HOMOLOGADO" and h["homologado_em"] == str(HOJE)

    for nota in (2, 2, 2):
        client.post(f"/api/cadastros/fornecedores/{f['id']}/avaliacoes", json={
            "qualidade": nota, "prazo": nota, "preco": 3, "atendimento": 1})
    ficha = client.get(f"/api/cadastros/fornecedores/{f['id']}/ficha").json()
    assert ficha["apto_para_compra"] and ficha["certidoes_vigentes"]
    assert ficha["indice"]["avaliacoes"] == 3 and ficha["indice"]["alerta"] is True
    assert ficha["documentos"][0]["situacao"] == "VENCE_EM_BREVE"
    vencendo = client.get("/api/cadastros/fornecedores/documentos-vencendo").json()
    assert [d["fornecedor"] for d in vencendo] == [f["nome"]]

    # bloqueio de pagamento exige motivo e trava a programação de pagamento
    assert client.put(f"/api/cadastros/fornecedores/{f['id']}/homologacao", json={"bloqueio_pagamento": True}).status_code == 422
    client.put(f"/api/cadastros/fornecedores/{f['id']}/homologacao", json={
        "bloqueio_pagamento": True, "motivo_bloqueio": "Divergência na conta bancária"})
    t = client.post("/api/financeiro/titulos", json={"tipo": "PAGAR", "numero": "HOM-1", "parceiro_id": f["id"],
                                                     "vencimento": str(HOJE + timedelta(days=5)), "valor": 100}).json()
    conta = client.get("/api/financeiro/contas").json()[0]
    r = client.post("/api/financeiro/programacoes", json={"titulo_id": t["id"], "conta_bancaria_id": conta["id"],
                                                         "data_programada": str(HOJE + timedelta(days=5))})
    assert r.status_code == 422 and "Divergência" in r.json()["detail"], r.text


def test_credito_por_condicao_grupo_bloqueio_manual_e_parametros(client):
    c = _cliente(client)
    cond = client.get("/api/cadastros/condicoes-pagamento").json()[0]
    base = client.get(f"/api/cadastros/clientes/{c['id']}/credito").json()
    aberto = float(base["em_aberto"])
    client.put(f"/api/cadastros/clientes/{c['id']}/limites-condicao", json=[
        {"condicao_id": cond["id"], "limite": aberto + 1000}])
    sim = lambda v, cd=None: client.get(f"/api/cadastros/clientes/{c['id']}/credito", params={  # noqa: E731
        "valor": v, **({"condicao_id": cd} if cd else {})}).json()["simulacao"]
    assert sim(500, cond["id"])["aprovado"] is True
    s = sim(1500, cond["id"])
    assert s["aprovado"] is False and "condição de pagamento" in s["motivos"][0]
    assert sim(1500)["aprovado"] is True  # sem a condição, só o limite geral (não cadastrado)

    # limite do grupo soma todas as empresas do grupo
    g = client.post("/api/cadastros/grupos-parceiro", json={"codigo": "GRP1", "descricao": "Grupo Cliente"}).json()
    client.put(f"/api/cadastros/parceiros/{c['id']}", json={**{k: v for k, v in c.items() if k != "id"}, "grupo_id": g["id"]})
    client.put(f"/api/cadastros/grupos-parceiro/{g['id']}/limite", json={"limite": aberto + 200})
    assert any("grupo" in m for m in sim(300)["motivos"])
    client.put(f"/api/cadastros/grupos-parceiro/{g['id']}/limite", json={"limite": 0})

    # bloqueio manual: quem bloqueou não desbloqueia
    b = client.post(f"/api/cadastros/clientes/{c['id']}/bloqueios", json={"motivo": "Cheque devolvido"}).json()
    assert "Cheque devolvido" in sim(10)["motivos"][0]
    assert client.post(f"/api/cadastros/clientes/bloqueios/{b['id']}/desbloquear").status_code == 422
    assert client.post(f"/api/cadastros/clientes/bloqueios/{b['id']}/desbloquear", headers=_outro(client)).status_code == 200
    assert sim(10)["aprovado"] is True

    # parâmetro: venda a prazo para cliente sem limite cadastrado é recusada
    novo = client.post("/api/cadastros/parceiros", json={"nome": "Cliente Sem Limite", "cpf_cnpj": "11144477735",
                                                         "tipo_pessoa": "F", "uf": "SP", "eh_cliente": True}).json()
    client.put("/api/cadastros/credito/parametros", json={"exigir_limite": True})
    simn = lambda cd=None: client.get(f"/api/cadastros/clientes/{novo['id']}/credito", params={  # noqa: E731
        "valor": 10, **({"condicao_id": cd} if cd else {})}).json()["simulacao"]
    assert simn()["motivos"] == ["Cliente sem limite de crédito cadastrado"]
    client.put(f"/api/cadastros/clientes/{novo['id']}/limites-condicao", json=[{"condicao_id": cond["id"], "limite": 500}])
    assert simn(cond["id"])["aprovado"] is True  # o limite da condição conta como limite cadastrado
    risco = client.get(f"/api/cadastros/clientes/{c['id']}/credito").json()["risco"]
    assert risco["risco"] in ("BAIXO", "MEDIO", "ALTO")


def test_contatos_e_enderecos_com_principal_e_endereco_fiscal(client):
    c = _cliente(client)
    for nome, principal in (("Ana", True), ("Bruno", True)):
        r = client.post(f"/api/cadastros/parceiros/{c['id']}/contatos", json={
            "nome": nome, "papel": "FINANCEIRO", "email": f"{nome.lower()}@cliente.com", "principal": principal})
        assert r.status_code == 201, r.text
    assert client.post(f"/api/cadastros/parceiros/{c['id']}/contatos", json={"nome": "Sem meio"}).status_code == 422
    contatos = client.get(f"/api/cadastros/parceiros/{c['id']}/contatos").json()
    assert [(x["nome"], x["principal"]) for x in contatos] == [("Bruno", True), ("Ana", False)]

    r = client.post(f"/api/cadastros/parceiros/{c['id']}/enderecos", json={
        "tipo": "ENTREGA", "logradouro": "Rua da Obra", "numero": "10", "cidade": "Manaus", "uf": "am", "principal": True})
    assert r.status_code == 201 and r.json()["uf"] == "AM"
    assert client.get(f"/api/cadastros/parceiros/{c['id']}/enderecos/ENTREGA").json()["logradouro"] == "Rua da Obra"
    assert client.get(f"/api/cadastros/parceiros/{c['id']}/enderecos/COBRANCA").json()["origem"] == "CADASTRO"
    # o endereço fiscal não muda de UF enquanto a inscrição estadual for de outra
    r = client.post(f"/api/cadastros/parceiros/{c['id']}/enderecos", json={
        "tipo": "FATURAMENTO", "cep": "69050000", "logradouro": "Av. Djalma Batista", "numero": "1661",
        "cidade": "Manaus", "uf": "AM", "codigo_ibge": "1302603", "principal": True})
    assert r.status_code == 422 and "inscrição estadual" in r.json()["detail"]
    client.post(f"/api/cadastros/parceiros/{c['id']}/enderecos", json={
        "tipo": "FATURAMENTO", "cep": "01310100", "logradouro": "Av. Paulista", "numero": "1000",
        "cidade": "São Paulo", "uf": c["uf"], "codigo_ibge": "3550308", "principal": True})
    p = client.get(f"/api/cadastros/parceiros/{c['id']}").json()
    assert p["logradouro"] == "Av. Paulista" and p["cep"] == "01310100"


def test_marca_familia_colecao_e_imagem_do_produto(client):
    prod = client.get("/api/cadastros/produtos").json()[0]
    marca = client.post("/api/cadastros/marcas", json={"codigo": "BONT", "nome": "Bontempo"}).json()
    fam = client.post("/api/cadastros/familias", json={"codigo": "MOV", "nome": "Móveis"}).json()
    assert client.post("/api/cadastros/familias", json={"codigo": "COZ", "nome": "Cozinhas", "nivel": "SUBGRUPO",
                                                       "pai_id": fam["id"]}).status_code == 422
    grupo = client.post("/api/cadastros/familias", json={"codigo": "COZ", "nome": "Cozinhas", "nivel": "GRUPO",
                                                         "pai_id": fam["id"]}).json()
    outra = client.post("/api/cadastros/marcas", json={"codigo": "OUT", "nome": "Outra"}).json()
    col = client.post("/api/cadastros/colecoes", json={"codigo": "C26", "nome": "Coleção 2026", "marca_id": marca["id"]}).json()
    assert client.put(f"/api/cadastros/produtos/{prod['id']}/classificacao", json={
        "marca_id": outra["id"], "colecao_id": col["id"]}).status_code == 422
    r = client.put(f"/api/cadastros/produtos/{prod['id']}/classificacao", json={
        "marca_id": marca["id"], "familia_id": grupo["id"], "colecao_id": col["id"], "codigo_legado": "LEG-1"})
    assert r.status_code == 200, r.text
    assert client.post(f"/api/cadastros/produtos/{prod['id']}/imagens",
                       files={"arquivo": ("x.txt", b"texto", "text/plain")}).status_code == 422
    img = client.post(f"/api/cadastros/produtos/{prod['id']}/imagens",
                      files={"arquivo": ("foto.png", b"\x89PNG imagem", "image/png")}).json()
    assert img["principal"] is True
    d = client.get(f"/api/cadastros/produtos/{prod['id']}/classificacao").json()
    assert d["familia_caminho"] == ["Móveis", "Cozinhas"] and len(d["imagens"]) == 1
    assert client.get(f"/api/cadastros/produtos/imagens/{img['id']}").content == b"\x89PNG imagem"
    assert [p["codigo"] for p in client.get(f"/api/cadastros/marcas/{marca['id']}/produtos").json()] == [prod["codigo"]]


def test_unidades_conversao_por_produto_e_fracao(client):
    assert client.post("/api/cadastros/unidades/padrao").json()["incluidas"] > 10
    assert client.post("/api/cadastros/unidades/padrao").json()["incluidas"] == 0
    conv = lambda **p: client.get("/api/cadastros/unidades/converter", params=p)  # noqa: E731
    assert float(conv(quantidade=2.5, origem="KG", destino="G").json()["convertida"]) == 2500
    assert float(conv(quantidade=24, origem="UN", destino="DZ").json()["convertida"]) == 2  # inversa
    r = conv(quantidade=5, origem="UN", destino="DZ")
    assert r.status_code == 422 and "fracionada" in r.json()["detail"]
    prod = client.get("/api/cadastros/produtos").json()[0]
    assert conv(quantidade=1, origem="CX", destino="UN", produto_id=prod["id"]).status_code == 422
    assert client.post("/api/cadastros/conversoes", json={"origem": "CX", "destino": "UN", "fator": 12,
                                                         "produto_id": prod["id"]}).status_code == 201
    assert client.post("/api/cadastros/conversoes", json={"origem": "UN", "destino": "CX", "fator": 0.0833,
                                                         "produto_id": prod["id"]}).status_code == 422
    assert float(conv(quantidade=3, origem="CX", destino="UN", produto_id=prod["id"]).json()["convertida"]) == 36
    assert client.post("/api/cadastros/conversoes", json={"origem": "XYZ", "destino": "UN", "fator": 2}).status_code == 422
    assert isinstance(client.get("/api/cadastros/unidades/sem-cadastro").json(), list)


def test_classificacao_fiscal_com_vigencia_e_regra_por_uf(client):
    base = {"ncm": "94033000", "descricao": "Móveis de madeira para escritórios", "cfop_interno": "5102",
            "cfop_interestadual": "6102", "aliquota_ipi": 0}
    r = client.post("/api/cadastros/classificacoes-fiscais", json={**base, "codigo": "MOV-2025",
                                                                    "vigencia_inicio": "2025-01-01", "vigencia_fim": "2025-12-31"})
    assert r.status_code == 201, r.text
    assert client.post("/api/cadastros/classificacoes-fiscais", json={**base, "codigo": "MOV-X",
                                                                       "vigencia_inicio": "2025-06-01"}).status_code == 422
    nova = client.post("/api/cadastros/classificacoes-fiscais", json={**base, "codigo": "MOV-2026", "cest": "2104400",
                                                                       "vigencia_inicio": "2026-01-01"}).json()
    client.put(f"/api/cadastros/classificacoes-fiscais/{nova['id']}/ufs", json=[
        {"uf_origem": "SP", "uf_destino": "AM", "aliquota_icms": 7}, {"uf_origem": "AM", "uf_destino": "AM", "aliquota_icms": 20, "fcp": 2}])
    c = client.get("/api/cadastros/classificacoes-fiscais/consulta", params={
        "ncm": "94033000", "uf_origem": "SP", "uf_destino": "AM", "data": "2026-03-01"}).json()
    assert c["classificacao"] == "MOV-2026" and c["cfop"] == "6102" and float(c["aliquota_icms"]) == 7
    antiga = client.get("/api/cadastros/classificacoes-fiscais/consulta", params={
        "ncm": "94033000", "uf_origem": "AM", "uf_destino": "AM", "data": "2025-03-01"}).json()
    assert antiga["classificacao"] == "MOV-2025" and antiga["cfop"] == "5102" and antiga["aliquota_icms"] is None
    pend = client.get("/api/cadastros/classificacoes-fiscais/pendencias").json()
    assert all(p["ncm"] != "94033000" for p in pend)
