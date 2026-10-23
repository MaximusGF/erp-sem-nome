"""Fiscal: simulador tributário, auditoria, painel e retenções na fonte."""
from datetime import date, timedelta

HOJE = date.today()


def _id(client, path, campo, valor):
    return next(x["id"] for x in client.get(path).json() if x[campo] == valor)


def test_simulador_usa_a_mesma_regra_da_nota(client):
    tipo = _id(client, "/api/movimentos/tipos", "codigo", "2.2.01")
    produto = _id(client, "/api/cadastros/produtos", "codigo", "1001")
    interno = client.post("/api/fiscal/simulador", json={
        "tipo_movimento_id": tipo, "uf": client.get("/api/filiais").json()[0]["uf"], "contribuinte": 1,
        "consumidor_final": False, "itens": [{"produto_id": produto, "quantidade": 10, "valor_unitario": 35}]})
    assert interno.status_code == 200, interno.text
    d = interno.json()
    assert d["contexto"]["interestadual"] is False
    assert d["itens"][0]["cfop"].startswith("5") and d["itens"][0]["regra"]
    assert d["totais"]["valor_icms"] > 0 and d["carga_tributaria_percentual"] > 0
    # consumidor final não contribuinte de outra UF: CFOP 6 e DIFAL
    uf_destino = "AM" if client.get("/api/filiais").json()[0]["uf"] != "AM" else "PA"
    r = client.put("/api/fiscal/aliquotas-uf", json={"uf": uf_destino, "aliquota_interna": 20, "fcp": 0,
                                                    "difal_base_dupla": True})
    assert r.status_code == 200, r.text
    inter = client.post("/api/fiscal/simulador", json={
        "tipo_movimento_id": tipo, "uf": uf_destino, "contribuinte": 9, "consumidor_final": True,
        "itens": [{"produto_id": produto, "quantidade": 10, "valor_unitario": 35}]}).json()
    assert inter["itens"][0]["cfop"].startswith("6") and inter["totais"]["valor_difal"] > 0
    assert client.post("/api/fiscal/simulador", json={"tipo_movimento_id": tipo, "itens": [
        {"produto_id": produto, "valor_unitario": 1}]}).status_code == 422


def test_auditoria_aponta_regra_com_cfop_errado(client):
    # a API já recusa CFOP incoerente; regras herdadas de uma migração entram direto no banco
    from app.database import SessionLocal
    from app.modules.fiscal.models import RegraFiscal
    with SessionLocal() as db:
        db.add(RegraFiscal(descricao="Regra migrada com CFOP trocado", operacao="SAIDA", prioridade=99,
                           ncm_prefixo="9999", cfop_interno="1102", cfop_interestadual="6102", cst_icms="20",
                           aliq_icms=18, red_bc_icms=0))
        db.commit()
    d = client.get(f"/api/fiscal/auditoria?de={HOJE - timedelta(days=30)}&ate={HOJE}").json()
    regras = {a["regra"] for a in d["achados"]}
    assert "CFOP_INTERNO" in regras and "REDUCAO_ZERADA" in regras
    assert d["total"] == len(d["achados"]) and d["por_severidade"]["ALTA"] >= 1
    painel = client.get(f"/api/fiscal/painel?ano={HOJE.year}&mes={HOJE.month}").json()
    assert set(painel["apuracao"]) == {"ICMS", "ICMS_ST", "IPI", "PIS", "COFINS"}
    assert painel["pendencias_auditoria"]["ALTA"] >= 1


def _orgao(client):
    r = client.post("/api/cadastros/parceiros", json={
        "nome": "Receita Federal do Brasil", "cpf_cnpj": "00394460005887", "eh_fornecedor": True,
        "tipo_pessoa": "J", "uf": "DF", "municipio": "Brasília"})
    if r.status_code != 201:
        return client.get("/api/cadastros/parceiros?eh_fornecedor=true").json()[-1]
    return r.json()


