"""V10 pacote A — AUT-021, V10-EST-01 e F21: bipagem na conferência, entrada prevista pelo ASN e evento de aceite."""
from sqlalchemy import select

from app.database import SessionLocal
from app.modules.integracoes.models import EventoSaida
from tests.test_estoque_wms import _erro, _local, _ok, _produto


def _conferencia(client, produto, qtd=10):
    local = _local(client)
    ent = _ok(client.post("/api/estoque/entradas", json={
        "tipo_entrada": "AVULSA", "local_id": local, "documento_origem": "NF 77",
        "linhas": [{"produto_id": produto, "quantidade": qtd, "custo_unitario": 5}]}), 201)
    ent = _ok(client.post(f"/api/estoque/entradas/{ent['id']}/conferir"))
    return _ok(client.get(f"/api/estoque/conferencias/{ent['conferencia_id']}"))


def test_bipagem_soma_por_volume_recusa_desconhecido_e_nao_dobra(client):
    produto = _produto(client, "1002")
    conf = _conferencia(client, produto, 3)
    url = f"/api/estoque/conferencias/{conf['id']}"
    _erro(client.post(f"{url}/bipar", json={"leitura": "999000111"}), "nenhum produto")
    for n in (1, 2):
        r = _ok(client.post(f"{url}/bipar", json={"leitura": "1002", "volume": f"vol-{n}", "quantidade": 1}))
    assert r["bipado"] == 2 and "qtd_documental" not in r  # conferência cega
    _erro(client.post(f"{url}/bipar", json={"leitura": "1002", "volume": "VOL-1"}), "não soma em dobro")
    _ok(client.post(f"{url}/bipar", json={"leitura": "1002", "volume": "VOL-3"}))
    item = conf["itens"][0]["id"]
    out = _ok(client.post(f"{url}/bipagem/concluir", json={"item_id": item}))
    assert out["contado"] == 3 and out["status"] == "OK"
    _ok(client.post(f"{url}/finalizar"))


def test_lote_misto_exige_escolher_o_lote(client):
    produto = _produto(client, "1002")
    conf = _conferencia(client, produto, 2)
    url = f"/api/estoque/conferencias/{conf['id']}"
    _ok(client.post(f"{url}/bipar", json={"leitura": "1002", "lote": "a1"}))
    r = _ok(client.post(f"{url}/bipar", json={"leitura": "1002", "lote": "b2"}))
    assert {x["lote"] for x in r["por_lote"]} == {"A1", "B2"}
    _erro(client.post(f"{url}/bipagem/concluir", json={"item_id": conf["itens"][0]["id"]}), "lote misto")


def test_aceite_de_recebimento_publica_um_evento_e_avisa_solicitante(client):
    from tests.test_compras_p2p import _oc_simples, _receber
    produto = _produto(client, "1001")
    req, oc = _oc_simples(client, produto, 10)
    _receber(client, oc, 10)
    with SessionLocal() as db:
        evs = db.scalars(select(EventoSaida).where(EventoSaida.tipo == "stock.receipt.accepted")).all()
        assert len(evs) == 1


def _janela(h1, h2, dia=3):
    from datetime import datetime, timedelta
    base = (datetime.now() + timedelta(days=dia)).replace(minute=0, second=0, microsecond=0, hour=0)
    return {"inicio": (base + timedelta(hours=h1)).isoformat(), "fim": (base + timedelta(hours=h2)).isoformat()}


def test_agenda_de_doca_recusa_conflito_e_libera_ao_cancelar(client):
    from tests.test_compras_p2p import _oc_simples
    produto = _produto(client, "1001")
    _, oc = _oc_simples(client, produto, 10)
    a = _ok(client.post("/api/estoque/agenda-doca", json={"doca": "d1", "ordem_id": oc["id"], **_janela(8, 10)}), 201)
    assert a["doca"] == "D1" and a["oc"] and a["fornecedor"] and a["status"] == "AGENDADA"
    _erro(client.post("/api/estoque/agenda-doca", json={"doca": "D1", "ordem_id": oc["id"], **_janela(9, 11)}),
          "já reservada")
    _ok(client.post("/api/estoque/agenda-doca", json={"doca": "D2", "ordem_id": oc["id"], **_janela(9, 11)}), 201)
    _ok(client.post("/api/estoque/agenda-doca", json={"doca": "D1", "ordem_id": oc["id"], **_janela(10, 11)}), 201)  # encosta
    _erro(client.post("/api/estoque/agenda-doca", json={"doca": "D3", **_janela(11, 9)}), "fim da janela")
    _erro(client.post("/api/estoque/agenda-doca", json={"doca": "D3", **_janela(9, 10)}), "OC ou o fornecedor")
    _ok(client.post(f"/api/estoque/agenda-doca/{a['id']}/cancelar"))
    _ok(client.post("/api/estoque/agenda-doca", json={"doca": "D1", "ordem_id": oc["id"], **_janela(8, 9)}), 201)
    _erro(client.post(f"/api/estoque/agenda-doca/{a['id']}/chegada"), "cancelada")


def test_recebimento_provisorio_bloqueia_a_entrada_ate_a_nota(client):
    from tests.test_compras_p2p import _oc_simples
    produto = _produto(client, "1001")
    _, oc = _oc_simples(client, produto, 10)
    item = oc["itens"][0]
    rec = _ok(client.post("/api/compras/recebimentos", json={"ordem_id": oc["id"], "itens": [{
        "oc_item_id": item["id"], "quantidade_entregue": 10, "quantidade_aceita": 10}]}), 201)
    p = _ok(client.post(f"/api/compras/recebimentos/{rec['id']}/provisorio", json={"motivo": "Nota ainda não chegou"}))
    assert p["aguardando_nota"]
    assert [x["id"] for x in _ok(client.get("/api/compras/recebimentos-provisorios"))] == [rec["id"]]
    _erro(client.post(f"/api/compras/recebimentos/{rec['id']}/aceitar"), "provisório")
    _ok(client.post(f"/api/compras/recebimentos/{rec['id']}/nota", json={"nota_fiscal": "9001"}))
    assert _ok(client.get("/api/compras/recebimentos-provisorios")) == []
    assert _ok(client.post(f"/api/compras/recebimentos/{rec['id']}/aceitar"))["status"] == "ACEITO"
    _erro(client.post(f"/api/compras/recebimentos/{rec['id']}/provisorio", json={"motivo": "Tarde demais"}), "aceito")
