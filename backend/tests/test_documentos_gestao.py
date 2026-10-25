"""Modelos e geração, assinaturas com evidências, versões, temporalidade/descarte, pesquisa e repositório fiscal."""
import io
import zipfile
from datetime import date, datetime, timedelta
from hashlib import sha256

from pypdf import PdfReader
from sqlalchemy import select

from app.database import SessionLocal
from app.modules.documentos.models import TextoVersao, Versao
from app.modules.documentos.modelos import extenso_reais

HOJE = date.today()


def _outro_admin(client, email="revisor.doc@erp.local"):
    r = client.post("/api/usuarios", json={"nome": "Revisora Documental", "email": email, "senha": "Teste@1234",
                                           "admin": True, "trocar_senha": False})
    assert r.status_code == 201, r.text
    token = client.post("/api/auth/login", data={"username": email, "password": "Teste@1234"}).json()["access_token"]
    return r.json(), {"Authorization": f"Bearer {token}"}


def _doc(client, titulo="Contrato de prestação", reter=-1, **extra):
    r = client.post("/api/documentos", json={"titulo": titulo, "tipo": "Contrato", "area": "Jurídico",
                                             "reter_ate": str(HOJE + timedelta(days=reter)),
                                             "base_retencao": "Política interna de guarda", **extra})
    assert r.status_code == 201, r.text
    return r.json()


def _upload(client, doc, conteudo, nome="contrato.txt", categoria="OUTRO"):
    r = client.post(f"/api/documentos/{doc['id']}/versoes", data={"motivo": "Versão do contrato", "categoria": categoria},
                    files={"arquivo": (nome, conteudo, "text/plain")})
    assert r.status_code == 201, r.text
    return r.json()


def _modelo(client, **extra):
    dados = {"codigo": "RECIBO", "nome": "Recibo de pagamento", "documento_tipo": "RECIBO", "entidade_origem": "PARCEIRO",
             "tipo_saida": "PDF", "corpo": "Recebemos de {{ cliente }}, CPF/CNPJ {{ documento }}, a quantia de "
             "{{ valor }} referente a {{ referencia }}.\n\n{{ local_data }}",
             "variaveis": [{"nome": "cliente", "fonte_dado": "parceiro.nome", "formato": "MAIUSCULO"},
                           {"nome": "documento", "fonte_dado": "parceiro.cpf_cnpj", "formato": "CPF_CNPJ"},
                           {"nome": "valor", "fonte_dado": "MANUAL", "formato": "MOEDA_EXTENSO"},
                           {"nome": "referencia", "fonte_dado": "MANUAL"},
                           {"nome": "local_data", "fonte_dado": "sistema.cidade_data"}], **extra}
    r = client.post("/api/documentos/modelos", json=dados)
    assert r.status_code == 201, r.text
    return r.json()


def _acao(client, caminho, headers=None, **corpo):
    return client.post(f"/api/documentos/{caminho}", json=corpo or {"motivo": "Conferido pela área"}, headers=headers)


def test_extenso_em_reais():
    assert extenso_reais(1250.5) == "mil duzentos e cinquenta reais e cinquenta centavos"
    assert extenso_reais(1_000_000) == "um milhão de reais"
    assert extenso_reais(101) == "cento e um reais"


