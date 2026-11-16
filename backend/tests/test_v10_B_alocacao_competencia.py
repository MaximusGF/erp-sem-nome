"""V10 pacote B — F28: confirmar alocação em projeto exige elegibilidade de competência ou justificativa do gestor."""
from datetime import timedelta

from test_desenvolvimento import D, HOJE, _competencia
from test_projetos import _em_andamento, _erro, _funcionarios, _ok


def _alocacao(client, p, a, func_id):
    segunda = HOJE - timedelta(days=HOJE.weekday())
    return _ok(client.post("/api/projetos/alocacoes", json={
        "projeto_id": p["id"], "atividade_id": a["id"], "papel": "Encarregado", "funcionario_id": func_id,
        "horas_previstas": 10, "taxa_custo": 50, "semanas": [{"semana": str(segunda), "horas": 10}]}), 201)


def test_confirmar_alocacao_exige_elegibilidade_ou_justificativa(client):
    p, a = _em_andamento(client)
    func = _funcionarios(client)
    comp = _competencia(client, "ORC")
    _ok(client.post(f"{D}/proficiencias", json={
        "funcionario_id": func["0001"], "competencia_id": comp["id"], "nivel": 4, "origem": "CERTIFICACAO",
        "metodo": "CERTIFICACAO_EXTERNA", "evidencias": "Certificado de orçamento de obra", "data": str(HOJE)}), 201)
    _ok(client.post(f"{D}/requisitos", json={
        "projeto_id": p["id"], "competencia_id": comp["id"], "nivel_minimo": 3, "quantidade": 2,
        "periodo_inicio": str(HOJE), "periodo_fim": str(HOJE + timedelta(days=60)),
        "justificativa": "Orçamentista para a obra"}), 201)
    # elegível confirma sem justificar
    ok = _alocacao(client, p, a, func["0001"])
    assert _ok(client.post(f"/api/projetos/alocacoes/{ok['id']}/confirmar"))["status"] == "CONFIRMADA"
    # não elegível: recusa sem justificativa (e a resposta não revela nível)
    fora = _alocacao(client, p, a, func["0002"])
    msg = _erro(client.post(f"/api/projetos/alocacoes/{fora['id']}/confirmar"), "justificativa do gestor")
    assert "nível" not in msg.lower()
    _erro(client.post(f"/api/projetos/alocacoes/{fora['id']}/confirmar", json={"justificativa_competencia": "ok"}),
          "justificativa do gestor")
    r = _ok(client.post(f"/api/projetos/alocacoes/{fora['id']}/confirmar", json={
        "justificativa_competencia": "Acompanhará o orçamentista durante a mobilização"}))
    assert r["status"] == "CONFIRMADA"


def test_projeto_sem_requisito_confirma_como_sempre(client):
    p, a = _em_andamento(client)
    func = _funcionarios(client)
    al = _alocacao(client, p, a, func["0002"])
    assert _ok(client.post(f"/api/projetos/alocacoes/{al['id']}/confirmar"))["status"] == "CONFIRMADA"
