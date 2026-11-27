"""V10 pacote E — documentos: duplicidade, classificação sugerida, vínculo/QR, ciência, publicação e prazos."""
from datetime import date, timedelta
from hashlib import sha256

from test_documentos import acao, criar, publicado, upload, usuario

from app import agendador
from app.database import SessionLocal
from app.modules.documentos.models import Envelope


def test_duplicidade_por_hash_avisa_e_nao_revela_o_que_o_usuario_nao_ve(client):
    a = criar(client, titulo="Original")
    assert upload(client, a, b"mesmo conteudo").status_code == 201
    b = criar(client, titulo="Outro")
    assert upload(client, b, b"mesmo conteudo").status_code == 201
    eventos = client.get(f"/api/documentos/{b['id']}").json()
    assert "DUPLICATA_DETECTADA" in str(eventos)
    sha = sha256(b"mesmo conteudo").hexdigest()
    r = client.post("/api/documentos-v10/duplicidade", json={"sha256": sha}).json()
    assert r["duplicado"] and len(r["documentos"]) == 2
    _, h = usuario(client, "SEMACL")
    r2 = client.post("/api/documentos-v10/duplicidade", json={"sha256": sha}, headers=h).json()
    assert r2["duplicado"] and r2["documentos"] == [] and r2["ocultos"] == 2
    # vincular em vez de copiar: admin vê, sem ACL recebe "COPIAR"
    v = client.post("/api/documentos-v10/vincular-existente?entidade=CHAMADO&entidade_id=1", json={"sha256": sha})
    assert v.json()["acao"] == "VINCULADO"
    v2 = client.post("/api/documentos-v10/vincular-existente?entidade=CHAMADO&entidade_id=2", json={"sha256": sha},
                     headers=h)
    assert v2.json() == {"vinculado": False, "documento_id": None, "acao": "COPIAR"}


def test_classificacao_sugerida_confirmacao_e_fila(client):
    assert client.post("/api/documentos-v10/regras-classificacao", json={}).status_code == 422
    assert client.post("/api/documentos-v10/regras-classificacao",
                       json={"padrao_nome": "NF_", "tipo_sugerido": "Fiscal"}).status_code == 201
    assert client.post("/api/documentos-v10/sugestao", json={"nome": "NF_123.pdf"}).json()["tipo_sugerido"] == "Fiscal"
    d = criar(client)
    upload(client, d, b"x1", nome="NF_123.txt")
    sem = criar(client, titulo="Sem regra")
    upload(client, sem, b"x2", nome="qualquer.txt")
    fila = client.get("/api/documentos-v10/a-classificar").json()
    assert [f["id"] for f in fila] == [sem["id"]]
    assert client.post(f"/api/documentos-v10/{d['id']}/confirmar-tipo", json={}).json()["tipo"] == "Fiscal"
    assert client.post(f"/api/documentos-v10/{sem['id']}/confirmar-tipo", json={}).status_code == 422


def test_qr_abre_vigente_registra_ciencia_e_revogada_avisa(client):
    doc, h = publicado(client)
    vin = client.post("/api/documentos-v10/vinculos", json={"documento_id": doc["id"], "entidade": "EQUIPAMENTO",
                                                           "entidade_id": 9, "etapa": "limpeza"})
    assert vin.status_code == 201, vin.text
    cod = vin.json()["codigo"]
    r = client.get(f"/api/p/{cod}").json()
    assert r["vigente"] and r["versao"] == 1
    assert client.get("/api/documentos-v10/vigente", params={"entidade": "EQUIPAMENTO", "entidade_id": 9}).json()
    assert client.post(f"/api/p/{cod}/feedback", json={"mensagem": "Passo 3 confuso"}).status_code == 201
    assert client.get("/api/p/INEXISTENTE").status_code == 404
    assert acao(client, doc, "gestao/arquivar").status_code == 200
    r = client.get(f"/api/p/{cod}").json()
    assert r["vigente"] is False and "substituído" in r["mensagem"]
    assert client.get("/api/documentos-v10/vigente", params={"entidade": "EQUIPAMENTO", "entidade_id": 9}).json() == []


