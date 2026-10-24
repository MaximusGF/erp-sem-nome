"""Apuração e conciliação fiscal: EFD-Reinf ponta a ponta, reforma tributária, cBenef, créditos por origem,
SPED M100/M500, conciliações, malha fiscal e fila de XML de entrada."""
import io
import zipfile
from datetime import date, datetime
from decimal import Decimal

from app.modules.fiscal.nfe import montar_chave
from tests.test_fiscal_gestao import _compra_com_nota, _orgao
from tests.test_nfe import _emitir_nf, _id, _subir_certificado

HOJE = date.today()
COMP = f"{HOJE:%Y-%m}"
FILIAL_CNPJ = "11222333000181"
BETA = "12345678000195"


def _retencao_irrf(client, valor=2000, numero="NFS-50"):
    orgao = _orgao(client)
    fornecedor = next(p for p in client.get("/api/cadastros/parceiros?eh_fornecedor=true").json()
                      if len(p["cpf_cnpj"]) == 14 and p["id"] != orgao["id"])
    client.post("/api/fiscal/regras-retencao", json={"tributo": "IRRF", "descricao": "IRRF", "aliquota": 1.5,
                                                     "codigo_receita": "1708", "codigo_reinf": "17001",
                                                     "orgao_parceiro_id": orgao["id"]})
    titulo = client.post("/api/financeiro/titulos", json={
        "tipo": "PAGAR", "numero": numero, "parceiro_id": fornecedor["id"], "vencimento": str(HOJE),
        "valor": valor}).json()
    assert client.post("/api/fiscal/retencoes/aplicar", json={"titulo_id": titulo["id"]}).status_code == 201
    return fornecedor


# ---- EFD-Reinf -----------------------------------------------------------------------------------

def test_reinf_envia_lote_assinado_consulta_recibos_e_retifica(client):
    _retencao_irrf(client)
    sem_cert = client.post("/api/fiscal/reinf/lotes", json={"competencia": COMP})
    assert sem_cert.status_code == 422 and "certificado" in sem_cert.text.lower()
    _subir_certificado(client)
    assert client.post("/api/fiscal/reinf/lotes", json={"competencia": COMP, "incluir_r1000": True}).status_code == 422
    resp = {"nome": "Maria Contadora", "cpf": "11144477735", "email": "fiscal@empresa.com.br"}
    assert client.post("/api/fiscal/reinf/lotes", json={"competencia": COMP, "incluir_r1000": True,
                                                         "responsavel": {**resp, "cpf": "11111111111"}}).status_code == 422
    r = client.post("/api/fiscal/reinf/lotes", json={"competencia": COMP, "incluir_r1000": True, "responsavel": resp})
    assert r.status_code == 200, r.text
    lote = r.json()
    assert [e["evento"] for e in lote["eventos"]] == ["R-1000", "R-4020", "R-4099"]
    assert lote["estado"] == "ENVIADO" and lote["protocolo"]
    xml = client.get(f"/api/fiscal/reinf/lotes/{lote['id']}/xml").json()["xml_lote"]
    assert xml.count("</Signature>") == 3 and "rsa-sha256" in xml and "envioLoteEventos" in xml
    assert all(f'URI="#{e["id_evento"]}"' in xml for e in lote["eventos"])
    assert "<cpfCtt>11144477735</cpfCtt>" in xml and "<cpfResp>11144477735</cpfResp>" in xml
    assert "00000000000" not in xml
    # a mesma competência não sai duas vezes
    assert client.post("/api/fiscal/reinf/lotes", json={"competencia": COMP}).status_code == 422
    # retificar só depois de processado
    assert client.post("/api/fiscal/reinf/lotes", json={"competencia": COMP, "retificar": True}).status_code == 422
    c = client.post(f"/api/fiscal/reinf/lotes/{lote['id']}/consultar").json()
    assert c["estado"] == "PROCESSADO" and all(e["estado"] == "ACEITO" and e["recibo"] for e in c["eventos"])
    recibo_4020 = next(e["recibo"] for e in c["eventos"] if e["evento"] == "R-4020")
    ret = client.post("/api/fiscal/reinf/lotes", json={"competencia": COMP, "retificar": True})
    assert ret.status_code == 200, ret.text
    ret = ret.json()
    assert ret["retificacao"] is True
    assert [e["evento"] for e in ret["eventos"]] == ["R-4098", "R-4020", "R-4099"]
    assert next(e for e in ret["eventos"] if e["evento"] == "R-4020")["recibo_retificado"] == recibo_4020
    xml_ret = client.get(f"/api/fiscal/reinf/lotes/{ret['id']}/xml").json()["xml_lote"]
    assert f"<indRetif>2</indRetif><nrRecibo>{recibo_4020}</nrRecibo>" in xml_ret
    assert len(client.get(f"/api/fiscal/reinf/lotes?competencia={COMP}").json()) == 2


