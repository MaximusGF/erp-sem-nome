"""V10-LOG-02 (pacote A2, claude-2): agenda de entrega — slot por capacidade da equipe, prontidão da obra,
confirmação do cliente pelo portal e entrada da parada no roteiro."""
from datetime import date, timedelta

from tests.test_engenharia import _ambientes, _contrato
from tests.test_logistica import _id, _pedido, _peso
from tests.test_portais import SENHA, _conta, _erro, _ok

A = "/api/logistica/agenda"


def _dia(n=3) -> date:
    d = date.today() + timedelta(days=n)
    while d.weekday() == 6:
        d += timedelta(days=1)
    return d


def _equipe(client, nome="Equipe 1", capacidade=1000, **extra):
    return _ok(client.post(f"{A}/equipes", json={"nome": nome, "capacidade_kg_dia": capacidade, **extra}), 201)


def _cenario(client, qtd=10, capacidade=1000):
    produto = _peso(client, "1001", 50)
    cliente = client.get("/api/cadastros/parceiros").json()[0]["id"]
    ped = _pedido(client, cliente, produto, qtd)
    return ped, cliente, _equipe(client, capacidade=capacidade)


def test_proposta_de_slot_respeita_capacidade_e_ocupacao(client):
    ped, _, eq = _cenario(client)  # 500 kg para 1000 kg/dia
    props = _ok(client.get(f"{A}/propostas", params={"movimento_id": ped["id"], "limite": 3}))
    assert len(props) == 3 and props[0]["equipe_id"] == eq["id"] and props[0]["capacidade_restante_kg"] == 500
    a = _ok(client.post(A, json={"movimento_id": ped["id"], "equipe_id": eq["id"], "data": props[0]["data"],
                                 "slot_inicio": props[0]["slot_inicio"]}), 201)
    assert a["status"] == "PROPOSTO" and a["slot_fim"] > a["slot_inicio"]
    # segundo pedido no mesmo slot: recusado; a proposta não oferece mais o slot ocupado
    ped2 = _pedido(client, a["parceiro_id"], _peso(client, "1001", 50), 4)
    _erro(client.post(A, json={"movimento_id": ped2["id"], "equipe_id": eq["id"], "data": props[0]["data"],
                               "slot_inicio": props[0]["slot_inicio"]}), "ocupado")
    novas = _ok(client.get(f"{A}/propostas", params={"movimento_id": ped2["id"], "limite": 50}))
    assert not any(p["data"] == props[0]["data"] and p["slot_inicio"] == props[0]["slot_inicio"] for p in novas)
    _erro(client.post(A, json={"movimento_id": ped["id"], "equipe_id": eq["id"], "data": str(_dia(5)),
                               "slot_inicio": "08:00"}), "já tem entrega agendada")


def test_slot_acima_da_capacidade_diaria_e_recusado(client):
    ped, _, eq = _cenario(client, qtd=10, capacidade=400)  # 500 kg > 400 kg/dia
    assert _ok(client.get(f"{A}/propostas", params={"movimento_id": ped["id"]})) == []
    _erro(client.post(A, json={"movimento_id": ped["id"], "equipe_id": eq["id"], "data": str(_dia()),
                               "slot_inicio": "08:00"}), "capacidade do dia excedida")
    _erro(client.post(A, json={"movimento_id": ped["id"], "equipe_id": eq["id"], "data": str(_dia()),
                               "slot_inicio": "08:07"}), "não é um slot")


def test_obra_nao_apta_bloqueia_o_agendamento(client):
    ped, cliente, eq = _cenario(client)
    c = _contrato(client, em_obra=False)
    item = c["checklist"][0]["id"]
    c = _ambientes(client, c, ("Cozinha",), respostas=[{"item_id": item, "resposta": "NAO"}])
    amb = c["ambientes_detalhe"][0]["id"]
    corpo = {"movimento_id": ped["id"], "equipe_id": eq["id"], "data": str(_dia()), "slot_inicio": "08:00",
             "contrato_id": c["id"], "ambiente_id": amb}
    r = client.post(A, json=corpo)
    if r.status_code == 422 and "outro cliente" in r.text:  # contrato de outro cliente: usa o do contrato
        ped = _pedido(client, c["cliente_id"], _peso(client, "1001", 50), 10)
        corpo["movimento_id"] = ped["id"]
        r = client.post(A, json=corpo)
    _erro(r, "obra não apta")