def test_modelo_aprovacao_segregada_geracao_pdf_e_lote(client):
    r = client.post("/api/documentos/modelos", json={
        "codigo": "X1", "nome": "Modelo com erro", "documento_tipo": "TERMO", "corpo": "Olá {{ nome }} e {{ outro }}",
        "variaveis": [{"nome": "nome", "fonte_dado": "MANUAL"}]})
    assert r.status_code == 422 and "não declarados: outro" in r.text
    m = _modelo(client)
    assert m["campos_de_mesclagem"] == ["cliente", "documento", "local_data", "referencia", "valor"]
    parceiro = client.get("/api/cadastros/parceiros").json()[0]
    gerar = {"modelo_id": m["id"], "origem_id": parceiro["id"], "valores": {"valor": "1250.50", "referencia": "serviços"}}
    r = client.post("/api/documentos/geracoes", json=gerar)
    assert r.status_code == 422 and "aprovada" in r.text
    assert _acao(client, f"modelos/{m['id']}/enviar").status_code == 200
    r = _acao(client, f"modelos/{m['id']}/decisao/aprovar")
    assert r.status_code == 422 and "outra pessoa" in r.text
    _, h = _outro_admin(client)
    m = _acao(client, f"modelos/{m['id']}/decisao/aprovar", headers=h).json()
    assert m["estado"] == "APROVADO" and m["revisao_aprovada"] == 1 and len(m["revisoes"]) == 1

    previa = client.post("/api/documentos/geracoes/previa", json=gerar).json()
    assert "mil duzentos e cinquenta reais e cinquenta centavos" in previa["texto"]
    assert previa["valores"]["cliente"] == parceiro["nome"].upper()
    r = client.post("/api/documentos/geracoes", json={**gerar, "valores": {"valor": "10"}})
    assert r.status_code == 422 and "referencia" in r.text
    g = client.post("/api/documentos/geracoes", json=gerar)
    assert g.status_code == 201, g.text
    g = g.json()
    assert g["resultado"] == "GERADO" and g["revisao"] == 1 and g["arquivo_nome"].endswith(".pdf")
    doc = client.get(f"/api/documentos/{g['documento_id']}").json()
    assert doc["versoes"][0]["sha256"] == g["sha256"] and doc["tipo"] == "RECIBO"
    pdf = client.get(f"/api/documentos/{doc['id']}/versoes/1/arquivo").content
    assert sha256(pdf).hexdigest() == g["sha256"]
    assert "RECEBEMOS" in "".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf)).pages).upper()

    # nova revisão não afeta a geração: segue a revisão aprovada
    assert _acao(client, f"modelos/{m['id']}/nova-revisao").json()["estado"] == "RASCUNHO"
    lote = client.post("/api/documentos/geracoes/lote", json={"modelo_id": m["id"], "valores": gerar["valores"],
                                                                     "origem_ids": [parceiro["id"], 999999]})
    assert lote.status_code == 201, lote.text
    assert [e["resultado"] for e in lote.json()] == ["GERADO", "ERRO"] and lote.json()[0]["revisao"] == 1
    assert len(client.get(f"/api/documentos/geracoes?lote={lote.json()[0]['lote']}").json()) == 2


