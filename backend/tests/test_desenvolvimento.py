"""RH — Competências e PDI (v5/v6 14-04, 14-05, WF-01) e requisito de competência dos projetos (F01)."""
from datetime import date, datetime, timedelta

import pytest

from app.database import SessionLocal
from tests.test_folha_apoio import funcionario

D = "/api/desenvolvimento"
HOJE = date.today()
SENHA = "Teste@5678"


def _ok(r, status=200):
    assert r.status_code == status, r.text
    return r.json()


def _erro(r, trecho, status=422):
    assert r.status_code == status, r.text
    assert trecho.lower() in str(r.json()["detail"]).lower(), r.json()["detail"]


def _usuario(client, email, sistema=None, perfil=None):
    coligada = client.get("/api/auth/me").json()["coligada"]["id"]
    u = _ok(client.post("/api/usuarios", json={"nome": email.split("@")[0].title(), "email": email, "senha": SENHA,
                                               "trocar_senha": False}), 201)
    acessos = []
    if perfil:
        pid = next(p["id"] for p in client.get("/api/perfis").json() if p["codigo"] == perfil)
        acessos.append({"coligada_id": coligada, "sistema": sistema, "perfil_id": pid})
    else:  # acesso à empresa sem permissão de RH (gestor de área, colaborador)
        pid = next(p["id"] for p in client.get("/api/perfis").json() if p["codigo"] == "RH_AVALIADOR_COMPETENCIA")
        acessos.append({"coligada_id": coligada, "sistema": "RH", "perfil_id": pid, "supervisor": False})
    _ok(client.put(f"/api/usuarios/{u['id']}/acessos", json={"acessos": acessos, "filiais": []}))
    token = client.post("/api/auth/login", data={"username": email, "password": SENHA}).json()["access_token"]
    return u["id"], {"Authorization": f"Bearer {token}"}


def _sem_permissao(client, email):
    """Usuário com acesso à empresa por um perfil sem nada de RH."""
    coligada = client.get("/api/auth/me").json()["coligada"]["id"]
    p = client.post("/api/perfis", json={"sistema": "GLOBAIS", "codigo": "SO_PAINEL", "nome": "Só painel",
                                         "permissoes": [{"recurso": "PAINEL", "acoes": ["consultar"]}]})
    pid = p.json()["id"] if p.status_code == 201 else next(x["id"] for x in client.get("/api/perfis").json()
                                                           if x["codigo"] == "SO_PAINEL")
    u = _ok(client.post("/api/usuarios", json={"nome": email.split("@")[0].title(), "email": email, "senha": SENHA,
                                               "trocar_senha": False}), 201)
    _ok(client.put(f"/api/usuarios/{u['id']}/acessos", json={"acessos": [
        {"coligada_id": coligada, "sistema": "GLOBAIS", "perfil_id": pid}], "filiais": []}))
    token = client.post("/api/auth/login", data={"username": email, "password": SENHA}).json()["access_token"]
    return u["id"], {"Authorization": f"Bearer {token}"}


def _vincular(funcionario_id, usuario_id):
    from app.modules.folha.models import IdentidadeFuncionario
    with SessionLocal() as db:
        db.add(IdentidadeFuncionario(funcionario_id=funcionario_id, usuario_id=usuario_id, vinculado_por_id=1,
                                     motivo="Teste de PDI", status="VINCULADA", acessos_revogados=[]))
        db.commit()


def _competencia(client, codigo="ORC", **extra):
    return _ok(client.post(f"{D}/competencias", json={
        "codigo": codigo, "nome": f"Orçamento de obra {codigo}", "categoria": "TECNICA",
        "descricao": "Monta orçamento de obra com composição de custos", "escala_codigo": "PADRAO",
        "indicadores": [{"nivel": 3, "comportamento": "Orça obra média sem revisão"}], **extra}), 201)


def _ciclo(client, codigo="C2026"):
    return _ok(client.post(f"{D}/ciclos", json={"codigo": codigo, "nome": "Ciclo do ano",
                                               "inicio": str(HOJE - timedelta(days=30)),
                                               "fim": str(HOJE + timedelta(days=200))}), 201)


