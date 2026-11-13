"""V10 pacote A — AUT-023 e V10-EST-03: plano cíclico por risco, agenda semanal e movimento após o congelamento."""
from sqlalchemy import select

from app.database import SessionLocal
from app.modules.estoque import inventario_ciclico_v10 as cic
from app.modules.estoque.models_wms import Inventario
from tests.test_estoque_wms import _entrar, _erro, _local, _ok, _produto


def _preparar(client):
    local = _local(client)
    a, b = _produto(client, "1002"), _produto(client, "1001")
    _entrar(client, a, 100, custo=50)   # valor alto
    _entrar(client, b, 5, custo=1)      # valor baixo
    return local, a, b


def test_plano_ciclico_escolhe_por_risco_e_nao_repete_item_recente(client):
    local, a, b = _preparar(client)
    sug = _ok(client.get(f"/api/estoque/inventarios/ciclico/sugestao?local_id={local}&itens=1&dias=30"))
    assert len(sug) == 1 and sug[0]["produto_id"] == a
    r = _ok(client.post("/api/estoque/inventarios/ciclico/gerar", json={"local_id": local, "ativo": True, "itens": 1,
                                                                        "dias_sem_recontar": 30}), 201)
    assert r["itens"] == 1
    r2 = _ok(client.post("/api/estoque/inventarios/ciclico/gerar", json={"local_id": local, "ativo": True, "itens": 60,
                                                                         "dias_sem_recontar": 30}), 201)
    assert r2["itens"] >= 1 and a not in [x["produto_id"] for x in _ok(client.get(f"/api/estoque/inventarios/ciclico/sugestao?local_id={local}&itens=60&dias=30"))]
    _erro(client.post("/api/estoque/inventarios/ciclico/gerar", json={"local_id": local, "ativo": True, "itens": 60,
                                                                      "dias_sem_recontar": 30}), "Nenhum produto elegível")


def test_rotina_semanal_cria_inventario_so_quando_ligada(client):
    local, a, b = _preparar(client)
    with SessionLocal() as db:
        assert cic.rotina_semanal(db, forcar=True)["inventarios"] == 0
    _ok(client.put("/api/estoque/inventarios/ciclico/plano", json={"local_id": local, "ativo": True, "itens": 2,
                                                                   "dias_sem_recontar": 30}))
    with SessionLocal() as db:
        assert cic.rotina_semanal(db, forcar=True)["inventarios"] == 1
        db.commit()
        assert db.scalars(select(Inventario).where(Inventario.plano_contagem.like("Cíclico%"))).first() is not None


def test_movimento_apos_congelar_atualiza_item_nao_contado(client):
    local, a, b = _preparar(client)
    r = _ok(client.post("/api/estoque/inventarios/ciclico/gerar", json={"local_id": local, "ativo": True, "itens": 1,
                                                                       "dias_sem_recontar": 30}), 201)
    _ok(client.post(f"/api/estoque/inventarios/{r['id']}/iniciar"))
    _entrar(client, a, 10, custo=50)
    c = _ok(client.post(f"/api/estoque/inventarios/{r['id']}/conferir-movimentos"))
    assert c["atualizados"] == 1
    assert _ok(client.post(f"/api/estoque/inventarios/{r['id']}/conferir-movimentos"))["atualizados"] == 0