def test_assinatura_sequencial_interna_e_externa_com_evidencias_e_verificacao(client):
    doc = _doc(client, reter=365)
    _upload(client, doc, b"Contrato assinado eletronicamente")
    me = client.get("/api/auth/me").json()["usuario"]
    base = {"documento_id": doc["id"], "titulo": "Contrato com fornecedor", "prazo": str(HOJE + timedelta(days=5)),
            "signatarios": [{"nome": me["nome"], "email": "admin@erp.local", "canal": "INTERNO", "usuario_id": me["id"]},
                            {"nome": "Maria Externa", "email": "maria@cliente.com", "canal": "LINK", "cpf": "52998224725"}]}
    r = client.post("/api/documentos/assinaturas", json={**base, "metodo_verificacao": "CERTIFICADO_ICP"})
    assert r.status_code == 422 and "internos" in r.text
    env = client.post("/api/documentos/assinaturas", json={**base, "metodo_verificacao": "LINK_CPF"})
    assert env.status_code == 201, env.text
    env = env.json()
    r = client.post(f"/api/documentos/assinaturas/{env['id']}/enviar")
    assert r.status_code == 200, r.text
    token = r.json()["links"][0]["token"]
    codigo = r.json()["envelope"]["codigo_verificacao"]
    publico = client.get(f"/api/publico/assinaturas/{token}").json()
    assert publico["sua_vez"] is False and publico["exige_cpf"]
    r = client.post(f"/api/publico/assinaturas/{token}/assinar", json={"nome": "Maria Externa", "cpf": "529.982.247-25", "aceite": True})
    assert r.status_code == 422 and "anteriores" in r.text
    r = client.post(f"/api/documentos/assinaturas/{env['id']}/assinar")
    assert r.status_code == 200, r.text
    assert r.json()["signatarios"][0]["estado"] == "ASSINADO" and r.json()["signatarios"][0]["hash_documento"] == env["sha256"]
    r = client.post(f"/api/publico/assinaturas/{token}/assinar", json={"nome": "Maria Externa", "cpf": "111.444.777-35", "aceite": True})
    assert r.status_code == 422 and "CPF" in r.text
    assert client.get(f"/api/publico/assinaturas/{token}/documento").content == b"Contrato assinado eletronicamente"
    r = client.post(f"/api/publico/assinaturas/{token}/assinar", json={"nome": "maria  externa", "cpf": "52998224725", "aceite": True})
    assert r.status_code == 200, r.text
    final = client.get(f"/api/documentos/assinaturas/{env['id']}").json()
    assert final["estado"] == "CONCLUIDO" and final["manifesto_sha256"]
    externo = final["signatarios"][1]
    assert externo["metodo"] == "LINK_CPF" and externo["ip"] and externo["data"]
    manifesto = client.get(f"/api/documentos/assinaturas/{env['id']}/manifesto")
    assert manifesto.headers["X-Content-SHA256"] == sha256(manifesto.content).hexdigest()
    v = client.get(f"/api/publico/verificacao/{codigo}?sha256={env['sha256']}").json()
    assert v["estado"] == "CONCLUIDO" and v["confere"] is True and v["signatarios"][1]["email"] == "ma***@cliente.com"
    assert client.get(f"/api/publico/verificacao/{codigo}?sha256={'0' * 64}").json()["confere"] is False
    assert client.get("/api/publico/verificacao/XXXX").status_code == 404
    assert client.post(f"/api/documentos/assinaturas/{env['id']}/cancelar", json={"motivo": "Tarde demais"}).status_code == 422


def test_assinatura_com_certificado_icp_da_filial(client):
    from tests.test_certificados import _enviar, _pfx
    assert _enviar(client, _pfx()).status_code == 201
    doc = _doc(client, reter=365)
    _upload(client, doc, b"Ata assinada com e-CNPJ")
    me = client.get("/api/auth/me").json()["usuario"]
    env = client.post("/api/documentos/assinaturas", json={
        "documento_id": doc["id"], "titulo": "Ata", "prazo": str(HOJE), "metodo_verificacao": "CERTIFICADO_ICP",
        "signatarios": [{"nome": me["nome"], "email": "admin@erp.local", "usuario_id": me["id"]}]}).json()
    client.post(f"/api/documentos/assinaturas/{env['id']}/enviar")
    r = client.post(f"/api/documentos/assinaturas/{env['id']}/assinar")
    assert r.status_code == 200, r.text
    s = r.json()["signatarios"][0]
    assert r.json()["estado"] == "CONCLUIDO" and s["metodo"] == "CERTIFICADO_ICP"
    assert s["certificado"]["cnpj"] == "11222333000181" and s["assinatura_cms"]
    p7s = client.get(f"/api/documentos/assinaturas/{env['id']}/signatarios/{s['id']}/p7s")
    assert p7s.status_code == 200 and p7s.content[:1] == b"\x30"  # DER