@pytest.fixture()
def cenario(client):
    carlos = funcionario(client, "0001")
    gestor_id, h_gestor = _sem_permissao(client, "gestor.pdi@teste.local")
    colab_id, h_colab = _usuario(client, "carlos.pdi@teste.local")
    _vincular(carlos["id"], colab_id)
    avaliador_id, h_aval = _usuario(client, "avaliador.pdi@teste.local", "RH", "RH_AVALIADOR_COMPETENCIA")
    c = _competencia(client)
    ciclo = _ciclo(client)
    return {"carlos": carlos, "gestor": (gestor_id, h_gestor), "colab": (colab_id, h_colab),
            "aval": (avaliador_id, h_aval), "comp": c, "ciclo": ciclo}


def _treinamento_concluido(client, funcionario_id, aprovado=True):
    t = _ok(client.post("/api/folha/treinamentos", json={
        "curso": "Orçamentação avançada", "data_inicio": str(HOJE - timedelta(days=2)), "data_fim": str(HOJE),
        "carga_horaria": 16}), 201)
    status = "PRESENTE" if aprovado else "AUSENTE"
    _ok(client.put(f"/api/folha/treinamentos/{t['id']}/presencas", json={"presencas": [
        {"funcionario_id": funcionario_id, "data": str(HOJE - timedelta(days=d)), "status": status, "nota": 9}
        for d in (2, 1)]}))
    return t


def _pdi(client, cn, acoes=None, **extra):
    gestor_id = cn["gestor"][0]
    corpo = {"funcionario_id": cn["carlos"]["id"], "gestor_id": gestor_id, "ciclo_id": cn["ciclo"]["id"],
             "competencia_id": cn["comp"]["id"], "nivel_alvo": 3,
             "objetivo": "Orçar obras médias sem revisão do coordenador",
             "indicador": "Três orçamentos aprovados sem retrabalho", "inicio": str(HOJE - timedelta(days=5)),
             "fim": str(HOJE + timedelta(days=90)),
             "acoes": acoes if acoes is not None else [
                 {"tipo": "MENTORIA", "descricao": "Mentoria quinzenal com o coordenador",
                  "responsavel_id": gestor_id, "prazo": str(HOJE + timedelta(days=60))}], **extra}
    return _ok(client.post(f"{D}/pdis", json=corpo), 201)


def _pactuado(client, cn, **kw):
    p = _pdi(client, cn, **kw)
    p = _ok(client.post(f"{D}/pdis/{p['id']}/propor", json={"versao": p["versao"]}))
    p = _ok(client.post(f"{D}/pdis/{p['id']}/pactuar", json={"versao": p["versao"]}, headers=cn["gestor"][1]))
    assert p["status"] == "PROPOSTO" and p["pacto_gestor"]  # falta a ciência do colaborador
    p = _ok(client.post(f"{D}/pdis/{p['id']}/pactuar", json={"versao": p["versao"]}, headers=cn["colab"][1]))
    assert p["status"] == "PACTUADO"
    return p


def test_escala_versionada_preserva_avaliacoes_historicas(client):
    carlos = funcionario(client, "0001")
    c = _competencia(client, "NR35", validade_meses=24)
    p = _ok(client.post(f"{D}/proficiencias", json={
        "funcionario_id": carlos["id"], "competencia_id": c["id"], "nivel": 4, "origem": "CERTIFICACAO",
        "metodo": "CERTIFICACAO_EXTERNA", "evidencias": "Certificado NR-35 emitido pela escola técnica",
        "data": str(HOJE)}), 201)
    assert p["escala"] == "PADRAO v1" and p["validade"]
    _erro(client.post(f"{D}/escalas", json={"codigo": "PADRAO", "nome": "Nova", "niveis": [
        {"nivel": 1, "nome": "Início", "descricao": "Inicial"}, {"nivel": 3, "nome": "Final", "descricao": "Final"}]}),
        "sequenciais")
    e = _ok(client.post(f"{D}/escalas", json={"codigo": "PADRAO", "nome": "Escala revisada", "niveis": [
        {"nivel": n, "nome": f"N{n}", "descricao": f"Descrição do nível {n}"} for n in range(1, 4)]}), 201)
    assert e["versao"] == 2
    _erro(client.post(f"{D}/escalas/{e['id']}/publicar"), "acima do novo nível")  # nível 4 ficaria sem sentido
    _erro(client.post(f"{D}/escalas", json={"codigo": "PADRAO", "nome": "Outra", "niveis": [
        {"nivel": n, "nome": f"N{n}", "descricao": f"Descrição do nível {n}"} for n in range(1, 7)]}), "rascunho")
    _ok(client.delete(f"{D}/escalas/{e['id']}"))  # rascunho nunca usado pode ser descartado
    e = _ok(client.post(f"{D}/escalas", json={"codigo": "PADRAO", "nome": "Escala revisada", "niveis": [
        {"nivel": n, "nome": f"N{n}", "descricao": f"Descrição do nível {n}"} for n in range(1, 7)]}), 201)
    _ok(client.post(f"{D}/escalas/{e['id']}/publicar"))
    estados = {x["versao"]: x["status"] for x in _ok(client.get(f"{D}/escalas")) if x["codigo"] == "PADRAO"}
    assert estados[1] == "SUBSTITUIDA" and estados[e["versao"]] == "VIGENTE"
    hist = _ok(client.get(f"{D}/proficiencias?funcionario_id={carlos['id']}"))
    assert hist[0]["escala"] == "PADRAO v1" and hist[0]["nivel"] == 4  # avaliação antiga não foi reescrita


