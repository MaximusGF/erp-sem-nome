"""NFC-e, NFS-e, CT-e, MDF-e, NF-e complementar, devoluções e remessas/retornos — modo SIMULADO com assinatura real."""
from datetime import date

from lxml import etree

from tests.test_nfe import _emitir_nf, _entrada_estoque, _id, _subir_certificado

HOJE = date.today()
NS = {"n": "http://www.portalfiscal.inf.br/nfe", "ds": "http://www.w3.org/2000/09/xmldsig#",
      "c": "http://www.portalfiscal.inf.br/cte", "m": "http://www.portalfiscal.inf.br/mdfe", "s": "http://www.sped.fazenda.gov.br/nfse"}


def _parceiro(client, nome, doc, tipo="J", **extra):
    r = client.post("/api/cadastros/parceiros", json={"nome": nome, "cpf_cnpj": doc, "tipo_pessoa": tipo, "uf": "AM",
                                                      "cidade": "Manaus", "codigo_ibge": "1302603", "eh_cliente": True,
                                                      "eh_fornecedor": True, "logradouro": "Av. Eduardo Ribeiro", "numero": "520",
                                                      "bairro": "Centro", "cep": "69010001", **extra})
    assert r.status_code == 201, r.text
    return r.json()


def _configurar_nfce(client):
    base = next(t for t in client.get("/api/movimentos/tipos").json() if t["codigo"] == "2.2.01")
    corpo = {k: base[k] for k in ("classe", "tipo_parceiro", "efeito_estoque", "efeito_financeiro", "efeito_fiscal",
                                  "calcula_impostos", "natureza_id")}
    r = client.post("/api/movimentos/tipos", json={**corpo, "codigo": "2.2.65", "descricao": "NFC-e venda balcão",
                                                   "emite_nfe": True, "modelo": "65", "serie": "1",
                                                   "natureza_operacao": "Venda ao consumidor"})
    assert r.status_code == 201, r.text
    filial = client.get("/api/filiais").json()[0]
    consumidor = _parceiro(client, "CONSUMIDOR NAO IDENTIFICADO", "39053344705", "F", uf=filial["uf"],
                           cidade=filial["cidade"], codigo_ibge=filial["codigo_ibge"], logradouro="Rua da Loja",
                           numero="100", bairro="Centro", cep=filial.get("cep") or "01001000")
    caixa = client.post("/api/financeiro/contas", json={"descricao": "Caixa PDV 1", "tipo": "CAIXA"}).json()
    cfg = client.put("/api/fiscal/nfce/config", json={
        "tipo_movimento_id": r.json()["id"], "condicao_id": _id(client, "/api/cadastros/condicoes-pagamento", "codigo", "001"),
        "conta_caixa_id": caixa["id"], "parceiro_consumidor_id": consumidor["id"], "csc_id": "000001",
        "csc": "0123456789ABCDEF0123456789ABCDEF", "url_qrcode": "https://www.homologacao.nfce.fazenda.sp.gov.br/qrcode",
        "url_consulta": "https://www.homologacao.nfce.fazenda.sp.gov.br/consulta"})
    assert cfg.status_code == 200, cfg.text
    return caixa


