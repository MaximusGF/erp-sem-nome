"""V10 pacote B — AUT-030 / V10-SUP-01: gatilho de manutenção por uso (horímetro) e por incidentes."""
from datetime import date, datetime, timedelta

from test_manutencao import HOJE, _agora, _equipamento, _erro, _ok

M = "/api/manutencao"


def _plano_uso(client, e, intervalo=100):
    corpo = {"equipamento_id": e["id"], "descricao": "Troca de óleo por uso", "periodicidade": "ANUAL",
             "proxima_execucao": str(HOJE + timedelta(days=300)), "tempo_padrao_horas": 2, "tecnico_equipe": "Equipe A",
             "checklist": "Óleo e filtro", "gatilho_uso_intervalo": intervalo, "gatilho_uso_unidade": "HORAS",
             "tarefas": [{"etapa": 1, "descricao": "Trocar óleo", "tempo_horas": 2, "criterio_aceite": "Nível no visor"}]}
    p = _ok(client.post(f"{M}/planos", json=corpo), 201)
    return _ok(client.post(f"{M}/planos/{p['id']}/ativar"))


def _leitura(client, e, valor, dias=0, **extra):
    return client.post(f"{M}/equipamentos/{e['id']}/leituras", json={
        "data": str(HOJE - timedelta(days=dias)), "valor": valor, "unidade": "HORAS", **extra})


def test_leitura_acima_do_intervalo_gera_uma_os_e_nao_duplica(client):
    e = _equipamento(client, "PRENSA-01")
    p = _plano_uso(client, e, 100)
    assert p["gatilho_uso_intervalo"] == 100
    _ok(_leitura(client, e, 1000, 5), 201)  # primeira leitura: define a base
    _ok(_leitura(client, e, 1050, 3), 201)
    _ok(_leitura(client, e, 1100, 1), 201)  # +100 desde a base: gera
    ordens = [o for o in _ok(client.get(f"{M}/ordens")) if o["equipamento_id"] == e["id"]]
    assert len(ordens) == 1 and ordens[0]["tipo"] == "PREVENTIVA" and ordens[0]["plano_id"] == p["id"]
    _ok(_leitura(client, e, 1300, 0), 201)  # OS ainda aberta: não duplica
    assert len([o for o in _ok(client.get(f"{M}/ordens")) if o["equipamento_id"] == e["id"]]) == 1


def test_leitura_menor_que_a_anterior_e_recusada(client):
    e = _equipamento(client, "PRENSA-02")
    _ok(_leitura(client, e, 500, 2), 201)
    _erro(_leitura(client, e, 450, 0), "não anda para trás")
    _erro(client.post(f"{M}/equipamentos/{e['id']}/leituras", json={"data": str(HOJE), "valor": 600, "unidade": "KM"}),
          "unidade")


def test_gatilho_exige_intervalo_e_unidade_juntos(client):
    e = _equipamento(client, "PRENSA-03")
    corpo = {"equipamento_id": e["id"], "descricao": "Plano sem unidade", "periodicidade": "MENSAL",
             "proxima_execucao": str(HOJE + timedelta(days=3)), "tempo_padrao_horas": 1, "tecnico_equipe": "Equipe A",
             "checklist": "Conferir tudo", "gatilho_uso_intervalo": 50,
             "tarefas": [{"etapa": 1, "descricao": "Ver tudo", "tempo_horas": 1, "criterio_aceite": "Sem falha"}]}
    _erro(client.post(f"{M}/planos", json=corpo), "intervalo e a unidade")


def test_tres_paradas_em_30_dias_geram_os_preditiva_uma_vez(client):
    from app.database import SessionLocal
    from app.modules.manutencao.gatilhos_v10 import gerar_por_incidentes
    e = _equipamento(client, "PRENSA-04")
    for i in range(3):
        _ok(client.post(f"{M}/paradas", json={
            "equipamento_id": e["id"], "inicio": _agora(-(48 - i * 12)), "fim": _agora(-(47 - i * 12)),
            "causa_provavel": "Falha no motor", "impacto_servico": "Linha parada"}), 201)
    with SessionLocal() as db:
        assert len(gerar_por_incidentes(db)) == 1
        db.commit()
        assert gerar_por_incidentes(db) == []  # OS preditiva aberta: não repete
    ordens = [o for o in _ok(client.get(f"{M}/ordens")) if o["equipamento_id"] == e["id"]]
    assert len(ordens) == 1 and ordens[0]["tipo"] == "PREDITIVA"


def test_duas_paradas_nao_geram_os(client):
    from app.database import SessionLocal
    from app.modules.manutencao.gatilhos_v10 import gerar_por_incidentes
    e = _equipamento(client, "PRENSA-05")
    for i in range(2):
        _ok(client.post(f"{M}/paradas", json={
            "equipamento_id": e["id"], "inicio": _agora(-(48 - i * 12)), "fim": _agora(-(47 - i * 12)),
            "causa_provavel": "Falha no motor", "impacto_servico": "Linha parada"}), 201)
    with SessionLocal() as db:
        assert gerar_por_incidentes(db) == []