def test_pdi_completo_curso_nao_vale_nivel_so_avaliacao(client, cenario):
    cn = cenario
    gestor_id = cn["gestor"][0]
    t = _treinamento_concluido(client, cn["carlos"]["id"])
    p = _pdi(client, cn, acoes=[
        {"tipo": "CURSO", "descricao": "Curso de orçamentação avançada", "responsavel_id": gestor_id,
         "prazo": str(HOJE + timedelta(days=30)), "treinamento_id": t["id"]},
        {"tipo": "PROJETO", "descricao": "Orçar a obra da loja 12 com o coordenador", "responsavel_id": cn["colab"][0],
         "prazo": str(HOJE + timedelta(days=60))}])
    assert p["status"] == "RASCUNHO" and p["numero"].startswith("PDI-") and p["nivel_atual"] is None

    # sem relação com o PDI: nem vê que existe
    _, h_estranho = _sem_permissao(client, "estranho@teste.local")
    assert client.get(f"{D}/pdis/{p['id']}", headers=h_estranho).status_code == 404

    p = _ok(client.post(f"{D}/pdis/{p['id']}/propor", json={"versao": p["versao"]}, headers=cn["colab"][1]))
    p = _ok(client.post(f"{D}/pdis/{p['id']}/pactuar", json={"versao": p["versao"]}, headers=cn["colab"][1]))
    p = _ok(client.post(f"{D}/pdis/{p['id']}/pactuar", json={"versao": p["versao"]}, headers=cn["gestor"][1]))
    assert p["status"] == "PACTUADO" and p["pactuado_em"]
    _erro(client.put(f"{D}/pdis/{p['id']}", json={**_corpo(p), "versao": p["versao"]}), "reabra o pacto")
    p = _ok(client.post(f"{D}/pdis/{p['id']}/iniciar", json={"versao": p["versao"]}, headers=cn["gestor"][1]))
    assert p["status"] == "EM_ANDAMENTO"

    curso, projeto = p["acoes_lista"]
    # curso ainda não concluído pelo RH: a ação não conclui
    _erro(client.post(f"{D}/pdis/{p['id']}/acoes/{curso['id']}/concluir",
                      json={"conclusao": str(HOJE), "versao": p["versao"]}, headers=cn["colab"][1]), "ainda não foi concluído")
    _ok(client.post(f"/api/folha/treinamentos/{t['id']}/concluir", json={"resultado_avaliacao": "Turma ok"}))
    p = _ok(client.post(f"{D}/pdis/{p['id']}/acoes/{curso['id']}/concluir",
                        json={"conclusao": str(HOJE), "versao": p["versao"]}, headers=cn["colab"][1]))
    assert "aprovado" in p["acoes_lista"][0]["evidencia"]
    # invariante: curso concluído não muda proficiência
    assert _ok(client.get(f"{D}/proficiencias?funcionario_id={cn['carlos']['id']}")) == []

    _erro(client.post(f"{D}/pdis/{p['id']}/solicitar-avaliacao", json={"versao": p["versao"]},
                      headers=cn["colab"][1]), "pendente")
    _erro(client.post(f"{D}/pdis/{p['id']}/acoes/{projeto['id']}/concluir",
                      json={"conclusao": str(HOJE), "evidencia": "ok", "versao": p["versao"]}, headers=cn["colab"][1]),
          "evidência")
    r = client.post(f"{D}/pdis/{p['id']}/documentos", data={"acao_id": str(projeto["id"])},
                    files={"arquivo": ("orcamento.pdf", b"%PDF-1.4 orcamento loja 12", "application/pdf")},
                    headers=cn["colab"][1])
    p = _ok(r, 201)
    assert len(p["documentos"][0]["sha256"]) == 64
    p = _ok(client.post(f"{D}/pdis/{p['id']}/acoes/{projeto['id']}/concluir",
                        json={"conclusao": str(HOJE), "versao": p["versao"]}, headers=cn["colab"][1]))
    p = _ok(client.post(f"{D}/pdis/{p['id']}/checkins", json={
        "data": str(HOJE), "participantes": "Carlos e gestor", "feedback": "Orçamento consistente, bom detalhamento",
        "proximos_passos": "Solicitar avaliação"}, headers=cn["gestor"][1]), 201)
    p = _ok(client.post(f"{D}/pdis/{p['id']}/solicitar-avaliacao", json={"versao": p["versao"]},
                        headers=cn["colab"][1]))
    assert p["status"] == "EM_REVISAO"

    # o colaborador não se avalia; o gestor sem habilitação também não
    corpo = {"metodo": "PROVA_PRATICA", "nivel_observado": 3, "data": str(HOJE), "versao": p["versao"],
             "evidencias": "Orçou a obra-teste com desvio de 2% sobre o real, sem revisão"}
    assert client.post(f"{D}/pdis/{p['id']}/avaliar", json=corpo, headers=cn["colab"][1]).status_code == 403
    assert client.post(f"{D}/pdis/{p['id']}/avaliar", json=corpo, headers=cn["gestor"][1]).status_code == 403
    pend = _ok(client.get(f"{D}/aguardando-avaliacao", headers=cn["aval"][1]))
    assert [x["id"] for x in pend] == [p["id"]]
    p = _ok(client.post(f"{D}/pdis/{p['id']}/avaliar", json=corpo, headers=cn["aval"][1]))
    assert p["status"] == "CONCLUIDO" and p["avaliacoes"][0]["resultado"] == "ATINGIU"
    prof = _ok(client.get(f"{D}/proficiencias?funcionario_id={cn['carlos']['id']}"))
    assert len(prof) == 1 and prof[0]["nivel"] == 3 and prof[0]["origem"] == "PDI"

    eventos = _ok(client.get(f"{D}/eventos?agregado=hr_proficiency&id={prof[0]['id']}"))
    assert eventos[0]["event_type"] == "competency_validated" and eventos[0]["correlation_id"]
    assert "nivel" not in eventos[0]["data"]  # o evento não leva nível nem avaliação
    # portal do colaborador
    meu = _ok(client.get(f"{D}/minhas-competencias", headers=cn["colab"][1]))
    assert meu["vinculado"] and meu["proficiencias"][0]["nivel"] == 3


