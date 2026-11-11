"""V10 pacote A — AUT-025: a reserva comercial (crm_reservas) entra no disponível do estoque e reservar trava o saldo."""
from datetime import date, timedelta

from sqlalchemy.dialects import postgresql

from tests.test_comercial_crm import API, _cliente, _estoque, _local, _pedido, _produto

HOJE = date.today()


def _reservar(client, quantidade, cliente=None):
    return client.post(f"{API}/reservas", json={
        "cliente_id": cliente or _cliente(client), "produto_id": _produto(client), "local_id": _local(client),
        "quantidade": quantidade, "validade": str(HOJE + timedelta(days=5))})


def test_reserva_comercial_tira_o_saldo_do_disponivel_do_estoque(client):
    _estoque(client, quantidade=5)
    assert _reservar(client, 5).status_code == 201
    produto, local = _produto(client), _local(client)
    atp = client.get("/api/estoque/disponivel-a-prometer", params={"produto_id": produto, "local_id": local})
    assert atp.status_code == 200, atp.text
    assert float(atp.json()["disponivel"]) == 0 and float(atp.json()["reservado_comercial"]) == 5
    # a reserva do estoque (requisição, separação, OS) não consome o que o comercial reservou
    r = client.post("/api/estoque/reservas", json={"local_id": local, "itens": [{"produto_id": produto,
                                                                                    "quantidade": 1}]})
    assert r.status_code == 422 and "disponível" in r.json()["detail"]
    # o disponível do comercial não desconta a reserva duas vezes
    d = client.get(f"{API}/reservas/disponibilidade", params={"produto_id": produto, "local_id": local}).json()
    assert d["reservado"] == 5 and d["disponivel"] == 0 and d["saldo_fisico"] == 5


def test_nota_de_outro_cliente_nao_consome_a_reserva_comercial(client):
    _estoque(client, quantidade=5)
    assert _reservar(client, 5).status_code == 201
    outro = _pedido(client, 2, cliente=_cliente(client, "Maria da Silva"), cond="001")
    r = client.post(f"/api/movimentos/{outro['id']}/faturar")
    assert r.status_code == 422 and "Estoque reservado" in r.json()["detail"]


def test_nota_do_proprio_cliente_usa_a_reserva_dele(client):
    _estoque(client, quantidade=5)
    assert _reservar(client, 5).status_code == 201
    pedido = _pedido(client, 5)
    r = client.post(f"/api/movimentos/{pedido['id']}/faturar")
    assert r.status_code == 201, r.text


def test_reserva_comercial_sequencial_do_ultimo_saldo_so_uma_passa(client):
    _estoque(client, quantidade=5)
    assert _reservar(client, 5).status_code == 201
    r = _reservar(client, 1, cliente=_cliente(client, "Maria da Silva"))
    assert r.status_code == 422 and "Disponível de 1001 no local é 0" in r.json()["detail"]


def test_reservar_trava_a_linha_de_saldo_antes_de_ler_o_disponivel(client, monkeypatch):
    from app.modules.estoque import service as estoque

    chamadas = []
    original = estoque.travar_saldo
    monkeypatch.setattr(estoque, "travar_saldo", lambda db, p, l: (chamadas.append((p, l)), original(db, p, l)))
    _estoque(client, quantidade=5)
    assert _reservar(client, 2).status_code == 201
    produto, local = _produto(client), _local(client)
    assert (produto, local) in chamadas
    r = client.post("/api/estoque/reservas", json={"local_id": local, "itens": [{"produto_id": produto,
                                                                                    "quantidade": 1}]})
    assert r.status_code == 201 and chamadas.count((produto, local)) == 2

    class _Db:
        def execute(self, stmt):
            self.sql = str(stmt.compile(dialect=postgresql.dialect()))

    db = _Db()
    original(db, produto, local)
    assert "FOR UPDATE" in db.sql