def test_cliente_confirma_ou_pede_outra_janela_pelo_portal(client):
    ped, cliente, eq = _cenario(client)
    _, h = _conta(client, "CLIENTE", cliente, "entregas@cliente.com.br", "Recebimento")
    a = _ok(client.post(A, json={"movimento_id": ped["id"], "equipe_id": eq["id"], "data": str(_dia()),
                                 "slot_inicio": "08:00"}), 201)
    P = "/api/portal-cliente/agenda-entregas"
    lista = _ok(client.get(P, headers=h))
    assert lista[0]["id"] == a["id"] and lista[0]["pode_responder"]
    _erro(client.post(f"{P}/{a['id']}/responder", headers=h, json={"acao": "CONFIRMAR"}), "quem vai receber")
    r = _ok(client.post(f"{P}/{a['id']}/responder", headers=h,
                        json={"acao": "CONFIRMAR", "responsavel_recebimento": "Dona Marta"}))
    assert r["status"] == "CONFIRMADO" and r["responsavel_recebimento"] == "Dona Marta"
    _erro(client.post(f"{P}/{a['id']}/responder", headers=h, json={"acao": "CONFIRMAR",
                                                                   "responsavel_recebimento": "Dona Marta"}), "não aguarda")
    interno = _ok(client.get(f"{A}/{a['id']}"))
    assert interno["cliente_resposta"] == "CONFIRMOU" and interno["cliente_resposta_canal"] == "PORTAL"

    # outra janela: libera o slot e fica registrado
    ped2 = _pedido(client, cliente, _peso(client, "1001", 50), 2)
    b = _ok(client.post(A, json={"movimento_id": ped2["id"], "equipe_id": eq["id"], "data": str(_dia()),
                                 "slot_inicio": "10:00"}), 201)
    _erro(client.post(f"{P}/{b['id']}/responder", headers=h, json={"acao": "OUTRA_JANELA"}), "janela desejada")
    r = _ok(client.post(f"{P}/{b['id']}/responder", headers=h,
                        json={"acao": "OUTRA_JANELA", "janela_sugerida": "semana que vem, à tarde"}))
    assert r["status"] == "OUTRA_JANELA"
    novo = _ok(client.post(f"{A}/{b['id']}/reagendar", json={"data": str(_dia(4)), "slot_inicio": "10:00"}))
    assert novo["status"] == "PROPOSTO" and novo["janela_sugerida"] is None


def test_entrega_confirmada_vira_parada_do_roteiro_e_so_ela(client):
    ped, cliente, eq = _cenario(client)
    dia = _dia()
    a = _ok(client.post(A, json={"movimento_id": ped["id"], "equipe_id": eq["id"], "data": str(dia),
                                 "slot_inicio": "08:00"}), 201)
    rot = _ok(client.post("/api/logistica/roteiros", json={
        "data": str(dia), "centro_distribuicao": "CD São Paulo", "cd_latitude": -23.55, "cd_longitude": -46.63,
        "hora_saida": "07:00", "capacidade_kg": 2000, "paradas": []}), 201)
    corpo = {"roteiro_id": rot["id"], "latitude": -23.6, "longitude": -46.7}
    _erro(client.post(f"{A}/{a['id']}/roteiro", json=corpo), "só entrega confirmada")
    _ok(client.post(f"{A}/{a['id']}/resposta-cliente", json={"acao": "CONFIRMAR", "canal": "TELEFONE",
                                                             "responsavel_recebimento": "Seu João"}))
    r = _ok(client.post(f"{A}/{a['id']}/roteiro", json=corpo))
    assert r["status"] == "NO_ROTEIRO" and r["roteiro_id"] == rot["id"]
    parada = _ok(client.get(f"/api/logistica/roteiros/{rot['id']}"))["paradas"][0]
    assert parada["movimento_id"] == ped["id"] and parada["janela_inicio"] == "08:00" and parada["peso"] == 500
    _erro(client.post(f"{A}/{a['id']}/cancelar", json={"motivo": "cliente desistiu"}), "retire a parada")