def _corpo(p):
    return {"funcionario_id": p["funcionario_id"], "gestor_id": p["gestor_id"], "ciclo_id": p["ciclo_id"],
            "competencia_id": p["competencia_id"], "nivel_alvo": p["nivel_alvo"], "objetivo": p["objetivo"],
            "indicador": p["indicador"], "inicio": p["inicio"], "fim": p["fim"],
            "acoes": [{k: a[k] for k in ("id", "tipo", "descricao", "responsavel_id", "prazo", "treinamento_id",
                                         "obrigatoria")} for a in p["acoes_lista"]]}


def test_concorrencia_guardas_e_reabertura_do_pacto(client, cenario):
    cn = cenario
    _erro(client.post(f"{D}/pdis/{_pdi(client, cn, acoes=[])['id']}/propor", json={}), "ao menos uma ação")
    cn2 = {**cn, "comp": _competencia(client, "LID")}
    p = _pdi(client, cn2)
    _erro(client.post(f"{D}/pdis", json={**_corpo(p), "acoes": []}), "já há o")  # um aberto por competência/ciclo
    v = p["versao"]
    p = _ok(client.put(f"{D}/pdis/{p['id']}", json={**_corpo(p), "objetivo": "Liderar equipe de montagem", "versao": v}))
    _erro(client.put(f"{D}/pdis/{p['id']}", json={**_corpo(p), "versao": v}), "alterado por outra pessoa", 409)
    _erro(client.post(f"{D}/pdis", json={**_corpo(p), "competencia_id": _competencia(client, "X1")["id"],
                                         "fim": str(HOJE + timedelta(days=400))}), "caber no ciclo")
    p = _ok(client.post(f"{D}/pdis/{p['id']}/propor", json={"versao": p["versao"]}))
    p = _ok(client.post(f"{D}/pdis/{p['id']}/pactuar", json={"versao": p["versao"]}, headers=cn["colab"][1]))
    p = _ok(client.post(f"{D}/pdis/{p['id']}/pactuar", json={"versao": p["versao"]}, headers=cn["gestor"][1]))
    assert p["status"] == "PACTUADO"
    _erro(client.post(f"{D}/pdis/{p['id']}/reabrir-pacto", json={"motivo": "curto", "versao": p["versao"]},
                      headers=cn["gestor"][1]), "15 caracteres")
    p = _ok(client.post(f"{D}/pdis/{p['id']}/reabrir-pacto", json={
        "motivo": "Escopo mudou: incluir mentoria externa", "versao": p["versao"]}, headers=cn["gestor"][1]))
    assert p["status"] == "PROPOSTO" and p["revisao"] == 1 and p["pactuado_em"] is None
    assert any(e["acao"] == "REABRIR_PACTO" for e in p["eventos"])
    # o colaborador não reabre nem cancela
    assert client.post(f"{D}/pdis/{p['id']}/cancelar", json={"motivo": "Não quero mais este plano"},
                       headers=cn["colab"][1]).status_code == 403
    p = _ok(client.post(f"{D}/pdis/{p['id']}/cancelar", json={"motivo": "Colaborador mudou de área", "versao": p["versao"]},
                        headers=cn["gestor"][1]))
    assert p["status"] == "CANCELADO"


