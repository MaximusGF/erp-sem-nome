"""V10 pacote D2 — ponto: apuração automática + aviso (AUT-001), REP/NSR/comprovante (V10-MEU-02, F19, MEU-T03.*,
MEU-T04.nsr). O registrador é SIMULADO: nada sai do ERP."""
from datetime import datetime, timedelta

from sqlalchemy import func, select

from app.database import SessionLocal
from app.modules.importacao.extra_models import MarcacaoPonto
from test_folha_apoio import COMP, dias_uteis, em, escala_comercial, funcionario, marcar, usuario
from tests.test_importacao_extra import _executar


def _vincular(client, f, codigo, perms=None):
    u, cab = usuario(client, codigo, perms or {"RH_PORTAL": ["consultar", "incluir"]})
    r = client.post("/api/folha/identidades", json={"funcionario_id": f["id"], "usuario_id": u["id"],
                                                    "motivo": "Conta corporativa do colaborador"})
    assert r.status_code == 201, r.text
    return u, cab


def _registrador(client, filial_id, ident="REP0000000000001", endpoint="simulado://ok", modalidade="SIMULADO"):
    r = client.post("/api/folha/ponto/registradores", json={"filial_id": filial_id, "modalidade": modalidade,
                                                            "identificador": ident, "endpoint": endpoint})
    assert r.status_code == 201, r.text
    return r.json()


def test_aut001_apura_apos_importacao_e_avisa_uma_vez_sem_tocar_a_marcacao(client):
    from app.agendador import executar
    carlos = funcionario(client, "0001")
    u, cab = _vincular(client, carlos, "CARLOSPONTO")
    e = escala_comercial(client)
    client.post(f"/api/folha/escalas/{e['id']}/atribuir", json={"funcionario_id": carlos["id"], "inicio": str(COMP)})
    dias = dias_uteis(COMP.year, COMP.month)
    falta, impar = dias[3], dias[6]
    for d in dias:
        if d == falta:
            continue
        if d == impar:
            marcar(carlos["id"], carlos["filial_id"], em(d, "08:00"), em(d, "12:00"), em(d, "13:00"))
        else:
            marcar(carlos["id"], carlos["filial_id"], em(d, "08:00"), em(d, "12:00"), em(d, "13:00"), em(d, "17:00"))
    with SessionLocal() as db:
        antes = [(m.id, m.data_hora, m.nsr, m.rep) for m in db.scalars(select(MarcacaoPonto).order_by(MarcacaoPonto.id))]
    from app.modules.folha import v10_ponto
    for _ in range(2):  # importar/rodar de novo não duplica apuração nem aviso
        with SessionLocal() as db:
            r = v10_ponto.apurar_importadas(db, dias=120)
            db.commit()
    assert r["avisos"] == 0  # 2ª rodada: nada novo
    with SessionLocal() as db:
        from app.modules.folha.v10_ponto import AvisoPonto
        from app.modules.folha.rh_models import ApuracaoPonto
        from app.modules.workflow.models import Notificacao
        avisos = list(db.scalars(select(AvisoPonto).where(AvisoPonto.funcionario_id == carlos["id"])))
        assert {"FALTA", "MARCACAO_IMPAR"} <= {a.tipo for a in avisos}
        n_avisos = len(avisos)
        assert db.scalar(select(func.count()).select_from(ApuracaoPonto).where(
            ApuracaoPonto.funcionario_id == carlos["id"])) == 1
        assert db.scalar(select(func.count()).select_from(Notificacao).where(
            Notificacao.usuario_id == u["id"], Notificacao.tipo == "PONTO")) == n_avisos
        depois = [(m.id, m.data_hora, m.nsr, m.rep) for m in db.scalars(select(MarcacaoPonto).order_by(MarcacaoPonto.id))]
        assert antes == depois  # marcação original intacta
    # colaborador vê o próprio espelho com os avisos; outro usuário vinculado não vê o dele
    esp = client.get(f"/api/folha/portal/espelho-apurado?ano={COMP.year}&mes={COMP.month}", headers=cab).json()
    assert esp["funcionario_id"] == carlos["id"] and len(esp["avisos"]) == n_avisos
    # a rotina existe no agendador
    assert executar("d2_apurar_ponto")["sucesso"] is not False


def test_aut001_espelho_exige_vinculo_e_permissao(client):
    u, cab = usuario(client, "SEMVINCULO", {"RH_PORTAL": ["consultar"]})
    assert client.get("/api/folha/portal/espelho-apurado", headers=cab).status_code == 422
    u2, cab2 = usuario(client, "SEMPERM", {"RH_PONTO": ["consultar"]})
    assert client.get("/api/folha/portal/espelho-apurado", headers=cab2).status_code == 403


