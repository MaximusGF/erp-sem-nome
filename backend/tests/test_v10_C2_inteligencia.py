"""V10 pacote C2 — AUT-010 (riscos de prazo na rotina), V10-COM-04 (promessa viva) e V10-COM-06 (aviso de prazo ao cliente)."""
from datetime import date, datetime, timedelta

from app.database import SessionLocal
from app.modules.inteligencia import prazos
from app.modules.inteligencia.models import ComunicadoPrazo, PromessaEntrega, PromessaVersao, RiscoNegocio
from tests.test_inteligencia import I, _comp, _dossie, _ok, _erro
from tests.test_portais import _conta, _parceiro


def _eu(client):
    return _ok(client.get("/api/auth/me"))["usuario"]["id"]


def test_aut010_rotina_cria_risco_antes_do_prazo_uma_vez_e_avisa_o_dono(client):
    d = _dossie(client)
    perto = _comp(client, d, "Entrega dos módulos da copa com romaneio assinado", 2, executor_id=_eu(client))
    _comp(client, d, "Instalação da copa com termo de aceite do cliente", 20, tipo="INSTALACAO")
    with SessionLocal() as db:
        assert "1 novo" in prazos.rotina_riscos(db, forcar=True)
        db.commit()
    riscos = [r for r in _ok(client.get(f"{I}/riscos")) if r["referencia"].get("compromisso_id") == perto["id"]]
    assert len(riscos) == 1 and riscos[0]["sinais"][0]["sinal"] == "vence_em_breve"
    assert len(_ok(client.get(f"{I}/riscos"))) == 1  # o compromisso a 20 dias não gera risco
    with SessionLocal() as db:
        assert "0 novo" in prazos.rotina_riscos(db, forcar=True)
        assert "já rodou hoje" not in prazos.rotina_riscos(db, forcar=True)
    from app.modules.workflow.models import Notificacao
    with SessionLocal() as db:
        assert db.query(Notificacao).filter(Notificacao.chave == f"risco-prazo:{perto['id']}").count() == 1


def test_aut010_rotina_registrada_no_agendador_e_roda_so_uma_vez_por_dia(client):
    from app import agendador
    assert "detectar_riscos" in agendador.ROTINAS and "recalcular_promessas" in agendador.ROTINAS
    d = _dossie(client)
    _comp(client, d, "Pagamento da terceira parcela pelo cliente", 1, tipo="PAGAMENTO")
    assert agendador.executar("detectar_riscos")["sucesso"]
    r = agendador.executar("detectar_riscos")
    assert r["sucesso"] and "já rodou hoje" in r["resultado"]


def _promessa(client, quantidade=10):
    from tests.test_estoque_wms import _entrar, _local, _produto
    local, produto = _local(client), _produto(client, "2001")
    _entrar(client, produto, 50)
    p = _ok(client.post(f"{I}/promessas", json={"produto_id": produto, "local_id": local, "quantidade": quantidade, "uf_entrega": "AM"}), 201)
    return _ok(client.post(f"{I}/promessas/{p['id']}/aprovar", json={}))


def test_com04_estimativa_que_passa_da_promessa_abre_risco_uma_vez_e_versiona(client):
    p = _promessa(client)
    with SessionLocal() as db:
        x = db.get(PromessaEntrega, p["id"])
        x.data_prometida = date.today()  # a estimativa recalculada (data útil futura) passa da promessa
        db.commit()
    with SessionLocal() as db:
        assert "1 risco" in prazos.rotina_promessas(db, forcar=True)
        db.commit()
    with SessionLocal() as db:
        assert "0 risco" in prazos.rotina_promessas(db, forcar=True)
        db.commit()
        riscos = list(db.query(RiscoNegocio).filter(RiscoNegocio.chave_deteccao == f"PROMESSA:{p['id']}"))
        assert len(riscos) == 1 and riscos[0].categoria == "SUPRIMENTO"
    versoes = _ok(client.get(f"{I}/promessas/{p['id']}/versoes"))
    assert versoes and versoes[0]["versao"] == 1  # a versão aprovada continua guardada


def test_com04_promessa_sem_mudanca_nao_abre_risco(client):
    p = _promessa(client)
    with SessionLocal() as db:
        assert "0 risco" in prazos.rotina_promessas(db, forcar=True)


def test_com06_mudanca_de_prazo_gera_aviso_e_cliente_registra_ciencia(client):
    from tests.test_formalizacao import _formalizacao
    f = _formalizacao(client)["formalizacao"]
    cliente_id = f["cliente_id"]
    p = _promessa(client)
    with SessionLocal() as db:
        x = db.get(PromessaEntrega, p["id"])
        x.item_venda = {"formalizacao_id": f["id"], "item_id": None}
        db.commit()
    # primeira promessa não é "mudança"
    assert _ok(client.get(f"{I}/comunicados-prazo")) == []
    nova = date.fromisoformat(p["data_prometida"]) + timedelta(days=7)
    _ok(client.post(f"{I}/promessas/{p['id']}/aprovar", json={"data_prometida": str(nova), "motivo": "Fornecedor atrasou o embarque"}))
    pend = _ok(client.get(f"{I}/comunicados-prazo?estado=PENDENTE"))
    assert len(pend) == 1 and pend[0]["motivo"] == "Fornecedor atrasou o embarque" and pend[0]["data_nova"] == str(nova)
    # portal: o cliente dono vê; o outro cliente não
    with SessionLocal() as db:
        nome = db.get(__import__("app.modules.cadastros.models", fromlist=["Parceiro"]).Parceiro, cliente_id).nome
    _, h = _conta(client, "CLIENTE", cliente_id, "prazo@cliente.com.br")
    m = _ok(client.get("/api/portal-cliente/marcos", headers=h))
    assert len(m["marcos"]) == 1 and m["avisos"][0]["estado"] == "PENDENTE" and m["marcos"][0]["origem"]
    outro = next(x["id"] for x in client.get("/api/cadastros/parceiros?eh_cliente=true").json() if x["id"] != cliente_id)
    _, h2 = _conta(client, "CLIENTE", outro, "outro@cliente.com.br")
    assert _ok(client.get("/api/portal-cliente/marcos", headers=h2)) == {"marcos": [], "avisos": []}
    aviso = m["avisos"][0]["id"]
    assert client.post(f"/api/portal-cliente/marcos/avisos/{aviso}/ciencia", headers=h2, json={"decisao": "CIENTE"}).status_code == 404
    _erro(client.post(f"/api/portal-cliente/marcos/avisos/{aviso}/ciencia", headers=h, json={"decisao": "DISCORDO"}), "motivo")
    r = _ok(client.post(f"/api/portal-cliente/marcos/avisos/{aviso}/ciencia", headers=h, json={"decisao": "CONCORDO"}))
    assert r["estado"] == "CONCORDOU" and r["ciencia_versao"] == 2 and r["ciencia_em"]
    _erro(client.post(f"/api/portal-cliente/marcos/avisos/{aviso}/ciencia", headers=h, json={"decisao": "CIENTE"}), "já tem resposta")
    assert _ok(client.get(f"{I}/comunicados-prazo?estado=PENDENTE")) == []
    assert len(_ok(client.get(f"{I}/promessas/{p['id']}/versoes"))) == 2
