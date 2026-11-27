"""V10 pacote B — AUT-029 (amostragem e bloqueio do lote) e V10-PROD-03 (série única no apontamento)."""
from test_producao import _apontar, _engenharia, _erro, _estoque_componentes, _ok, _ordem


def _insp(client, op, operacao, amostra=1):
    return client.post("/api/producao/inspecoes", json={
        "ordem_id": op["id"], "operacao_id": operacao["id"], "ponto_controle": "Resistência", "amostra": amostra,
        "medicoes": [{"caracteristica": "MPa", "limite_inferior": 4, "limite_superior": 10}]})


def _registrar(client, insp, valor):
    return client.post(f"/api/producao/inspecoes/{insp['id']}/registrar", json={
        "inspetor": "Ana", "evidencia": "foto.jpg", "valores": [{"medicao_id": insp["medicoes"][0]["id"], "valor": valor}]})


def test_amostragem_por_criticidade_recusa_amostra_curta(client):
    eng = _engenharia(client)
    _estoque_componentes(client, eng)
    op = _ordem(client, eng, 10)
    o10, o20 = op["operacoes"]
    _ok(_apontar(client, op, o10, 10, True), 201)
    plano = _ok(client.put("/api/producao/planos-amostragem", json={"produto_id": eng["acabado"], "criticidade": "ALTA"}))
    assert float(plano["percentual"]) == 25  # padrão da criticidade
    _erro(_insp(client, op, o20, amostra=1), "amostra insuficiente")
    _ok(_insp(client, op, o20, amostra=3), 201)  # 25% de 10 = 3
    assert len(_ok(client.get("/api/producao/planos-amostragem"))) == 1
    _ok(client.put("/api/producao/planos-amostragem", json={"produto_id": eng["acabado"], "ativo": False}))
    _ok(_insp(client, op, o20, amostra=1), 201)  # plano inativo não exige


def test_reprovacao_bloqueia_lote_da_op_e_aprovacao_libera(client):
    eng = _engenharia(client)
    _estoque_componentes(client, eng)
    op = _ordem(client, eng, 10)
    o10, o20 = op["operacoes"]
    _ok(_apontar(client, op, o10, 10, True), 201)
    _ok(_apontar(client, op, o20, 5), 201)
    _ok(client.post("/api/producao/entradas", json={"ordem_id": op["id"], "quantidade": 5, "lote": "L-AMO-1"}), 201)

    def status_lote():
        return [l["status"] for l in _ok(client.get("/api/estoque/lotes")) if l["numero"] == "L-AMO-1"][0]
    assert status_lote() == "LIBERADO"
    insp = _ok(_insp(client, op, o20), 201)
    _ok(_registrar(client, insp, 2))
    assert status_lote() == "BLOQUEADO"
    insp2 = _ok(_insp(client, op, o20), 201)
    _ok(_registrar(client, insp2, 6))
    assert status_lote() == "LIBERADO"


def test_serie_unica_por_produto_no_apontamento(client):
    eng = _engenharia(client)
    _estoque_componentes(client, eng)
    op = _ordem(client, eng, 10)
    o10 = op["operacoes"][0]
    ap = _ok(_apontar(client, op, o10, 1, numero_serie="sn-001"), 201)
    assert ap["numero_serie"] == "SN-001"
    _erro(_apontar(client, op, o10, 1, numero_serie="SN-001"), "já apontada")
    _ok(_apontar(client, op, o10, 1, numero_serie="SN-002"), 201)
    _ok(client.post(f"/api/producao/apontamentos/{ap['id']}/estornar", json={"motivo": "Erro de digitação"}))
    _ok(_apontar(client, op, o10, 1, numero_serie="SN-001"), 201)  # série do apontamento estornado volta a ficar livre
