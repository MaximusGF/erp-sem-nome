"""V10 pacote D: política com público-alvo, aviso ao publicar e leitura antes da ciência (F25)."""
from test_corporativo import _outro


def _publicar(client, aprovador, codigo, **extra):
    p = client.post("/api/corporativo/politicas", json={"codigo": codigo, "tipo": "COMPLIANCE", "titulo": f"Política {codigo}",
                                                        **extra}).json()
    base = f"/api/corporativo/politicas/{p['id']}/versoes"
    client.post(base, json={"alteracao": "Versão inicial", "texto": "Texto da política com regras claras."})
    client.post(f"{base}/1/enviar")
    r = client.post(f"{base}/1/decidir", json={"aprovar": True}, headers=aprovador)
    assert r.status_code == 200, r.text
    return p


def test_ciencia_exige_leitura_aviso_e_nova_versao_preserva_prova(client):
    uid, aprovador = _outro(client)
    p = _publicar(client, aprovador, "POL-V10A", aprovador_id=uid)
    # aviso ao publicar: o outro usuário (do público) recebeu no sino
    avisos = client.get("/api/workflow/notificacoes", headers=aprovador).json()["itens"]
    assert any(n["tipo"] == "POLITICA" for n in avisos)
    url = f"/api/corporativo/politicas/{p['id']}"
    assert client.post(f"{url}/ciencia").status_code == 422  # sem visualizar antes
    assert client.post(f"{url}/visualizar").status_code == 200
    assert client.post(f"{url}/ciencia").status_code == 200
    ciente = client.get("/api/corporativo/minhas-politicas").json()
    assert ciente[0]["pendente"] is False and ciente[0]["visualizada"] is True
    # nova revisão: pendência volta, ciência da anterior continua registrada
    client.post(f"{url}/versoes", json={"alteracao": "Revisão", "texto": "Texto revisado da política vigente."})
    client.post(f"{url}/versoes/2/enviar")
    assert client.post(f"{url}/versoes/2/decidir", json={"aprovar": True}, headers=aprovador).status_code == 200
    nova = client.get("/api/corporativo/minhas-politicas").json()[0]
    assert nova["pendente"] is True and nova["visualizada"] is False and nova["revisao"] == 2


def test_publico_por_perfil_limita_quem_recebe_pendencia(client):
    uid, aprovador = _outro(client)
    p = _publicar(client, aprovador, "POL-V10B", aprovador_id=uid, perfis=[999999])
    assert client.get(f"/api/corporativo/politicas/{p['id']}/ciencias").json()["pendentes"] == []
    assert not [n for n in client.get("/api/workflow/notificacoes", headers=aprovador).json()["itens"]
                if "POL-V10B" in n["titulo"] or "Política POL-V10B" in n["titulo"]]


def test_ciencia_tambem_fica_no_dms(client):
    uid, aprovador = _outro(client)
    p = _publicar(client, aprovador, "POL-V10C", aprovador_id=uid)
    url = f"/api/corporativo/politicas/{p['id']}"
    assert client.post(f"{url}/ciencia").status_code == 422  # sem leitura: nada vai ao DMS
    client.post(f"{url}/visualizar")
    r = client.post(f"{url}/ciencia")
    assert r.status_code == 200 and r.json()["documento_id"]
    doc = client.get(f"/api/documentos/{r.json()['documento_id']}")
    assert doc.status_code == 200, doc.text
    assert doc.json()["tipo"] == "CIENCIA_POLITICA" and doc.json()["estado"] == "PUBLICADO"
    assert client.post(f"{url}/ciencia").json()["documento_id"] == r.json()["documento_id"]  # idempotente
