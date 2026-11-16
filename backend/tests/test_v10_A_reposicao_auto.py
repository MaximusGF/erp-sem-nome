"""V10 pacote A — AUT-016: reposição diária automática com teto de valor e origem na requisição."""
from datetime import datetime

from sqlalchemy import select

from app.database import SessionLocal
from app.modules.compras.models import Requisicao
from app.modules.estoque import reposicao_v10
from app.modules.estoque.models_wms import SugestaoReposicao
from tests.test_estoque_wms import _entrar, _erro, _local, _ok, _produto


def _preparar(client):
    produto, local = _produto(client, "1002"), _local(client)
    _ok(client.post("/api/estoque/reposicao/parametros", json={
        "produto_id": produto, "local_id": local, "estoque_minimo": 10, "estoque_maximo": 50, "estoque_seguranca": 5,
        "lead_time_dias": 10}), 201)
    _entrar(client, produto, 4, custo=9)  # sugere 46 un x 9 = 414


def test_reposicao_automatica_exige_teto_e_gera_requisicao_rascunho_com_origem(client):
    _preparar(client)
    _erro(client.put("/api/estoque/reposicao/automatica", json={"ativo": True, "teto_valor": 0}), "teto")
    assert _ok(client.put("/api/estoque/reposicao/automatica", json={"ativo": True, "teto_valor": 1000}))["ativo"]
    with SessionLocal() as db:
        r = reposicao_v10.reposicao_diaria(db, forcar=True)
        db.commit()
        assert r["requisicoes"] == 1 and r["acima_do_teto"] == 0
        s = db.scalars(select(SugestaoReposicao).where(SugestaoReposicao.status == "REQUISITADA")).all()[-1]
        req = db.get(Requisicao, s.requisicao_id)
        assert req.status == "RASCUNHO" and req.origem == f"SUGESTAO:{s.id}"


def test_sugestao_acima_do_teto_fica_pendente_com_motivo(client):
    _preparar(client)
    _ok(client.put("/api/estoque/reposicao/automatica", json={"ativo": True, "teto_valor": 100}))
    with SessionLocal() as db:
        r = reposicao_v10.reposicao_diaria(db, forcar=True)
        db.commit()
        assert r["requisicoes"] == 0 and r["acima_do_teto"] == 1
        s = db.scalars(select(SugestaoReposicao).where(SugestaoReposicao.status == "PENDENTE")).all()[-1]
        assert "Acima do teto" in s.motivo
    _ok(client.put("/api/estoque/reposicao/automatica", json={"ativo": False, "teto_valor": 100}))
    with SessionLocal() as db:
        assert reposicao_v10.reposicao_diaria(db, forcar=True)["acima_do_teto"] == 0