def test_reinf_modo_real_le_protocolo_e_ocorrencias(client, monkeypatch):
    from app.config import settings
    from app.modules.fiscal import reinf_envio
    _retencao_irrf(client)
    _subir_certificado(client)
    chamadas = []

    def falso(db, filial_id, metodo, caminho, corpo=None):
        chamadas.append((metodo, caminho))
        if metodo == "POST":
            chamadas.append(corpo)
            return ('<Reinf xmlns="http://www.reinf.esocial.gov.br/schemas/retornoLoteEventosAssincrono/v1_00_00">'
                    '<retornoLoteEventosAssincrono><dadosRecepcaoLote><protocoloEnvio>2.202610.0000123</protocoloEnvio>'
                    '</dadosRecepcaoLote></retornoLoteEventosAssincrono></Reinf>')
        from lxml import etree
        ids = [el.get("Id") for el in etree.fromstring(chamadas[1].encode()).iter() if el.get("Id")]
        evs = (f'<evento Id="{ids[0]}"><retornoEvento><dadosRecepcaoEvento><nrRecibo>1-00-2026-0001</nrRecibo>'
               f'</dadosRecepcaoEvento><ideStatus><cdRetorno>0</cdRetorno></ideStatus></retornoEvento></evento>'
               f'<evento Id="{ids[1]}"><retornoEvento><ideStatus><cdRetorno>2</cdRetorno><regOcorrs>'
               f'<dscResp>CNPJ do beneficiário inválido</dscResp></regOcorrs></ideStatus></retornoEvento></evento>')
        return f'<Reinf><retornoLoteEventosAssincrono><retornoEventos>{evs}</retornoEventos></retornoLoteEventosAssincrono></Reinf>'

    monkeypatch.setattr(settings, "fiscal_sefaz_modo", "REAL")
    monkeypatch.setattr(reinf_envio, "_http", falso)
    lote = client.post("/api/fiscal/reinf/lotes", json={"competencia": COMP}).json()
    assert lote["protocolo"] == "2.202610.0000123" and chamadas[0] == ("POST", "/recepcao/lotes")
    c = client.post(f"/api/fiscal/reinf/lotes/{lote['id']}/consultar").json()
    assert chamadas[-1] == ("GET", "/consulta/lotes/2.202610.0000123")
    assert c["estado"] == "REJEITADO"
    estados = {e["evento"]: e for e in c["eventos"]}
    assert estados["R-4020"]["estado"] == "ACEITO" and estados["R-4020"]["recibo"] == "1-00-2026-0001"
    assert estados["R-4099"]["estado"] == "REJEITADO" and "inválido" in estados["R-4099"]["ocorrencias"]
    # rejeitado não bloqueia novo envio da competência
    assert client.post("/api/fiscal/reinf/lotes", json={"competencia": COMP}).status_code == 200


# ---- reforma tributária e cBenef ------------------------------------------------------------------

