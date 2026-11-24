"""claude-2 — Studio: importação do pacote do Promob (listagem do pedido + desenhos das peças especiais). Pacote
sintético com a mesma estrutura dos reais (sem dados de cliente). Arquivo hostil (DOCTYPE/ENTITY) é recusado."""
import io
import uuid
import zipfile

S = "/api/studio"

LISTAGEM = """<LISTING LIBRARYVERSION="1261" LIBRARYREVISION="2026" VERSION="5.60.47" SYSTEMREVISION="11/08/2026 14:23:07" ORDERNUMBER="999" TOTALPRICE="1.234,50" >
<ITEMS>
<ITEM DESCRIPTION="Fonte 24V 75W" REFERENCE="81461" WIDTH="240" HEIGHT="16" DEPTH="75" QUANTITY="1" UNIT="un" CATEGORY="COMPLEMENTOS" AMBIENTE="Projeto - BANHEIRO TESTE" TABLEPRICE="178,27" ORDERPRICE="195,24" BUDGETPRICE="805,20" GUID="g1" ></ITEM>
</ITEMS>
<ITEMS>
<ITEM DESCRIPTION="Armario Giro Superior" REFERENCE="9100" WIDTH="350" HEIGHT="1000" DEPTH="150" QUANTITY="1" UNIT="un" CATEGORY="LINHA COZINHA" AMBIENTE="Projeto - BANHEIRO TESTE" TABLEPRICE="100,00" ORDERPRICE="110,00" BUDGETPRICE="429,30" GUID="g2" >
<REFERENCES><COMPLETE REFERENCE="9100"/><CARAC_COR_PADRAO REFERENCE="BNE"/><DOBRADICA REFERENCE="BLUM"/></REFERENCES>
<ITEMS>
<ITEM DESCRIPTION="Costa Armario" REFERENCE="910511-BNE" WIDTH="321" HEIGHT="972" DEPTH="12" QUANTITY="0.313" UNIT="m²" CATEGORY="Armario Giro Superior" TABLEPRICE="10,00" ORDERPRICE="11,00" BUDGETPRICE="0" GUID="g3" ></ITEM>
<ITEM DESCRIPTION="Prateleira 22 mm" REFERENCE="910550-BNE" WIDTH="313" HEIGHT="22" DEPTH="90" QUANTITY="0.029" UNIT="m²" CATEGORY="Armario Giro Superior" GUID="g4" ></ITEM>
</ITEMS>
</ITEM>
</ITEMS>
</LISTING>"""

DXF = "\n".join(["0", "SECTION", "2", "ENTITIES", "0", "LINE", "8", "Shape", "10", "0", "20", "0", "11", "1400", "21", "0",
                 "0", "TEXT", "8", "Dimensions", "10", "700", "20", "300", "40", "60", "1", "1400",
                 "0", "POLYLINE", "8", "Shape", "66", "1", "0", "VERTEX", "8", "Shape", "10", "0", "20", "0", "0", "VERTEX", "8", "Shape",
                 "10", "1400", "20", "175", "0", "SEQEND", "0", "ENDSEC", "0", "EOF"])


def _pacote(xml=LISTAGEM) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("8. BANHEIRO TESTE Conferido.xml", xml)
        z.writestr("1ddc1f49.dxf", DXF)
        z.writestr("8. BANHEIRO TESTE.promob", b"PK")
    return b.getvalue()


def test_importar_pacote_promob_na_cena_e_fora_da_lista_de_corte(client, tmp_path, monkeypatch):
    monkeypatch.setenv("STUDIO_ARQUIVOS_DIR", str(tmp_path))
    p = client.post(f"{S}/projetos", json={"nome": "Banheiro", "cliente_provisorio": "Cliente"}).json()
    r = client.post(f"{S}/projetos/{p['id']}/promob", files={"arquivo": ("8. BANHEIRO TESTE Conferido.pct", _pacote(), "application/zip")})
    assert r.status_code == 201, r.text
    d = r.json()
    assert d["ambiente"] == "BANHEIRO TESTE" and d["numero_pedido"] == "999" and d["total_listagem"] == 1234.5
    assert d["total_orcamento"] == 1234.5 and d["total_pedido"] == 316.24 and d["dados"]["contagem"] == {"itens": 4, "modulos": 1, "complementos": 1}
    arm = d["dados"]["grupos"][1][0]
    assert arm["largura"] == 350 and arm["caracteristicas"] == {"CARAC_COR_PADRAO": "BNE", "DOBRADICA": "BLUM"}
    assert [f["descricao"] for f in arm["filhos"]] == ["Costa Armario", "Prateleira 22 mm"] and arm["filhos"][0]["quantidade"] == 0.313
    des = d["desenhos"][0]
    assert des["caixa"] == [0.0, 0.0, 1400.0, 300.0] and des["cotas_principais"] == ["1400"] and len(des["polilinhas"][0]["p"]) == 2
    assert [x["id"] for x in client.get(f"{S}/projetos/{p['id']}/promob").json()] == [d["id"]]
    assert client.get(f"{S}/promob/{d['id']}").json()["dados"]["grupos"][0][0]["preco_orcamento"] == 805.2
    # arquivo hostil e arquivo que não é do Promob
    hostil = '<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]><LISTING><ITEMS><ITEM DESCRIPTION="&a;"/></ITEMS></LISTING>'
    assert client.post(f"{S}/projetos/{p['id']}/promob", files={"arquivo": ("x.xml", hostil.encode(), "text/xml")}).status_code == 422
    assert client.post(f"{S}/projetos/{p['id']}/promob", files={"arquivo": ("x.xml", b"<OUTRO/>", "text/xml")}).status_code == 422
    # módulo posto na cena com a origem do Promob: a engenharia lista como "da fábrica", não na lista de corte
    rev = p["revisao_atual"]["id"]
    pav = next(n for n in client.get(f"{S}/revisoes/{rev}/cena").json()["nos"] if n["tipo"] == "PAVIMENTO")["chave"]

    def cmd(v, tipo, dados):
        return client.post(f"{S}/revisoes/{rev}/comandos", json={"comando_id": uuid.uuid4().hex, "tipo": tipo, "dados": dados, "versao_base": v})
    sala = cmd(1, "no.criar", {"tipo": "AMBIENTE", "pai": pav, "nome": "Banheiro", "propriedades": {"contorno_mm": [[0, 0], [3000, 0], [3000, 2500], [0, 2500]]}}).json()["chave"]
    r = cmd(2, "no.criar", {"tipo": "OBJETO", "pai": sala, "nome": "Armario Giro Superior · 9100", "modelo": "generico:ARMARIO", "posicao_mm": [500, 100, 1450],
                            "dimensoes_mm": [350, 150, 1000], "propriedades": {"origem_promob": {"referencia": "9100", "guid": "g2", "listagem": d["id"]}}})
    assert r.status_code == 200, r.text
    e = client.get(f"{S}/revisoes/{rev}/engenharia").json()
    assert e["moveis"] == [] and e["fabrica"][0]["referencia"] == "9100"
