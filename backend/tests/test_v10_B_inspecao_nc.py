"""V10 pacote B — AUT-029: inspeção reprovada abre NC e suspende a OP; aprovada libera."""
from test_producao import _apontar, _engenharia, _erro, _estoque_componentes, _ok, _ordem


def test_reprovacao_abre_uma_nc_suspende_a_op_e_nova_aprovacao_libera(client):
    from app.database import SessionLocal
    from app.modules.qualidade.models import NaoConformidade
    from sqlalchemy import select
    eng = _engenharia(client)
    _estoque_componentes(client, eng)
    op = _ordem(client, eng, 10)
    o10, o20 = op["operacoes"]
    _ok(_apontar(client, op, o10, 10, True), 201)
    corpo = {"ordem_id": op["id"], "operacao_id": o20["id"], "ponto_controle": "Resistência", "medicoes": [
        {"caracteristica": "MPa", "limite_inferior": 4, "limite_superior": 10}]}
    insp = _ok(client.post("/api/producao/inspecoes", json=corpo), 201)
    _ok(client.post(f"/api/producao/inspecoes/{insp['id']}/registrar", json={
        "inspetor": "Ana", "evidencia": "foto.jpg", "valores": [{"medicao_id": insp["medicoes"][0]["id"], "valor": 2}]}))
    assert _ok(client.get(f"/api/producao/ordens/{op['id']}"))["status"] == "SUSPENSA"
    with SessionLocal() as db:
        assert len(db.scalars(select(NaoConformidade).where(NaoConformidade.origem_tipo == "INSPECAO_PRD")).all()) == 1
    _erro(_apontar(client, op, o20, 5), "suspensa")
    insp2 = _ok(client.post("/api/producao/inspecoes", json=corpo), 201)
    _ok(client.post(f"/api/producao/inspecoes/{insp2['id']}/registrar", json={
        "inspetor": "Ana", "valores": [{"medicao_id": insp2["medicoes"][0]["id"], "valor": 6}]}))
    assert _ok(client.get(f"/api/producao/ordens/{op['id']}"))["status"] == "EM_PROCESSO"
    _ok(_apontar(client, op, o20, 10, True), 201)


def test_refugo_acima_do_limite_abre_inspecao_e_retem_a_op(client):
    eng = _engenharia(client)
    _estoque_componentes(client, eng)
    op = _ordem(client, eng, 10)
    o10 = op["operacoes"][0]
    _ok(_apontar(client, op, o10, 8, quantidade_refugo=2, justificativa_perda="Peça trincada"), 201)  # 20%
    assert _ok(client.get(f"/api/producao/ordens/{op['id']}"))["status"] == "SUSPENSA"
    pend = [i for i in _ok(client.get("/api/producao/inspecoes")) if i["resultado"] == "PENDENTE"]
    assert len(pend) == 1 and pend[0]["ponto_controle"] == "Refugo acima do limite"
    _erro(_apontar(client, op, o10, 1), "suspensa")


def test_refugo_dentro_do_limite_nao_retem(client):
    eng = _engenharia(client)
    _estoque_componentes(client, eng)
    op = _ordem(client, eng, 100)
    _ok(_apontar(client, op, op["operacoes"][0], 98, quantidade_refugo=2, justificativa_perda="Perda normal"), 201)
    assert _ok(client.get(f"/api/producao/ordens/{op['id']}"))["status"] != "SUSPENSA"