def test_nfce_venda_com_troco_qrcode_baixa_no_caixa_e_contingencia(client):
    _subir_certificado(client)
    _entrada_estoque(client)
    caixa = _configurar_nfce(client)
    produto = _id(client, "/api/cadastros/produtos", "codigo", "1001")
    r = client.post("/api/fiscal/nfce/vendas", json={"pdv": "CX01", "itens": [{"produto_id": produto, "quantidade": 2,
                                                                                "preco_unitario": 42.90}],
                                                    "pagamentos": [{"forma": "01", "valor": 100}]})
    assert r.status_code == 201, r.text
    v = r.json()
    assert v["status_nfe"] == "AUTORIZADA" and v["chave"][20:22] == "65" and v["pagamentos"][0]["troco"] == 14.2
    p = v["qrcode"].split("?p=")[1].split("|")
    assert p[0] == v["chave"] and p[1] == "2" and p[3] == "1" and len(p[4]) == 40
    xml = client.get(f"/api/fiscal/nfe/{v['id']}/xml").text
    raiz = etree.fromstring(xml.encode())
    assert raiz.findtext(".//n:ide/n:tpImp", namespaces=NS) == "4"
    assert raiz.find(".//n:dest", NS) is None  # consumidor não identificado
    assert raiz.findtext(".//n:pag/n:vTroco", namespaces=NS) == "14.20"
    supl, sig = raiz.find(".//n:infNFeSupl", NS), raiz.find(".//ds:Signature", NS)
    nfe = supl.getparent()
    assert list(nfe).index(supl) == list(nfe).index(nfe.find("n:infNFe", NS)) + 1 < list(nfe).index(sig)
    extrato = client.get(f"/api/financeiro/extrato?conta_id={caixa['id']}&de={HOJE}&ate={HOJE}").json()
    assert extrato["saldo_final"] == 85.8 or abs(sum(m["valor"] for m in extrato.get("movimentos", [])) - 85.8) < 0.01
    assert client.get(f"/api/fiscal/nfce/{v['id']}/danfe").content[:4] == b"%PDF"

    # consumidor identificado: só CPF e nome, sem endereço
    r = client.post("/api/fiscal/nfce/vendas", json={"pdv": "CX01", "cpf_cnpj": "529.982.247-25", "nome": "Maria",
                                                    "itens": [{"produto_id": produto, "quantidade": 1}],
                                                    "pagamentos": [{"forma": "17", "valor": 200}]})
    assert r.status_code == 422 and "Troco só" in r.json()["detail"]
    r = client.post("/api/fiscal/nfce/vendas", json={"pdv": "CX01", "cpf_cnpj": "529.982.247-25", "nome": "Maria",
                                                    "itens": [{"produto_id": produto, "quantidade": 1, "preco_unitario": 42.90}],
                                                    "pagamentos": [{"forma": "17", "valor": 42.90}]}).json()
    raiz = etree.fromstring(client.get(f"/api/fiscal/nfe/{r['id']}/xml").text.encode())
    assert raiz.findtext(".//n:dest/n:CPF", namespaces=NS) == "52998224725" and raiz.find(".//n:enderDest", NS) is None

    # contingência off-line: emite sem a SEFAZ (tpEmis 9) e transmite depois
    r = client.post("/api/fiscal/nfce/vendas", json={"pdv": "CX02", "contingencia": True,
                                                    "justificativa_contingencia": "Internet da loja fora do ar",
                                                    "itens": [{"produto_id": produto, "quantidade": 1, "preco_unitario": 42.90}],
                                                    "pagamentos": [{"forma": "01", "valor": 50}]})
    assert r.status_code == 201 and r.json()["status_nfe"] == "CONTINGENCIA" and r.json()["chave"][34] == "9", r.text
    res = client.post("/api/fiscal/nfce/contingencia/transmitir").json()
    assert [x["status"] for x in res] == ["AUTORIZADA"]
    raiz = etree.fromstring(client.get(f"/api/fiscal/nfe/{r.json()['id']}/xml").text.encode())
    assert raiz.findtext(".//n:ide/n:tpEmis", namespaces=NS) == "9" and raiz.findtext(".//n:ide/n:dhCont", namespaces=NS)
    qr = raiz.findtext(".//n:qrCode", namespaces=NS).split("?p=")[1].split("|")
    assert len(qr) == 8 and qr[4] == "42.90"  # off-line: dia, valor e digest no QR


