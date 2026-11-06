"""Engenharia Bontempo: contrato, documentos, ambientes, visitas, execução, liberação, passagem, alterações e desvios."""
from datetime import date, timedelta

import pytest

SENHA = "Zx9@klmn7"
E = "/api/engenharia"
PNG = ("foto.png", b"\x89PNG\r\n\x1a\nconteudo", "image/png")
PDF = ("medidas.pdf", b"%PDF-1.4 medidas", "application/pdf")


def _dia(regular=True, minimo=7) -> date:
    """Data com antecedência folgada: segunda a quarta (regular) ou quinta a sexta (fora do calendário)."""
    d = date.today() + timedelta(days=minimo)
    while (d.weekday() in (0, 1, 2)) != regular or d.weekday() > 4:
        d += timedelta(days=1)
    return d


def _ok(r, status=200):
    assert r.status_code == status, r.text
    return r.json()


def _erro(r, trecho, status=422):
    assert r.status_code == status, r.text
    assert trecho.lower() in str(r.json()["detail"]).lower(), r.json()["detail"]


def _usuario(client, email, papel):
    coligada = client.get("/api/coligadas").json()[0]["id"]
    perfil = next(p for p in client.get("/api/perfis").json() if p["codigo"] == f"ENG_{papel}")
    u = _ok(client.post("/api/usuarios", json={"nome": f"{papel.title()} Teste", "email": email, "senha": SENHA,
                                               "admin": False, "trocar_senha": False}), 201)
    _ok(client.put(f"/api/usuarios/{u['id']}/acessos", json={"acessos": [
        {"coligada_id": coligada, "sistema": "ENGENHARIA", "perfil_id": perfil["id"], "supervisor": False}],
        "filiais": []}))
    token = client.post("/api/auth/login", data={"username": email, "password": SENHA}).json()["access_token"]
    return u["id"], {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def equipe(client):
    return {p: _usuario(client, f"{p.lower()}@bontempo.local", p) for p in ("CONSULTOR", "LIDER", "CONFERENTE", "GERENTE")}


def _contrato(client, h=None, **extra):
    cliente = client.get("/api/cadastros/parceiros").json()[0]["id"]
    corpo = {"cliente_id": cliente, "em_obra": False, "quantidade_ambientes": 3, **extra}
    return _ok(client.post(f"{E}/contratos", json=corpo, headers=h or {}), 201)


def _ambientes(client, c, nomes=("Cozinha", "Suíte", "Closet"), h=None, respostas=None):
    corpo = {"versao": c["versao"], "ambientes": [{"nome": n, "valor": 20000 + i * 1000, "respostas": respostas or []}
                                                  for i, n in enumerate(nomes)]}
    return _ok(client.put(f"{E}/contratos/{c['id']}/ambientes", json=corpo, headers=h or {}))


def _documentos(client, c, categorias=("CONTRATO_ASSINADO", "CADERNO_VENDAS", "FOLHAS_MEDICAO"), h=None):
    for cat in categorias:
        c = _ok(client.post(f"{E}/contratos/{c['id']}/documentos", data={"categoria": cat},
                            files={"arquivo": ("doc.pdf", b"%PDF-1.4", "application/pdf")}, headers=h or {}), 201)
    return c


def _pronto(client, h=None, nomes=("Cozinha", "Suíte", "Closet")):
    c = _contrato(client, h, quantidade_ambientes=len(nomes))
    c = _ambientes(client, c, nomes, h)
    return _documentos(client, c, h=h)


def _ids(c):
    return [a["id"] for a in c["ambientes_detalhe"]]


def _solicitar(client, c, etapa="MEDICAO", ids=None, dia=None, h=None, **extra):
    return client.post(f"{E}/contratos/{c['id']}/solicitacoes", headers=h or {}, json={
        "etapa": etapa, "ambiente_ids": ids or _ids(c), "data_desejada": str(dia or _dia()), "hora_desejada": "09:00",
        **extra})


def _confirmar(client, s, conferente, dia=None, hora="09:00", h=None, etapa=None):
    return client.post(f"{E}/solicitacoes/{s['id']}/confirmar", headers=h or {}, json={
        "data": str(dia or _dia()), "hora": hora, "conferente_id": conferente, "versao": s["versao"],
        **({"etapa": etapa} if etapa else {})})


def _executar(client, s, aid, resultado="CONFORME", h=None, completo=True, **extra):
    s = _ok(client.get(f"{E}/solicitacoes/{s['id']}", headers=h or {}))
    if s["estado"] in ("CONFIRMADA", "REAGENDADA"):
        _ok(client.post(f"{E}/solicitacoes/{s['id']}/iniciar", headers=h or {}))
    e = _ok(client.put(f"{E}/solicitacoes/{s['id']}/ambientes/{aid}", headers=h or {}, json={
        "resultado": resultado, "acesso_tipo": "APARTAMENTO", "acesso_pavimento": "12", "acesso_elevador": True,
        "medidas": [{"titulo": "Parede A", "valor_mm": 3250}], **extra}))
    if completo:
        for arq in (PDF, PNG):
            client.post(f"{E}/solicitacoes/{s['id']}/ambientes/{aid}/arquivos", headers=h or {},
                        data={"tipo": "MEDIDAS" if arq is PDF else "FOTO"}, files={"arquivo": arq})
        e = _ok(client.get(f"{E}/solicitacoes/{s['id']}", headers=h or {}))
        e = next(d["execucao"] for d in e["detalhes"] if d["ambiente"]["id"] == aid)
    return client.post(f"{E}/solicitacoes/{s['id']}/ambientes/{aid}/finalizar", headers=h or {},
                       json={"versao": e["versao"]})


def _aprovar_tudo(client, c, conferente):
    s = _ok(_solicitar(client, c), 201)
    s = _ok(_confirmar(client, s, conferente))
    for aid in _ids(c):
        _ok(_executar(client, s, aid))
    return _ok(client.get(f"{E}/contratos/{c['id']}"))


# ---- perfis e contrato -------------------------------------------------------------------------------------------

def test_cinco_perfis_e_regras_do_cadastro(client, equipe):
    codigos = {p["codigo"] for p in client.get("/api/perfis").json() if p["sistema"] == "ENGENHARIA"}
    assert {"ENG_MASTER", "ENG_GERENTE", "ENG_LIDER", "ENG_CONSULTOR", "ENG_CONFERENTE"} <= codigos
    _erro(client.post(f"{E}/contratos", json={"cliente_id": 999999, "em_obra": True}), "cliente")
    cliente = client.get("/api/cadastros/parceiros").json()[0]["id"]
    _erro(client.post(f"{E}/contratos", json={"cliente_id": cliente}), "em obra")
    assert client.post(f"{E}/contratos", json={"cliente_id": cliente, "em_obra": True,
                                                "quantidade_ambientes": 201}).status_code == 422
    c = _contrato(client, numero_contrato="BT-100")
    assert c["numero_cadastro"].startswith("ENG-")
    _erro(client.post(f"{E}/contratos", json={"cliente_id": cliente, "em_obra": True, "numero_contrato": "BT-100"}),
          "Já existe contrato")
    # consultor fica preso ao próprio usuário e só vê os próprios contratos
    cid, h = equipe["CONSULTOR"]
    meu = _contrato(client, h, consultor_id=1)
    assert meu["consultor_id"] == cid
    assert {x["id"] for x in client.get(f"{E}/contratos", headers=h).json()} == {meu["id"]}
    assert client.get(f"{E}/contratos/{c['id']}", headers=h).status_code == 403
    # conflito de versão: duas sessões
    corpo = {"cliente_id": cliente, "em_obra": False, "observacao": "primeira", "versao": meu["versao"]}
    _ok(client.put(f"{E}/contratos/{meu['id']}", json=corpo, headers=h))
    _erro(client.put(f"{E}/contratos/{meu['id']}", json={**corpo, "observacao": "segunda"}, headers=h),
          "alterado por outra pessoa", 409)


def test_documentacao_presenca_nao_e_validacao_e_bancada_substitui_anexo(client):
    c = _contrato(client)
    _erro(client.post(f"{E}/contratos/{c['id']}/documentos", data={"categoria": "CONTRATO_ASSINADO"},
                      files={"arquivo": ("x.exe", b"MZ", "application/octet-stream")}), "Formato")
    c = _documentos(client, c)
    assert c["completude"]["pronto_medicao"] and not c["completude"]["completo"]
    assert c["documentos"][0]["validacao"] == "PENDENTE"
    for _ in range(4):
        client.post(f"{E}/contratos/{c['id']}/documentos", data={"categoria": "CONTRATO_ASSINADO"},
                    files={"arquivo": ("doc.pdf", b"%PDF", "application/pdf")})
    _erro(client.post(f"{E}/contratos/{c['id']}/documentos", data={"categoria": "CONTRATO_ASSINADO"},
                      files={"arquivo": ("doc.pdf", b"%PDF", "application/pdf")}), "Limite de 5")
    c = _documentos(client, c, ("LISTA_ELETROS", "PROJETO_ELETRICO", "PROJETO_HIDRAULICO"))
    assert c["completude"]["faltam"] == ["Detalhamento de bancadas"]
    c = _ok(client.put(f"{E}/contratos/{c['id']}", json={"cliente_id": c["cliente_id"], "em_obra": False,
                                                         "espessura_bancada": "20 mm", "versao": c["versao"]}))
    assert c["completude"]["completo"]
    doc = c["documentos"][0]
    _erro(client.post(f"{E}/documentos/{doc['id']}/validar", json={"aprovado": False}), "motivo")
    c = _ok(client.post(f"{E}/documentos/{doc['id']}/validar", json={"aprovado": True}))
    _erro(client.delete(f"{E}/documentos/{doc['id']}"), "validado")


def test_checklist_por_obra_e_aptidao(client):
    em_obra = _contrato(client, em_obra=True)
    sem_obra = _contrato(client, em_obra=False)
    assert len(em_obra["checklist"]) == 8 and len(sem_obra["checklist"]) == 6
    assert any("Iluminação Bontempo" in i["descricao"] for i in sem_obra["checklist"])
    item = sem_obra["checklist"][0]["id"]
    c = _ambientes(client, sem_obra, ("Cozinha", "Sala"), respostas=[{"item_id": item, "resposta": "NAO"}])
    assert all(not a["apto"] and a["impedimentos"] for a in c["ambientes_detalhe"])
    c = _ok(client.put(f"{E}/contratos/{c['id']}/ambientes", json={"versao": c["versao"], "ambientes": [
        {"id": a["id"], "nome": a["nome"], "respostas": [{"item_id": item, "resposta": None}]}
        for a in c["ambientes_detalhe"]]}))
    assert all(a["apto"] for a in c["ambientes_detalhe"])  # em branco não impede: o checklist é opcional
    _erro(client.put(f"{E}/contratos/{c['id']}/ambientes", json={"versao": c["versao"], "ambientes": [
        {"nome": "Sala"}, {"nome": "sala"}]}), "repetido")


# ---- solicitação e agenda ---------------------------------------------------------------------------------------

def test_solicitacao_exige_documentos_e_excecoes_vao_a_gerencia(client, equipe):
    c = _ambientes(client, _contrato(client), ("Cozinha", "Suíte", "Closet"))
    _erro(_solicitar(client, c), "Documentos exigidos")
    c = _documentos(client, c)
    ids = _ids(c)
    _erro(_solicitar(client, c, ids=ids[:2]), "justifique")  # parcial
    s = _ok(_solicitar(client, c, ids=ids[:2], justificativa="Closet ainda em obra civil"), 201)
    assert s["estado"] == "AGUARDANDO_GERENTE" and s["tipo"] == "PARCIAL"
    _erro(_solicitar(client, c, ids=[ids[0]], justificativa="x" * 12), "outra solicitação ativa")
    _erro(client.post(f"{E}/solicitacoes/{s['id']}/decidir", json={"aprovar": False, "parecer": "não"},
                      headers=equipe["CONSULTOR"][1]), "Sem permissão", 403)
    s = _ok(client.post(f"{E}/solicitacoes/{s['id']}/decidir", json={"aprovar": False, "parecer": "Aguardar obra",
                                                                      "versao": s["versao"]}, headers=equipe["GERENTE"][1]))
    assert s["estado"] == "RECUSADA"
    s = _ok(_solicitar(client, c, dia=_dia(regular=False), justificativa="Cliente viaja na próxima semana"), 201)
    assert s["estado"] == "AGUARDANDO_GERENTE" and "fora do calendário" in s["excecoes"]
    s = _ok(client.post(f"{E}/solicitacoes/{s['id']}/cancelar", json={"motivo": "Pedido duplicado no cadastro",
                                                                       "versao": s["versao"]}))
    s = _ok(_solicitar(client, c, dia=date.today() + timedelta(days=1), justificativa="Prioridade do cliente"), 201)
    assert "antecedência curta" in s["excecoes"]
    _ok(client.post(f"{E}/solicitacoes/{s['id']}/cancelar", json={"motivo": "Teste de antecedência ok",
                                                                    "versao": s["versao"]}))
    s = _ok(_solicitar(client, c), 201)
    assert s["estado"] == "AGUARDANDO_LIDER" and s["tipo"] == "COMPLETA"


def test_confirmacao_capacidade_conflito_conversao_e_data_fora_do_calendario(client, equipe):
    conferente = equipe["CONFERENTE"][0]
    lider = equipe["LIDER"][1]
    dia = _dia()
    sols = []
    for _ in range(3):
        c = _pronto(client, nomes=("Cozinha",))
        sols.append(_ok(_solicitar(client, c, etapa="VISTORIA"), 201))
    s1 = _ok(_confirmar(client, sols[0], conferente, dia, "09:00", lider, etapa="MEDICAO"))
    assert s1["etapa"] == "MEDICAO" and s1["etapa_solicitada"] == "VISTORIA" and s1["estado"] == "CONFIRMADA"
    _erro(_confirmar(client, sols[1], conferente, dia, "09:00", lider, etapa="MEDICAO"), "outra visita")  # mesmo horário
    _ok(_confirmar(client, sols[1], conferente, dia, "14:00", lider, etapa="MEDICAO"))
    _erro(_confirmar(client, sols[2], conferente, dia, "16:00", lider, etapa="MEDICAO"), "capacidade")
    # líder propõe data fora dos dias regulares: vira pendência da gerência, sem confirmar
    s3 = _ok(_confirmar(client, sols[2], conferente, _dia(regular=False), "10:00", lider))
    assert s3["estado"] == "AGUARDANDO_LIDER"
    prop = _ok(client.get(f"{E}/aprovacoes", headers=equipe["GERENTE"][1]))["propostas"][0]
    s3 = _ok(client.post(f"{E}/propostas/{prop['id']}/decidir", json={"aprovar": True}, headers=equipe["GERENTE"][1]))
    assert s3["estado"] == "CONFIRMADA"
    _erro(client.post(f"{E}/solicitacoes/{s1['id']}/reagendar", headers=lider, json={
        "categoria": "CLIENTE_INDISPONIVEL", "motivo": "", "data": str(dia), "hora": "11:00", "versao": s1["versao"]}),
        "motivo")
    s1 = _ok(client.post(f"{E}/solicitacoes/{s1['id']}/reagendar", headers=lider, json={
        "categoria": "CLIENTE_INDISPONIVEL", "motivo": "Cliente pediu outro horário", "data": str(dia), "hora": "11:00",
        "versao": s1["versao"]}))
    assert s1["estado"] == "REAGENDADA" and s1["reagendamentos"] == 1


# ---- execução ------------------------------------------------------------------------------------------------------

def test_execucao_exige_evidencias_e_resultados_tem_consequencias(client, equipe):
    conferente, hc = equipe["CONFERENTE"]
    c = _pronto(client, nomes=("Cozinha", "Suíte", "Closet", "Lavabo"))
    cozinha, suite, closet, lavabo = _ids(c)
    s = _ok(_confirmar(client, _ok(_solicitar(client, c), 201), conferente))
    _erro(_executar(client, s, cozinha, h=hc, completo=False), "arquivo de medidas")
    _ok(_executar(client, s, cozinha, h=hc))
    _erro(_executar(client, s, suite, "NAO_REALIZADO", h=hc, completo=False), "por que")
    _ok(_executar(client, s, suite, "NAO_REALIZADO", h=hc, completo=False, motivo_nao_realizado="Cliente ausente"))
    _ok(_executar(client, s, closet, "NAO_CONFORME", h=hc, pendencias="Parede fora de esquadro"))
    _ok(_executar(client, s, lavabo, "PENDENTE", h=hc, pendencias="Revestimento não assentado"))
    s = _ok(client.get(f"{E}/solicitacoes/{s['id']}"))
    assert s["estado"] == "CONCLUIDA"  # concluída não quer dizer tudo aprovado
    amb = {a["nome"]: a for a in _ok(client.get(f"{E}/contratos/{c['id']}"))["ambientes_detalhe"]}
    assert amb["Cozinha"]["situacao"] == "APROVADO" and amb["Closet"]["situacao"] == "REVISAO_COMERCIAL"
    assert amb["Lavabo"]["situacao"] == "NOVA_MEDICAO"
    assert {a["nome"] for a in s["pendentes_reagendaveis"]} == {"Suíte", "Lavabo"}
    # revisão comercial antes de nova visita
    _erro(_solicitar(client, c, ids=[closet], justificativa="nova visita do closet"), "revisão comercial")
    _ok(client.post(f"{E}/contratos/{c['id']}/ambientes/{closet}/revisao", json={"descricao": "Projeto ajustado ao esquadro"}))
    nova = _ok(_solicitar(client, c, ids=[suite, lavabo], origem_id=s["id"]), 201)
    assert nova["tipo"] == "PENDENTES" and nova["estado"] == "AGUARDANDO_LIDER"
    # registro finalizado não se reedita
    _erro(client.put(f"{E}/solicitacoes/{s['id']}/ambientes/{cozinha}", headers=hc, json={"resultado": "CONFORME"}),
          "Inicie a visita")


def test_checklist_tecnico_nao_exige_motivo_e_foto(client, equipe):
    conferente, hc = equipe["CONFERENTE"]
    c = _pronto(client, nomes=("Cozinha",))
    item = c["checklist"][0]["id"]
    s = _ok(_confirmar(client, _ok(_solicitar(client, c), 201), conferente))  # medição sem vistoria: checklist junto
    _erro(_executar(client, s, _ids(c)[0], "NAO_CONFORME", h=hc, pendencias="Piso",
                    itens=[{"item_id": item, "resposta": "NAO"}]), "motivo e foto")


# ---- liberação, passagem, reabertura e alterações ----------------------------------------------------------------

def test_liberacao_antecipada_e_passagem_parcial_em_lotes(client, equipe):
    conferente = equipe["CONFERENTE"][0]
    gerente = equipe["GERENTE"][1]
    c = _pronto(client, nomes=("Cozinha", "Suíte", "Closet"))
    cozinha, suite, closet = _ids(c)
    s = _ok(_confirmar(client, _ok(_solicitar(client, c), 201), conferente))
    _ok(_executar(client, s, cozinha))
    _ok(_executar(client, s, suite))
    _ok(_executar(client, s, closet, "NAO_REALIZADO", completo=False, motivo_nao_realizado="Sem acesso"))
    _erro(client.post(f"{E}/contratos/{c['id']}/passagem-integral", json={"data": str(_dia())}), "todos os ambientes")
    _erro(client.post(f"{E}/contratos/{c['id']}/passagem-parcial", json={"ambiente_ids": [cozinha],
                                                                          "justificativa": "Adiantar a cozinha"}),
          "liberadas")
    _erro(client.post(f"{E}/contratos/{c['id']}/liberacao", json={"justificativa": "curta"}), "10")
    c = _ok(client.post(f"{E}/contratos/{c['id']}/liberacao", json={"justificativa": "Cliente quer adiantar a fábrica"}),
            201)
    lib = c["liberacoes"][0]
    assert lib["estado"] == "AGUARDANDO_GERENTE" and any(d["tipo"] == "LIBERACAO_ANTECIPADA" for d in c["desvios"])
    c = _ok(client.post(f"{E}/liberacoes/{lib['id']}/decidir", json={"aprovar": True, "parecer": "ok"}, headers=gerente))
    assert c["liberacao_etapas"] == "ANTECIPADA"
    assert any(s["tipo"] == "PENDENTES" and s["estado"] == "AGUARDANDO_LIDER" for s in c["solicitacoes"])
    amb = {a["nome"]: a for a in c["ambientes_detalhe"]}
    assert amb["Closet"]["situacao"] != "APROVADO"  # liberação não aprova os pendentes
    _erro(client.post(f"{E}/contratos/{c['id']}/passagem-parcial", json={"ambiente_ids": [closet],
                                                                          "justificativa": "Passar o closet junto"}),
          "não está aprovado")
    c = _ok(client.post(f"{E}/contratos/{c['id']}/passagem-parcial", json={
        "ambiente_ids": [cozinha], "justificativa": "Primeiro lote para a fábrica"}), 201)
    _erro(client.post(f"{E}/contratos/{c['id']}/passagem-parcial", json={
        "ambiente_ids": [suite], "justificativa": "Segundo lote em paralelo"}), "lote")
    lote = c["passagens"][0]
    c = _ok(client.post(f"{E}/passagens/{lote['id']}/decidir", json={"aprovar": True, "parecer": "ok"}, headers=gerente))
    lote = c["passagens"][0]
    c = _ok(client.post(f"{E}/passagens/{lote['id']}/agendar", json={"data": str(_dia()), "versao": lote["versao"]}))
    lote = c["passagens"][0]
    c = _ok(client.post(f"{E}/passagens/{lote['id']}/realizar", json={"versao": lote["versao"]}))
    assert c["situacao_pasta"] == "PARCIAL" and c["passados"] == 1
    _erro(client.post(f"{E}/contratos/{c['id']}/passagem-parcial", json={
        "ambiente_ids": [cozinha], "justificativa": "Repetir a cozinha"}), "já foi passado")
    _erro(client.post(f"{E}/contratos/{c['id']}/ambientes/{cozinha}/reabrir", json={
        "tipo": "MEDICAO", "motivo": "Cliente mudou a bancada"}), "já foi passado")
    # reabertura preserva a aprovação anterior
    c = _ok(client.post(f"{E}/contratos/{c['id']}/ambientes/{suite}/reabrir", json={
        "tipo": "MEDICAO", "motivo": "Cliente trocou o guarda-roupa de lugar"}))
    sui = next(a for a in c["ambientes_detalhe"] if a["id"] == suite)
    assert sui["situacao"] == "VISTORIA_APROVADA" and sui["reaberturas"][0]["motivo"].startswith("Cliente")


def test_passagem_integral_e_alteracoes_de_projeto(client, equipe):
    c = _pronto(client, nomes=("Cozinha", "Sala"))
    _erro(client.post(f"{E}/contratos/{c['id']}/alteracoes", json={"ambiente_id": _ids(c)[0],
                                                                    "categoria": "SOLICITACAO_CLIENTE",
                                                                    "descricao": "Trocar puxador da cozinha"}), "liberação")
    c = _aprovar_tudo(client, c, equipe["CONFERENTE"][0])
    assert c["liberacao_etapas"] == "INTEGRAL"
    _erro(client.post(f"{E}/contratos/{c['id']}/passagem-integral", json={"data": str(_dia())}), "Documentação incompleta")
    c = _documentos(client, c, ("LISTA_ELETROS", "PROJETO_ELETRICO", "PROJETO_HIDRAULICO", "BANCADAS"))
    c = _ok(client.post(f"{E}/contratos/{c['id']}/passagem-integral", json={"data": str(_dia())}), 201)
    assert c["situacao_pasta"] == "AGENDADA"
    p = c["passagens"][0]
    c = _ok(client.post(f"{E}/passagens/{p['id']}/realizar", json={"versao": p["versao"]}))
    assert c["situacao_pasta"] == "REALIZADA"
    cozinha = _ids(c)[0]
    c = _ok(client.post(f"{E}/contratos/{c['id']}/alteracoes", json={
        "ambiente_id": cozinha, "categoria": "ERRO_PROJETO", "descricao": "Torre quente sem folga para o forno",
        "impacto": "Refazer a torre"}), 201)
    alt = c["alteracoes"][0]
    assert alt["versao_anterior"] == "R0" and alt["versao_nova"] == "R1" and alt["responsabilidade"] == "Projetista"
    alt = _ok(client.post(f"{E}/alteracoes/{alt['id']}/estado", json={"estado": "EM_ANALISE", "versao": alt["versao"]},
                          headers=equipe["LIDER"][1]))
    _erro(client.post(f"{E}/alteracoes/{alt['id']}/estado", json={"estado": "EM_ANALISE", "versao": alt["versao"]}),
          "não passa")
    _ok(client.post(f"{E}/alteracoes/{alt['id']}/estado", json={"estado": "APLICADA", "versao": alt["versao"]}))


def test_desvios_e_indicadores(client, equipe):
    c = _pronto(client, nomes=("Cozinha",))
    base = {"tipo": "ANTECIPACAO_MEDICAO", "motivo": "Obra adiantada", "justificativa": "Cliente antecipou a entrega",
            "prioridade": "ALTA", "etapa_afetada": "MEDICAO"}
    hoje = date.today()
    _erro(client.post(f"{E}/contratos/{c['id']}/desvios", json={**base, "prazo_normal": str(hoje + timedelta(days=5)),
                                                                 "prazo_especial": str(hoje + timedelta(days=9))}),
          "anterior ao prazo normal")
    _erro(client.post(f"{E}/contratos/{c['id']}/desvios", json={**base, "prazo_normal": str(hoje + timedelta(days=20)),
                                                                 "prazo_especial": str(_dia(regular=False))}),
          "impacto foi avaliado")
    d = _ok(client.post(f"{E}/contratos/{c['id']}/desvios", json={
        **base, "prazo_normal": str(hoje + timedelta(days=20)), "prazo_especial": str(_dia(regular=False)),
        "impacto_avaliado": True}), 201)
    assert d["dias_antecipados"] > 0
    # o desvio aberto autoriza a visita fora do calendário
    s = _ok(_solicitar(client, c, dia=_dia(regular=False), desvio_id=d["id"]), 201)
    assert s["estado"] == "AGUARDANDO_LIDER"
    d = _ok(client.post(f"{E}/desvios/{d['id']}/concluir", json={"versao": d["versao"]}))
    assert d["estado"] == "CONCLUIDO" and d["cumpriu_prazo"] is True
    ind = _ok(client.get(f"{E}/indicadores", params={"periodo": "30d"}))
    assert set(ind) >= {"contratos", "ambientes", "produtividade", "projetistas", "alteracoes", "agenda", "desvios"}
    assert ind["desvios"]["total"] >= 1 and ind["contratos"]["total"] >= 1
    assert client.get(f"{E}/indicadores", headers=equipe["CONSULTOR"][1]).status_code == 403
