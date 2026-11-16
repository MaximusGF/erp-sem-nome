"""V10 pacote A — V10-EST-05: tom/calibre do lote, separação num só tom e amostra de showroom que sai do disponível."""
from datetime import datetime
from decimal import Decimal


from app.database import SessionLocal
from app.modules.cadastros.complementos_one import ComplementoProduto
from app.modules.estoque import nucleo
from tests.test_estoque_wms import _controles, _entrar, _erro, _local, _ok, _produto


def _lote(client, produto, numero):
    return next(l["id"] for l in client.get(f"/api/estoque/lotes?produto_id={produto}").json() if l["numero"] == numero)


def test_separacao_sai_de_um_unico_tom_e_lote_sem_tom_nao_vende(client):
    produto, local = _produto(client, "1002"), _local(client)
    _controles(client, produto, controla_lote=True)
    _entrar(client, produto, 5, lote="A1")
    _entrar(client, produto, 10, lote="B1")
    with SessionLocal() as db:
        db.add(ComplementoProduto(produto_id=produto, rastreia_lote_tonalidade=True, atualizado_em=datetime.now()))
        db.commit()
        assert nucleo.sugerir_fefo(db, produto, local, Decimal(3)) == []  # nenhum lote com tom informado
    a, b = _lote(client, produto, "A1"), _lote(client, produto, "B1")
    _ok(client.put(f"/api/estoque/lotes/{a}/tonalidade", json={"tonalidade": "t1", "calibre": "c1"}))
    _ok(client.put(f"/api/estoque/lotes/{b}/tonalidade", json={"tonalidade": "t2", "calibre": "c1"}))
    with SessionLocal() as db:
        plano = nucleo.sugerir_fefo(db, produto, local, Decimal(8))
        assert {p.lote_id for p, _ in plano} == {b}
    r = _ok(client.put(f"/api/estoque/lotes/{a}/tonalidade", json={"tonalidade": "t2", "calibre": "c9"}))
    assert r["status"] == "BLOQUEADO" and "Calibre" in r["motivo_bloqueio"]
    _erro(client.put(f"/api/estoque/lotes/{a}/tonalidade", json={"tonalidade": " ", "calibre": "c1"}), "tonalidade")


def test_amostra_sai_do_disponivel_e_volta_na_devolucao(client):
    produto, local = _produto(client, "1002"), _local(client)
    _entrar(client, produto, 10)
    am = _ok(client.post("/api/estoque/amostras-showroom", json={
        "produto_id": produto, "local_id": local, "quantidade": 8, "responsavel": "Showroom SP"}), 201)
    _erro(client.post("/api/estoque/amostras-showroom", json={
        "produto_id": produto, "local_id": local, "quantidade": 5, "responsavel": "Showroom RJ"}), "insuficiente")
    _ok(client.post(f"/api/estoque/amostras-showroom/{am['id']}/devolver"))
    _erro(client.post(f"/api/estoque/amostras-showroom/{am['id']}/devolver"), "já devolvida")
    _ok(client.post("/api/estoque/amostras-showroom", json={
        "produto_id": produto, "local_id": local, "quantidade": 5, "responsavel": "Showroom RJ"}), 201)
