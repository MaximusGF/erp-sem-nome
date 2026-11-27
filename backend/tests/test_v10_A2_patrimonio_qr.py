"""V10-SUP-04 (pacote A2, claude-2): etiqueta QR, coleta do inventário por leitura e alerta de manutenção vencida."""
from datetime import timedelta

from sqlalchemy import select

from app.database import SessionLocal
from app.modules.workflow.models import Notificacao
from tests.test_patrimonio import HOJE, _bem, _erro, _ok

P = "/api/patrimonio"


def test_qr_lido_localiza_bem_e_bem_de_outro_local_gera_divergencia(client):
    a, b = _bem(client, "QR-1", localizacao="Sala 1"), _bem(client, "QR-2", localizacao="Sala 1")
    et = _ok(client.get(f"{P}/bens/{a['id']}/etiqueta"))
    assert et["qr_texto"] == "PAT:QR-1" and et["plaqueta"] == "QR-1"
    inv = _ok(client.post(f"{P}/inventarios", json={"campanha": "Por QR", "data_corte": str(HOJE),
                                                    "equipe_conferente": "Ana", "localizacao_filtro": "Sala"}), 201)
    _erro(client.post(f"{P}/inventarios/{inv['id']}/leituras", json={"leituras": [
        {"qr": et["qr_texto"], "local_fisico": "Sala 1"}]}), "em contagem")
    _ok(client.post(f"{P}/inventarios/{inv['id']}/iniciar"))
    r = _ok(client.post(f"{P}/inventarios/{inv['id']}/leituras", json={"leituras": [
        {"qr": "PAT:QR-1", "local_fisico": "Sala 1"}, {"qr": "PAT:QR-2", "local_fisico": "Depósito"}]}))
    assert [x["situacao"] for x in r["lidos"]] == ["LOCALIZADO", "LOCAL_DIVERGENTE"]
    assert r["resumo"]["divergencias"] == 1


def test_leitura_invalida_e_recusada(client):
    _bem(client, "QR-3", localizacao="Sala 1")
    inv = _ok(client.post(f"{P}/inventarios", json={"campanha": "QR ruim", "data_corte": str(HOJE),
                                                    "equipe_conferente": "Ana", "localizacao_filtro": "Sala"}), 201)
    _ok(client.post(f"{P}/inventarios/{inv['id']}/iniciar"))
    _erro(client.post(f"{P}/inventarios/{inv['id']}/leituras", json={"leituras": [
        {"qr": "https://exemplo.com/x", "local_fisico": "Sala 1"}]}), "não é uma etiqueta")
    assert client.get(f"{P}/bens/999999/etiqueta").status_code == 404


def test_manutencao_vencida_avisa_e_nao_repete(client):
    from app.modules.patrimonio.qr import avisar_manutencoes_vencidas
    bem = _bem(client, "QR-4")
    _ok(client.post(f"{P}/manutencoes", json={"bem_id": bem["id"], "tipo": "CORRETIVA", "equipe": "Oficina",
                                              "data_programada": str(HOJE - timedelta(days=5)),
                                              "servicos": [{"tarefa": "Trocar peça", "responsavel": "Carlos"}]}), 201)
    with SessionLocal() as db:
        assert "1 aviso" in avisar_manutencoes_vencidas(db)
        db.commit()
        assert "0 aviso" in avisar_manutencoes_vencidas(db)
        n = db.scalars(select(Notificacao).where(Notificacao.tipo == "PATRIMONIO")).all()
        assert n and "QR-4" in n[0].mensagem and "vencida há 5 dia" in n[0].mensagem
