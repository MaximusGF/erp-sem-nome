"""Regressões das colisões entre os pacotes V10."""
from datetime import date, datetime, timedelta

from app.database import SessionLocal


def test_caixa_combina_politica_d_e_alerta_bi_e(client):
    from test_corporativo import _outro
    from test_v10_E_caixa_bi import _alerta
    uid, outro = _outro(client)
    p = client.post("/api/corporativo/politicas", json={
        "codigo": "POL-INTEGRACAO", "tipo": "COMPLIANCE", "titulo": "Conduta integrada",
        "aprovador_id": uid}).json()
    base = f"/api/corporativo/politicas/{p['id']}/versoes"
    client.post(base, json={"alteracao": "Inicial", "texto": "Texto da política de conduta."})
    client.post(f"{base}/1/enviar")
    assert client.post(f"{base}/1/decidir", json={"aprovar": True}, headers=outro).status_code == 200
    alerta = _alerta(client)
    assert client.post(f"/api/bi/alertas/{alerta['id']}/avaliar").status_code == 200
    r = client.get("/api/workflow/caixa")
    assert r.status_code == 200, r.text
    caixa = r.json()
    assert caixa["modulos_indisponiveis"] == []
    assert {"POLITICA", "ALERTA_BI"} <= {i["tipo"] for i in caixa["itens"]}
    assert len({i["ref"] for i in caixa["itens"]}) == caixa["total"]


def test_preferencias_d_e_compartilham_canais_e_preservam_criticos(client, monkeypatch):
    from app.modules.workflow import caixa, notificacoes
    from app.modules.workflow.models import PreferenciaNotificacao
    assert caixa.PreferenciaNotificacao is PreferenciaNotificacao
    monkeypatch.setattr(notificacoes, "_email", lambda *args: True)
    uid = client.get("/api/auth/me").json()["usuario"]["id"]
    assert client.put("/api/workflow/preferencias-notificacao", json={
        "tipo": "INTEGRACAO", "canal": "EMAIL", "silenciado": True}).status_code == 200
    with SessionLocal() as db:
        aviso = notificacoes.notificar(db, uid, "INTEGRACAO", "No sino", "Mensagem")
        assert aviso is not None and not aviso.email_enviado
        db.commit()
    assert client.put("/api/workflow/notificacoes/preferencias", json={
        "tipo": "INTEGRACAO", "silenciado": True}).status_code == 200
    with SessionLocal() as db:
        assert notificacoes.notificar(db, uid, "INTEGRACAO", "Silenciado", "Mensagem") is None
        critico = notificacoes.notificar(db, uid, "INTEGRACAO", "Crítico", "Mensagem", severidade="CRITICO")
        assert critico is not None and critico.severidade == "CRITICA"
        db.commit()


def test_caixa_aceita_datas_e_isola_falha_de_provedor(client, monkeypatch):
    from app.modules.workflow import caixa
    def falhar(db, ctx):
        raise ValueError("Provedor indisponível no teste")
    monkeypatch.setattr(caixa, "_PROVEDORES", {
        **caixa._PROVEDORES,
        "data": ("WKF_TAREFAS", "consultar", lambda db, ctx: [
            caixa.item("TESTE", "dia", "Dia", "/", date.today()),
            caixa.item("TESTE", "hora", "Hora", "/", datetime.now() + timedelta(days=1))]),
        "falho": ("WKF_TAREFAS", "consultar", falhar),
    })
    r = client.get("/api/workflow/caixa")
    assert r.status_code == 200, r.text
    assert r.json()["modulos_indisponiveis"] == ["falho"]
    assert [i["ref"] for i in r.json()["itens"] if i["tipo"] == "TESTE"] == ["dia", "hora"]
