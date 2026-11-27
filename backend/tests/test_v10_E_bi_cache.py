"""V10-BI-02 — cache do painel por escopo do usuário, com horário do snapshot."""
from app.modules.bi import cache

BI = "/api/bi"


def test_segundo_acesso_no_ttl_vem_do_cache_e_escopo_diferente_nao_reaproveita(client, monkeypatch):
    monkeypatch.setattr(cache, "DESLIGAR_NOS_TESTES", False)
    cache.limpar()
    a = client.get(f"{BI}/executivo").json()
    assert a["do_cache"] is False and a["snapshot_time"] and a["fonte_parcial"] is False
    b = client.get(f"{BI}/executivo").json()
    assert b["do_cache"] is True and b["snapshot_time"] == a["snapshot_time"]
    c = client.get(f"{BI}/executivo", params={"modulo": "VENDAS"}).json()  # outro escopo/consulta
    assert c["do_cache"] is False
    monkeypatch.setattr(cache, "TTL_SEGUNDOS", 0)
    assert client.get(f"{BI}/executivo").json()["do_cache"] is False  # TTL vencido recalcula
    cache.limpar()


def test_indicador_que_falha_marca_fonte_parcial_sem_derrubar_o_painel(client, monkeypatch):
    import dataclasses

    from app.modules.bi import metricas as mt
    from app.modules.bi.service import EXECUTIVO

    def quebrado(*a, **k):
        raise RuntimeError("fonte fora")
    codigo = EXECUTIVO["VENDAS"][0]
    monkeypatch.setitem(mt.METRICAS, codigo, dataclasses.replace(mt.METRICAS[codigo], valor=quebrado))
    r = client.get(f"{BI}/executivo")
    assert r.status_code == 200 and r.json()["fonte_parcial"] is True and codigo in str(r.json()["falhas"])
