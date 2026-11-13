"""V10 pacote A — V10-CPR-05: devolução com reposição abre follow-up com prazo e avisa o impacto."""
from sqlalchemy import select

from app.database import SessionLocal
from app.modules.compras.models_p2p import FollowUp
from tests.apoio_segregacao import segundo_aprovador
from tests.test_compras_p2p import _erro, _oc_simples, _ok, _produto, _receber


def _dev(client, tratamento):
    produto = _produto(client)
    _, oc = _oc_simples(client, produto, quantidade=20, preco=30)
    rec = _receber(client, oc, 20)
    dev = _ok(client.post("/api/compras/devolucoes", json={
        "recebimento_id": rec["id"], "motivo": "Lote com defeito de fabricação", "tratamento": tratamento,
        "itens": [{"recebimento_item_id": rec["itens"][0]["id"], "quantidade": 5}]}), 201)
    _ok(client.post(f"/api/compras/devolucoes/{dev['id']}/inspecionar", headers=segundo_aprovador(client), json={
        "procedente": True, "resultado": "Sacos empedrados confirmados"}))
    return oc, dev


def test_autorizar_reposicao_cria_followup_com_prazo(client):
    oc, dev = _dev(client, "REPOSICAO")
    _erro(client.post(f"/api/compras/devolucoes/{dev['id']}/autorizar", json={"autorizacao": "x"}), "autorizacao")
    _ok(client.post(f"/api/compras/devolucoes/{dev['id']}/autorizar", json={"autorizacao": "RMA-77"}))
    with SessionLocal() as db:
        f = db.scalars(select(FollowUp).where(FollowUp.ordem_id == oc["id"])).all()
        assert len(f) == 1 and f[0].nova_previsao is not None and "RMA-77" in f[0].ocorrencia


def test_autorizar_credito_nao_cria_followup(client):
    oc, dev = _dev(client, "CREDITO")
    _ok(client.post(f"/api/compras/devolucoes/{dev['id']}/autorizar", json={"autorizacao": "RMA-78"}))
    with SessionLocal() as db:
        assert not db.scalars(select(FollowUp).where(FollowUp.ordem_id == oc["id"])).all()


def test_reposicao_recalcula_promessas_afetadas_sem_mudar_a_prometida(client):
    """V10-CPR-05: a promessa aberta do produto/local é recalculada e o dono avisado; a data prometida fica."""
    from app.modules.inteligencia.models import PromessaEntrega
    from app.modules.workflow.models import Notificacao
    from tests.test_compras_p2p import _local
    from tests.test_estoque_wms import _entrar
    produto, local = _produto(client), _local(client)
    _entrar(client, produto, 10)
    _, oc = _oc_simples(client, produto, quantidade=20, preco=30, local=local)
    rec = _receber(client, oc, 20)
    prom = _ok(client.post("/api/inteligencia/promessas", json={"produto_id": produto, "local_id": local,
                                                                "quantidade": 3}), 201)
    dev = _ok(client.post("/api/compras/devolucoes", json={
        "recebimento_id": rec["id"], "motivo": "Lote com defeito de fabricação", "tratamento": "REPOSICAO",
        "itens": [{"recebimento_item_id": rec["itens"][0]["id"], "quantidade": 5}]}), 201)
    _ok(client.post(f"/api/compras/devolucoes/{dev['id']}/inspecionar", headers=segundo_aprovador(client), json={
        "procedente": True, "resultado": "Defeito confirmado"}))
    _ok(client.post(f"/api/compras/devolucoes/{dev['id']}/autorizar", json={"autorizacao": "RMA-90"}))
    with SessionLocal() as db:
        p = db.get(PromessaEntrega, prom["id"])
        assert p.data_prometida is None  # nunca muda sozinha
        avisos = db.scalars(select(Notificacao).where(Notificacao.chave == f"reposicao-dev:{dev['id']}:promessa:{p.id}")).all()
        assert len(avisos) == 1 and "reposta" in avisos[0].mensagem
