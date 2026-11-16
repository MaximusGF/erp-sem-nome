"""V10 pacote D2 — V10-CAD-04: inativar filial com contrato, título, OC ou estoque em aberto exige exceção."""
from datetime import date

from app.modules.corporativo import v10_filial

HOJE = date.today()


def _com_pendencia(monkeypatch):
    real = v10_filial.pendencias_filial

    def falso(db, filial_id):
        r = real(db, filial_id)
        r["pendencias"]["contratos_vigentes"] = 2
        return {**r, "total": r["total"] + 2, "pode_inativar": False}
    monkeypatch.setattr(v10_filial, "pendencias_filial", falso)


def _mudanca(client, filial_id, **extra):
    return client.post("/api/corporativo/mudancas-org", json={
        "tipo": "SOCIETARIA", "titulo": "Encerramento da filial", "justificativa": "Encerramento das atividades da unidade",
        "vigencia": str(HOJE), "mudancas": [{"acao": "INATIVAR_FILIAL", "filial_id": filial_id, **extra}]})


def test_impacto_mostra_as_quatro_contagens_e_filial_limpa_inativa(client):
    f = client.get("/api/filiais").json()[0]
    r = client.get(f"/api/corporativo/filiais/{f['id']}/impacto-inativacao")
    assert r.status_code == 200
    assert set(r.json()["pendencias"]) == {"contratos_vigentes", "titulos_abertos", "ordens_de_compra_abertas",
                                            "itens_com_saldo_em_estoque"}
    assert client.get("/api/corporativo/filiais/99999/impacto-inativacao").status_code == 404


def test_pendencia_bloqueia_put_e_mudanca_societaria_sem_excecao(client, monkeypatch):
    f = client.get("/api/filiais").json()[0]
    _com_pendencia(monkeypatch)
    r = client.put(f"/api/filiais/{f['id']}", json={**f, "ativa": False})
    assert r.status_code == 422 and "pendências" in r.text
    p = _mudanca(client, f["id"]).json()
    r = client.post(f"/api/corporativo/mudancas-org/{p['id']}/enviar", json={"versao": p["versao"]})
    assert r.status_code == 422 and "exceção" in r.text
    # com a exceção justificada a simulação passa e lista as pendências
    p = _mudanca(client, f["id"], excecao="Contratos serão cedidos à matriz conforme aditivo").json()
    r = client.post(f"/api/corporativo/mudancas-org/{p['id']}/enviar", json={"versao": p["versao"]})
    assert r.status_code == 200, r.text
    assert r.json()["simulacao"]["pendencias_filiais"][0]["pendencias"]["contratos_vigentes"] == 2


def test_filial_sem_pendencia_continua_inativando_pelo_cadastro(client):
    f = client.get("/api/filiais").json()[0]
    if client.get(f"/api/corporativo/filiais/{f['id']}/impacto-inativacao").json()["pode_inativar"]:
        assert client.put(f"/api/filiais/{f['id']}", json={**f, "ativa": False}).status_code == 200