def test_retencao_reduz_o_liquido_e_gera_a_guia(client):
    orgao = _orgao(client)
    fornecedor = next(p for p in client.get("/api/cadastros/parceiros?eh_fornecedor=true").json()
                      if len(p["cpf_cnpj"]) == 14 and p["id"] != orgao["id"])
    for tributo, aliq, minimo, codigo in (("IRRF", 1.5, 10, "1708"), ("PCC", 4.65, 10, "5952")):
        r = client.post("/api/fiscal/regras-retencao", json={
            "tributo": tributo, "descricao": f"{tributo} sobre serviços", "aliquota": aliq, "valor_minimo": minimo,
            "codigo_receita": codigo, "orgao_parceiro_id": orgao["id"]})
        assert r.status_code == 201, r.text
    titulo = client.post("/api/financeiro/titulos", json={
        "tipo": "PAGAR", "numero": "NFS-321", "parceiro_id": fornecedor["id"], "vencimento": str(HOJE + timedelta(days=10)),
        "valor": 10000}).json()
    sim = client.get(f"/api/fiscal/retencoes/simular?titulo_id={titulo['id']}").json()
    assert sim["retido"] == 615 and sim["liquido"] == 9385
    r = client.post("/api/fiscal/retencoes/aplicar", json={"titulo_id": titulo["id"]})
    assert r.status_code == 201, r.text
    d = r.json()
    assert d["saldo_liquido"] == 9385 and all(x["titulo_recolhimento_id"] for x in d["retencoes"])
    guia = client.get(f"/api/financeiro/titulos/{d['retencoes'][0]['titulo_recolhimento_id']}").json()
    assert guia["parceiro_id"] == orgao["id"] and guia["origem"] == "RETENCAO"
    assert guia["vencimento"] > str(HOJE)
    # não aplica duas vezes
    assert client.post("/api/fiscal/retencoes/aplicar", json={"titulo_id": titulo["id"]}).status_code == 422
    resumo = client.get(f"/api/fiscal/retencoes?competencia={HOJE:%Y-%m}").json()
    assert {r["tributo"]: r["retido"] for r in resumo} == {"IRRF": 150, "PCC": 465}
    # estorno devolve o bruto e cancela as guias
    r = client.post("/api/fiscal/retencoes/estornar", json={"titulo_id": titulo["id"], "motivo": "Nota de serviço errada"})
    assert r.status_code == 200 and r.json()["estornadas"] == 2
    assert client.get(f"/api/financeiro/titulos/{titulo['id']}").json()["saldo"] == 10000
    assert client.get(f"/api/financeiro/titulos/{guia['id']}").json()["status"] == "CANCELADO"


def test_retencao_abaixo_do_minimo_e_dispensada(client):
    orgao = _orgao(client)
    fornecedor = next(p for p in client.get("/api/cadastros/parceiros?eh_fornecedor=true").json()
                      if len(p["cpf_cnpj"]) == 14 and p["id"] != orgao["id"])
    client.post("/api/fiscal/regras-retencao", json={"tributo": "IRRF", "descricao": "IRRF", "aliquota": 1.5,
                                                     "valor_minimo": 10, "orgao_parceiro_id": orgao["id"]})
    titulo = client.post("/api/financeiro/titulos", json={
        "tipo": "PAGAR", "numero": "NFS-9", "parceiro_id": fornecedor["id"], "vencimento": str(HOJE), "valor": 500}).json()
    d = client.post("/api/fiscal/retencoes/aplicar", json={"titulo_id": titulo["id"]}).json()
    assert d["retencoes"][0]["dispensada"] is True and d["saldo_liquido"] == 500


# ---- SPED e EFD-Reinf ------------------------------------------------------------------

