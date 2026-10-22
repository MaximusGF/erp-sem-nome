"""Motor de workflow: alçadas em sequência, segregação de funções, delegação, escalonamento e trilha."""
from datetime import date, datetime, timedelta


def _perfil_aprovador(client, codigo="APROV"):
    """Perfil que só vê e decide tarefas — é com ele que o aprovador entra no sistema."""
    r = client.post("/api/perfis", json={"sistema": "GLOBAIS", "codigo": codigo, "nome": "Aprovador",
                                         "permissoes": [{"recurso": "WKF_TAREFAS",
                                                         "acoes": ["consultar", "aprovar"]}]})
    assert r.status_code in (200, 201), r.text
    return r.json()["id"]


def _usuario(client, nome, email, perfil_id=None):
    r = client.post("/api/usuarios", json={"nome": nome, "email": email, "senha": "Teste@1234",
                                           "admin": False, "trocar_senha": False})
    assert r.status_code == 201, r.text
    usuario = r.json()
    perfil_id = perfil_id if perfil_id is not None else _perfil_aprovador(client, f"AP{usuario['id']}")
    r = client.put(f"/api/usuarios/{usuario['id']}/acessos", json={
        "acessos": [{"coligada_id": 1, "sistema": "GLOBAIS", "perfil_id": perfil_id, "supervisor": False}],
        "filiais": []})
    assert r.status_code == 200, r.text
    return usuario