def test_reforma_aliquota_do_ano_reducao_por_ncm_is_e_cbenef_no_xml(client):
    from app.database import SessionLocal
    from app.modules.movimentos.models import Movimento
    assert client.put("/api/fiscal/reforma/parametros", json={
        "ano": HOJE.year, "aliquota_cbs": 0.9, "aliquota_ibs_uf": 0.1, "imposto_seletivo_ativo": True}).status_code == 200
    assert client.put("/api/fiscal/reforma/parametros", json={"ano": 2020, "aliquota_cbs": 1,
                                                              "aliquota_ibs_uf": 1}).status_code == 422
    assert client.post("/api/fiscal/reforma/classificacoes", json={
        "ncm_prefixo": "2523", "cst": "400", "cclass_trib": "200001", "reducao_percentual": 60,
        "descricao": "Isenção errada", "vigencia_inicio": f"{HOJE.year}-01-01"}).status_code == 422
    r = client.post("/api/fiscal/reforma/classificacoes", json={
        "ncm_prefixo": "2523", "cst": "200", "cclass_trib": "200003", "reducao_percentual": 60,
        "descricao": "Materiais de construção com alíquota reduzida", "vigencia_inicio": f"{HOJE.year}-01-01"})
    assert r.status_code == 200, r.text
    assert client.post("/api/fiscal/reforma/seletivo", json={
        "ncm_prefixo": "252329", "descricao": "Cimento (teste)", "aliquota": 2,
        "vigencia_inicio": f"{HOJE.year}-01-01"}).status_code == 200
    assert client.post("/api/cadastros/classificacoes-fiscais", json={
        "codigo": "CIM-BENEF", "ncm": "25232910", "descricao": "Cimento", "cfop_interno": "5102",
        "cfop_interestadual": "6102", "beneficio_fiscal": "SP800001", "vigencia_inicio": f"{HOJE.year}-01-01"}
    ).status_code == 201

    nf = _emitir_nf(client)
    with SessionLocal() as db:
        mov = db.get(Movimento, nf["id"])
        it = mov.itens[0]
        assert it.valor_cbs == (it.bc_ibs_cbs * Decimal("0.9") * Decimal("0.4") / 100).quantize(Decimal("0.01"))
        assert it.valor_ibs == (it.bc_ibs_cbs * Decimal("0.1") * Decimal("0.4") / 100).quantize(Decimal("0.01"))
        xml = mov.xml_nfe
    assert "<cBenef>SP800001</cBenef>" in xml and xml.index("<cBenef>") < xml.index("<CFOP>")
    assert "<IBSCBS><CST>200</CST><cClassTrib>200003</cClassTrib>" in xml
    assert "<pRedAliq>60.0000</pRedAliq>" in xml and "<pCBS>0.9000</pCBS>" in xml
    assert "<IBSCBSTot>" in xml and "<ISTot><vIS>" in xml and "<IS><CSTIS>000</CSTIS>" in xml
    assert xml.index("<IS>") < xml.index("<IBSCBS>")
    assert "IBS/CBS 2026 (informativo" not in xml  # já vai no grupo próprio

    ap = client.get(f"/api/fiscal/reforma/apuracao?ano={HOJE.year}&mes={HOJE.month}").json()
    assert ap["debitos"]["cbs"] == float(it.valor_cbs) and ap["imposto_seletivo"] > 0
    vigente = client.get("/api/fiscal/reforma/parametros").json()["vigente"]
    assert vigente["aliquota_ibs"] == 0.1 and vigente["imposto_seletivo_ativo"] is True

    ben = client.get(f"/api/fiscal/beneficios?inicio={HOJE.replace(day=1)}&fim={HOJE}").json()
    linha = next(l for l in ben["linhas"] if l["cbenef"] == "SP800001" and l["operacao"] == "SAIDA")
    assert linha["documentos"] == 1 and linha["valor_operacao"] > 0


# ---- créditos e SPED ------------------------------------------------------------------------------

def test_creditos_por_origem_batem_com_a_apuracao_e_vao_ao_m100_m105(client):
    _compra_com_nota(client, 901)
    d = client.get(f"/api/fiscal/creditos?ano={HOJE.year}&mes={HOJE.month}").json()
    revenda = next(l for l in d["linhas"] if l["natureza"] == "01")
    assert revenda["icms"] > 0 and revenda["pis"] > 0 and "1102" in revenda["cfops"]
    assert all(abs(c["diferenca"]) < 0.01 for c in d["conferencia"])
    assert d["base_pis_cofins"][0]["natureza"] == "01" and d["base_pis_cofins"][0]["credito_cofins"] > 0
    r = client.post("/api/fiscal/sped/efd-contribuicoes", json={"ano": HOJE.year, "mes": HOJE.month})
    linhas = [l for l in r.content.decode("latin-1").split("\r\n") if l]
    m100 = next(l for l in linhas if l.startswith("|M100|")).split("|")
    assert m100[2] == "101" and m100[8].replace(",", ".") == f"{revenda['pis']:.2f}"
    assert any(l.startswith("|M105|01|") for l in linhas) and any(l.startswith("|M505|01|") for l in linhas)
    ordem = [l.split("|")[1] for l in linhas if l.startswith("|M")]
    assert ordem.index("M100") < ordem.index("M200") < ordem.index("M500") < ordem.index("M600")
    conferido = client.post("/api/fiscal/sped/efd-contribuicoes?conferir=true",
                            json={"ano": HOJE.year, "mes": HOJE.month}).json()
    assert conferido["valido"] is True, conferido["erros"]


