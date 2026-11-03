"""Previsão de baixa: nasce igual ao vencimento, é alterável e acompanha a prorrogação enquanto não for ajustada."""
from datetime import date, timedelta

HOJE = date.today()


def _titulo(client, numero, **extra):
    fornecedor = client.get("/api/cadastros/parceiros?eh_fornecedor=true").json()[0]
    r = client.post("/api/financeiro/titulos", json={
        "tipo": "PAGAR", "numero": numero, "parceiro_id": fornecedor["id"], "emissao": str(HOJE),
        "vencimento": str(HOJE + timedelta(days=30)), "valor": 500, **extra})
    assert r.status_code == 201, r.text
    return r.json()


def test_previsao_nasce_do_vencimento_e_aceita_outra_data(client):
    t = _titulo(client, "PREV-1")
    assert t["data_previsao_baixa"] == t["vencimento"]
    outra = _titulo(client, "PREV-2", data_previsao_baixa=str(HOJE + timedelta(days=45)))
    assert outra["data_previsao_baixa"] == str(HOJE + timedelta(days=45))
    r = client.post("/api/financeiro/titulos", json={
        "tipo": "PAGAR", "numero": "PREV-3", "parceiro_id": t["parceiro_id"], "emissao": str(HOJE),
        "vencimento": str(HOJE + timedelta(days=30)), "valor": 500,
        "data_previsao_baixa": str(HOJE - timedelta(days=1))})
    assert r.status_code == 422 and "emissão" in r.text


def test_prorrogacao_leva_a_previsao_junto_so_se_ela_nao_foi_ajustada(client):
    t = _titulo(client, "PREV-4")
    nova = HOJE + timedelta(days=60)
    r = client.patch(f"/api/financeiro/titulos/{t['id']}/datas", params={"vencimento": str(nova), "motivo": "Prorrogação"})
    assert r.status_code == 200, r.text
    assert r.json()["vencimento"] == str(nova) and r.json()["data_previsao_baixa"] == str(nova)

    ajustada = HOJE + timedelta(days=70)
    r = client.patch(f"/api/financeiro/titulos/{t['id']}/datas", params={"previsao_baixa": str(ajustada)})
    assert r.json()["data_previsao_baixa"] == str(ajustada)
    r = client.patch(f"/api/financeiro/titulos/{t['id']}/datas", params={"vencimento": str(HOJE + timedelta(days=90))})
    assert r.json()["data_previsao_baixa"] == str(ajustada)  # ajustada à mão: não muda com o vencimento

    r = client.patch(f"/api/financeiro/titulos/{t['id']}/datas", params={"previsao_baixa": str(HOJE - timedelta(days=1))})
    assert r.status_code == 422 and "anterior à emissão" in r.text