def _token(client, email):
    r = client.post("/api/auth/login", data={"username": email, "password": "Teste@1234"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _processo(client, niveis, **extra):
    corpo = {"codigo": "SOLIC_PGTO", "descricao": "Solicitação de pagamento", "entidade": "SOLICITACAO",
             "niveis": niveis, **extra}
    r = client.post("/api/workflow/processos", json=corpo)
    assert r.status_code == 201, r.text
    return r.json()


def _abrir(client, db_api, valor, solicitante_id):
    """Abre uma instância usando o serviço, como os módulos de negócio fazem."""
    from app.database import SessionLocal
    from app.modules.workflow import service
    with SessionLocal() as db:
        inst = service.abrir(db, codigo_processo="SOLIC_PGTO", coligada_id=1, filial_id=None,
                             documento_tipo="SOLICITACAO", documento_id=db_api, descricao="Compra de insumos",
                             solicitante_id=solicitante_id, valor=valor, documento_numero=f"SOL-{db_api}")
        db.commit()
        return inst.id


def test_sem_alcada_a_instancia_nasce_liberada(client):
    _processo(client, [{"sequencia": 1, "descricao": "Diretor", "aprovador_id": 1, "valor_minimo": 10000}])
    inst_id = _abrir(client, 101, 500, solicitante_id=1)
    inst = client.get(f"/api/workflow/instancias/{inst_id}").json()
    assert inst["estado"] == "SEM_ALCADA"
    assert inst["tarefas"] == []
    assert inst["eventos"][0]["acao"] == "ABRIR"


def test_duas_alcadas_em_sequencia_e_trilha_de_eventos(client):
    gerente = _usuario(client, "Gerente Um", "gerente@erp.local")
    diretor = _usuario(client, "Diretor Dois", "diretor@erp.local")
    _processo(client, [
        {"sequencia": 1, "descricao": "Gerente", "aprovador_id": gerente["id"], "valor_minimo": 0},
        {"sequencia": 2, "descricao": "Diretor", "aprovador_id": diretor["id"], "valor_minimo": 5000},
    ])
    inst_id = _abrir(client, 102, 8000, solicitante_id=1)
    inst = client.get(f"/api/workflow/instancias/{inst_id}").json()
    assert inst["estado"] == "EM_APROVACAO"
    assert [(t["sequencia"], t["estado"]) for t in inst["tarefas"]] == [(1, "PENDENTE"), (2, "AGUARDANDO")]

    # o gerente só enxerga a etapa dele
    fila = client.get("/api/workflow/tarefas", headers=_token(client, "gerente@erp.local")).json()
    assert [t["sequencia"] for t in fila] == [1]
    assert fila[0]["valor"] == 8000

    t1 = inst["tarefas"][0]["id"]
    r = client.post(f"/api/workflow/tarefas/{t1}/decidir", json={"decisao": "APROVAR", "comentario": "ok"},
                    headers=_token(client, "gerente@erp.local"))
    assert r.status_code == 200, r.text
    inst = r.json()
    assert inst["estado"] == "EM_APROVACAO"  # ainda falta o diretor
    assert [(t["sequencia"], t["estado"]) for t in inst["tarefas"]] == [(1, "APROVADA"), (2, "PENDENTE")]

    t2 = inst["tarefas"][1]["id"]
    # fora de ordem já não é possível: a etapa 1 foi decidida
    assert client.post(f"/api/workflow/tarefas/{t1}/decidir", json={"decisao": "APROVAR"}).status_code == 422

    inst = client.post(f"/api/workflow/tarefas/{t2}/decidir", json={"decisao": "APROVAR"},
                       headers=_token(client, "diretor@erp.local")).json()
    assert inst["estado"] == "APROVADA" and inst["encerrada_em"]
    assert [e["acao"] for e in inst["eventos"]] == ["ABRIR", "APROVAR", "APROVAR"]
    assert inst["eventos"][1]["estado_anterior"] == "EM_APROVACAO"


def test_valor_abaixo_da_faixa_nao_aciona_o_nivel_superior(client):
    gerente = _usuario(client, "Gerente Um", "gerente@erp.local")
    diretor = _usuario(client, "Diretor Dois", "diretor@erp.local")
    _processo(client, [
        {"sequencia": 1, "descricao": "Gerente", "aprovador_id": gerente["id"], "valor_minimo": 0},
        {"sequencia": 2, "descricao": "Diretor", "aprovador_id": diretor["id"], "valor_minimo": 5000},
    ])
    inst_id = _abrir(client, 103, 900, solicitante_id=1)
    inst = client.get(f"/api/workflow/instancias/{inst_id}").json()
    assert len(inst["tarefas"]) == 1
    inst = client.post(f"/api/workflow/tarefas/{inst['tarefas'][0]['id']}/decidir", json={"decisao": "APROVAR"},
                       headers=_token(client, "gerente@erp.local")).json()
    assert inst["estado"] == "APROVADA"

    simulacao = client.post("/api/workflow/simular", json={"codigo_processo": "SOLIC_PGTO", "valor": 900}).json()
    assert [n["sequencia"] for n in simulacao["niveis"]] == [1]
    simulacao = client.post("/api/workflow/simular", json={"codigo_processo": "SOLIC_PGTO", "valor": 9000}).json()
    assert [n["sequencia"] for n in simulacao["niveis"]] == [1, 2]
    assert simulacao["resultado"] == "APROVACAO_NECESSARIA"


def test_segregacao_impede_o_solicitante_de_aprovar_e_excecao_libera(client):
    gerente = _usuario(client, "Gerente Um", "gerente@erp.local")
    _processo(client, [{"sequencia": 1, "descricao": "Gerente", "aprovador_id": gerente["id"]}])
    inst_id = _abrir(client, 104, 1000, solicitante_id=gerente["id"])
    tarefa = client.get(f"/api/workflow/instancias/{inst_id}").json()["tarefas"][0]["id"]

    h = _token(client, "gerente@erp.local")
    r = client.post(f"/api/workflow/tarefas/{tarefa}/decidir", json={"decisao": "APROVAR"}, headers=h)
    assert r.status_code == 422 and "Segregação" in r.json()["detail"]

    client.post("/api/workflow/excecoes", json={
        "regra": "SEGREGACAO_SOLICITANTE", "documento_tipo": "SOLICITACAO", "documento_id": 104,
        "justificativa": "Aprovador único em férias, autorizado pela diretoria",
        "validade": str(date.today() + timedelta(days=5))})
    r = client.post(f"/api/workflow/tarefas/{tarefa}/decidir", json={"decisao": "APROVAR"}, headers=h)
    assert r.status_code == 200 and r.json()["estado"] == "APROVADA"
    assert client.get("/api/workflow/excecoes").json()[0]["usada_em"]


def test_rejeicao_exige_motivo_e_cancela_as_etapas_seguintes(client):
    gerente = _usuario(client, "Gerente Um", "gerente@erp.local")
    diretor = _usuario(client, "Diretor Dois", "diretor@erp.local")
    _processo(client, [
        {"sequencia": 1, "descricao": "Gerente", "aprovador_id": gerente["id"]},
        {"sequencia": 2, "descricao": "Diretor", "aprovador_id": diretor["id"]},
    ])
    inst_id = _abrir(client, 105, 1000, solicitante_id=1)
    tarefas = client.get(f"/api/workflow/instancias/{inst_id}").json()["tarefas"]
    h = _token(client, "gerente@erp.local")

    r = client.post(f"/api/workflow/tarefas/{tarefas[0]['id']}/decidir", json={"decisao": "REJEITAR"}, headers=h)
    assert r.status_code == 422 and "motivo" in r.json()["detail"].lower()

    inst = client.post(f"/api/workflow/tarefas/{tarefas[0]['id']}/decidir",
                       json={"decisao": "REJEITAR", "comentario": "Sem orçamento"}, headers=h).json()
    assert inst["estado"] == "REJEITADA" and inst["motivo"] == "Sem orçamento"
    assert [t["estado"] for t in inst["tarefas"]] == ["REJEITADA", "CANCELADA"]


def test_devolucao_encerra_a_instancia_preservando_o_historico(client):
    gerente = _usuario(client, "Gerente Um", "gerente@erp.local")
    _processo(client, [{"sequencia": 1, "descricao": "Gerente", "aprovador_id": gerente["id"]}])
    inst_id = _abrir(client, 106, 1000, solicitante_id=1)
    tarefa = client.get(f"/api/workflow/instancias/{inst_id}").json()["tarefas"][0]["id"]
    inst = client.post(f"/api/workflow/tarefas/{tarefa}/decidir",
                       json={"decisao": "DEVOLVER", "comentario": "Falta anexar a proposta"},
                       headers=_token(client, "gerente@erp.local")).json()
    assert inst["estado"] == "DEVOLVIDA"
    assert inst["tarefas"][0]["estado"] == "DEVOLVIDA"
    assert [e["acao"] for e in inst["eventos"]] == ["ABRIR", "DEVOLVER"]


def test_delegacao_permite_o_substituto_decidir_dentro_do_limite(client):
    gerente = _usuario(client, "Gerente Um", "gerente@erp.local")
    substituto = _usuario(client, "Substituto Tres", "sub@erp.local")
    _processo(client, [{"sequencia": 1, "descricao": "Gerente", "aprovador_id": gerente["id"]}])

    r = client.post("/api/workflow/delegacoes", json={
        "usuario_origem_id": gerente["id"], "substituto_id": substituto["id"],
        "inicio": str(date.today()), "fim": str(date.today() + timedelta(days=10)),
        "limite_valor": 2000, "justificativa": "Férias do gerente titular"})
    assert r.status_code == 201, r.text

    h = _token(client, "sub@erp.local")
    inst_id = _abrir(client, 107, 1500, solicitante_id=1)
    tarefa = client.get(f"/api/workflow/instancias/{inst_id}").json()["tarefas"][0]["id"]
    fila = client.get("/api/workflow/tarefas", headers=h).json()
    assert fila and fila[0]["delegada"] is True
    inst = client.post(f"/api/workflow/tarefas/{tarefa}/decidir", json={"decisao": "APROVAR"}, headers=h).json()
    assert inst["estado"] == "APROVADA"
    assert inst["tarefas"][0]["por_delegacao_de_id"] == gerente["id"]

    # acima do limite delegado, o substituto não decide
    inst_id = _abrir(client, 108, 5000, solicitante_id=1)
    tarefa = client.get(f"/api/workflow/instancias/{inst_id}").json()["tarefas"][0]["id"]
    r = client.post(f"/api/workflow/tarefas/{tarefa}/decidir", json={"decisao": "APROVAR"}, headers=h)
    assert r.status_code == 422 and "delegação" in r.json()["detail"]


def test_escalonamento_de_etapa_vencida(client):
    gerente = _usuario(client, "Gerente Um", "gerente@erp.local")
    diretor = _usuario(client, "Diretor Dois", "diretor@erp.local")
    _processo(client, [
        {"sequencia": 1, "descricao": "Gerente", "aprovador_id": gerente["id"], "sla_horas": 1},
        {"sequencia": 2, "descricao": "Diretor", "aprovador_id": diretor["id"]},
    ])
    inst_id = _abrir(client, 109, 1000, solicitante_id=1)

    from sqlalchemy import select
    from app.database import SessionLocal
    from app.modules.workflow.models import PENDENTE, TarefaWorkflow
    with SessionLocal() as db:  # vence o prazo da etapa pendente
        tarefa = db.scalars(select(TarefaWorkflow).where(TarefaWorkflow.instancia_id == inst_id,
                                                         TarefaWorkflow.estado == PENDENTE)).one()
        tarefa.prazo = datetime.now() - timedelta(hours=2)
        db.commit()

    r = client.post("/api/workflow/escalonar").json()
    assert r["processadas"] == 1 and r["itens"][0]["resultado"] == "ESCALONADA"
    inst = client.get(f"/api/workflow/instancias/{inst_id}").json()
    assert [(t["sequencia"], t["estado"]) for t in inst["tarefas"]] == [(1, "ESCALONADA"), (2, "PENDENTE")]
    assert inst["tarefas"][1]["escalonada_de_id"] == inst["tarefas"][0]["id"]
    assert "ESCALONAR" in [e["acao"] for e in inst["eventos"]]


def test_aprovacao_por_perfil_sem_aprovador_nominal(client):
    perfil = _perfil_aprovador(client, "PERFILONLY")
    _usuario(client, "Aprovador Perfil", "aprovperfil@erp.local", perfil_id=perfil)

    _processo(client, [{"sequencia": 1, "descricao": "Quem tiver o perfil", "perfil_id": perfil}])
    inst_id = _abrir(client, 110, 1000, solicitante_id=1)
    tarefa = client.get(f"/api/workflow/instancias/{inst_id}").json()["tarefas"][0]["id"]

    h = _token(client, "aprovperfil@erp.local")
    assert client.get("/api/workflow/tarefas", headers=h).json()[0]["tarefa_id"] == tarefa
    inst = client.post(f"/api/workflow/tarefas/{tarefa}/decidir", json={"decisao": "APROVAR"}, headers=h).json()
    assert inst["estado"] == "APROVADA"


def test_painel_conta_pendentes_e_vencidas(client):
    gerente = _usuario(client, "Gerente Um", "gerente@erp.local")
    _processo(client, [{"sequencia": 1, "descricao": "Gerente", "aprovador_id": gerente["id"]}])
    _abrir(client, 111, 1000, solicitante_id=1)
    painel = client.get("/api/workflow/painel", headers=_token(client, "gerente@erp.local")).json()
    assert painel["minhas_pendentes"] == 1 and painel["vencidas"] == 0
    assert painel["instancias_por_estado"]["EM_APROVACAO"] == 1


def test_processo_duplicado_e_exclusao_com_instancia(client):
    _processo(client, [{"sequencia": 1, "descricao": "Gerente", "aprovador_id": 1}])
    r = client.post("/api/workflow/processos", json={"codigo": "SOLIC_PGTO", "descricao": "Outro",
                                                     "entidade": "SOLICITACAO", "niveis": []})
    assert r.status_code == 422 and "já existe" in r.json()["detail"]

    processos = client.get("/api/workflow/processos").json()
    _abrir(client, 112, 1000, solicitante_id=1)
    r = client.delete(f"/api/workflow/processos/{processos[0]['id']}")
    assert r.status_code == 422 and "instâncias" in r.json()["detail"]


def test_nivel_exige_perfil_ou_aprovador(client):
    r = client.post("/api/workflow/processos", json={
        "codigo": "TESTE_NIVEL", "descricao": "Teste", "entidade": "X",
        "niveis": [{"sequencia": 1, "descricao": "Sem ninguém"}]})
    assert r.status_code == 422 and "perfil ou o aprovador" in r.text