def test_nfse_nacional_calcula_iss_assina_sha256_gera_titulo_e_cancela(client):
    _subir_certificado(client)
    tomador = _parceiro(client, "Escritório Tomador Ltda", "19131243000197")
    corpo = {"competencia": str(HOJE), "tomador_id": tomador["id"], "municipio_prestacao": "1302603",
             "codigo_tributacao_nacional": "010101", "discriminacao": "Desenvolvimento de sistema sob encomenda",
             "valor_servico": 1000, "aliquota_iss": 5, "iss_retido": True, "retencao_irrf": 15}
    calc = client.post("/api/fiscal/nfse/calcular", json=corpo).json()
    assert calc == {"base_iss": 1000.0, "valor_iss": 50.0, "valor_liquido": 935.0}
    assert client.post("/api/fiscal/nfse", json={**corpo, "aliquota_iss": 1.5}).status_code == 422  # mínimo de 2%
    r = client.post("/api/fiscal/nfse", json=corpo)
    assert r.status_code == 201, r.text
    n = r.json()
    assert n["estado"] == "AUTORIZADO" and len(n["chave"]) == 50 and n["numero_nfse"]
    xml = client.get(f"/api/fiscal/nfse/{n['id']}/xml").text
    assert "rsa-sha256" in xml and "<cTribNac>010101</cTribNac>" in xml and "<tpRetISSQN>2</tpRetISSQN>" in xml
    titulo = client.get(f"/api/financeiro/titulos/{n['titulo_id']}").json()
    assert titulo["valor"] == 935 and titulo["tipo"] == "RECEBER" and titulo["origem"] == "NFSE"
    assert client.get(f"/api/fiscal/nfse/{n['id']}/pdf").content[:4] == b"%PDF"
    c = client.post(f"/api/fiscal/nfse/{n['id']}/cancelar", json={"justificativa": "Serviço lançado em duplicidade"}).json()
    assert c["estado"] == "CANCELADO" and c["eventos"][0]["tipo_evento"] == "101101"
    assert client.get(f"/api/financeiro/titulos/{n['titulo_id']}").json()["status"] == "CANCELADO"


def _chave_nfe():
    return "13261011222333000181550010000000011000000014"


def test_cte_autoriza_com_qrcode_gera_frete_a_receber_e_cancela(client):
    _subir_certificado(client)
    rem = _parceiro(client, "Remetente Indústria Ltda", "19131243000197")
    dest = _parceiro(client, "Destinatário Comércio Ltda", "45678123000114")
    corpo = {"cfop": "5353", "remetente_id": rem["id"], "destinatario_id": dest["id"], "municipio_inicio": "1302603",
             "uf_inicio": "AM", "municipio_fim": "1302603", "uf_fim": "AM", "valor_prestacao": 500, "valor_receber": 500,
             "componentes": [{"nome": "FRETE PESO", "valor": 400}, {"nome": "PEDAGIO", "valor": 50}],
             "aliquota_icms": 12, "valor_carga": 20000, "produto_predominante": "MOVEIS", "peso_kg": 850,
             "documentos": [{"chave": _chave_nfe(), "valor": 20000, "peso": 850}], "rntrc": "12345678"}
    r = client.post("/api/fiscal/cte", json=corpo)
    assert r.status_code == 422 and "componentes" in r.json()["detail"]
    corpo["componentes"][1]["valor"] = 100
    r = client.post("/api/fiscal/cte", json=corpo)
    assert r.status_code == 201, r.text
    c = r.json()
    assert c["estado"] == "AUTORIZADO" and c["chave"][20:22] == "57" and float(c["valor_icms"]) == 60
    raiz = etree.fromstring(client.get(f"/api/fiscal/cte/{c['id']}/xml").text.encode())
    assert raiz.findtext(".//c:qrCodCTe", namespaces=NS).endswith(f"chCTe={c['chave']}&tpAmb=2")
    assert raiz.find(".//ds:Signature", NS) is not None and raiz.findtext(".//c:infNFe/c:chave", namespaces=NS) == _chave_nfe()
    assert client.get(f"/api/financeiro/titulos/{c['titulo_id']}").json()["valor"] == 500
    assert client.get(f"/api/fiscal/cte/{c['id']}/pdf").content[:4] == b"%PDF"
    x = client.post(f"/api/fiscal/cte/{c['id']}/cancelar", json={"justificativa": "Frete emitido com valor errado"}).json()
    assert x["estado"] == "CANCELADO" and client.get(f"/api/financeiro/titulos/{c['titulo_id']}").json()["status"] == "CANCELADO"


