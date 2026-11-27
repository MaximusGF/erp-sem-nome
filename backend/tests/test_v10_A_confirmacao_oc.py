"""V10 pacote A — AUT-018: SLA de confirmação da OC com cobrança diária e proposta de nova data a aceitar."""
from datetime import date, datetime, timedelta

from sqlalchemy import select

from app.database import SessionLocal
from app.modules.compras import confirmacao_v10
from app.modules.compras.models import OrdemCompra
from app.modules.compras.models_p2p import FollowUp
from app.modules.portal_fornecedor.models import MensagemPortal
from tests.test_portais import _conta, _erro, _id, _oc, _ok, _parceiro

HOJE = date.today()


def _cenario(client):
    beta = _parceiro(client, "Distribuidora Beta Ltda")
    produto = _id(client, "/api/cadastros/produtos", "codigo", "1001")
    cond = _id(client, "/api/cadastros/condicoes-pagamento", "codigo", "003")
    local = next(l["id"] for l in client.get("/api/estoque/locais").json() if l["codigo"] == "01")
    _, h = _conta(client, "FORNECEDOR", beta, "vendas@beta.com.br", "Vendas Beta")
    return _oc(client, produto, beta, cond, local), h


def test_oc_sem_confirmacao_apos_sla_e_cobrada_uma_vez_por_dia(client):
    oc, _ = _cenario(client)
    assert _ok(client.put("/api/compras/parametros-confirmacao", json={"horas_sla_confirmacao": 24}))
    _erro(client.put("/api/compras/parametros-confirmacao", json={"horas_sla_confirmacao": 0}), "", 422)
    with SessionLocal() as db:
        assert confirmacao_v10.cobrar_confirmacoes(db)["cobradas"] == 0  # dentro do SLA
        depois = datetime.now() + timedelta(hours=30)
        assert confirmacao_v10.cobrar_confirmacoes(db, depois)["cobradas"] == 1
        assert confirmacao_v10.cobrar_confirmacoes(db, depois)["cobradas"] == 0  # já cobrada hoje
        db.commit()
        tipos = list(db.scalars(select(FollowUp.tipo).where(FollowUp.ordem_id == oc["id"])))
        assert tipos.count("COBRANCA") == 1
        assert db.scalar(select(MensagemPortal.id).where(MensagemPortal.contexto == "OC",
                                                         MensagemPortal.referencia_id == oc["id"]))


def test_fornecedor_propoe_nova_data_e_comprador_decide(client):
    oc, h = _cenario(client)
    nova = str(HOJE + timedelta(days=15))
    _erro(client.post(f"/api/portal-fornecedor/pedidos/{oc['id']}/propor-data", headers=h, json={
        "data_proposta": nova, "motivo": "Falta de matéria-prima"}), "confirmado")
    _ok(client.post(f"/api/portal-fornecedor/pedidos/{oc['id']}/confirmar", headers=h, json={
        "confirmada": True, "data_prometida": str(HOJE + timedelta(days=5))}))
    p = _ok(client.post(f"/api/portal-fornecedor/pedidos/{oc['id']}/propor-data", headers=h, json={
        "data_proposta": nova, "motivo": "Falta de matéria-prima"}), 201)
    assert p["estado"] == "PENDENTE"
    _erro(client.post(f"/api/portal-fornecedor/pedidos/{oc['id']}/propor-data", headers=h, json={
        "data_proposta": str(HOJE + timedelta(days=16)), "motivo": "Outra data"}), "aguardando o comprador")
    with SessionLocal() as db:  # a OC não muda antes do aceite
        assert db.get(OrdemCompra, oc["id"]).data_prometida == HOJE + timedelta(days=5)
    _erro(client.post(f"/api/compras/ordens/{oc['id']}/propostas-data/{p['id']}/decidir", json={"aceitar": False}),
          "motivo da recusa")
    r = _ok(client.post(f"/api/compras/ordens/{oc['id']}/propostas-data/{p['id']}/decidir", json={"aceitar": True}))
    assert r["estado"] == "ACEITA"
    with SessionLocal() as db:
        assert db.get(OrdemCompra, oc["id"]).data_prometida == HOJE + timedelta(days=15)
    assert _ok(client.get(f"/api/compras/ordens/{oc['id']}/propostas-data"))[0]["estado"] == "ACEITA"