def test_nao_atingiu_replaneja_com_acoes_pendentes(client, cenario):
    cn = cenario
    p = _pactuado(client, cn)
    p = _ok(client.post(f"{D}/pdis/{p['id']}/iniciar", json={"versao": p["versao"]}))
    a = p["acoes_lista"][0]
    p = _ok(client.post(f"{D}/pdis/{p['id']}/acoes/{a['id']}/concluir", json={
        "conclusao": str(HOJE), "evidencia": "Seis encontros de mentoria registrados em ata", "versao": p["versao"]},
        headers=cn["gestor"][1]))
    p = _ok(client.post(f"{D}/pdis/{p['id']}/solicitar-avaliacao", json={"versao": p["versao"]}, headers=cn["gestor"][1]))
    p = _ok(client.post(f"{D}/pdis/{p['id']}/avaliar", json={
        "metodo": "OBSERVACAO_PRATICA", "nivel_observado": 2, "data": str(HOJE), "versao": p["versao"],
        "evidencias": "Ainda precisa de revisão em orçamentos com estrutura metálica"}, headers=cn["aval"][1]))
    assert p["status"] == "EM_REVISAO" and p["avaliacoes"][0]["resultado"] == "NAO_ATINGIU"
    prof = _ok(client.get(f"{D}/proficiencias?funcionario_id={cn['carlos']['id']}"))
    assert prof[0]["nivel"] == 2  # o nível observado é comprovado, mas o alvo (3) não
    novo = _ok(client.post(f"{D}/pdis/{p['id']}/replanejar", json={
        "motivo": "Lacuna em estrutura metálica: nova mentoria", "novo_fim": str(HOJE + timedelta(days=120)),
        "versao": p["versao"]}, headers=cn["gestor"][1]), 201)
    assert novo["status"] == "RASCUNHO" and novo["replanejado_de_id"] == p["id"] and novo["nivel_atual"] == 2
    antigo = _ok(client.get(f"{D}/pdis/{p['id']}", headers=cn["gestor"][1]))
    assert antigo["status"] == "REPLANEJADO"


