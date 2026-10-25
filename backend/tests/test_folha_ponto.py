"""Escalas, ponto eletrônico, tratamento de ponto, banco de horas e integração com a folha."""
from datetime import date, timedelta

from test_folha_apoio import COMP, dias_uteis, em, escala_comercial, funcionario, marcar, usuario


def _jornada_normal(f, dias, exceto=()):
    for d in dias:
        if d not in exceto:
            marcar(f["id"], f["filial_id"], em(d, "08:00"), em(d, "12:00"), em(d, "13:00"), em(d, "17:00"))


def test_escala_valida_limites_legais(client):
    base = {"codigo": "X", "descricao": "Inválida", "tipo_jornada": "SEMANAL", "carga_semanal": 44,
            "turno_inicio": "08:00", "turno_fim": "18:00", "intervalo_minutos": 60}
    sete = [{"dia_semana": d, "entrada": "08:00", "saida": "14:00", "intervalo_minutos": 15} for d in range(7)]
    r = client.post("/api/folha/escalas", json={**base, "dias": sete})
    assert r.status_code == 422 and "descanso semanal" in r.text
    longo = [{"dia_semana": d, "entrada": "07:00", "saida": "19:00", "intervalo_minutos": 60} for d in range(5)]
    r = client.post("/api/folha/escalas", json={**base, "dias": longo})
    assert r.status_code == 422 and "10 horas" in r.text
    sem_intervalo = [{"dia_semana": d, "entrada": "08:00", "saida": "16:00", "intervalo_minutos": 0} for d in range(5)]
    r = client.post("/api/folha/escalas", json={**base, "carga_semanal": 40, "dias": sem_intervalo})
    assert r.status_code == 422 and "intervalo" in r.text
    e = escala_comercial(client)
    assert e["carga_semanal"] == 40 and len(e["dias"]) == 5
    r = client.put(f"/api/folha/escalas/{e['id']}", json={**{k: e[k] for k in (
        "codigo", "descricao", "tipo_jornada", "turno_inicio", "turno_fim", "intervalo_minutos")},
        "carga_semanal": 39, "dias": [{k: x[k] for k in ("dia_semana", "entrada", "saida", "intervalo_minutos")}
                                      for x in e["dias"]]})
    assert r.status_code == 422 and "difere da soma" in r.text


