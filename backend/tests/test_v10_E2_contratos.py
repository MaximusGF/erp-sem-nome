"""V10 pacote E2 — contratos: obrigações em rascunho geradas das cláusulas padrão (AUT-085)."""
from tests.test_contratos import API, _vigente


def _modelo(client, n, gera=True):
    r = client.post(f"{API}/clausulas-modelo", json={
        "codigo": f"E2-{n}", "titulo": f"Cláusula padrão {n}", "texto": "Texto da cláusula padrão para o contrato.",
        "gera_obrigacao": gera, "obrigacao_prazo_dias": 10 * n, "obrigacao_recorrencia": "MENSAL" if n == 1 else "UNICA",
        "obrigacao_texto": f"Cumprir a obrigação {n}"})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_aut085_tres_clausulas_padrao_geram_tres_obrigacoes_em_rascunho(client):
    ids = [_modelo(client, n) for n in (1, 2, 3)] + [_modelo(client, 4, gera=False)]
    c = _vigente(client, clausulas=[{"modelo_id": i} for i in ids])
    obs = client.get(f"{API}/obrigacoes?contrato_id={c['id']}").json()
    rasc = [o for o in obs if o["estado"] == "RASCUNHO"]
    assert sorted(o["clausula"] for o in rasc) == ["E2-1", "E2-2", "E2-3"]
    assert next(o for o in rasc if o["clausula"] == "E2-1")["recorrencia"] == "MENSAL"
    # idempotente
    assert client.post(f"{API}/{c['id']}/gerar-obrigacoes").json() == []
    # rascunho não é cumprível
    o = rasc[0]
    assert client.post(f"{API}/obrigacoes/{o['id']}/cumprir", json={"evidencia": "protocolo 12345"}).status_code == 422
    # revisão do jurídico confirma
    r = client.post(f"{API}/obrigacoes/{o['id']}/confirmar", json={})
    assert r.status_code == 200 and r.json()["estado"] == "PENDENTE", r.text
    assert client.post(f"{API}/obrigacoes/{o['id']}/confirmar", json={}).status_code == 422
    # prazo fora da vigência é recusado na confirmação
    o2 = rasc[1]
    assert client.post(f"{API}/obrigacoes/{o2['id']}/confirmar", json={"prazo": "2001-01-01"}).status_code == 422
