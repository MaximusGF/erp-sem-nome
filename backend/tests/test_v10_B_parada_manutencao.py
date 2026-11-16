"""V10 pacote B — V10-PROD-05: parada por quebra abre solicitação na Manutenção e interdita o centro."""
from datetime import datetime, timedelta

from test_manutencao import _equipamento
from test_producao import HOJE, _apontar, _engenharia, _erro, _estoque_componentes, _ok, _ordem


def _parada(client, eng, equip_id, **extra):
    inicio = datetime.combine(HOJE, datetime.min.time()) + timedelta(hours=7)
    return client.post("/api/producao/paradas", json={
        "centro_trabalho_id": eng["centro"]["id"], "equipamento_id": equip_id, "inicio": inicio.isoformat(),
        "motivo_parada": "QUEBRA"} | extra)


def test_parada_por_quebra_abre_solicitacao_uma_vez_e_interdita_o_centro(client):
    eng = _engenharia(client)
    _estoque_componentes(client, eng)
    op = _ordem(client, eng, 10)
    eq = _equipamento(client, "MIX-01")
    p = _ok(_parada(client, eng, eq["id"]), 201)
    assert p["solicitacao_manutencao_id"]
    sol = _ok(client.get(f"/api/manutencao/solicitacoes/{p['solicitacao_manutencao_id']}"))
    assert sol["impacto_operacao"] == "PARADO" and sol["parada_id"] == p["id"]
    # salvar de novo a mesma parada não abre outra solicitação
    p2 = _ok(client.put(f"/api/producao/paradas/{p['id']}", json={
        "centro_trabalho_id": eng["centro"]["id"], "equipamento_id": eq["id"], "inicio": p["inicio"],
        "motivo_parada": "QUEBRA"}))
    assert p2["solicitacao_manutencao_id"] == p["solicitacao_manutencao_id"]
    assert len(_ok(client.get("/api/manutencao/solicitacoes"))) == 1
    # centro interditado não aceita apontamento
    _erro(_apontar(client, op, op["operacoes"][0], 5), "interditado")
    # com OS gerada (ainda aberta) segue interditado; OS concluída libera
    _ok(client.post(f"/api/manutencao/solicitacoes/{sol['id']}/aprovar"))
    os_ = _ok(client.post(f"/api/manutencao/solicitacoes/{sol['id']}/gerar-ordem", json={
        "equipe_designada": "Equipe A", "inicio_previsto": datetime.now().isoformat(),
        "fim_previsto": (datetime.now() + timedelta(hours=4)).isoformat()}), 201)
    _erro(_apontar(client, op, op["operacoes"][0], 5), "interditado")
    from app.database import SessionLocal
    from app.modules.manutencao.models import OrdemManutencao
    with SessionLocal() as db:
        db.get(OrdemManutencao, os_["id"]).status = "CONCLUIDA"
        db.commit()
    _ok(_apontar(client, op, op["operacoes"][0], 5), 201)


def test_parada_sem_quebra_ou_sem_equipamento_nao_abre_solicitacao(client):
    eng = _engenharia(client)
    eq = _equipamento(client, "MIX-02")
    p = _ok(_parada(client, eng, eq["id"], motivo_parada="SETUP"), 201)
    assert p["solicitacao_manutencao_id"] is None
    p = _ok(client.post("/api/producao/paradas", json={
        "centro_trabalho_id": eng["centro"]["id"], "inicio": datetime.now().isoformat(), "motivo_parada": "QUEBRA"}), 201)
    assert p["solicitacao_manutencao_id"] is None
    assert _ok(client.get("/api/manutencao/solicitacoes")) == []
