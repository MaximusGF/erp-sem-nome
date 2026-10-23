"""Máquina de estados desenhada, formulários dinâmicos, notificações e rotinas agendadas."""
from datetime import datetime, timedelta


def _processo(client, codigo="CONTRATO"):
    r = client.post("/api/workflow/processos", json={"codigo": codigo, "descricao": "Fluxo de contrato",
                                                     "entidade": "CONTRATO", "niveis": []})
    assert r.status_code == 201, r.text
    return r.json()


DESENHO = {
    "estados": [
        {"codigo": "RASCUNHO", "nome": "Rascunho", "tipo": "INICIAL", "x": 40, "y": 40},
        {"codigo": "JURIDICO", "nome": "Análise jurídica", "tipo": "INTERMEDIARIO", "sla_horas": 24, "x": 240, "y": 40},
        {"codigo": "DIRETORIA", "nome": "Diretoria", "x": 440, "y": 40},
        {"codigo": "ASSINADO", "nome": "Assinado", "tipo": "FINAL", "x": 640, "y": 40},
        {"codigo": "RECUSADO", "nome": "Recusado", "tipo": "FINAL", "x": 640, "y": 160},
    ],
    "transicoes": [
        {"origem": "RASCUNHO", "destino": "JURIDICO", "acao": "ENVIAR"},
        {"origem": "JURIDICO", "destino": "DIRETORIA", "acao": "APROVAR", "condicao": "valor > 50000"},
        {"origem": "JURIDICO", "destino": "ASSINADO", "acao": "APROVAR", "condicao": "valor <= 50000"},
        {"origem": "JURIDICO", "destino": "RECUSADO", "acao": "RECUSAR", "exige_motivo": True},
        {"origem": "DIRETORIA", "destino": "ASSINADO", "acao": "APROVAR"},
        {"origem": "DIRETORIA", "destino": "RECUSADO", "acao": "RECUSAR", "exige_motivo": True},
    ],
}


def test_desenho_invalido_e_recusado_com_os_problemas(client):
    p = _processo(client)
    ruim = {"estados": [{"codigo": "A", "nome": "A", "tipo": "INICIAL"}, {"codigo": "B", "nome": "B"},
                        {"codigo": "C", "nome": "C"}],
            "transicoes": [{"origem": "A", "destino": "B", "acao": "IR", "condicao": "valor >>> 3"}]}
    r = client.post(f"/api/workflow/processos/{p['id']}/fluxo/validar", json=ruim).json()
    assert r["valido"] is False
    texto = " ".join(r["problemas"])
    assert "final" in texto and "Condição inválida" in texto
    assert client.put(f"/api/workflow/processos/{p['id']}/fluxo", json=ruim).status_code == 422


def test_documento_anda_pelo_fluxo_conforme_condicao_e_motivo(client):
    p = _processo(client)
    r = client.put(f"/api/workflow/processos/{p['id']}/fluxo", json=DESENHO)
    assert r.status_code == 200, r.text
    assert len(r.json()["estados"]) == 5

    grande = client.post("/api/workflow/fluxos/documentos", json={
        "processo_codigo": "CONTRATO", "documento_tipo": "CONTRATO", "documento_id": 10,
        "contexto": {"valor": 80000}}).json()
    assert grande["estado"] == "RASCUNHO" and [a["acao"] for a in grande["acoes"]] == ["ENVIAR"]
    # ação que não existe no estado
    r = client.post(f"/api/workflow/fluxos/documentos/{grande['id']}/transicionar", json={"acao": "APROVAR"})
    assert r.status_code == 422 and "ENVIAR" in r.json()["detail"]
    d = client.post(f"/api/workflow/fluxos/documentos/{grande['id']}/transicionar", json={"acao": "ENVIAR"}).json()
    assert d["estado"] == "JURIDICO" and d["prazo"]
    d = client.post(f"/api/workflow/fluxos/documentos/{grande['id']}/transicionar", json={"acao": "APROVAR"}).json()
    assert d["estado"] == "DIRETORIA"  # valor acima de 50 mil passa pela diretoria
    r = client.post(f"/api/workflow/fluxos/documentos/{grande['id']}/transicionar", json={"acao": "RECUSAR"})
    assert r.status_code == 422 and "motivo" in r.json()["detail"]
    d = client.post(f"/api/workflow/fluxos/documentos/{grande['id']}/transicionar", json={
        "acao": "RECUSAR", "motivo": "Cláusula de multa fora da política"}).json()
    assert d["estado"] == "RECUSADO" and d["encerrado"] is True and d["acoes"] == []
    assert [h["acao"] for h in d["historico"]] == ["INICIAR", "ENVIAR", "APROVAR", "RECUSAR"]

    pequeno = client.post("/api/workflow/fluxos/documentos", json={
        "processo_codigo": "CONTRATO", "documento_tipo": "CONTRATO", "documento_id": 11,
        "contexto": {"valor": 9000}}).json()
    client.post(f"/api/workflow/fluxos/documentos/{pequeno['id']}/transicionar", json={"acao": "ENVIAR"})
    d = client.post(f"/api/workflow/fluxos/documentos/{pequeno['id']}/transicionar", json={"acao": "APROVAR"}).json()
    assert d["estado"] == "ASSINADO"  # abaixo do limite vai direto
    # o mesmo documento não entra duas vezes
    assert client.post("/api/workflow/fluxos/documentos", json={
        "processo_codigo": "CONTRATO", "documento_tipo": "CONTRATO", "documento_id": 11}).status_code == 422
    # com documento em andamento, não dá para remover estado em uso
    menor = {"estados": [e for e in DESENHO["estados"] if e["codigo"] != "DIRETORIA"],
             "transicoes": [t for t in DESENHO["transicoes"] if "DIRETORIA" not in (t["origem"], t["destino"])]}
    client.post("/api/workflow/fluxos/documentos", json={"processo_codigo": "CONTRATO", "documento_tipo": "CONTRATO",
                                                         "documento_id": 12, "contexto": {"valor": 1}})
    menor["transicoes"].append({"origem": "JURIDICO", "destino": "ASSINADO", "acao": "APROVAR_DIRETO"})
    r = client.put(f"/api/workflow/processos/{p['id']}/fluxo", json=menor)
    assert r.status_code == 422 and "DIRETORIA" in r.json()["detail"]