def test_apuracao_ponto_ajuste_aprovacao_e_integracao_na_folha(client):
    carlos = funcionario(client, "0001")
    e = escala_comercial(client)
    r = client.post(f"/api/folha/escalas/{e['id']}/atribuir", json={"funcionario_id": carlos["id"], "inicio": str(COMP)})
    assert r.status_code == 200, r.text
    dias = dias_uteis(COMP.year, COMP.month)
    extra, falta, impar = dias[2], dias[5], dias[8]
    _jornada_normal(carlos, dias, exceto=(extra, falta, impar))
    marcar(carlos["id"], carlos["filial_id"], em(extra, "08:00"), em(extra, "12:00"), em(extra, "13:00"), em(extra, "19:00"))
    marcar(carlos["id"], carlos["filial_id"], em(impar, "08:00"), em(impar, "12:00"), em(impar, "13:00"))
    domingo = next(d for d in (COMP + timedelta(days=i) for i in range(28)) if d.weekday() == 6)
    marcar(carlos["id"], carlos["filial_id"], em(domingo, "08:00"), em(domingo, "12:00"))

    espelho = client.get(f"/api/folha/ponto/espelho?funcionario_id={carlos['id']}&inicio={extra}&fim={extra}").json()
    assert espelho[0]["resultado"]["he50"] == 120 and len(espelho[0]["marcacoes"]) == 4

    ap = client.post("/api/folha/ponto/apuracoes", json={"ano": COMP.year, "mes": COMP.month,
                                                        "funcionario_id": carlos["id"]})
    assert ap.status_code == 200, ap.text
    ap = ap.json()[0]
    assert ap["horas_extras_50"] == 2 and ap["horas_extras_100"] == 4 and ap["faltas"] == 1 and ap["dsr_perdidos"] == 1
    tipos = {o["tipo"] for o in ap["ocorrencias"]}
    assert {"FALTA", "MARCACAO_IMPAR", "HORA_EXTRA_50", "HORA_EXTRA_100"} <= tipos

    # marcação ímpar impede a aprovação até o tratamento
    r = client.post(f"/api/folha/ponto/apuracoes/{ap['id']}/aprovar")
    assert r.status_code == 422 and "ímpares" in r.text

    # inclusão manual com justificativa, aprovada por outro usuário (segregação)
    r = client.post("/api/folha/ponto/ajustes", json={
        "funcionario_id": carlos["id"], "operacao": "INCLUSAO", "data_hora": f"{impar}T17:00:00", "tipo": "SAIDA",
        "justificativa": "Esqueceu de registrar a saída; confirmado pelo gestor"})
    assert r.status_code == 201, r.text
    ajuste = r.json()
    r = client.post(f"/api/folha/ponto/ajustes/{ajuste['id']}/decidir", json={"aprovar": True})
    assert r.status_code == 422 and "registrou" in r.text
    _, outro = usuario(client, "PONTOAPR", {"RH_PONTO": ["consultar", "aprovar"]})
    r = client.post(f"/api/folha/ponto/ajustes/{ajuste['id']}/decidir", json={"aprovar": True}, headers=outro)
    assert r.status_code == 200 and r.json()["status"] == "APROVADA"

    # abono da falta com atestado e recálculo
    ap = client.post("/api/folha/ponto/apuracoes", json={"ano": COMP.year, "mes": COMP.month,
                                                        "funcionario_id": carlos["id"]}).json()[0]
    assert "MARCACAO_IMPAR" not in {o["tipo"] for o in ap["ocorrencias"]}
    oc_falta = next(o for o in ap["ocorrencias"] if o["tipo"] == "FALTA")
    r = client.post(f"/api/folha/ponto/apuracoes/{ap['id']}/justificar", json={
        "ocorrencia_id": oc_falta["id"], "justificativa": "Atestado médico de 1 dia apresentado", "abonar": True})
    assert r.status_code == 200 and r.json()["faltas"] == 0 and r.json()["dsr_perdidos"] == 0

    assert client.post(f"/api/folha/ponto/apuracoes/{ap['id']}/integrar").status_code == 422
    r = client.post(f"/api/folha/ponto/apuracoes/{ap['id']}/aprovar")
    assert r.status_code == 200 and r.json()["status"] == "APROVADA"
    r = client.post(f"/api/folha/ponto/apuracoes/{ap['id']}/integrar")
    assert r.status_code == 200 and r.json()["status"] == "INTEGRADA"

    lancs = client.get(f"/api/folha/lancamentos?ano={COMP.year}&mes={COMP.month}").json()
    eventos = {e["id"]: e["codigo"] for e in client.get("/api/folha/eventos").json()}
    por_codigo = {eventos[l["evento_id"]]: l["referencia"] for l in lancs if l["funcionario_id"] == carlos["id"]}
    assert por_codigo["002"] == 2 and por_codigo["003"] == 4 and "050" not in por_codigo

    folha = client.post("/api/folha/folhas", json={"ano": COMP.year, "mes": COMP.month, "tipo": "MENSAL"}).json()
    h = next(h for h in client.get(f"/api/folha/folhas/{folha['id']}/holerites").json()
             if h["funcionario_id"] == carlos["id"])
    itens = {i["codigo"]: i for i in h["itens"]}
    valor_hora = carlos["salario"] / 220
    assert abs(itens["002"]["valor"] - round(2 * valor_hora * 1.5, 2)) < 0.02
    assert "005" in itens  # DSR sobre as horas extras

    # ajuste em competência integrada é bloqueado
    r = client.post("/api/folha/ponto/ajustes", json={
        "funcionario_id": carlos["id"], "operacao": "INCLUSAO", "data_hora": f"{falta}T08:00:00",
        "justificativa": "Tentativa de ajuste após a integração"})
    assert r.status_code == 422 and "reabra" in r.text
    assert client.post(f"/api/folha/ponto/apuracoes/{ap['id']}/reabrir").status_code == 200
    assert not [l for l in client.get(f"/api/folha/lancamentos?ano={COMP.year}&mes={COMP.month}").json()
                if l["funcionario_id"] == carlos["id"]]


def test_banco_de_horas_credita_extra_e_debita_atraso(client):
    ana = funcionario(client, "0002")
    e = escala_comercial(client, "BH40", banco=True)
    client.post(f"/api/folha/escalas/{e['id']}/atribuir", json={"funcionario_id": ana["id"], "inicio": str(COMP)})
    dias = dias_uteis(COMP.year, COMP.month)
    _jornada_normal(ana, dias, exceto=(dias[1], dias[3]))
    marcar(ana["id"], ana["filial_id"], em(dias[1], "08:00"), em(dias[1], "12:00"), em(dias[1], "13:00"), em(dias[1], "20:00"))
    marcar(ana["id"], ana["filial_id"], em(dias[3], "08:00"), em(dias[3], "12:00"), em(dias[3], "13:00"), em(dias[3], "16:00"))
    ap = client.post("/api/folha/ponto/apuracoes", json={"ano": COMP.year, "mes": COMP.month,
                                                        "funcionario_id": ana["id"]}).json()[0]
    assert ap["banco_credito"] == 3 and ap["banco_debito"] == 1 and ap["horas_extras_50"] == 0 and ap["atrasos"] == 0
    banco = client.get(f"/api/folha/ponto/banco-horas?funcionario_id={ana['id']}").json()
    assert banco["saldo"] == 2


def test_apuracao_sem_escala_e_folha_fechada(client):
    carlos = funcionario(client, "0001")
    r = client.post("/api/folha/ponto/apuracoes", json={"ano": COMP.year, "mes": COMP.month,
                                                       "funcionario_id": carlos["id"]})
    assert r.status_code == 422 and "sem escala" in r.text
    r = client.post("/api/folha/ponto/ajustes", json={"funcionario_id": carlos["id"], "operacao": "INCLUSAO",
                                                     "data_hora": f"{date.today() + timedelta(days=2)}T08:00:00",
                                                     "justificativa": "Marcação futura não pode"})
    assert r.status_code == 422 and "futuro" in r.text
