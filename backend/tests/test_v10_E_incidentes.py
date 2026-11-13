"""V10 F27 — incidente de integração: timeout é indeterminado e exige consultar o destino antes de reprocessar."""
import pytest

from app.common import RegraNegocio
from app.database import SessionLocal
from app.modules.integracoes import incidentes

BASE = "/api/integracoes/incidentes"


def test_incidente_timeout_e_indeterminado_idempotente_e_exige_consulta(client):
    r = client.post(BASE, json={"integracao": "BANCO", "origem_tipo": "OPERACAO", "origem_id": 99, "timeout": True})
    assert r.status_code == 201 and r.json()["estado"] == "INDETERMINADO" and r.json()["classificacao"] == "TIMEOUT"
    outro = client.post(BASE, json={"integracao": "BANCO", "origem_tipo": "OPERACAO", "origem_id": 99}).json()
    assert outro["id"] == r.json()["id"]  # não duplica
    iid = r.json()["id"]
    assert client.post(f"{BASE}/{iid}/fechar", json={"resolucao": "teste"}).status_code == 422
    assert client.post(f"{BASE}/{iid}/classificar", json={"classificacao": "XYZ"}).status_code == 422
    c = client.post(f"{BASE}/{iid}/consultar-destino").json()
    assert c["estado"] == "CONSULTADO" and c["resultado_consulta"] == "SEM_RESPOSTA"
    assert client.post(f"{BASE}/{iid}/fechar", json={"resolucao": "Reenviado"}).json()["estado"] == "FECHADO"
    assert client.get(BASE).json() == []


def test_destino_que_ja_recebeu_bloqueia_o_reenvio(client):
    incidentes.registrar_consultor("PSP", lambda inc: ("RECEBIDO", "Pagamento localizado no PSP"))
    try:
        iid = client.post(BASE, json={"integracao": "PSP", "origem_tipo": "OPERACAO", "origem_id": 5,
                                      "timeout": True}).json()["id"]
        with SessionLocal() as db:
            with pytest.raises(RegraNegocio, match="consulte o status"):
                incidentes.exigir_consulta(db, "OPERACAO", 5)
        client.post(f"{BASE}/{iid}/consultar-destino")
        with SessionLocal() as db:
            with pytest.raises(RegraNegocio, match="já recebeu"):
                incidentes.exigir_consulta(db, "OPERACAO", 5)
    finally:
        incidentes._CONSULTORES.pop("PSP", None)
