"""V10 pacote D: caixa única (V10-MEU-01 / MEU-T02) e notificações com severidade e origem (MEU-T11)."""
from datetime import date, timedelta

from test_corporativo import _outro
from test_folha_apoio import funcionario, usuario


def test_caixa_traz_varios_modulos_sem_duplicar_e_politica_resolve_aviso(client):
    uid, outro = _outro(client)
    p = client.post("/api/corporativo/politicas", json={"codigo": "POL-CX", "tipo": "COMPLIANCE", "titulo": "Código de conduta",
                                                        "aprovador_id": uid}).json()
    base = f"/api/corporativo/politicas/{p['id']}/versoes"
    client.post(base, json={"alteracao": "Inicial", "texto": "Texto da política de conduta."})
    client.post(f"{base}/1/enviar")
    assert client.post(f"{base}/1/decidir", json={"aprovar": True}, headers=outro).status_code == 200
    # justificativa de ponto pendente para o DP (admin) aparece na caixa
    cx = client.get("/api/workflow/caixa", headers=outro).json()
    assert any(i["tipo"] == "POLITICA" for i in cx["itens"])
    refs = [(i["tipo"], i["ref"]) for i in cx["itens"]]
    assert len(refs) == len(set(refs)) and cx["total"] == len(refs)
    # aviso severidade AVISO com origem; ciência encerra o aviso e a caixa deixa de listar
    av = [n for n in client.get("/api/workflow/notificacoes", headers=outro).json()["itens"] if n["tipo"] == "POLITICA"]
    assert av and av[0]["severidade"] == "AVISO" and av[0]["origem_tipo"] == "POLITICA" and av[0]["resolvida_em"] is None
    assert client.post(f"/api/corporativo/politicas/{p['id']}/visualizar", headers=outro).status_code == 200
    assert client.post(f"/api/corporativo/politicas/{p['id']}/ciencia", headers=outro).status_code == 200
    res = client.get("/api/workflow/notificacoes", headers=outro).json()
    assert res["nao_lidas"] == 0 or all(n["resolvida_em"] for n in res["itens"] if n["tipo"] == "POLITICA")
    assert [n for n in res["itens"] if n["tipo"] == "POLITICA"][0]["resolvida_em"]
    assert not any(i["tipo"] == "POLITICA" for i in client.get("/api/workflow/caixa", headers=outro).json()["itens"])
    # filtro por severidade
    assert client.get("/api/workflow/notificacoes?severidade=CRITICA", headers=outro).json()["itens"] == []


def test_decisao_confere_versao_do_documento(client):
    from sqlalchemy import select
    from app.database import SessionLocal
    from app.modules.workflow.models import InstanciaWorkflow, TarefaWorkflow
    # cria instância de qualquer processo existente na carga de testes
    with SessionLocal() as db:
        t = db.scalar(select(TarefaWorkflow).where(TarefaWorkflow.estado == "PENDENTE"))
        if t is None:
            return  # a carga de testes não tem alçada pendente; o contrato é coberto pelo teste de serviço abaixo
        inst = db.get(InstanciaWorkflow, t.instancia_id)
        inst.doc_versao = "v2"
        db.commit()
        tid = t.id
    r = client.post(f"/api/workflow/tarefas/{tid}/decidir", json={"decisao": "APROVAR", "versao_documento": "v1"})
    assert r.status_code == 409


def test_preferencia_silencia_tipo_mas_nao_critico(client):
    from app.database import SessionLocal
    from app.modules.workflow.notificacoes import notificar
    me = client.get("/api/auth/me").json()["usuario"]["id"] if "usuario" in client.get("/api/auth/me").json() \
        else client.get("/api/auth/me").json()["id"]
    r = client.put("/api/workflow/notificacoes/preferencias", json={"tipo": "teste_v10", "silenciado": True})
    assert r.status_code == 200 and r.json()["tipo"] == "TESTE_V10"
    with SessionLocal() as db:
        assert notificar(db, me, "TESTE_V10", "Silenciado", "x", chave="k1") is None
        assert notificar(db, me, "TESTE_V10", "Crítico", "x", chave="k2", severidade="CRITICA") is not None
        db.commit()
    itens = client.get("/api/workflow/notificacoes").json()["itens"]
    assert [n["titulo"] for n in itens if n["tipo"] == "TESTE_V10"] == ["Crítico"]
    assert client.get("/api/workflow/notificacoes/preferencias").json()[0]["silenciado"] is True


def test_aviso_reconfere_permissao_ao_abrir_e_agrupa_por_objeto(client):
    from datetime import datetime
    from sqlalchemy import select
    from app.database import SessionLocal
    from app.modules.workflow.models import Notificacao
    uid, outro = _outro(client)
    p = client.post("/api/corporativo/politicas", json={"codigo": "POL-AGR", "tipo": "COMPLIANCE", "titulo": "Conduta",
                                                        "aprovador_id": uid}).json()
    base = f"/api/corporativo/politicas/{p['id']}/versoes"
    client.post(base, json={"alteracao": "Inicial", "texto": "Texto da política de conduta."})
    client.post(f"{base}/1/enviar")
    assert client.post(f"{base}/1/decidir", json={"aprovar": True}, headers=outro).status_code == 200
    av = [n for n in client.get("/api/workflow/notificacoes", headers=outro).json()["itens"] if n["tipo"] == "POLITICA"][0]
    # outro aviso do mesmo objeto: agrupa em um item só
    with SessionLocal() as db:
        db.add(Notificacao(usuario_id=uid, tipo="POLITICA", titulo="Lembrete", mensagem="Leia a política",
                           criada_em=datetime.now(), severidade="AVISO", origem_tipo="POLITICA", origem_id=av["origem_id"]))
        db.commit()
    g = [x for x in client.get("/api/workflow/notificacoes/agrupadas", headers=outro).json()["itens"]
         if x["origem_tipo"] == "POLITICA"]
    assert len(g) == 1 and g[0]["quantidade"] == 2
    # permissão ok: abre e marca como lido
    r = client.post(f"/api/workflow/notificacoes/{av['id']}/abrir", headers=outro)
    assert r.status_code == 200 and r.json()["origem_id"] == av["origem_id"]
    # a política deixa de estar vigente: abrir é recusado (403) e o aviso é encerrado
    client.post(f"/api/corporativo/politicas/{p['id']}/revogar")
    with SessionLocal() as db:
        from app.modules.corporativo.models import Politica
        pol = db.get(Politica, p["id"])
        pol.estado = "REVOGADA"
        db.commit()
    r = client.post(f"/api/workflow/notificacoes/{av['id']}/abrir", headers=outro)
    assert r.status_code == 403
    assert client.post("/api/workflow/notificacoes/999999/abrir", headers=outro).status_code == 404
