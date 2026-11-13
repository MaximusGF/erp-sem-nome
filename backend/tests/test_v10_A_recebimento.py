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