def test_versoes_comparacao_restauracao_e_categoria(client):
    doc = _doc(client, reter=365)
    _upload(client, doc, b"Clausula 1: prazo de 30 dias\nClausula 2: multa de 2%")
    _upload(client, doc, b"Clausula 1: prazo de 45 dias\nClausula 2: multa de 2%", categoria="CORRECAO")
    c = client.get(f"/api/documentos/{doc['id']}/versoes/comparar?de=1&para=2").json()
    assert c["comparavel"] and c["categoria_motivo"] == "CORRECAO" and c["hash_antes"] != c["hash_depois"]
    assert c["diferencas"][0]["anterior"] == "Clausula 1: prazo de 30 dias" and "45" in c["diferencas"][0]["novo"]
    assert client.get(f"/api/documentos/{doc['id']}/versoes/comparar?de=2&para=2").status_code == 422
    r = client.post(f"/api/documentos/{doc['id']}/versoes/1/restaurar", json={"motivo": "Volta ao texto anterior"})
    assert r.status_code == 201 and r.json()["numero"] == 3
    versoes = client.get(f"/api/documentos/versoes?documento_id={doc['id']}").json()
    assert versoes[0]["hash_depois"] == versoes[2]["hash_depois"] and versoes[0]["hash_antes"] == versoes[1]["hash_depois"]
    assert versoes[0]["categoria_motivo"] == "RESTAURACAO"
    r = client.post(f"/api/documentos/{doc['id']}/versoes/3/restaurar", json={"motivo": "Sem efeito algum"})
    assert r.status_code == 422


def test_temporalidade_classe_e_descarte_em_lote_com_termo(client):
    r = client.post("/api/documentos/temporalidade/classes", json={"codigo": "FIS", "nome": "Fiscal", "prazo_anos": 3,
                                                                   "base_legal": "CTN art. 173", "fiscal": True})
    assert r.status_code == 422 and "5 anos" in r.text
    classe = client.post("/api/documentos/temporalidade/classes", json={
        "codigo": "CTR", "nome": "Contratos", "prazo_anos": 10, "base_legal": "Código Civil art. 205"}).json()
    vinculado = _doc(client, titulo="Contrato antigo")
    r = client.put(f"/api/documentos/{vinculado['id']}/classe", json={"classe_id": classe["id"], "motivo": "Classificação"})
    assert r.status_code == 200 and r.json()["reter_ate"].startswith(str(HOJE.year + 10))
    assert client.get(f"/api/documentos/temporalidade/painel?classe_id={classe['id']}").json()[0]["estado_retencao"] == "EM_GUARDA"

    _, h = _outro_admin(client)
    docs = []
    for i in range(2):
        d = _doc(client, titulo=f"Proposta vencida {i}")
        _upload(client, d, f"proposta {i}".encode())
        _acao(client, f"{d['id']}/revisar")
        _acao(client, f"{d['id']}/decisao/publicar", headers=h)
        assert _acao(client, f"{d['id']}/gestao/arquivar").json()["estado"] == "ARQUIVADO"
        docs.append(d)
    assert client.get("/api/documentos/temporalidade/painel?situacao=ELEGIVEL").json()[0]["estado_retencao"] == "ELEGIVEL"
    r = client.post("/api/documentos/temporalidade/descartes", json={"documentos": [vinculado["id"]],
                                                                     "justificativa": "Limpeza do acervo vencido"})
    assert r.status_code == 422 and "RASCUNHO" in r.text
    lote = client.post("/api/documentos/temporalidade/descartes", json={
        "documentos": [d["id"] for d in docs], "justificativa": "Propostas vencidas sem contrato"}).json()
    assert lote["numero"].startswith("DESC-") and len(lote["itens"]) == 2
    assert client.post("/api/documentos/temporalidade/descartes", json={
        "documentos": [docs[0]["id"]], "justificativa": "Duplicado no outro lote"}).status_code == 422
    assert _acao(client, f"temporalidade/descartes/{lote['id']}/enviar", parecer="Para aprovação").status_code == 200
    r = _acao(client, f"temporalidade/descartes/{lote['id']}/decisao/aprovar", parecer="Aprovo")
    assert r.status_code == 422 and "outra pessoa" in r.text
    # legal hold aplicado depois do pedido barra a execução
    client.put(f"/api/documentos/{docs[1]['id']}/retencao", json={"reter_ate": docs[1]["reter_ate"],
               "base_retencao": "Investigação", "legal_hold": True, "motivo": "Preservar evidência"})
    r = _acao(client, f"temporalidade/descartes/{lote['id']}/decisao/aprovar", headers=h, parecer="Aprovo")
    assert r.status_code == 422 and "legal hold" in r.text
    client.put(f"/api/documentos/{docs[1]['id']}/retencao", json={"reter_ate": docs[1]["reter_ate"],
               "base_retencao": "Investigação encerrada", "legal_hold": False, "motivo": "Hold encerrado"})
    r = _acao(client, f"temporalidade/descartes/{lote['id']}/decisao/aprovar", headers=h, parecer="Aprovo o descarte")
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "EXECUTADO" and r.json()["termo_sha256"]
    termo = client.get(f"/api/documentos/temporalidade/descartes/{lote['id']}/termo")
    assert sha256(termo.content).hexdigest() == r.json()["termo_sha256"]
    assert client.get(f"/api/documentos/{docs[0]['id']}").json()["estado"] == "DESCARTADO"
    with SessionLocal() as db:
        assert db.scalar(select(Versao.conteudo).where(Versao.documento_id == docs[0]["id"])) is None
        assert not db.scalars(select(TextoVersao).where(TextoVersao.documento_id == docs[0]["id"])).all()


