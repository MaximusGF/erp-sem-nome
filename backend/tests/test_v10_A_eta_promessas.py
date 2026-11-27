"""V10 pacote A — AUT-009 e F13: reprogramar a OC recalcula as promessas em proposta e avisa os donos e o solicitante."""
from datetime import date, timedelta

from sqlalchemy import select

from app.database import SessionLocal
from app.modules.inteligencia.models import PromessaEntrega
from app.modules.workflow.models import Notificacao
from tests.test_compras_p2p import _erro, _local, _oc_simples, _ok, _produto
from tests.test_estoque_wms import _entrar

HOJE = date.today()
I = "/api/inteligencia"


def _avisos(titulo: str) -> list[Notificacao]:
    with SessionLocal() as db:
        return list(db.scalars(select(Notificacao).where(Notificacao.titulo.like(f"%{titulo}%"))))


def test_reprogramar_oc_recalcula_promessas_sem_mudar_a_prometida(client):
    produto, local = _produto(client), _local(client)
    _entrar(client, produto, 10)
    _, oc = _oc_simples(client, produto, quantidade=50, local=local)
    firme = _ok(client.post(f"{I}/promessas", json={"produto_id": produto, "local_id": local, "quantidade": 5}), 201)
    firme = _ok(client.post(f"{I}/promessas/{firme['id']}/aprovar", json={}))
    prometida = firme["data_prometida"]
    depende = _ok(client.post(f"{I}/promessas", json={"produto_id": produto, "local_id": local, "quantidade": 40}),
                  201)
    _ok(client.post(f"/api/compras/ordens/{oc['id']}/followups", json={
        "tipo": "REPROGRAMACAO", "ocorrencia": "Fornecedor atrasou", "nova_previsao": str(HOJE + timedelta(days=20))}),
        201)
    with SessionLocal() as db:
        assert db.get(PromessaEntrega, firme["id"]).data_prometida.isoformat() == prometida
        assert db.get(PromessaEntrega, depende["id"]).data_prometida is None
    avisos = _avisos("Prazo do fornecedor mudou")
    assert {f"promessa {firme['id']}", f"promessa {depende['id']}"} <= {a.titulo.split(": ")[1] for a in avisos}
    assert all("não muda sozinha" in a.mensagem or "aprove uma nova promessa" in a.mensagem for a in avisos)
    # F13: o solicitante da requisição de origem é avisado
    assert _avisos(f"Previsão da OC {oc['numero']} mudou")


def test_reprogramacao_sem_data_e_recusada_e_nao_avisa(client):
    produto = _produto(client)
    _, oc = _oc_simples(client, produto, quantidade=5)
    _erro(client.post(f"/api/compras/ordens/{oc['id']}/followups", json={
        "tipo": "REPROGRAMACAO", "ocorrencia": "Sem data"}), "nova previsão")
    assert not _avisos(f"Previsão da OC {oc['numero']} mudou")