# ---- conciliações e estado integrado --------------------------------------------------------------

def test_conciliacoes_fiscal_contabil_financeiro_livros_e_estado(client):
    from app.database import SessionLocal
    from app.modules.financeiro.models import Titulo
    _compra_com_nota(client, 902)
    nf = _emitir_nf(client)
    periodo = f"inicio={HOJE.replace(day=1)}&fim={HOJE}"
    fin = client.get(f"/api/fiscal/conciliacao/financeiro?{periodo}").json()
    assert fin["conciliados"] >= 2 and not fin["divergencias"], fin["divergencias"]
    cont = client.get(f"/api/fiscal/conciliacao/contabil?{periodo}").json()
    assert cont["conciliados"] >= 1
    assert not [d for d in cont["divergencias"] if d["tipo_divergencia"] == "VALOR_DIVERGENTE"]
    livros = client.get(f"/api/fiscal/conciliacao/livros?ano={HOJE.year}&mes={HOJE.month}").json()
    assert all(abs(c["diferenca"]) < 0.01 for c in livros["comparacoes"]) and livros["resumo_cfop"]["ENTRADA"]
    estado = client.get(f"/api/fiscal/conciliacao/estado?{periodo}").json()
    venda = next(d for d in estado["documentos"] if d["movimento_id"] == nf["id"])
    assert venda["financeiro"] == "OK" and venda["contabil"] in ("OK", "NAO_SE_APLICA")
    assert venda["estado"] == "PENDENTE" and any("NF-e" in p for p in venda["pendencias"])  # ainda não transmitida
    # título da venda cancelado por fora: aparece nas duas conferências
    with SessionLocal() as db:
        for t in db.query(Titulo).filter(Titulo.origem == "MOVIMENTO", Titulo.origem_id == nf["id"]):
            t.status = "CANCELADO"
        db.commit()
    fin = client.get(f"/api/fiscal/conciliacao/financeiro?{periodo}").json()
    assert any(d["movimento_id"] == nf["id"] and d["tipo_divergencia"] == "VALOR_DIVERGENTE" for d in fin["divergencias"])
    estado = client.get(f"/api/fiscal/conciliacao/estado?{periodo}").json()
    venda = next(d for d in estado["documentos"] if d["movimento_id"] == nf["id"])
    assert venda["estado"] == "PENDENTE" and venda["financeiro"] == "DIVERGENTE"
    assert client.get("/api/fiscal/conciliacao/financeiro?inicio=2026-02-01&fim=2026-01-01").status_code == 422


def test_malha_aponta_nfe_nao_escriturada_reinf_pendente_e_credito_indevido(client):
    from app.database import SessionLocal
    from app.modules.fiscal.models import DocumentoRecebido
    _retencao_irrf(client, numero="NFS-77")
    chave = montar_chave("SP", datetime.now(), BETA, "55", "1", 4321)
    with SessionLocal() as db:
        db.add(DocumentoRecebido(filial_id=1, chave=chave, cnpj_emitente=BETA, nome_emitente="Distribuidora Beta Ltda",
                                 data_emissao=HOJE, valor=Decimal("1500"), situacao_sefaz="AUTORIZADA"))
        db.commit()
    d = client.get(f"/api/fiscal/malha?inicio={HOJE.replace(day=1)}&fim={HOJE}").json()
    regras = {a["regra"]: a for a in d["achados"]}
    assert regras["NFE_RECEBIDA_NAO_ESCRITURADA"]["referencia"] == chave
    assert regras["REINF_PENDENTE"]["valor"] == 30
    assert d["total"] == len(d["achados"]) and d["por_severidade"]["ALTA"] >= 1
    # com a Reinf processada, a pendência some
    _subir_certificado(client)
    lote = client.post("/api/fiscal/reinf/lotes", json={"competencia": COMP}).json()
    client.post(f"/api/fiscal/reinf/lotes/{lote['id']}/consultar")
    d = client.get(f"/api/fiscal/malha?inicio={HOJE.replace(day=1)}&fim={HOJE}").json()
    assert "REINF_PENDENTE" not in {a["regra"] for a in d["achados"]}