def test_mdfe_um_aberto_por_veiculo_e_trajeto_ate_encerrar(client):
    _subir_certificado(client)
    corpo = {"uf_inicio": "AM", "uf_fim": "AM", "carregamento": [{"codigo_ibge": "1302603", "nome": "Manaus"}],
             "descarregamento": [{"codigo_ibge": "1302603", "nome": "Manaus", "nfe": [_chave_nfe()]}],
             "placa": "ABC1D23", "tara_kg": 6000, "uf_veiculo": "AM", "condutores": [{"nome": "José da Silva", "cpf": "52998224725"}],
             "valor_carga": 20000, "peso_kg": 850}
    r = client.post("/api/fiscal/mdfe", json=corpo)
    assert r.status_code == 201 and r.json()["estado"] == "AUTORIZADO", r.text
    m = r.json()
    raiz = etree.fromstring(client.get(f"/api/fiscal/mdfe/{m['id']}/xml").text.encode())
    assert raiz.findtext(".//m:qrCodMDFe", namespaces=NS) and raiz.findtext(".//m:veicTracao/m:placa", namespaces=NS) == "ABC1D23"
    assert client.post("/api/fiscal/mdfe", json=corpo).status_code == 422  # outro aberto no mesmo trajeto
    segundo = client.post("/api/fiscal/mdfe?emitir=false", json=corpo).json()
    assert segundo["estado"] == "RASCUNHO"
    r = client.post(f"/api/fiscal/mdfe/{segundo['id']}/emitir")
    assert r.status_code == 422 and "encerre" in r.json()["detail"]
    e = client.post(f"/api/fiscal/mdfe/{m['id']}/encerrar", json={"data": str(HOJE), "municipio": "1302603"}).json()
    assert e["estado"] == "ENCERRADO" and e["eventos"][0]["tipo_evento"] == "110112"
    assert client.post(f"/api/fiscal/mdfe/{segundo['id']}/emitir").json()["estado"] == "AUTORIZADO"
    assert client.get(f"/api/fiscal/mdfe/{m['id']}/pdf").content[:4] == b"%PDF"


def test_complementar_de_preco_e_icms_entram_no_livro_e_na_apuracao(client):
    _subir_certificado(client)
    nf = _emitir_nf(client)
    assert client.post(f"/api/fiscal/nfe/{nf['id']}/transmitir").json()["status_nfe"] == "AUTORIZADA"
    base = {"movimento_origem_id": nf["id"], "justificativa": "Reajuste de preço acordado após a emissão"}
    assert client.post("/api/fiscal/complementares", json={**base, "tipo": "PRECO", "descricao": "Diferença de preço"}).status_code == 422
    r = client.post("/api/fiscal/complementares", json={**base, "tipo": "PRECO", "descricao": "Diferença de preço",
                                                        "valor_produtos": 100})
    assert r.status_code == 201 and r.json()["estado"] == "AUTORIZADO", r.text
    c = r.json()
    raiz = etree.fromstring(client.get(f"/api/fiscal/complementares/{c['id']}/xml").text.encode())
    assert raiz.findtext(".//n:ide/n:finNFe", namespaces=NS) == "2"
    assert raiz.findtext(".//n:NFref/n:refNFe", namespaces=NS) == nf["chave_acesso"]
    assert int(c["numero"]) == int(nf["numero"]) + 1  # mesma sequência da NF-e
    assert client.get(f"/api/financeiro/titulos/{c['titulo_id']}").json()["valor"] == 100
    antes = client.get(f"/api/fiscal/apuracao/ICMS?ano={HOJE.year}&mes={HOJE.month}").json()
    r = client.post("/api/fiscal/complementares", json={**base, "tipo": "ICMS", "descricao": "Diferença de ICMS",
                                                        "bc_icms": 200, "valor_icms": 36})
    assert r.status_code == 201, r.text
    depois = client.get(f"/api/fiscal/apuracao/ICMS?ano={HOJE.year}&mes={HOJE.month}").json()
    assert round(depois["debitos"] - antes["debitos"], 2) == 36
    livro = client.get(f"/api/fiscal/livro/SAIDA?inicio={HOJE.replace(day=1)}&fim={HOJE}").json()
    assert len([l for l in livro["linhas"] if l.get("complementar")]) == 2