def test_pesquisa_por_conteudo_e_trilha_com_acesso_negado(client):
    doc = _doc(client, titulo="Política de viagens", reter=365)
    _upload(client, doc, b"Reembolso de quilometragem limitado a 300 km por viagem")
    outro = _doc(client, titulo="Manual de compras", reter=365)
    _upload(client, outro, b"Cotacao com tres fornecedores")
    r = client.get("/api/documentos/pesquisa?texto=quilometragem").json()
    assert [d["id"] for d in r] == [doc["id"]] and "quilometragem" in r[0]["trecho"]
    assert client.get("/api/documentos/pesquisa?q=compras").json()[0]["id"] == outro["id"]
    client.get(f"/api/documentos/{doc['id']}/versoes/1/arquivo")
    perfil = client.post("/api/perfis", json={"sistema": "GLOBAIS", "codigo": "LEITOR_DOC", "nome": "Leitor",
                                              "permissoes": [{"recurso": "DOC_DOCUMENTOS", "acoes": ["consultar", "baixar"]}]}).json()
    u = client.post("/api/usuarios", json={"nome": "Leitor Doc", "email": "leitor.doc@erp.local", "senha": "Xz7@qwop9",
                                           "admin": False, "trocar_senha": False}).json()
    coligada = client.get("/api/auth/me").json()["coligada"]["id"]
    client.put(f"/api/usuarios/{u['id']}/acessos", json={"acessos": [{"coligada_id": coligada, "sistema": "GLOBAIS",
               "perfil_id": perfil["id"], "supervisor": False}], "filiais": []})
    token = client.post("/api/auth/login", data={"username": "leitor.doc@erp.local", "password": "Xz7@qwop9"}).json()
    assert client.get(f"/api/documentos/{doc['id']}/versoes/1/arquivo",
                      headers={"Authorization": f"Bearer {token['access_token']}"}).status_code == 404
    trilha = client.get(f"/api/documentos/auditoria/trilha?documento_id={doc['id']}").json()
    assert {(t["operacao"], t["resultado"]) for t in trilha} >= {("DOWNLOAD", "PERMITIDO"), ("DOWNLOAD", "NEGADO")}
    negado = next(t for t in trilha if t["resultado"] == "NEGADO")
    assert negado["usuario_id"] == u["id"] and negado["download"]
    assert client.get("/api/documentos/auditoria/trilha?recurso=PESQUISA").json()[0]["operacao"] == "PESQUISA"