# ---- fila de XML de entrada -----------------------------------------------------------------------

def _xml_fornecedor(numero, cprod="CIM-NOVO", dest=FILIAL_CNPJ, qtd=10, preco=30, cfop="5102"):
    chave = montar_chave("SP", datetime.now(), BETA, "55", "1", numero)
    vprod = Decimal(qtd * preco)
    vicms = (vprod * Decimal("0.18")).quantize(Decimal("0.01"))
    return chave, (
        '<?xml version="1.0" encoding="UTF-8"?><nfeProc xmlns="http://www.portalfiscal.inf.br/nfe" versao="4.00">'
        f'<NFe><infNFe Id="NFe{chave}" versao="4.00"><ide><cUF>35</cUF><natOp>VENDA</natOp><mod>55</mod>'
        f'<serie>1</serie><nNF>{numero}</nNF><dhEmi>{HOJE}T10:00:00-03:00</dhEmi><tpNF>1</tpNF></ide>'
        f'<emit><CNPJ>{BETA}</CNPJ><xNome>Distribuidora Beta Ltda</xNome></emit><dest><CNPJ>{dest}</CNPJ></dest>'
        f'<det nItem="1"><prod><cProd>{cprod}</cProd><cEAN>SEM GTIN</cEAN><xProd>Cimento 50kg</xProd>'
        f'<NCM>25232910</NCM><CFOP>{cfop}</CFOP><uCom>SC</uCom><qCom>{qtd}</qCom><vUnCom>{preco}</vUnCom>'
        f'<vProd>{vprod:.2f}</vProd></prod><imposto><ICMS><ICMS00><orig>0</orig><CST>00</CST><vBC>{vprod:.2f}</vBC>'
        f'<pICMS>18.00</pICMS><vICMS>{vicms}</vICMS></ICMS00></ICMS></imposto></det><total><ICMSTot>'
        f'<vBC>{vprod:.2f}</vBC><vICMS>{vicms}</vICMS><vFrete>0.00</vFrete><vSeg>0.00</vSeg><vOutro>0.00</vOutro>'
        f'<vNF>{vprod:.2f}</vNF></ICMSTot></total><transp><modFrete>9</modFrete></transp></infNFe></NFe>'
        '<protNFe versao="4.00"><infProt><cStat>100</cStat></infProt></protNFe></nfeProc>').encode()


