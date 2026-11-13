"""V10 pacote E2 — fiscal: causa por cStat e retentativa das transitórias (AUT-059)."""
from datetime import datetime, timedelta

from app.database import SessionLocal


def _nf_rejeitada(client, cstats):
    from app.modules.fiscal.dominio10 import registrar_rejeicao
    from app.modules.movimentos.models import Movimento
    from tests.test_nfe import _emitir_nf, _subir_certificado
    _subir_certificado(client)
    nf = _emitir_nf(client)
    with SessionLocal() as db:
        m = db.get(Movimento, nf["id"])
        m.status_nfe = "REJEITADA"
        for c in cstats:
            registrar_rejeicao(db, m, c, f"motivo {c}")
        db.commit()
    return nf


def test_aut059_cstat_539_e_duplicidade_e_nao_entra_na_fila_de_retentativa(client):
    nf = _nf_rejeitada(client, ["539"])
    linha = next(x for x in client.get("/api/fiscal/rejeicoes/classificadas").json() if x["movimento_id"] == nf["id"])
    assert linha["categoria"] == "DUPLICIDADE" and linha["transitoria"] is False and linha["sugestao"]
    assert client.get("/api/fiscal/rejeicoes/classificadas?categoria=SCHEMA").json() == []
    assert client.post("/api/fiscal/rejeicoes/retentativas/avaliar").status_code == 200
    assert all(r["movimento_id"] != nf["id"] for r in client.get("/api/fiscal/rejeicoes/retentativas").json())
    assert client.post(f"/api/fiscal/nfe/{nf['id']}/transmitir").status_code == 422  # XML igual não é reenviado


def test_aut059_transitoria_108_vira_pronta_apos_backoff_e_esgota_no_limite(client):
    from app.modules.fiscal.rejeicoes_causa import avaliar_retentativas
    nf = _nf_rejeitada(client, ["108"])
    with SessionLocal() as db:
        avaliar_retentativas(db, datetime.now())
        db.commit()
    r = next(x for x in client.get("/api/fiscal/rejeicoes/retentativas").json() if x["movimento_id"] == nf["id"])
    assert r["estado"] == "AGUARDANDO" and r["tentativas"] == 0
    with SessionLocal() as db:
        res = avaliar_retentativas(db, datetime.now() + timedelta(hours=1))
        db.commit()
    assert res["prontas"] >= 1
    r = next(x for x in client.get("/api/fiscal/rejeicoes/retentativas").json() if x["movimento_id"] == nf["id"])
    assert r["estado"] == "PRONTA"
    # mais três rejeições transitórias: passa do limite e exige análise humana
    from app.modules.fiscal.dominio10 import registrar_rejeicao
    from app.modules.movimentos.models import Movimento
    with SessionLocal() as db:
        m = db.get(Movimento, nf["id"])
        for _ in range(3):
            registrar_rejeicao(db, m, "108", "serviço paralisado")
        avaliar_retentativas(db, datetime.now() + timedelta(days=1))
        db.commit()
    r = next(x for x in client.get("/api/fiscal/rejeicoes/retentativas").json() if x["movimento_id"] == nf["id"])
    assert r["estado"] == "ESGOTADA" and r["tentativas"] == 3
