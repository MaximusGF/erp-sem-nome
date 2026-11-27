"""V10 pacote B — AUT-028 / V10-PROD-02 (terminal do posto) e AUT-027 (sequência e impedimento)."""
from datetime import datetime, timedelta

from app.database import SessionLocal
from test_producao import HOJE, _engenharia, _erro, _estoque_componentes, _local, _ok, _ordem

P = "/api/producao/posto"


def _preparar(client):
    eng = _engenharia(client)
    _estoque_componentes(client, eng)
    op = _ordem(client, eng, 10)
    return eng, op, op["operacoes"][0]


def _recuar_inicio(sessao_id, minutos):
    from app.modules.producao.models import SessaoPosto
    with SessionLocal() as db:
        db.get(SessaoPosto, sessao_id).inicio = datetime.now() - timedelta(minutes=minutos)
        db.commit()


def test_iniciar_duas_vezes_e_recusado_e_horas_vem_do_servidor(client):
    eng, op, o10 = _preparar(client)
    fila = _ok(client.get(f"{P}/fila?centro_trabalho_id={eng['centro']['id']}"))
    assert fila[0]["qr"] == f"OP-{op['numero']}" and _ok(client.get(f"{P}/qr/OP-{op['numero']}"))
    s = _ok(client.post(f"{P}/iniciar", json={"operacao_id": o10["id"], "operador": "João"}), 201)
    _erro(client.post(f"{P}/iniciar", json={"operacao_id": o10["id"], "operador": "João"}), "já está em andamento")
    _recuar_inicio(s["id"], 90)
    r = _ok(client.post(f"{P}/{s['id']}/concluir", json={"quantidade_boa": 10, "finaliza_operacao": True, "chave": "k1"}))
    assert r["status"] == "CONCLUIDA" and r["apontamento_id"]
    ap = next(a for a in _ok(client.get("/api/producao/apontamentos")) if a["id"] == r["apontamento_id"])
    assert 1.4 <= float(ap["horas"]) <= 1.6  # 90 min do relógio do servidor


def test_concluir_duas_vezes_com_a_mesma_chave_e_idempotente(client):
    eng, op, o10 = _preparar(client)
    s = _ok(client.post(f"{P}/iniciar", json={"operacao_id": o10["id"], "operador": "João"}), 201)
    corpo = {"quantidade_boa": 5, "chave": "toque-1"}
    a = _ok(client.post(f"{P}/{s['id']}/concluir", json=corpo))
    b = _ok(client.post(f"{P}/{s['id']}/concluir", json=corpo))
    assert a["apontamento_id"] == b["apontamento_id"]
    assert len(_ok(client.get("/api/producao/apontamentos"))) == 1
    _erro(client.post(f"{P}/{s['id']}/concluir", json={"quantidade_boa": 5, "chave": "outra"}), "já concluída")


def test_pausa_abre_parada_com_motivo_e_retomar_encerra(client):
    eng, op, o10 = _preparar(client)
    s = _ok(client.post(f"{P}/iniciar", json={"operacao_id": o10["id"], "operador": "João"}), 201)
    s = _ok(client.post(f"{P}/{s['id']}/pausar", json={"motivo": "FALTA_MATERIAL"}))
    assert s["status"] == "PAUSADA" and s["parada_id"]
    par = _ok(client.get(f"/api/producao/paradas/{s['parada_id']}"))
    assert par["motivo_parada"] == "FALTA_MATERIAL" and par["status"] == "ABERTA"
    _erro(client.post(f"{P}/{s['id']}/pausar", json={"motivo": "SETUP"}), "não pode ser pausada")
    s2 = _ok(client.post(f"{P}/{s['id']}/retomar"))
    assert s2["status"] == "EM_ANDAMENTO"
    assert _ok(client.get(f"/api/producao/paradas/{par['id']}"))["status"] == "ENCERRADA"


def test_sequencia_leva_op_sem_material_para_o_fim_e_aceite_gera_evento(client):
    from sqlalchemy import select
    from app.modules.integracoes.models import EventoSaida
    eng = _engenharia(client)
    _estoque_componentes(client, eng)
    com_material = _ordem(client, eng, 10)
    # segunda OP, de prazo anterior, mas sem reserva de componentes (estoque esgotado pela primeira)
    local = _local(client)
    outra = _ok(client.post("/api/producao/ordens", json={
        "produto_id": eng["acabado"], "quantidade": 5000, "data_inicio_prevista": str(HOJE),
        "data_fim_prevista": str(HOJE + timedelta(days=1)), "local_origem_id": local, "local_destino_id": local}), 201)
    _ok(client.post(f"/api/producao/ordens/{outra['id']}/firmar"))
    _ok(client.post(f"/api/producao/ordens/{outra['id']}/liberar", json={"parcial": True}))
    prop = _ok(client.get(f"/api/producao/centros-trabalho/{eng['centro']['id']}/sequencia"))
    ordem = [i["ordem_numero"] for i in prop["itens"]]
    assert ordem.index(com_material["numero"]) < ordem.index(outra["numero"])
    sem = next(i for i in prop["itens"] if i["ordem_numero"] == outra["numero"])
    assert "Material" in sem["motivo"]
    _ok(client.post(f"/api/producao/centros-trabalho/{eng['centro']['id']}/sequencia/aceitar"), 201)
    with SessionLocal() as db:
        assert db.scalar(select(EventoSaida.id).where(EventoSaida.tipo == "production_sequence_accepted")) is not None


def test_mesmo_setup_fica_adjacente_e_impedimento_vai_para_o_fim(client):
    eng, op, o10 = _preparar(client)
    op2 = _ordem(client, eng, 10)
    prop = _ok(client.get(f"/api/producao/centros-trabalho/{eng['centro']['id']}/sequencia"))
    pos = {(i["ordem_numero"], i["sequencia"]): i["posicao"] for i in prop["itens"]}
    assert abs(pos[(op["numero"], 10)] - pos[(op2["numero"], 10)]) <= 2  # mesmo produto agrupado
    imp = _ok(client.post("/api/producao/impedimentos", json={
        "operacao_id": o10["id"], "tipo": "FERRAMENTA", "descricao": "Molde quebrado na linha"}), 201)
    _erro(client.post("/api/producao/impedimentos", json={
        "operacao_id": o10["id"], "tipo": "OUTRO", "descricao": "Outro problema qualquer"}), "já tem um impedimento")
    prop = _ok(client.get(f"/api/producao/centros-trabalho/{eng['centro']['id']}/sequencia"))
    it = next(i for i in prop["itens"] if i["operacao_id"] == o10["id"])
    assert it["motivo"].startswith("Impedimento")
    _ok(client.post(f"/api/producao/impedimentos/{imp['id']}/resolver"))
    prop = _ok(client.get(f"/api/producao/centros-trabalho/{eng['centro']['id']}/sequencia"))
    assert next(i for i in prop["itens"] if i["operacao_id"] == o10["id"])["motivo"] is None