def test_fila_de_xml_regra_amarracao_escrituracao_e_zip(client):
    chave, xml = _xml_fornecedor(5001)
    r = client.post("/api/fiscal/entradas-xml", files={"arquivo": ("nota.xml", xml, "application/xml")})
    assert r.status_code == 200, r.text
    e = r.json()["recebidas"][0]
    assert e["estado"] == "RECEBIDA" and e["pendencias"][0]["tipo"] == "REGRA" and e["valor"] == 300
    # duplicada é recusada
    assert client.post("/api/fiscal/entradas-xml", files={"arquivo": ("nota.xml", xml, "application/xml")}).status_code == 422
    tipo = _id(client, "/api/movimentos/tipos", "codigo", "1.2.01")
    cond = _id(client, "/api/cadastros/condicoes-pagamento", "codigo", "003")
    assert client.post("/api/fiscal/regras-entrada", json={
        "descricao": "Pedido de compra não é entrada", "tipo_movimento_id": _id(client, "/api/movimentos/tipos",
                                                                                 "codigo", "1.1.01")}).status_code == 422
    regra = client.post("/api/fiscal/regras-entrada", json={
        "descricao": "Beta: insumos", "parceiro_id": _id(client, "/api/cadastros/parceiros", "nome",
                                                         "Distribuidora Beta Ltda"),
        "cfop_origem": "5102", "tipo_movimento_id": tipo, "condicao_id": cond, "natureza_base_credito": "02"})
    assert regra.status_code == 200, regra.text
    e = client.post(f"/api/fiscal/entradas-xml/{e['id']}/classificar", json={}).json()
    assert e["classificacao"]["regra"] == "Beta: insumos"
    assert [p["tipo"] for p in e["pendencias"]] == ["PRODUTO"] and e["pendencias"][0]["codigo_fornecedor"] == "CIM-NOVO"
    assert client.post(f"/api/fiscal/entradas-xml/{e['id']}/escriturar").status_code == 422
    e = client.post(f"/api/fiscal/entradas-xml/{e['id']}/amarrar", json={
        "codigo_fornecedor": "CIM-NOVO", "produto_id": _id(client, "/api/cadastros/produtos", "codigo", "1001")}).json()
    assert e["estado"] == "CLASSIFICADA" and not e["pendencias"]
    r = client.post(f"/api/fiscal/entradas-xml/{e['id']}/escriturar")
    assert r.status_code == 200, r.text
    e = r.json()
    assert e["estado"] == "ESCRITURADA" and e["movimento_id"]
    mov = client.get(f"/api/movimentos/{e['movimento_id']}").json()
    assert mov["chave_acesso"] == chave and mov["status"] == "CONCLUIDO" and float(mov["valor_total"]) == 300
    # a natureza da base de crédito vem da regra
    cred = client.get(f"/api/fiscal/creditos?ano={HOJE.year}&mes={HOJE.month}").json()
    assert any(l["natureza"] == "02" and l["icms"] == 54 for l in cred["linhas"])

    # ZIP: uma nova (vai direto, regra já existe e amarração também), uma já escriturada, uma de outro destinatário
    _, nova = _xml_fornecedor(5002)
    _, outra = _xml_fornecedor(5003, dest="99888777000166")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("a/5002.xml", nova)
        z.writestr("b/5001.xml", xml)
        z.writestr("c/5003.xml", outra)
        z.writestr("leia-me.txt", "ignorar")
    r = client.post("/api/fiscal/entradas-xml", files={"arquivo": ("lote.zip", buf.getvalue(), "application/zip")})
    assert r.status_code == 200, r.text
    d = r.json()
    assert [x["estado"] for x in d["recebidas"]] == ["CLASSIFICADA"]
    motivos = " ".join(x["motivo"] for x in d["ignoradas"])
    assert len(d["ignoradas"]) == 2 and "já" in motivos and "não à filial" in motivos
    id_nova = d["recebidas"][0]["id"]
    assert client.post(f"/api/fiscal/entradas-xml/{id_nova}/rejeitar", json={"motivo": "x"}).status_code == 422
    rej = client.post(f"/api/fiscal/entradas-xml/{id_nova}/rejeitar", json={"motivo": "Mercadoria devolvida na portaria"})
    assert rej.json()["estado"] == "REJEITADA"
    assert client.post(f"/api/fiscal/entradas-xml/{id_nova}/reabrir").json()["estado"] == "CLASSIFICADA"
    fila = client.get("/api/fiscal/entradas-xml").json()
    assert fila["resumo"] == {"ESCRITURADA": 1, "CLASSIFICADA": 1}