def test_devolucao_fiscal_com_previa_proporcional_e_motivo(client):
    _subir_certificado(client)
    nf = _emitir_nf(client)
    client.post(f"/api/fiscal/nfe/{nf['id']}/transmitir")
    doc = client.get(f"/api/fiscal/devolucoes/documento?chave={nf['chave_acesso']}").json()
    item = doc["itens"][0]
    assert float(item["saldo"]) == 10
    previa = client.post("/api/fiscal/devolucoes/previa", json={"movimento_origem_id": nf["id"], "motivo": "Produto com avaria",
                                                               "itens": [{"item_id": item["item_id"], "quantidade": 2}]}).json()
    assert abs(float(previa["itens"][0]["valor_total"]) - float(item["valor_total"]) * 0.2) < 0.02
    assert client.post("/api/fiscal/devolucoes", json={"movimento_origem_id": nf["id"], "motivo": "curto",
                                                       "itens": [{"item_id": item["item_id"], "quantidade": 2}]}).status_code == 422
    r = client.post("/api/fiscal/devolucoes", json={"movimento_origem_id": nf["id"], "motivo": "Produto com avaria no transporte",
                                                    "itens": [{"item_id": item["item_id"], "quantidade": 2}]})
    assert r.status_code == 201, r.text
    d = r.json()
    assert d["status_nfe"] == "GERADA" and "avaria" in d["observacao"]
    xml = client.get(f"/api/fiscal/nfe/{d['id']}/xml").text
    assert nf["chave_acesso"] in xml and "<finNFe>4</finNFe>" in xml and "avaria" in xml
    assert float(client.get(f"/api/fiscal/devolucoes/documento?chave={nf['chave_acesso']}").json()["itens"][0]["saldo"]) == 8


def test_remessa_para_conserto_tem_prazo_e_retorno_parcial(client):
    _entrada_estoque(client)
    fornecedor = _parceiro(client, "Assistência Técnica Ltda", "19131243000197")
    produto = _id(client, "/api/cadastros/produtos", "codigo", "1001")
    tipos = {}
    for codigo, corpo in (("5.9.15", {"descricao": "Remessa para conserto", "efeito_fiscal": "SAIDA", "emite_nfe": True,
                                      "cfop_interno": "5915", "cfop_interestadual": "6915"}),
                          ("1.9.16", {"descricao": "Retorno de conserto", "efeito_fiscal": "ENTRADA", "documento_terceiro": True,
                                      "cfop_interno": "1916", "cfop_interestadual": "2916"})):
        r = client.post("/api/movimentos/tipos", json={"codigo": codigo, "classe": "ESTOQUE", "tipo_parceiro": "FORNECEDOR",
                                                       "natureza_operacao": corpo["descricao"], **corpo})
        assert r.status_code == 201, r.text
        tipos[codigo] = r.json()["id"]
    remessa = client.post("/api/movimentos", json={"tipo_id": tipos["5.9.15"], "parceiro_id": fornecedor["id"],
                                                   "itens": [{"produto_id": produto, "quantidade": 5, "preco_unitario": 30}]}).json()
    assert client.post(f"/api/movimentos/{remessa['id']}/concluir").status_code == 200
    painel = client.get("/api/fiscal/remessas").json()
    c = next(x for x in painel if x["movimento_id"] == remessa["id"])
    assert c["tipo"] == "CONSERTO" and c["estado"] == "ABERTA" and c["prazo"] and c["dias_para_vencer"] == 180
    from datetime import datetime

    from app.modules.fiscal.nfe import montar_chave
    chave = montar_chave("AM", datetime.now(), "19131243000197", "55", "1", 77)
    retorno = client.post("/api/movimentos", json={"tipo_id": tipos["1.9.16"], "parceiro_id": fornecedor["id"], "numero": 77,
                                                   "serie": "1", "chave_acesso": chave, "itens": [{"produto_id": produto, "quantidade": 3,
                                                                            "preco_unitario": 30}]}).json()
    assert client.post(f"/api/movimentos/{retorno['id']}/concluir").status_code == 200, retorno
    c = next(x for x in client.get("/api/fiscal/remessas").json() if x["movimento_id"] == remessa["id"])
    assert c["estado"] == "PARCIAL" and float(c["itens"][0]["saldo"]) == 2 and c["retornos"][0]["movimento_id"] == retorno["id"]
