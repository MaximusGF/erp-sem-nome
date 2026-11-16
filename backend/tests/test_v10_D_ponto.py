"""V10 pacote D: ponto no Meu espaço (MEU-T04, MEU-T05, V10-MEU-03)."""
from datetime import timedelta

from sqlalchemy import select

from app.database import SessionLocal
from test_folha_apoio import COMP, dias_uteis, em, escala_comercial, funcionario, marcar, usuario


def _colab(client, matricula, codigo):
    f = funcionario(client, matricula)
    u, cab = usuario(client, codigo, {"RH_PORTAL": ["consultar", "incluir"]})
    assert client.post("/api/folha/identidades", json={"funcionario_id": f["id"], "usuario_id": u["id"],
                                                       "motivo": "Conta corporativa do colaborador"}).status_code == 201
    return f, u, cab


def test_colaborador_ve_so_o_proprio_ponto_e_justifica(client):
    carlos, _, cab = _colab(client, "0001", "CARLOSPT")
    _, _, cab_ana = _colab(client, "0002", "ANAPT")
    e = escala_comercial(client)
    client.post(f"/api/folha/escalas/{e['id']}/atribuir", json={"funcionario_id": carlos["id"], "inicio": str(COMP)})
    dia = dias_uteis(COMP.year, COMP.month)[3]
    marcar(carlos["id"], carlos["filial_id"], em(dia, "08:00"), em(dia, "12:00"), em(dia, "13:00"))
    par = f"inicio={dia}&fim={dia}"
    r = client.get(f"/api/folha/portal/marcacoes?{par}", headers=cab)
    assert r.status_code == 200 and r.json()["editavel"] is False and len(r.json()["marcacoes"]) == 3
    assert r.json()["marcacoes"][0]["origem"] == "AFD" and r.json()["marcacoes"][0]["nsr"] is None
    assert client.get(f"/api/folha/portal/marcacoes?{par}", headers=cab_ana).json()["marcacoes"] == []
    assert len(client.get(f"/api/folha/portal/espelho?{par}", headers=cab).json()["dias"]) == 1
    assert client.get("/api/folha/portal/espelho?inicio=2020-01-01&fim=2026-01-01", headers=cab).status_code == 422

    # apuração gera a ocorrência de marcação ímpar
    ap = client.post("/api/folha/ponto/apuracoes", json={"ano": COMP.year, "mes": COMP.month,
                                                        "funcionario_id": carlos["id"]}).json()[0]
    oc = next(o for o in ap["ocorrencias"] if o["tipo"] == "MARCACAO_IMPAR")
    corpo = {"tipo": "ESQUECIMENTO", "data": str(dia), "ocorrencia_id": oc["id"], "enviar": True,
             "motivo": "Esqueci de registrar a saída do dia", "hora_marcacao": f"{dia}T17:00:00"}
    # outro colaborador não usa a ocorrência de Carlos
    assert client.post("/api/folha/portal/justificativas", json=corpo, headers=cab_ana).status_code == 404
    # sem motivo: erro de negócio
    r = client.post("/api/folha/portal/justificativas", json={**corpo, "motivo": "curto"}, headers=cab)
    assert r.status_code == 422
    r = client.post("/api/folha/portal/justificativas", json={**corpo, "enviar": False}, headers=cab)
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["estado"] == "RASCUNHO"
    # segunda justificativa para a mesma ocorrência é recusada
    assert client.post("/api/folha/portal/justificativas", json=corpo, headers=cab).status_code == 422
    # anexo: tipo inválido e outro colaborador
    url = f"/api/folha/portal/justificativas/{j['id']}/anexos"
    assert client.post(url, files={"arquivo": ("x.exe", b"abc")}, headers=cab).status_code == 422
    r = client.post(url, files={"arquivo": ("atestado.pdf", b"%PDF-1.4 teste", "application/pdf")}, headers=cab)
    assert r.status_code == 201 and r.json()["anexos"][0]["sha256"]
    anexo = r.json()["anexos"][0]["id"]
    assert client.get(f"/api/folha/justificativas-anexos/{anexo}/arquivo", headers=cab_ana).status_code == 404
    assert client.get(f"/api/folha/justificativas-anexos/{anexo}/arquivo", headers=cab).status_code == 200
    assert client.post(f"/api/folha/portal/justificativas/{j['id']}/enviar", headers=cab).json()["estado"] == "ENVIADA"
    # colaborador não decide a própria justificativa (nem tem permissão do DP)
    r = client.post(f"/api/folha/ponto/justificativas/{j['id']}/decidir", json={"acao": "DEFERIR", "resposta": "ok ok ok"},
                    headers=cab)
    assert r.status_code == 403

    # DP: sem resposta não indefere; complementação; deferimento gera ajuste PENDENTE (original intacta)
    base = f"/api/folha/ponto/justificativas/{j['id']}/decidir"
    assert client.post(base, json={"acao": "INDEFERIR"}).status_code == 422
    assert client.get("/api/folha/ponto/justificativas").json()[0]["id"] == j["id"]
    from app.modules.importacao.extra_models import MarcacaoPonto
    with SessionLocal() as db:
        antes = len(list(db.scalars(select(MarcacaoPonto).where(MarcacaoPonto.funcionario_id == carlos["id"]))))
    r = client.post(base, json={"acao": "DEFERIR", "resposta": "Confirmado com o gestor"})
    assert r.status_code == 200 and r.json()["estado"] == "DEFERIDA" and r.json()["ajuste_id"]
    with SessionLocal() as db:
        assert len(list(db.scalars(select(MarcacaoPonto).where(MarcacaoPonto.funcionario_id == carlos["id"])))) == antes
    ajs = client.get(f"/api/folha/ponto/ajustes?funcionario_id={carlos['id']}").json()
    aj = next(a for a in ajs if a["id"] == r.json()["ajuste_id"])
    assert aj["status"] == "PENDENTE"
    # decidida: não decide de novo
    assert client.post(base, json={"acao": "INDEFERIR", "resposta": "tarde demais"}).status_code == 422
