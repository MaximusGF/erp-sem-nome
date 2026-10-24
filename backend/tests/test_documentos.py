"""Jornadas documentais reais: bytes/hash, revisão independente, acesso e descarte."""
from datetime import date, timedelta
from hashlib import sha256

import pytest
from sqlalchemy import select, update

from app.database import SessionLocal
from app.modules.documentos.models import Versao
from app.modules.seguranca.models import AuditoriaAlteracao


def criar(client, **extra):
    dados = {"titulo": "Procedimento de compras", "tipo": "Procedimento", "area": "Suprimentos",
             "classificacao": "RESTRITO", "tags": "compras,manual", "reter_ate": str(date.today() - timedelta(days=1)),
             "base_retencao": "Política interna aprovada", **extra}
    r = client.post("/api/documentos", json=dados)
    assert r.status_code == 201, r.text
    return r.json()


def upload(client, doc, conteudo=b"procedimento versao 1", nome="manual.txt", **kwargs):
    return client.post(f"/api/documentos/{doc['id']}/versoes", data={"motivo": "Revisão do procedimento"},
                       files={"arquivo": (nome, conteudo, "text/plain")}, **kwargs)


def acao(client, doc, caminho, **kwargs):
    return client.post(f"/api/documentos/{doc['id']}/{caminho}", json={"motivo": "Conferência realizada"}, **kwargs)


def usuario(client, codigo="REVISOR", acoes=None):
    acoes = acoes or ["consultar", "baixar", "alterar", "aprovar"]
    perfil = client.post("/api/perfis", json={"sistema": "GLOBAIS", "codigo": codigo, "nome": codigo,
        "permissoes": [{"recurso": "DOC_DOCUMENTOS", "acoes": acoes}]}).json()
    u = client.post("/api/usuarios", json={"nome": "Pessoa " + codigo, "email": f"{codigo.lower()}@erp.local",
        "senha": "Xz7@qwop9", "admin": False, "trocar_senha": False}).json()
    assert "id" in u and "id" in perfil, (u, perfil)
    coligada = client.get("/api/auth/me").json()["coligada"]["id"]
    r = client.put(f"/api/usuarios/{u['id']}/acessos", json={"acessos": [
        {"coligada_id": coligada, "sistema": "GLOBAIS", "perfil_id": perfil["id"], "supervisor": False}], "filiais": []})
    assert r.status_code == 200, r.text
    token = client.post("/api/auth/login", data={"username": u["email"], "password": "Xz7@qwop9"}).json()
    return u, {"Authorization": f"Bearer {token['access_token']}"}


def publicado(client, **extra):
    doc = criar(client, **extra)
    assert upload(client, doc).status_code == 201
    u, h = usuario(client)
    r = client.put(f"/api/documentos/{doc['id']}/acessos", json={"usuario_id": u["id"], "papel": "REVISOR"})
    assert r.status_code == 200, r.text
    assert acao(client, doc, "revisar").status_code == 200
    r = acao(client, doc, "decisao/publicar", headers=h)
    assert r.status_code == 200, r.text
    return r.json(), h


def test_biblioteca_upload_revisao_e_download_com_hash(client):
    doc = criar(client)
    assert client.get("/api/documentos?q=manual").json()[0]["id"] == doc["id"]
    assert acao(client, doc, "revisar").status_code == 422
    r = upload(client, doc)
    assert r.status_code == 201, r.text
    v = r.json()["versoes"][0]
    assert v["sha256"] == sha256(b"procedimento versao 1").hexdigest()
    assert "conteudo" not in v and v["numero"] == 1
    assert acao(client, doc, "revisar").status_code == 200
    r = acao(client, doc, "decisao/publicar")
    assert r.status_code == 422 and "outra pessoa" in r.text
    d = client.get(f"/api/documentos/{doc['id']}/versoes/1/arquivo")
    assert d.content == b"procedimento versao 1" and d.headers["X-Content-SHA256"] == v["sha256"]
    assert "attachment" in d.headers["content-disposition"]
    assert client.get(f"/api/documentos/{doc['id']}").json()["eventos"][1]["acao"] == "DOWNLOAD"


def test_versao_publicada_preservada_enquanto_nova_revisao(client):
    doc, h = publicado(client)
    assert doc["versao_publicada"] == 1
    duplicate = upload(client, doc)
    assert duplicate.status_code == 422 and "idêntico" in duplicate.text
    r = upload(client, doc, b"procedimento versao 2")
    assert r.status_code == 201 and r.json()["versao_atual"] == 2
    assert r.json()["versao_publicada"] == 1 and r.json()["estado"] == "RASCUNHO"
    assert acao(client, doc, "revisar").status_code == 200
    assert upload(client, doc, b"edicao indevida").status_code == 422
    assert acao(client, doc, "decisao/devolver", headers=h).json()["estado"] == "RASCUNHO"
    assert acao(client, doc, "revisar").status_code == 200
    assert acao(client, doc, "decisao/publicar", headers=h).json()["versao_publicada"] == 2
    assert client.get(f"/api/documentos/{doc['id']}/versoes/1/arquivo").content == b"procedimento versao 1"


