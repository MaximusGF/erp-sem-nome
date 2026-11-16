"""V10 pacote D: dossiê do funcionário no DMS (MEU-T10)."""
from test_folha_apoio import funcionario, usuario


def _vincular(client, matricula, codigo):
    f = funcionario(client, matricula)
    u, cab = usuario(client, codigo, {"RH_PORTAL": ["consultar", "incluir"]})
    assert client.post("/api/folha/identidades", json={"funcionario_id": f["id"], "usuario_id": u["id"],
                                                      "motivo": "Conta corporativa do colaborador"}).status_code in (200, 201)
    return f, cab


def test_dossie_dp_anexa_colaborador_ve_so_o_proprio(client):
    carlos, hc = _vincular(client, "0001", "CARLOSDOS")
    ana, ha = _vincular(client, "0002", "ANADOS")
    arq = {"arquivo": ("aso_admissional.pdf", b"%PDF-1.4 aso carlos", "application/pdf")}
    r = client.post(f"/api/folha/dossie/{carlos['id']}/documentos", files=arq,
                    data={"categoria": "ASO", "descricao": "ASO admissional"})
    assert r.status_code == 201, r.text
    doc_id = r.json()["id"]
    # categoria inválida e extensão proibida: 422
    assert client.post(f"/api/folha/dossie/{carlos['id']}/documentos", files=arq,
                       data={"categoria": "XPTO", "descricao": "ASO admissional"}).status_code == 422
    assert client.post(f"/api/folha/dossie/{carlos['id']}/documentos", data={"categoria": "ASO", "descricao": "Programa"},
                       files={"arquivo": ("virus.exe", b"MZ", "application/octet-stream")}).status_code == 422
    # DP vê o dossiê; o colaborador vê o próprio e o conteúdo íntegro
    assert len(client.get(f"/api/folha/dossie/{carlos['id']}").json()["documentos"]) == 1
    assert [d["id"] for d in client.get("/api/folha/portal/dossie", headers=hc).json()["documentos"]] == [doc_id]
    got = client.get(f"/api/folha/dossie-documentos/{doc_id}/arquivo", headers=hc)
    assert got.status_code == 200 and got.content == b"%PDF-1.4 aso carlos"
    # outra colaboradora não vê nem baixa (sigilo), e não tem acesso à visão do DP
    assert client.get("/api/folha/portal/dossie", headers=ha).json()["documentos"] == []
    assert client.get(f"/api/folha/dossie-documentos/{doc_id}/arquivo", headers=ha).status_code == 404
    assert client.get(f"/api/folha/dossie/{carlos['id']}", headers=ha).status_code == 403
    # o documento está no DMS
    assert client.get(f"/api/documentos/{r.json()['documento_id']}").json()["tipo"] == "DOSSIE_FUNCIONARIO"