def test_escrituracao_automatica_e_importacao_da_dfe(client):
    from app.database import SessionLocal
    from app.modules.fiscal.models import DocumentoRecebido
    tipo = _id(client, "/api/movimentos/tipos", "codigo", "1.2.01")
    cond = _id(client, "/api/cadastros/condicoes-pagamento", "codigo", "003")
    client.post("/api/fiscal/regras-entrada", json={"descricao": "Geral revenda", "tipo_movimento_id": tipo,
                                                    "condicao_id": cond, "escriturar_automatico": True})
    from app.modules.cadastros.models import ProdutoFornecedor
    chave, xml = _xml_fornecedor(6001, cprod="CIM-AUTO")
    with SessionLocal() as db:
        db.add(ProdutoFornecedor(parceiro_id=_id(client, "/api/cadastros/parceiros", "nome", "Distribuidora Beta Ltda"),
                                 codigo_fornecedor="CIM-AUTO", produto_id=_id(client, "/api/cadastros/produtos", "codigo", "1001")))
        db.add(DocumentoRecebido(filial_id=1, chave=chave, cnpj_emitente=BETA, nome_emitente="Distribuidora Beta Ltda",
                                 data_emissao=HOJE, valor=Decimal("300"), xml=xml.decode()))
        db.commit()
    d = client.post("/api/fiscal/entradas-xml/dfe").json()
    assert len(d["trazidas"]) == 1 and d["trazidas"][0]["estado"] == "ESCRITURADA"
    with SessionLocal() as db:
        rec = db.query(DocumentoRecebido).filter_by(chave=chave).one()
        assert rec.movimento_id is not None
    assert client.post("/api/fiscal/entradas-xml/dfe").json()["trazidas"] == []


# ---- obrigações acessórias ------------------------------------------------------------------------

def test_calendario_de_obrigacoes_entrega_e_malha(client):
    from datetime import timedelta
    r = client.post("/api/fiscal/obrigacoes-acessorias", json={"codigo": "efd-contrib", "descricao": "EFD-Contribuições",
                                                                "dia_vencimento": 10, "meses_apos": 2})
    assert r.status_code == 201, r.text
    efd = r.json()
    assert efd["codigo"] == "EFD-CONTRIB"
    assert client.post("/api/fiscal/obrigacoes-acessorias", json={"codigo": "ECD", "descricao": "ECD", "periodicidade": "ANUAL",
                                                                   "dia_vencimento": 31}).status_code == 422  # anual sem mês
    ecd = client.post("/api/fiscal/obrigacoes-acessorias", json={"codigo": "ECD", "descricao": "ECD", "periodicidade": "ANUAL",
                                                                  "dia_vencimento": 31, "mes_vencimento": 6, "meses_apos": 0}).json()
    gia = client.post("/api/fiscal/obrigacoes-acessorias", json={"codigo": "GIA", "descricao": "GIA mensal", "esfera": "ESTADUAL",
                                                                  "dia_vencimento": 1, "meses_apos": 0}).json()
    inicio, fim = HOJE - timedelta(days=60), HOJE + timedelta(days=400)
    cal = client.get(f"/api/fiscal/obrigacoes-acessorias/calendario?inicio={inicio}&fim={fim}").json()
    assert all(c["prazo"][8:] == "10" for c in cal if c["codigo"] == "EFD-CONTRIB")
    ecds = [c for c in cal if c["codigo"] == "ECD"]
    assert ecds and all(c["prazo"][5:] == "06-30" and c["competencia"].endswith("-12") for c in ecds)  # 31 vira 30 em junho
    vencida = next(c for c in cal if c["codigo"] == "GIA" and c["situacao"] == "VENCIDA")
    malha = client.get(f"/api/fiscal/malha?inicio={inicio}&fim={HOJE}").json()
    assert any(a["regra"] == "OBRIGACAO_NAO_ENTREGUE" and vencida["competencia"] in a["referencia"] for a in malha["achados"])
    r = client.post(f"/api/fiscal/obrigacoes-acessorias/{gia['id']}/entregas",
                    json={"competencia": vencida["competencia"], "entregue_em": str(HOJE), "recibo": "GIA-123"})
    assert r.status_code == 200, r.text
    cal = client.get(f"/api/fiscal/obrigacoes-acessorias/calendario?inicio={inicio}&fim={fim}").json()
    assert next(c for c in cal if c["codigo"] == "GIA" and c["competencia"] == vencida["competencia"])["situacao"] == "ENTREGUE_ATRASO"
    assert client.post(f"/api/fiscal/obrigacoes-acessorias/{ecd['id']}/entregas",
                       json={"competencia": f"{HOJE.year}-05", "entregue_em": str(HOJE)}).status_code == 422  # anual é dezembro
    assert client.post(f"/api/fiscal/obrigacoes-acessorias/{efd['id']}/entregas",
                       json={"competencia": f"{HOJE:%Y-%m}", "entregue_em": str(HOJE + timedelta(days=3))}).status_code == 422