def test_registrador_rep_nsr_pendencias_e_rejeicao(client):
    carlos = funcionario(client, "0001")
    # REP não cadastrado é rejeitado (MEU-T03.rep_provider_ref)
    r = client.post("/api/folha/ponto/rep/marcacoes", json={
        "rep": "NAOCADASTRADO0001", "nsr": "000000001", "funcionario_id": carlos["id"],
        "data_hora": f"{COMP}T08:00:00"})
    assert r.status_code == 422 and "não está cadastrado" in r.text
    reg = _registrador(client, carlos["filial_id"], "REP0000000000001", modalidade="REP-P")
    assert client.post("/api/folha/ponto/registradores", json={
        "filial_id": carlos["filial_id"], "modalidade": "REP-P", "identificador": "REP0000000000001"}).status_code == 422
    corpo = {"rep": reg["identificador"], "nsr": "000000007", "funcionario_id": carlos["id"],
             "data_hora": f"{COMP}T08:00:00"}
    assert client.post("/api/folha/ponto/rep/marcacoes", json=corpo).json()["resultado"] == "CRIADA"
    # NSR repetido do mesmo REP não duplica (V10-MEU-02 / MEU-T04.nsr)
    assert client.post("/api/folha/ponto/rep/marcacoes", json=corpo).json()["resultado"] == "DUPLICADA"
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(MarcacaoPonto).where(MarcacaoPonto.nsr == "000000007")) == 1
    # hora divergente em tempo real vai para pendência, não para a base do ponto
    agora = datetime.now()
    r = client.post("/api/folha/ponto/rep/marcacoes", json={
        "rep": reg["identificador"], "nsr": "000000008", "funcionario_id": carlos["id"],
        "data_hora": (agora - timedelta(hours=2)).isoformat(), "tempo_real": True}).json()
    assert r["resultado"] == "PENDENCIA" and r["motivo"] == "HORA_DIVERGENTE"
    pend = client.get("/api/folha/ponto/pendencias").json()
    assert len(pend) == 1
    assert client.post(f"/api/folha/ponto/pendencias/{pend[0]['id']}/decidir", json={"aceitar": False}).status_code == 200
    assert client.post(f"/api/folha/ponto/pendencias/{pend[0]['id']}/decidir", json={"aceitar": False}).status_code == 422
    # estabelecimento diferente: registrador de outra filial
    filiais = client.get("/api/filiais").json()
    outra = next((x for x in filiais if x["id"] != carlos["filial_id"]), None)
    if outra:
        reg2 = _registrador(client, outra["id"], "REP0000000000002", modalidade="REP-C")
        r = client.post("/api/folha/ponto/rep/marcacoes", json={
            "rep": reg2["identificador"], "nsr": "000000001", "funcionario_id": carlos["id"],
            "data_hora": f"{COMP}T09:00:00"}).json()
        assert r["resultado"] == "PENDENCIA" and r["motivo"] == "ESTABELECIMENTO_DIFERENTE"
    # permissão: quem só consulta não cadastra registrador
    _u, cab = usuario(client, "SOCONSULTA", {"RH_REGISTRADOR": ["consultar"]})
    assert client.post("/api/folha/ponto/registradores", headers=cab, json={
        "filial_id": carlos["filial_id"], "modalidade": "REP-P", "identificador": "X1"}).status_code == 403


def test_nsr_repetido_na_importacao_de_afd_e_recusado(client):
    from tests.test_importacao import _enviar
    ontem = (datetime.now() - timedelta(days=1)).date()
    cab = ("000000000" + "1").ljust(187) + "00004000700000123" + " " * 30
    afd = "\r\n".join([cab, f"000000002{3}{ontem:%d%m%Y}0801012052235673", "999999999"])
    r = client.post("/api/importacao/jobs", data={"entidade": "MARCACOES_PONTO", "idempotency_key": "d2-afd-1"},
                    files={"arquivo": ("r.txt", afd.encode("latin-1"), "text/plain")})
    assert r.status_code == 201, r.text
    assert _executar(client, r.json())["criadas"] == 1
    afd2 = "\r\n".join([cab, f"000000002{3}{ontem:%d%m%Y}0902012052235673", "999999999"])  # mesmo NSR, outra hora
    r = client.post("/api/importacao/jobs", data={"entidade": "MARCACOES_PONTO", "idempotency_key": "d2-afd-2"},
                    files={"arquivo": ("r2.txt", afd2.encode("latin-1"), "text/plain")}).json()
    assert r["validas"] == 0 and r["invalidas"] == 1


