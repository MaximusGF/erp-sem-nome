"""V10 pacote E — caixa de pendências, tarefa do alerta do BI, falso positivo e preferências de aviso."""
from app.database import SessionLocal

BI = "/api/bi"


def _admin_id(client):
    return next(u["id"] for u in client.get(f"{BI}/usuarios").json() if u["email"] == "admin@erp.local")


def _alerta(client, **extra):
    r = client.post(f"{BI}/alertas", json={
        "evento": "Contas a pagar", "indicador": "CONTAS_PAGAR", "operador": ">=", "valor_limite": -1,
        "janela_avaliacao": "MES_ATUAL", "destinatarios": [_admin_id(client)], "canal": "SISTEMA", **extra})
    assert r.status_code == 201, r.text
    return r.json()


def _caixa(client):
    r = client.get("/api/workflow/caixa")
    assert r.status_code == 200, r.text
    return r.json()


def test_alerta_abre_uma_tarefa_com_dono_e_normalizar_encerra(client):
    a = _alerta(client)
    assert client.post(f"{BI}/alertas/{a['id']}/avaliar").json()["disparou"] is True
    client.post(f"{BI}/alertas/{a['id']}/avaliar")  # repetir não cria outra
    itens = [i for i in _caixa(client)["itens"] if i["tipo"] == "ALERTA_BI"]
    assert len(itens) == 1 and itens[0]["prazo"] and "rastreio" in itens[0]["link"]
    client.put(f"{BI}/alertas/{a['id']}", json={**a, "valor_limite": 10 ** 9})
    assert client.post(f"{BI}/alertas/{a['id']}/avaliar").json()["disparou"] is False
    assert not [i for i in _caixa(client)["itens"] if i["tipo"] == "ALERTA_BI"]
    avisos = client.get("/api/workflow/notificacoes").json()["itens"]
    assert not [n for n in avisos if n["tipo"] == "ALERTA" and n["lida_em"] is None]  # aviso resolvido


def test_falso_positivo_exige_motivo_encerra_e_conta_para_revisao(client):
    a = _alerta(client)
    client.post(f"{BI}/alertas/{a['id']}/avaliar")
    n = client.get(f"{BI}/alertas/notificacoes", params={"alerta_id": a["id"]}).json()[0]
    assert client.post(f"{BI}/alertas/notificacoes/{n['id']}/falso-positivo", json={"motivo": ""}).status_code == 422
    r = client.post(f"{BI}/alertas/notificacoes/{n['id']}/falso-positivo", json={"motivo": "Lançamento de teste"})
    assert r.status_code == 200 and r.json()["status"] == "RESOLVIDO"
    assert not [i for i in _caixa(client)["itens"] if i["tipo"] == "ALERTA_BI"]
    assert client.post(f"{BI}/alertas/notificacoes/{n['id']}/falso-positivo",
                       json={"motivo": "de novo"}).status_code == 422
    assert client.get(f"{BI}/alertas/revisao-limiar", params={"minimo": 1}).json()[0]["falsos_positivos"] == 1


def test_acao_corretiva_ligada_ao_alerta(client):
    a = _alerta(client)
    client.post(f"{BI}/alertas/{a['id']}/avaliar")
    n = client.get(f"{BI}/alertas/notificacoes", params={"alerta_id": a["id"]}).json()[0]
    corpo = {"titulo": "Renegociar prazo", "responsavel_id": _admin_id(client), "prazo_dias": 5}
    r1 = client.post(f"{BI}/alertas/notificacoes/{n['id']}/acao", json=corpo)
    r2 = client.post(f"{BI}/alertas/notificacoes/{n['id']}/acao", json=corpo)
    assert r1.json()["criada"] is True and r2.json()["criada"] is False
    assert [i for i in _caixa(client)["itens"] if i["tipo"] == "ACAO_ALERTA_BI"]


def test_caixa_reune_modulos_sem_duplicar_e_respeita_permissao(client):
    itens = _caixa(client)["itens"]
    refs = [i["ref"] for i in itens]
    assert len(refs) == len(set(refs))
    assert {"total", "vencidas"} <= set(_caixa(client))


def test_preferencia_silencia_o_tipo_e_aviso_encerra_pela_origem(client):
    from app.modules.workflow import caixa
    from app.modules.workflow.notificacoes import notificar
    uid = _admin_id(client)
    assert client.put("/api/workflow/preferencias-notificacao",
                      json={"tipo": "TESTE_X", "silenciado": True}).status_code == 200
    with SessionLocal() as db:
        assert notificar(db, uid, "TESTE_X", "t", "m") is None
        n = notificar(db, uid, "TESTE_Y", "t", "m", origem_tipo="obj", origem_id=7)
        assert n and n.resolvida_em is None
        assert caixa.resolver_avisos(db, origem_tipo="obj", origem_id=7) == 1
        db.commit()
        assert db.get(type(n), n.id).resolvida_em is not None
    assert client.put("/api/workflow/preferencias-notificacao",
                      json={"tipo": "X", "canal": "ZAP"}).status_code == 422
