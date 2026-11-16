"""V10 pacote B — AUT-031 / V10-PROJ-01: formalização liberada abre o contrato da engenharia com os ambientes."""
from test_formalizacao_compras import _liberada
from test_formalizacao import _dossie
from test_engenharia import _erro, _ok


def _contratos(client, dossie_id):
    from app.database import SessionLocal
    from app.modules.engenharia.models import ContratoEngenharia
    from sqlalchemy import select
    with SessionLocal() as db:
        return [{"id": c.id} for c in db.scalars(select(ContratoEngenharia).where(ContratoEngenharia.dossie_id == dossie_id))]


def test_liberar_formalizacao_cria_um_contrato_com_os_ambientes_e_nao_duplica(client):
    f_id = _liberada(client)
    f = _ok(client.get(f"/api/comercial/formalizacoes/{f_id}"))
    dossie_id = f["formalizacao"]["dossie_id"]
    c = _contratos(client, dossie_id)[0]
    det = _ok(client.get(f"/api/engenharia/contratos/{c['id']}"))
    assert [a["nome"] for a in det["ambientes_detalhe"]] == ["Cozinha", "Sala"]
    assert det["formalizacao_id"] == f_id
    # reprocessar o evento não duplica
    from app.database import SessionLocal
    from app.modules.integracoes import reacoes
    with SessionLocal() as db:
        reacoes.processar_reacoes(db)
        db.commit()
    assert len(_contratos(client, dossie_id)) == 1
    # a ação manual recusa o segundo contrato do mesmo dossiê
    _erro(client.post("/api/engenharia/contratos/do-dossie", json={"dossie_id": dossie_id}), "já tem contrato")


def test_acao_manual_exige_formalizacao_liberada(client):
    d = _dossie(client)
    r = client.post("/api/engenharia/contratos/do-dossie", json={"dossie_id": (d.get("dossie") or d)["id"]})
    assert r.status_code == 422 and "formalização" in str(r.json()["detail"]).lower()