def test_publicacao_avisa_uma_vez_exige_ciencia_por_versao_e_envelope_bloqueia(client):
    doc = criar(client)
    upload(client, doc)
    u, h = usuario(client)
    client.put(f"/api/documentos/{doc['id']}/acessos", json={"usuario_id": u["id"], "papel": "REVISOR"})
    client.put(f"/api/documentos-v10/{doc['id']}/exige-ciencia?valor=true")
    acao(client, doc, "revisar")
    assert acao(client, doc, "decisao/publicar", headers=h).status_code == 200
    assert client.get(f"/api/documentos-v10/{doc['id']}/ciencia").json()["pendentes"]
    assert client.post(f"/api/documentos-v10/{doc['id']}/ciencia").json()["registrada"] is True
    assert client.post(f"/api/documentos-v10/{doc['id']}/ciencia").json()["registrada"] is False
    # nova versão: a ciência é por versão
    upload(client, doc, b"versao 2")
    acao(client, doc, "revisar")
    with SessionLocal() as db:  # envelope em andamento da versão anterior bloqueia a publicação
        from app.modules.documentos.models import Documento
        d = db.get(Documento, doc["id"])
        db.add(Envelope(coligada_id=d.coligada_id, filial_id=d.filial_id, documento_id=d.id, versao=1,
                        nome_arquivo="a.txt", sha256="0" * 64, titulo="Env", prazo=date.today() + timedelta(days=5),
                        estado="EM_ASSINATURA", criado_por=d.proprietario_id))
        db.commit()
    r = acao(client, doc, "decisao/publicar", headers=h)
    assert r.status_code == 422 and "assinatura em andamento" in r.text


def test_rotina_expira_envelope_vencido_e_nao_repete(client):
    doc = criar(client)
    upload(client, doc)
    with SessionLocal() as db:
        from app.modules.documentos.models import Documento
        d = db.get(Documento, doc["id"])
        db.add(Envelope(coligada_id=d.coligada_id, filial_id=d.filial_id, documento_id=d.id, versao=1,
                        nome_arquivo="a.txt", sha256="0" * 64, titulo="Env", prazo=date.today() - timedelta(days=1),
                        estado="EM_ASSINATURA", criado_por=d.proprietario_id))
        db.commit()
    r = agendador.executar("assinaturas_prazos")
    assert r["sucesso"] and "1 envelope" in r["resultado"], r
    with SessionLocal() as db:
        assert db.query(Envelope).one().estado == "EXPIRADO"
    assert agendador.executar("assinaturas_prazos")["resultado"] == "já executada hoje"


def test_dossie_lista_lancamentos_e_os_sem_comprovante(client):
    comp = f"{date.today():%Y-%m}"
    caixa = next(c["id"] for c in client.get("/api/contabil/contas").json() if c["codigo"] == "1.1.01.001")
    capital = next(c["id"] for c in client.get("/api/contabil/contas").json() if c["codigo"] == "3.1.01")
    lanc = client.post("/api/contabil/lancamentos", json={
        "data": str(date.today()), "historico": "Aporte", "partidas": [
            {"conta_id": caixa, "tipo": "D", "valor": 10}, {"conta_id": capital, "tipo": "C", "valor": 10}]})
    assert lanc.status_code in (200, 201), lanc.text
    lid = lanc.json()["id"]
    d = client.get(f"/api/contabil/fechamento/{comp}/dossie").json()
    assert d["sem_comprovante"] >= 1
    doc = criar(client)
    client.put(f"/api/documentos-v10/{doc['id']}/origem", json={"entidade_origem": "lancamento", "registro_id": lid})
    d2 = client.get(f"/api/contabil/fechamento/{comp}/dossie").json()
    item = next(i for i in d2["itens"] if i["lancamento_id"] == lid)
    assert item["documentos"] and item["sem_comprovante"] is False
    assert client.get("/api/contabil/fechamento/2026-13/dossie").status_code == 422


def test_regras_de_classificacao_listam_e_desativam(client):
    r = client.post("/api/documentos-v10/regras-classificacao", json={"padrao_nome": "BOLETO", "tipo_sugerido": "Financeiro"})
    assert r.status_code == 201
    regras = client.get("/api/documentos-v10/regras-classificacao").json()
    assert any(x["id"] == r.json()["id"] and x["ativa"] for x in regras)
    assert client.put(f"/api/documentos-v10/regras-classificacao/{r.json()['id']}/ativa?valor=false").json()["ativa"] is False
    assert client.put("/api/documentos-v10/regras-classificacao/999999/ativa?valor=false").status_code == 404
    assert client.post("/api/documentos-v10/sugestao", json={"nome": "BOLETO_1.pdf"}).json()["a_classificar"] is True
