"""V10 pacote A2 (claude-2): aviso de embarque -> carga do container + ETA com fonte (V10-LOG-01)."""
from datetime import date, timedelta

from sqlalchemy import select

from app.database import SessionLocal
from app.modules.workflow.models import Notificacao
from tests.test_portais import _conta, _erro, _id, _ok, _parceiro
from tests.test_portais import _oc

HOJE = date.today()
L = "/api/logistica"
CONTAINER = "CSQU3054383"


def _oc_confirmada(client):
    beta = _parceiro(client, "Distribuidora Beta Ltda")
    produto = _id(client, "/api/cadastros/produtos", "codigo", "1001")
    cond = _id(client, "/api/cadastros/condicoes-pagamento", "codigo", "003")
    local = next(l["id"] for l in client.get("/api/estoque/locais").json() if l["codigo"] == "01")
    _, h = _conta(client, "FORNECEDOR", beta, "vendas@beta.com.br", "Vendas Beta")
    oc = _oc(client, produto, beta, cond, local)
    _ok(client.post(f"/api/portal-fornecedor/pedidos/{oc['id']}/confirmar", headers=h, json={
        "confirmada": True, "data_prometida": str(HOJE + timedelta(days=30)), "responsavel": "Ana"}))
    return oc, h


def _aviso(**extra):
    return {"data_expedicao": str(HOJE), "previsao_chegada": str(HOJE + timedelta(days=20)), "transportadora": "Maersk",
            "volumes": 1, "peso_bruto": 5000, **extra}


def test_aviso_com_container_vira_carga_uma_vez_e_eta_avisa_compras(client):
    oc, h = _oc_confirmada(client)
    url = f"/api/portal-fornecedor/pedidos/{oc['id']}/embarques"
    a = _ok(client.post(url, headers=h, json=_aviso(container_codigo=CONTAINER, booking="BK-77", container_tipo="20DC")), 201)
    assert a["container"] == CONTAINER and a["booking"] == "BK-77"
    cs = [c for c in client.get(f"{L}/containers").json() if c["codigo"] == CONTAINER]
    assert len(cs) == 1
    c = _ok(client.get(f"{L}/containers/{cs[0]['id']}"))
    assert len(c["cargas"]) == 1 and c["cargas"][0]["peso"] == 5000 and c["cargas"][0]["referencia_oc"] == f"OC-{oc['numero']}"
    assert c["eta"] == str(HOJE + timedelta(days=20)) and c["eta_fonte"] == "AVISO_FORNECEDOR" and not c["eta_estimada"]
    ped = _ok(client.get(f"/api/portal-fornecedor/pedidos/{oc['id']}", headers=h))
    assert ped["eta_fonte"] == "AVISO_FORNECEDOR" and ped["data_entrega_prevista"] == str(HOJE + timedelta(days=20))

    # segundo aviso do mesmo container: a carga do primeiro aviso não duplica, ETA muda e as OCs/Compras são avisadas
    base = {k: c[k] for k in ("codigo", "tipo", "fornecedor_id", "booking", "navio", "porto_embarque", "porto_destino", "etd")}
    nova = HOJE + timedelta(days=27)
    r = _ok(client.put(f"{L}/containers/{c['id']}", json={**base, "capacidade_kg": c["capacidade_kg"],
                                                          "capacidade_m3": c["capacidade_m3"], "eta": str(nova),
                                                          "eta_fonte": "ARMADOR"}))
    assert r["eta"] == str(nova) and r["eta_fonte"] == "ARMADOR" and r["eta_confianca"] == "ALTA"
    ped = _ok(client.get(f"/api/portal-fornecedor/pedidos/{oc['id']}", headers=h))
    assert ped["data_entrega_prevista"] == str(nova) and ped["eta_fonte"] == "ARMADOR"
    with SessionLocal() as db:
        avisos = db.scalars(select(Notificacao).where(Notificacao.tipo == "LOGISTICA")).all()
        assert avisos and CONTAINER in avisos[0].mensagem and str(nova) in avisos[0].mensagem
    # reenviar o mesmo PUT não repete o evento
    _ok(client.put(f"{L}/containers/{c['id']}", json={**base, "capacidade_kg": c["capacidade_kg"],
                                                      "capacidade_m3": c["capacidade_m3"], "eta": str(nova), "eta_fonte": "ARMADOR"}))
    assert len(_ok(client.get(f"{L}/containers/{c['id']}"))["cargas"]) == 1


def test_eta_sem_fonte_ou_estimada_aparece_como_estimada(client):
    oc, h = _oc_confirmada(client)
    a = _ok(client.post(f"/api/portal-fornecedor/pedidos/{oc['id']}/embarques", headers=h,
                        json=_aviso(container_codigo=CONTAINER, container_tipo="20DC", previsao_estimada=True)), 201)
    assert a["previsao_estimada"]
    c = next(x for x in client.get(f"{L}/containers").json() if x["codigo"] == CONTAINER)
    assert c["eta_estimada"] and c["eta_confianca"] == "BAIXA"
    assert _ok(client.get(f"/api/portal-fornecedor/pedidos/{oc['id']}", headers=h))["eta_estimada"]


def test_aviso_com_container_invalido_booking_desconhecido_ou_peso_acima_da_capacidade_e_recusado(client):
    oc, h = _oc_confirmada(client)
    url = f"/api/portal-fornecedor/pedidos/{oc['id']}/embarques"
    _erro(client.post(url, headers=h, json=_aviso(container_codigo="CSQU3054384")), "ISO 6346")
    _erro(client.post(url, headers=h, json=_aviso(booking="NAO-EXISTE")), "Booking não localizado")
    _erro(client.post(url, headers=h, json=_aviso(container_codigo=CONTAINER, container_tipo="20DC",
                                                  peso_bruto=30000)), "capacidade")
    assert not [c for c in client.get(f"{L}/containers").json() if c["codigo"] == CONTAINER]  # nada ficou pela metade