def test_acl_oculta_documento_e_revogacao_impede_download(client):
    doc = criar(client)
    upload(client, doc)
    u, h = usuario(client, "LEITOR")
    assert client.get("/api/documentos", headers=h).json() == []
    assert client.get(f"/api/documentos/{doc['id']}", headers=h).status_code == 404
    assert client.put(f"/api/documentos/{doc['id']}/acessos", json={"usuario_id": u["id"], "papel": "LEITOR"}).status_code == 200
    assert client.get(f"/api/documentos/{doc['id']}/versoes/1/arquivo", headers=h).status_code == 200
    assert upload(client, doc, b"sem autorizacao", headers=h).status_code == 403
    assert client.delete(f"/api/documentos/{doc['id']}/acessos/{u['id']}").status_code == 204
    assert client.get(f"/api/documentos/{doc['id']}/versoes/1/arquivo", headers=h).status_code == 404


def test_permissao_global_e_filial_sao_obrigatorias(client):
    doc = criar(client)
    u, h = usuario(client, "CONSULTOR", ["consultar"])
    client.put(f"/api/documentos/{doc['id']}/acessos", json={"usuario_id": u["id"], "papel": "EDITOR"})
    assert upload(client, doc, headers=h).status_code == 403
    assert client.get(f"/api/documentos/{doc['id']}", headers={"X-Filial-Id": "999999"}).status_code == 403
    assert client.get(f"/api/documentos/{doc['id']}", headers={"X-Coligada-Id": "999999"}).status_code == 403


def test_descarte_dupla_aprovacao_preserva_evidencia_sem_copiar_bytes(client):
    doc, h = publicado(client)
    digest = doc["versoes"][0]["sha256"]
    assert acao(client, doc, "gestao/arquivar").status_code == 200
    assert acao(client, doc, "gestao/solicitar-descarte").status_code == 200
    assert acao(client, doc, "decisao/descartar").status_code == 422
    r = acao(client, doc, "decisao/descartar", headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "DESCARTADO" and r.json()["versoes"][0]["sha256"] == digest
    assert client.get(f"/api/documentos/{doc['id']}/versoes/1/arquivo").status_code == 422
    with SessionLocal() as db:
        assert db.scalar(select(Versao.conteudo).where(Versao.documento_id == doc["id"])) is None
        assert not db.scalars(select(AuditoriaAlteracao).where(AuditoriaAlteracao.tabela == "doc_versoes",
                                                              AuditoriaAlteracao.campo == "conteudo")).all()


def test_retencao_e_legal_hold_bloqueiam_descarte(client):
    doc, h = publicado(client)
    acao(client, doc, "gestao/arquivar")
    url = f"/api/documentos/{doc['id']}/retencao"
    dados = {"reter_ate": doc["reter_ate"], "base_retencao": "Investigação interna", "legal_hold": True,
             "motivo": "Preservar evidência"}
    assert client.put(url, json=dados).status_code == 200
    assert "legal hold" in acao(client, doc, "gestao/solicitar-descarte").text
    dados.update(legal_hold=False, reter_ate=str(date.today() + timedelta(days=30)))
    assert client.put(url, json=dados).status_code == 200
    assert "retenção" in acao(client, doc, "gestao/solicitar-descarte").text
    dados["reter_ate"] = doc["reter_ate"]
    assert client.put(url, json=dados).status_code == 422


def test_integridade_detecta_conteudo_corrompido(client):
    doc = criar(client)
    upload(client, doc)
    with SessionLocal() as db:
        db.execute(update(Versao).where(Versao.documento_id == doc["id"]).values(conteudo=b"alterado"))
        db.commit()
    r = client.get(f"/api/documentos/{doc['id']}/versoes/1/arquivo")
    assert r.status_code == 422 and "integridade" in r.text
    assert acao(client, doc, "revisar").status_code == 422


@pytest.mark.parametrize("nome,conteudo", [("../manual.txt", b"x"), ("arquivo.exe", b"x"), ("vazio.txt", b"")])
def test_upload_recusa_nome_formato_e_arquivo_vazio(client, nome, conteudo):
    doc = criar(client)
    assert upload(client, doc, conteudo, nome).status_code == 422
    assert client.get(f"/api/documentos/{doc['id']}").json()["versao_atual"] == 0


def test_publicacao_recusa_documento_vencido(client):
    doc = criar(client, validade=str(date.today() - timedelta(days=1)))
    upload(client, doc)
    u, h = usuario(client)
    client.put(f"/api/documentos/{doc['id']}/acessos", json={"usuario_id": u["id"], "papel": "REVISOR"})
    acao(client, doc, "revisar")
    r = acao(client, doc, "decisao/publicar", headers=h)
    assert r.status_code == 422 and "vencido" in r.text