def test_requisito_de_projeto_recebe_so_elegibilidade(client, cenario):
    cn = cenario
    from tests.test_projetos import _corpo_projeto
    prj = _ok(client.post("/api/projetos/projetos", json=_corpo_projeto(client)), 201)
    _, h_prj = _usuario(client, "pm.obra@teste.local", "PROJETOS", "PRJ_COMPETENCIAS")
    r = _ok(client.post(f"{D}/requisitos", json={
        "projeto_id": prj["id"], "competencia_id": cn["comp"]["id"], "nivel_minimo": 3, "quantidade": 1,
        "periodo_inicio": str(HOJE), "periodo_fim": str(HOJE + timedelta(days=60)),
        "justificativa": "Orçamentista para a obra da loja 12"}, headers=h_prj), 201)
    e = _ok(client.get(f"{D}/requisitos/{r['id']}/elegibilidade", headers=h_prj))
    assert e["elegiveis"] == [] and e["lacuna"] == 1
    # o projeto não lê PDI nem proficiência
    assert client.get(f"{D}/proficiencias", headers=h_prj).status_code == 403
    p = _pactuado(client, cn, requisito_id=r["id"])
    e = _ok(client.get(f"{D}/requisitos/{r['id']}/elegibilidade", headers=h_prj))
    assert e["em_desenvolvimento"] == 1
    p = _ok(client.post(f"{D}/pdis/{p['id']}/iniciar", json={"versao": p["versao"]}))
    a = p["acoes_lista"][0]
    p = _ok(client.post(f"{D}/pdis/{p['id']}/acoes/{a['id']}/concluir", json={
        "conclusao": str(HOJE), "evidencia": "Mentorias concluídas com ata assinada", "versao": p["versao"]}))
    p = _ok(client.post(f"{D}/pdis/{p['id']}/solicitar-avaliacao", json={"versao": p["versao"]}))
    p = _ok(client.post(f"{D}/pdis/{p['id']}/avaliar", json={
        "metodo": "PORTFOLIO", "nivel_observado": 3, "data": str(HOJE), "versao": p["versao"],
        "evidencias": "Portfólio de três orçamentos aprovados pela diretoria"}, headers=cn["aval"][1]))
    e = _ok(client.get(f"{D}/requisitos/{r['id']}/elegibilidade", headers=h_prj))
    assert e["status"] == "ATENDIDO" and e["lacuna"] == 0
    assert set(e["elegiveis"][0]) == {"funcionario_id", "nome", "cargo", "elegivel"}  # sem nível, nota ou feedback
    eventos = _ok(client.get(f"{D}/eventos?agregado=hr_skill_requirement&id={r['id']}"))
    assert [x["event_type"] for x in eventos] == ["project_skill_requirement", "skill_requirement_fulfilled"]
    assert len({x["correlation_id"] for x in eventos}) == 1  # mesma correlação do pedido ao atendimento


def test_lacunas_por_cargo_e_painel(client, cenario):
    cn = cenario
    cargo_id = next(f for f in client.get("/api/folha/funcionarios").json() if f["id"] == cn["carlos"]["id"])["cargo_id"]
    _ok(client.put(f"{D}/cargos/{cargo_id}/competencias", json={"itens": [
        {"competencia_id": cn["comp"]["id"], "nivel_esperado": 3}]}))
    lac = _ok(client.get(f"{D}/lacunas"))
    assert any(x["funcionario_id"] == cn["carlos"]["id"] and x["nivel_comprovado"] == 0 for x in lac)
    painel = _ok(client.get(f"{D}/painel"))
    assert painel["lacunas"] >= 1
    assert client.get(f"{D}/painel", headers=cn["gestor"][1]).status_code == 403


def test_colaborador_sem_acesso_tem_ciencia_presencial_pelo_rh(client, cenario):
    cn = cenario
    ana = funcionario(client, "0002")  # sem usuário vinculado
    p = _pdi(client, {**cn, "carlos": ana})
    p = _ok(client.post(f"{D}/pdis/{p['id']}/propor", json={"versao": p["versao"]}, headers=cn["gestor"][1]))
    p = _ok(client.post(f"{D}/pdis/{p['id']}/pactuar", json={"versao": p["versao"]}, headers=cn["gestor"][1]))
    assert p["status"] == "PROPOSTO" and not p["colaborador_tem_acesso"]
    _erro(client.post(f"{D}/pdis/{p['id']}/pactuar", json={"versao": p["versao"]}, headers=cn["gestor"][1]),
          "falta a ciência do colaborador")
    p = _ok(client.post(f"{D}/pdis/{p['id']}/pactuar", json={
        "versao": p["versao"], "justificativa": "Ciência colhida em reunião presencial, ata assinada"}))
    assert p["status"] == "PACTUADO" and any(e["acao"] == "CIENCIA_PRESENCIAL" for e in p["eventos"])