def test_formulario_valida_no_servidor_e_versiona(client):
    corpo = {"codigo": "VISTORIA", "nome": "Vistoria técnica", "campos": [
        {"nome": "area", "rotulo": "Área (m²)", "tipo": "numero", "obrigatorio": True, "minimo": 1, "maximo": 5000},
        {"nome": "situacao", "rotulo": "Situação", "tipo": "lista", "obrigatorio": True,
         "opcoes": ["Conforme", "Com ressalva", "Reprovada"]},
        {"nome": "data", "rotulo": "Data da visita", "tipo": "data"},
        {"nome": "cliente", "rotulo": "CPF/CNPJ do cliente", "tipo": "cpf_cnpj"}]}
    f = client.post("/api/workflow/formularios", json=corpo)
    assert f.status_code == 201, f.text
    f = f.json()
    r = client.post(f"/api/workflow/formularios/{f['id']}/respostas", json={"dados": {"area": 0, "situacao": "Ótima",
                                                                                      "cliente": "123"}})
    assert r.status_code == 422
    erro = r.json()["detail"]
    assert "mínimo" in erro and "opções" in erro and "CPF/CNPJ" in erro
    ok = client.post(f"/api/workflow/formularios/{f['id']}/respostas", json={
        "dados": {"area": "120,5", "situacao": "Conforme", "data": "2026-10-20", "cliente": "111.444.777-35"}})
    assert ok.status_code == 201, ok.text
    assert ok.json()["dados"]["area"] == "120.5" and ok.json()["dados"]["cliente"] == "11144477735"
    # publicar de novo cria a versão 2 e desativa a 1
    v2 = client.post("/api/workflow/formularios", json=corpo).json()
    assert v2["versao"] == 2
    r = client.post(f"/api/workflow/formularios/{f['id']}/respostas", json={"dados": {"area": 1, "situacao": "Conforme"}})
    assert r.status_code == 422 and "versão" in r.json()["detail"]
    # lista com uma opção só é recusada
    assert client.post("/api/workflow/formularios", json={"codigo": "X", "nome": "X", "campos": [
        {"nome": "a", "rotulo": "A", "tipo": "lista", "opcoes": ["só"]}]}).status_code == 422


def test_notificacao_ao_aprovador_e_rotina_de_escalonamento(client):
    from app.database import SessionLocal
    from app.modules.workflow.models import TarefaWorkflow
    # aprovador nominal = admin (id 1); solicitante = outro usuário
    r = client.post("/api/usuarios", json={"nome": "Solicitante", "email": "sol.wkf@erp.local", "senha": "Teste@1234",
                                           "admin": True, "trocar_senha": False})
    solicitante = r.json()
    client.post("/api/workflow/processos", json={
        "codigo": "SOLIC_PGTO", "descricao": "Pagamentos", "entidade": "SOLICITACAO", "sla_horas_padrao": 1,
        "niveis": [{"sequencia": 1, "descricao": "Gestor", "aprovador_id": 1},
                   {"sequencia": 2, "descricao": "Diretor", "aprovador_id": 1}]})
    from app.modules.workflow import service as wkf
    with SessionLocal() as db:
        inst = wkf.abrir(db, codigo_processo="SOLIC_PGTO", coligada_id=1, filial_id=None, documento_tipo="TESTE",
                         documento_id=1, descricao="Pagamento de teste", solicitante_id=solicitante["id"],
                         valor=100)
        db.commit()
        tarefa = next(t for t in inst.tarefas if t.estado == "PENDENTE")
        db.get(TarefaWorkflow, tarefa.id).prazo = datetime.now() - timedelta(hours=2)
        db.commit()
    avisos = client.get("/api/workflow/notificacoes?nao_lidas=true").json()
    assert avisos["nao_lidas"] >= 1 and "Pagamento de teste" in avisos["itens"][0]["titulo"]

    rotinas = client.get("/api/workflow/rotinas").json()
    assert {r["rotina"] for r in rotinas["rotinas"]} >= {"escalonar_workflow", "avisar_atrasos"}
    r = client.post("/api/workflow/rotinas/escalonar_workflow/executar").json()
    assert r["sucesso"] is True and "1 etapa" in r["resultado"]
    execucoes = client.get("/api/workflow/rotinas/execucoes?rotina=escalonar_workflow").json()
    assert execucoes[0]["origem"] == "MANUAL" and execucoes[0]["sucesso"] is True
    client.post("/api/workflow/notificacoes/lidas")
    assert client.get("/api/workflow/notificacoes?nao_lidas=true").json()["nao_lidas"] == 0