def test_marcacao_web_idempotente_ack_timeout_e_comprovante(client):
    carlos = funcionario(client, "0001")
    u, cab = _vincular(client, carlos, "CARLOSREP")
    h = {"headers": cab}
    # sem registrador cadastrado: erro de negócio
    assert client.post("/api/folha/portal/ponto/tentativas", json={"chave": "chave-00001"}, **h).status_code == 422
    assert client.get("/api/folha/ponto/rep/estado", **h).json()["estado"] == "OFFLINE"
    reg = _registrador(client, carlos["filial_id"], "SIM0000000000001")
    assert client.get("/api/folha/ponto/rep/estado", **h).json()["estado"] == "ONLINE"
    # duplo clique (mesma chave) gera 1 tentativa e 1 comprovante
    a = client.post("/api/folha/portal/ponto/tentativas", json={"chave": "chave-00002"}, **h)
    b = client.post("/api/folha/portal/ponto/tentativas", json={"chave": "chave-00002"}, **h)
    assert a.status_code == 201 and a.json()["estado"] == "CONFIRMADA" and a.json()["comprovante_ref"]
    assert b.json()["id"] == a.json()["id"] and b.json()["nsr"] == a.json()["nsr"]
    assert len(client.get("/api/folha/portal/ponto/comprovantes", **h).json()) == 1
    # chave inválida
    assert client.post("/api/folha/portal/ponto/tentativas", json={"chave": "x"}, **h).status_code == 422
    # outro colaborador não vê o comprovante
    ana = funcionario(client, "0002")
    _u2, cab2 = _vincular(client, ana, "ANAREP")
    assert client.get("/api/folha/portal/ponto/comprovantes", headers=cab2).json() == []
    assert client.post(f"/api/folha/portal/ponto/tentativas/{a.json()['id']}/consultar", headers=cab2).status_code == 404
    # simulado não entra na base legal do ponto
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(MarcacaoPonto).where(MarcacaoPonto.funcionario_id == carlos["id"])) == 0

    # timeout sem efetivação: sem ACK não há sucesso nem comprovante; consulta antes de repetir
    client.put(f"/api/folha/ponto/registradores/{reg['id']}", json={
        "filial_id": carlos["filial_id"], "modalidade": "SIMULADO", "identificador": "SIM0000000000001",
        "endpoint": "simulado://timeout"})
    t = client.post("/api/folha/portal/ponto/tentativas", json={"chave": "chave-00003"}, **h).json()
    assert t["estado"] == "INDETERMINADA" and t["comprovante_ref"] is None and t["nsr"] is None
    c = client.post(f"/api/folha/portal/ponto/tentativas/{t['id']}/consultar", **h).json()
    assert c["estado"] == "NAO_EFETIVADA" and c["comprovante_ref"] is None
    # timeout com efetivação (resposta perdida): a consulta recupera o ACK sem gravar em dobro
    client.put(f"/api/folha/ponto/registradores/{reg['id']}", json={
        "filial_id": carlos["filial_id"], "modalidade": "SIMULADO", "identificador": "SIM0000000000001",
        "endpoint": "simulado://timeout-efetivada"})
    t = client.post("/api/folha/portal/ponto/tentativas", json={"chave": "chave-00004"}, **h).json()
    assert t["estado"] == "INDETERMINADA"
    c = client.post(f"/api/folha/portal/ponto/tentativas/{t['id']}/consultar", **h).json()
    assert c["estado"] == "CONFIRMADA" and c["comprovante_ref"]
    # recusa do registrador
    client.put(f"/api/folha/ponto/registradores/{reg['id']}", json={
        "filial_id": carlos["filial_id"], "modalidade": "SIMULADO", "identificador": "SIM0000000000001",
        "endpoint": "simulado://recusa"})
    t = client.post("/api/folha/portal/ponto/tentativas", json={"chave": "chave-00005"}, **h).json()
    assert t["estado"] == "RECUSADA" and t["comprovante_ref"] is None
    # canal offline: nada é enviado (o botão fica desabilitado no front)
    client.put(f"/api/folha/ponto/registradores/{reg['id']}", json={
        "filial_id": carlos["filial_id"], "modalidade": "SIMULADO", "identificador": "SIM0000000000001",
        "endpoint": "simulado://offline"})
    assert client.get("/api/folha/ponto/rep/estado", **h).json()["estado"] == "OFFLINE"
    assert client.post("/api/folha/portal/ponto/tentativas", json={"chave": "chave-00006"}, **h).status_code == 422
    # a hora do servidor é só referência
    assert "referencia" in "".join(client.get("/api/folha/ponto/rep/estado", **h).json())
