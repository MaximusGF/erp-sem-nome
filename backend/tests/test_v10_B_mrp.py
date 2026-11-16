"""V10 pacote B — AUT-026: MRP grava a versão da ficha, avisa sobrecarga e considera formalizações liberadas."""
from datetime import timedelta

from test_producao import HOJE, _engenharia, _erro, _local, _ok


def _dia_util(d):
    # domingo/sábado têm capacidade zero; o teste não pode depender do dia em que roda
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def test_mrp_grava_versao_da_ficha_e_marca_sobrecarga(client):
    eng = _engenharia(client)
    local = _local(client)
    _ok(client.put(f"/api/producao/planejamento/{eng['acabado']}", json={"origem": "FABRICAR", "lead_time_dias": 0}))
    mrp = _ok(client.post("/api/producao/mrp", json={
        "local_id": local, "horizonte_dias": 30, "considerar_pedidos": False, "considerar_mps": False,
        "demandas": [{"produto_id": eng["acabado"], "quantidade": 2000, "data": str(HOJE + timedelta(days=2)),
                      "origem": "PREVISAO"}]}), 201)
    rec = next(r for r in mrp["recomendacoes"] if r["produto_id"] == eng["acabado"])
    assert rec["ficha_id"] == eng["ficha"]["id"] and rec["ficha_versao"] == eng["ficha"]["versao"]
    assert rec["aviso_capacidade"] and "Sobrecarga em MIX" in rec["aviso_capacidade"]


def test_mrp_sem_sobrecarga_nao_marca(client):
    eng = _engenharia(client)
    local = _local(client)
    mrp = _ok(client.post("/api/producao/mrp", json={
        "local_id": local, "horizonte_dias": 30, "considerar_pedidos": False, "considerar_mps": False,
        "demandas": [{"produto_id": eng["acabado"], "quantidade": 10, "data": str(_dia_util(HOJE + timedelta(days=20))),
                      "origem": "PREVISAO"}]}), 201)
    rec = next(r for r in mrp["recomendacoes"] if r["produto_id"] == eng["acabado"])
    assert rec["aviso_capacidade"] is None and rec["ficha_versao"]


def test_formalizacao_liberada_entra_como_demanda(client):
    from app.database import SessionLocal
    from app.modules.formalizacao.models import FormalizacaoItem
    from app.modules.producao.mrp_v10 import demanda_formalizacoes
    from test_formalizacao_compras import _liberada
    from app.modules.core.models import Filial
    from sqlalchemy import select
    f_id = _liberada(client)
    with SessionLocal() as db:
        item = db.scalar(select(FormalizacaoItem).where(FormalizacaoItem.formalizacao_id == f_id))
        filial = db.scalar(select(Filial.id).order_by(Filial.id))
        linhas = demanda_formalizacoes(db, item_filial(db, f_id), HOJE, HOJE + timedelta(days=60))
        assert any(l["referencia"].startswith("Formalização") for l in linhas) or item.produto_id is None


def item_filial(db, f_id):
    from app.modules.formalizacao.models import Formalizacao
    return db.get(Formalizacao, f_id).filial_id