def test_upload_em_lote_por_zip(client):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("pasta/nota1.txt", "primeiro anexo")
        z.writestr("foto.png", b"\x89PNG fake")
        z.writestr("virus.exe", b"MZ")
    r = client.post("/api/documentos/lote", data={"tipo": "Anexo", "reter_ate": str(HOJE + timedelta(days=30)),
                                                   "base_retencao": "Carga inicial do acervo"},
                    files={"arquivo": ("anexos.zip", buf.getvalue(), "application/zip")})
    assert r.status_code == 201, r.text
    assert sorted(c["nome"] for c in r.json()["criados"]) == ["foto.png", "nota1.txt"]
    assert r.json()["recusados"][0]["nome"] == "virus.exe"
    r = client.post("/api/documentos/lote", data={"tipo": "Anexo", "reter_ate": str(HOJE), "base_retencao": "Carga inicial"},
                    files={"arquivo": ("anexos.zip", b"nao e zip", "application/zip")})
    assert r.status_code == 422 and "ZIP" in r.text


def test_repositorio_fiscal_indexa_xml_e_eventos_com_guarda(client):
    from app.modules.fiscal.models import DocumentoRecebido, EventoNFe
    chave = "35" + "2610" + "12345678000195" + "55" + "001" + "000000123" + "1" + "00000001" + "0"
    with SessionLocal() as db:
        d = DocumentoRecebido(filial_id=1, chave=chave, origem="XML", cnpj_emitente="12345678000195",
                              nome_emitente="Distribuidora Beta Ltda", data_emissao=date(2021, 3, 10), valor=1500,
                              situacao_sefaz="AUTORIZADA", xml="<nfeProc><NFe>teste</NFe></nfeProc>")
        db.add(d)
        db.add(EventoNFe(filial_id=1, chave=chave, tipo_evento="210210", descricao="Ciência da operação",
                         protocolo="135210000000001", data_registro=datetime(2021, 3, 11, 10, 0), xml="<evento/>"))
        db.commit()
        doc_id = d.id
    lista = client.get(f"/api/documentos/fiscal?chave={chave}").json()
    assert len(lista) == 1 and lista[0]["tipo"] == "NFE_RECEBIDA" and lista[0]["guarda_ate"] == "2026-12-31"
    assert lista[0]["em_guarda_obrigatoria"] == (HOJE <= date(2026, 12, 31))
    assert client.get("/api/documentos/fiscal?cnpj=12.345.678/0001-95&tipo=NFE_RECEBIDA").json()[0]["id"] == doc_id
    assert client.get("/api/documentos/fiscal?inicio=2022-01-01&tipo=NFE_RECEBIDA").json() == []
    det = client.get(f"/api/documentos/fiscal/NFE_RECEBIDA/{doc_id}").json()
    assert det["eventos"][0]["protocolo"] == "135210000000001"
    xml = client.get(f"/api/documentos/fiscal/NFE_RECEBIDA/{doc_id}/xml")
    assert xml.content == b"<nfeProc><NFe>teste</NFe></nfeProc>" and xml.headers["X-Content-SHA256"] == det["xml_sha256"]
    ev = client.get(f"/api/documentos/fiscal/NFE_RECEBIDA/{doc_id}/eventos/{det['eventos'][0]['id']}/xml")
    assert ev.content == b"<evento/>"
    r = client.get(f"/api/documentos/fiscal/NFE_RECEBIDA/{doc_id}/pdf")
    assert r.status_code == 422 and "XML" in r.text
    assert client.get("/api/documentos/fiscal?tipo=XYZ").status_code == 422
    assert client.get(f"/api/documentos/fiscal/NFE_RECEBIDA/{doc_id}", headers={"X-Filial-Id": "999999"}).status_code == 403
    ops = [t["operacao"] for t in client.get("/api/documentos/auditoria/trilha?recurso=FISCAL").json()]
    assert "DOWNLOAD_XML" in ops and "CONSULTA" in ops