def _compra_com_nota(client, numero=777):
    from datetime import datetime

    from app.modules.fiscal.nfe import montar_chave
    fornecedor = _id(client, "/api/cadastros/parceiros", "nome", "Distribuidora Beta Ltda")
    pedido = client.post("/api/movimentos", json={
        "tipo_id": _id(client, "/api/movimentos/tipos", "codigo", "1.1.01"), "parceiro_id": fornecedor,
        "condicao_pagamento_id": _id(client, "/api/cadastros/condicoes-pagamento", "codigo", "003"),
        "itens": [{"produto_id": _id(client, "/api/cadastros/produtos", "codigo", "1001"), "quantidade": 100,
                   "preco_unitario": 30}]}).json()
    client.post(f"/api/movimentos/{pedido['id']}/aprovar")
    chave = montar_chave("SP", datetime.now(), "12345678000195", "55", "1", numero)
    r = client.post(f"/api/movimentos/{pedido['id']}/faturar", json={"numero": numero, "serie": "1", "chave_acesso": chave})
    assert r.status_code == 201, r.text
    return chave


def test_efd_icms_ipi_fecha_o_bloco_9_e_traz_a_nota(client):
    chave = _compra_com_nota(client)
    corpo = {"ano": HOJE.year, "mes": HOJE.month, "contabilista": {"nome": "Contador Teste", "cpf": "11144477735",
                                                                    "crc": "SP123456"}}
    r = client.post("/api/fiscal/sped/efd-icms-ipi", json=corpo)
    assert r.status_code == 200, r.text
    texto = r.content.decode("latin-1")
    linhas = [l for l in texto.split("\r\n") if l]
    assert linhas[0].startswith("|0000|020|0|") and linhas[-1].startswith("|9999|")
    assert any(l.startswith("|C100|0|1|") and chave in l for l in linhas)  # entrada de terceiro
    assert any(l.startswith("|C170|") for l in linhas) and any(l.startswith("|C190|") for l in linhas)
    assert any(l.startswith("|E110|") for l in linhas) and any(l.startswith("|0100|Contador Teste|") for l in linhas)
    conferido = client.post("/api/fiscal/sped/efd-icms-ipi?conferir=true", json=corpo).json()
    assert conferido["valido"] is True, conferido["erros"]
    assert conferido["registros"]["C100"] >= 1


def test_efd_contribuicoes_e_estrutura_valida(client):
    _compra_com_nota(client, 778)
    r = client.post("/api/fiscal/sped/efd-contribuicoes?conferir=true", json={"ano": HOJE.year, "mes": HOJE.month})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["valido"] is True, d["erros"]
    assert d["registros"]["M200"] == 1 and d["registros"]["M600"] == 1 and d["registros"]["0110"] == 1


def test_reinf_gera_r4020_das_retencoes(client):
    orgao = _orgao(client)
    fornecedor = next(p for p in client.get("/api/cadastros/parceiros?eh_fornecedor=true").json()
                      if len(p["cpf_cnpj"]) == 14 and p["id"] != orgao["id"])
    client.post("/api/fiscal/regras-retencao", json={"tributo": "IRRF", "descricao": "IRRF", "aliquota": 1.5,
                                                     "codigo_receita": "1708", "codigo_reinf": "17001",
                                                     "orgao_parceiro_id": orgao["id"]})
    titulo = client.post("/api/financeiro/titulos", json={
        "tipo": "PAGAR", "numero": "NFS-50", "parceiro_id": fornecedor["id"], "vencimento": str(HOJE), "valor": 2000}).json()
    client.post("/api/fiscal/retencoes/aplicar", json={"titulo_id": titulo["id"]})
    eventos = client.get(f"/api/fiscal/reinf?competencia={HOJE:%Y-%m}").json()
    assert len(eventos) == 1 and eventos[0]["evento"] == "R-4020" and eventos[0]["valor_retido"] == 30
    assert "<natRend>17001</natRend>" in eventos[0]["xml"] and "<vlrIR>30,00</vlrIR>" in eventos[0]["xml"]
    z = client.get(f"/api/fiscal/reinf/arquivo?competencia={HOJE:%Y-%m}")
    assert z.status_code == 200 and z.content[:2] == b"PK"
    assert client.get("/api/fiscal/reinf?competencia=2001-01").status_code == 422
