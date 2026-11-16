"""V10 pacote C2 — Serviços: AUT-011/SER-01 (motivo, série, sugestões, reincidência), AUT-012/SER-02 (sugestão de agenda e
pré-visita), AUT-013 (reserva de kit e requisição), SER-04 (kit do técnico), SER-05 (reincidência e satisfação),
AUT-014/SER-03 (relatório da OS e fila offline) e F03 (liberação técnica → tarefa)."""
from datetime import date, datetime, timedelta

from tests.test_servicos import API, HOJE, _chamado, _cliente, _produto, _servico, _tecnico, _dia_util


def _ok(r, status=200):
    assert r.status_code == status, r.text
    return r.json()


def _erro(r, trecho, status=422):
    assert r.status_code == status, r.text
    assert trecho.lower() in str(r.json()["detail"]).lower(), r.json()["detail"]


def test_aut011_motivo_catalogo_serie_e_sugestoes(client):
    prod = _produto(client)
    assert any(m["codigo"] == "DEFEITO_FABRICA" for m in _ok(client.get(f"{API}/motivos")))
    _erro(client.post(f"{API}/chamados", json={"cliente_id": _cliente(client), "assunto": "Defeito", "descricao": "Peça quebrada",
                                               "motivo_codigo": "INEXISTENTE"}), "motivo inválido")
    # três chamados resolvidos do mesmo produto/motivo viram sugestões
    for i, sol in enumerate(["Troca da fonte", "Reaperto do conector", "Substituição da placa"]):
        c = _chamado(client, produto_id=prod, motivo_codigo="DEFEITO_FABRICA", numero_serie=f"SN-AUT{i}")
        for est, obs in (("EM_TRIAGEM", None), ("EM_ATENDIMENTO", None), ("RESOLVIDO", sol)):
            _ok(client.post(f"{API}/chamados/{c['id']}/mover", json={"estado": est, "observacao": obs}))
    sug = _ok(client.get(f"{API}/sugestoes-solucao", params={"produto_id": prod, "motivo_codigo": "DEFEITO_FABRICA"}))
    assert len(sug) == 3 and {s["solucao"] for s in sug} == {"Troca da fonte", "Reaperto do conector", "Substituição da placa"}
    assert _ok(client.get(f"{API}/sugestoes-solucao", params={"produto_id": prod, "motivo_codigo": "MAU_USO"})) == []
    # a série conhecida preenche cliente e produto; a desconhecida recusa
    s = _ok(client.get(f"{API}/series/SN-AUT1"))
    assert s["cliente_id"] == _cliente(client) and s["produto_id"] == prod and "chamado_anterior" in s["fontes"]
    assert s["garantia"]["elegivel"] in (True, False)
    _erro(client.get(f"{API}/series/NAO-EXISTE"), "série desconhecida")


def test_ser01_segundo_chamado_da_serie_nasce_reincidente_com_vinculo_e_historico(client):
    prod = _produto(client)
    c1 = _chamado(client, produto_id=prod, numero_serie="SN-REINC")
    assert c1["reincidente"] is False
    c2 = _chamado(client, produto_id=prod, numero_serie="SN-REINC", assunto="Voltou a falhar")
    assert c2["reincidente"] is True and c2["chamado_anterior_id"] == c1["id"]
    assert any("Reincidência" in e["resumo"] for e in c2["eventos"])
    # outra série do mesmo produto não é reincidência
    assert _chamado(client, produto_id=prod, numero_serie="SN-OUTRA")["reincidente"] is False
    h = _ok(client.get(f"{API}/chamados/{c2['id']}/historico-item"))
    assert [x["numero"] for x in h["chamados"]] == [c1["numero"]]
    # a triagem mostra o histórico
    t = _ok(client.post(f"{API}/triagens", json={"chamado_id": c2["id"], "sintoma": "Falha repetida"}), 201)
    assert t["historico_item"]["reincidente"] is True and len(t["historico_item"]["chamados"]) == 1
    # fora da janela de 90 dias: não é reincidente
    antigo = _ok(client.post(f"{API}/chamados", json={"cliente_id": _cliente(client), "assunto": "Antigo", "descricao": "Chamado antigo do item",
                                                      "produto_id": prod, "numero_serie": "SN-VELHO",
                                                      "aberto_em": (datetime.now() - timedelta(days=29)).isoformat()}), 201)
    assert antigo["reincidente"] is False


# ---- helpers de OS -------------------------------------------------------------------------------------------

def _os(client, servico_id=None, qtd=None, peca=None, escopo="Revisão geral do equipamento", **extra):
    corpo = {"cliente_id": _cliente(client), "descricao_escopo": escopo,
             "atividades": [{"tarefa": "Revisão", "horas_previstas": 2}], **extra}
    if servico_id:
        corpo["servico_id"] = servico_id
    if qtd:
        corpo["materiais"] = [{"produto_id": peca or _produto(client), "quantidade_prevista": qtd}]
    return _ok(client.post(f"{API}/ordens", json=corpo), 201)


def _agendar(client, os_id, tec_id, dia, ini="09:00", fim="11:00"):
    return client.post(f"{API}/ordens/{os_id}/agendar", json={"tecnico_id": tec_id, "inicio": f"{dia}T{ini}:00", "fim": f"{dia}T{fim}:00"})


def _previsita(client, os_id, nao=None):
    crit = _ok(client.get(f"{API}/previsita/criterios"))
    resp = [{"criterio": c, "resposta": "NAO" if c == nao else "SIM", "evidencia": "Elevador de serviço em manutenção" if c == nao else None}
            for c in crit]
    return client.post(f"{API}/ordens/{os_id}/previsita", json={"respostas": resp})


def test_ser02_previsita_bloqueia_agendamento_e_versiona(client):
    s = _servico(client, codigo="PRE-01", exige_previsita=True)
    tec = _tecnico(client)
    o = _os(client, servico_id=s["id"])
    dia = _dia_util(client, tec["id"])
    _erro(_agendar(client, o["id"], tec["id"], dia), "pré-visita")
    # NAO sem descrever a pendência é recusado
    crit = _ok(client.get(f"{API}/previsita/criterios"))
    ruim = [{"criterio": c, "resposta": "NAO"} for c in crit]
    _erro(client.post(f"{API}/ordens/{o['id']}/previsita", json={"respostas": ruim}), "descreva a pendência")
    _erro(client.post(f"{API}/ordens/{o['id']}/previsita", json={"respostas": ruim[:2]}), "todos os critérios")
    v1 = _ok(_previsita(client, o["id"], nao="Elevador ou transporte de carga disponível"), 201)
    assert v1["versao"] == 1 and v1["resultado"] == "REPROVADA" and "Elevador" in v1["pendencias"]
    _erro(_agendar(client, o["id"], tec["id"], dia), "reprovada")
    v2 = _ok(_previsita(client, o["id"]), 201)
    assert v2["versao"] == 2 and v2["resultado"] == "APROVADA"
    assert len(_ok(client.get(f"{API}/ordens/{o['id']}/previsita"))) == 2
    assert _ok(_agendar(client, o["id"], tec["id"], dia))["estado"] == "AGENDADA"
    # serviço que não pede pré-visita agenda direto
    s2 = _servico(client, codigo="PRE-02")
    o2 = _os(client, servico_id=s2["id"])
    assert _ok(_agendar(client, o2["id"], tec["id"], dia, "13:00", "15:00"))["estado"] == "AGENDADA"


def test_aut012_sugestoes_de_agenda_ranqueiam_tecnicos_aptos(client):
    s = _servico(client, codigo="AGE-01")
    _tecnico(client, nome="Técnico Apto SP")
    _tecnico(client, nome="Técnico Outro RJ", regiao_ufs="RJ")
    o = _os(client, servico_id=s["id"])
    sug = _ok(client.get(f"{API}/ordens/{o['id']}/sugestoes-agenda"))
    assert sug["duracao_min"] == 120 and sug["ambiente_apto"] is None and "pré-visita" in sug["aviso"]
    nomes = [p["tecnico"] for p in sug["propostas"]]
    assert "Técnico Apto SP" in nomes and "Técnico Outro RJ" not in nomes  # UF fora da região não é proposta
    p = sug["propostas"][0]
    assert p["habilidade_exata"] and p["deslocamento_min"] == 30
    # a proposta é agendável como veio
    r = client.post(f"{API}/ordens/{o['id']}/agendar", json={"tecnico_id": p["tecnico_id"], "inicio": p["inicio"], "fim": p["fim"]})
    assert r.status_code == 200, r.text
    # com a janela ocupada, a proposta seguinte muda
    o2 = _os(client, servico_id=s["id"])
    sug2 = _ok(client.get(f"{API}/ordens/{o2['id']}/sugestoes-agenda"))
    assert (sug2["propostas"][0]["tecnico_id"], sug2["propostas"][0]["inicio"]) != (p["tecnico_id"], p["inicio"])
    _ok(client.post(f"{API}/ordens/{o2['id']}/cancelar", json={"motivo": "Teste de agenda"}))
    _erro(client.get(f"{API}/ordens/{o2['id']}/sugestoes-agenda"), "não é agendada")


def test_aut013_reserva_do_kit_evita_disputa_e_abre_requisicao_da_falta(client):
    from tests.test_nfe import _entrada_estoque
    _entrada_estoque(client)
    peca = _produto(client)
    tec = _tecnico(client)
    a = _os(client, qtd=60, peca=peca, escopo="OS A com peças")
    r = _ok(client.post(f"{API}/ordens/{a['id']}/reservar-kit"))
    assert r["reserva_id"] and r["faltas"] == [] and r["requisicao_id"] is None
    # a segunda OS disputa o mesmo estoque: reserva o que sobra e pede o resto ao Compras
    b = _os(client, qtd=60, peca=peca, escopo="OS B com peças")
    rb = _ok(client.post(f"{API}/ordens/{b['id']}/reservar-kit"))
    assert rb["reservados"][0]["quantidade"] == 40 and rb["faltas"][0]["quantidade"] == 20 and rb["requisicao_id"]
    req = _ok(client.get(f"/api/compras/requisicoes/{rb['requisicao_id']}"))
    assert "OS" in req["titulo"] and req["itens"][0]["quantidade"] == 20
    # reservar de novo não duplica nem abre outra requisição
    rb2 = _ok(client.post(f"{API}/ordens/{b['id']}/reservar-kit"))
    assert rb2["reserva_id"] is None and rb2["requisicao_id"] == rb["requisicao_id"]
    # a OS A agenda com a própria reserva; a OS B não agenda (só 40 livres para ela)
    dia = _dia_util(client, tec["id"])
    assert _ok(_agendar(client, a["id"], tec["id"], dia))["estado"] == "AGENDADA"
    _erro(_agendar(client, b["id"], tec["id"], dia, "13:00", "15:00"), "material indisponível")
    # cancelar a OS A libera a reserva para a B
    _ok(client.post(f"{API}/ordens/{a['id']}/cancelar", json={"motivo": "Cliente remarcou"}))
    _erro(client.post(f"{API}/ordens/{a['id']}/reservar-kit"), "não reserva")
    rb3 = _ok(client.post(f"{API}/ordens/{b['id']}/reservar-kit"))
    assert rb3["reservados"][0]["quantidade"] == 20 and rb3["faltas"] == []


def test_ser04_kit_do_tecnico_concilia_antes_do_aceite_e_ser05_pesquisa(client):
    from tests.test_nfe import _entrada_estoque
    from tests.test_servicos import _saldo
    _entrada_estoque(client)
    inicial = _saldo(client)
    peca = _produto(client)
    local = _ok(client.post("/api/estoque/locais", json={"codigo": "VEIC1", "descricao": "Veículo do técnico"}), 201)
    tec_sem = _tecnico(client, nome="Técnico Sem Local")
    tec = _tecnico(client, nome="Técnico Com Kit", local_id=local["id"])
    # o PUT sem local_id não apaga o local cadastrado
    _ok(client.put(f"{API}/tecnicos/{tec['id']}", json={"nome": "Técnico Com Kit", "regiao_ufs": "SP", "habilidades": "MANUTENCAO_CORRETIVA"}))
    s = _servico(client, codigo="KIT-01", garantia_dias=0)
    o = _os(client, servico_id=s["id"], qtd=5, peca=peca)
    _erro(client.post(f"{API}/ordens/{o['id']}/kit/retirar"), "agende antes")
    dia = _dia_util(client, tec["id"])
    _ok(client.post(f"{API}/ordens/{o['id']}/reservar-kit"))
    _ok(_agendar(client, o["id"], tec["id"], dia))
    # técnico sem local não monta kit
    o2 = _os(client, servico_id=s["id"], qtd=1, peca=peca)
    _ok(_agendar(client, o2["id"], tec_sem["id"], dia, "13:00", "15:00"))
    _erro(client.post(f"{API}/ordens/{o2['id']}/kit/retirar"), "não tem local de estoque")
    _ok(client.post(f"{API}/ordens/{o2['id']}/cancelar", json={"motivo": "Teste sem local"}))
    # retirada do kit consome a reserva e leva o saldo ao veículo
    k = _ok(client.post(f"{API}/ordens/{o['id']}/kit/retirar"))
    lin = k["linhas"][0]
    assert lin["retirado_kit"] == 5 and lin["saldo_no_kit"] == 5 and lin["reservado"] == 0 and k["conciliado"] is False
    assert _saldo(client) == inicial  # continua na empresa (agora no veículo)
    _erro(client.post(f"{API}/ordens/{o['id']}/kit/retirar"), "não há peça pendente")
    # execução: consome 3 do kit e conclui
    e = _ok(client.post(f"{API}/ordens/{o['id']}/iniciar", json={}))
    _ok(client.post(f"{API}/ordens/{o['id']}/consumir", json={"itens": [{"produto_id": peca, "quantidade": 3}]}))
    assert _saldo(client) == inicial - 3
    assert _ok(client.get(f"{API}/ordens/{o['id']}/kit"))["linhas"][0]["saldo_no_kit"] == 2
    itens = [{"id": i["id"], "resultado": "OK", "evidencia": "foto.jpg"} if i["tipo"] == "OK_NOK" else {"id": i["id"], "valor_medido": 220}
             for i in e["itens"]]
    _ok(client.put(f"{API}/execucoes/{e['id']}", json={"chegada": f"{dia}T09:00:00", "saida": f"{dia}T11:00:00",
                                                       "procedimentos": "Troca de componente", "itens": itens}))
    _ok(client.post(f"{API}/execucoes/{e['id']}/concluir"))
    aceite = {"responsavel_cliente": "Maria Cliente", "assinatura": "Maria Cliente"}
    _erro(client.post(f"{API}/ordens/{o['id']}/aceitar", json=aceite), "kit do técnico não conciliado")
    c = _ok(client.post(f"{API}/ordens/{o['id']}/kit/devolver"))
    assert c["conciliado"] is True and c["linhas"][0]["consumido"] == 3
    assert _saldo(client) == inicial - 3  # as 2 voltaram ao local da OS: nada se perdeu
    _erro(client.post(f"{API}/ordens/{o['id']}/kit/devolver"), "não tem saldo")
    assert _ok(client.post(f"{API}/ordens/{o['id']}/aceitar", json=aceite))["estado"] in ("ACEITA", "ENCERRADA")
    # SER-05: o aceite abre a pesquisa de satisfação
    pend = _ok(client.get(f"{API}/pesquisas-satisfacao?estado=PENDENTE"))
    pq = next(p for p in pend if p["os_id"] == o["id"])
    _erro(client.post(f"{API}/pesquisas-satisfacao/{pq['id']}/responder", json={"nota": 2}), "comentário")
    r = _ok(client.post(f"{API}/pesquisas-satisfacao/{pq['id']}/responder", json={"nota": 5, "comentario": "Ótimo atendimento"}))
    assert r["estado"] == "RESPONDIDA" and r["nota"] == 5
    _erro(client.post(f"{API}/pesquisas-satisfacao/{pq['id']}/responder", json={"nota": 4}), "já foi respondida")


def test_ser04_substituicao_de_peca_exige_motivo_e_registra_a_troca(client):
    p1, p2 = _produto(client), _produto(client, "1002")
    o = _os(client, qtd=4, peca=p1)
    corpo = {"produto_id": p1, "substituto_id": p2, "quantidade": 3, "motivo": "Peça original descontinuada"}
    assert client.post(f"{API}/ordens/{o['id']}/substituir-peca", json={**corpo, "motivo": "ok"}).status_code == 422
    _erro(client.post(f"{API}/ordens/{o['id']}/substituir-peca", json={**corpo, "quantidade": 9}), "maior que a prevista")
    _erro(client.post(f"{API}/ordens/{o['id']}/substituir-peca", json={**corpo, "substituto_id": p1}), "outra")
    k = _ok(client.post(f"{API}/ordens/{o['id']}/substituir-peca", json=corpo))
    por = {x["produto_id"]: x for x in k["linhas"]}
    assert por[p1]["previsto"] == 1 and por[p2]["previsto"] == 3 and por[p2]["substitui_produto_id"] == p1
    assert por[p2]["motivo_substituicao"] == "Peça original descontinuada"


def test_ser05_indicador_de_reincidencia_e_reabertura(client):
    prod = _produto(client)
    cs = [_chamado(client, produto_id=prod, numero_serie="SN-IND", assunto=f"Falha {i}") for i in range(3)]
    assert [c["reincidente"] for c in cs] == [False, True, True]
    for est, obs in (("EM_TRIAGEM", None), ("EM_ATENDIMENTO", None), ("RESOLVIDO", "Reaperto")):
        _ok(client.post(f"{API}/chamados/{cs[0]['id']}/mover", json={"estado": est, "observacao": obs}))
    _ok(client.post(f"{API}/chamados/{cs[0]['id']}/mover", json={"estado": "EM_ATENDIMENTO", "observacao": "Voltou"}))
    ind = _ok(client.get(f"{API}/indicadores/reincidencia"))
    item = next(i for i in ind["itens"] if i["chave"] == ["serie", "SN-IND"])
    assert item["ocorrencias"] == 3 and item["acima_do_limite"] is True and item["reaberturas"] == 1
    assert ind["reincidentes"] >= 2 and ind["reabertos"] >= 1 and ind["taxa_reincidencia"] > 0


def test_aut014_relatorio_rascunho_revisao_pdf_e_voz_simulada(client):
    import base64
    from tests.test_nfe import _entrada_estoque
    from tests.test_servicos import _executar_os
    _entrada_estoque(client)
    peca = _produto(client)
    tec = _tecnico(client)
    o = _os(client, qtd=2, peca=peca)
    dia = _dia_util(client, tec["id"])
    _executar_os(client, o["id"], tec["id"], dia, consumir=[{"produto_id": peca, "quantidade": 2}])
    rel = _ok(client.get(f"{API}/ordens/{o['id']}/relatorio"))
    assert rel["exige_revisao"] is True and "Troca de componente" in rel["rascunho"] and "Peças aplicadas" in rel["rascunho"]
    assert "Atividades" in rel["rascunho"] and rel["versoes"] == []
    assert client.post(f"{API}/ordens/{o['id']}/relatorio", json={"texto": "curto demais"}).status_code == 422
    r = _ok(client.post(f"{API}/ordens/{o['id']}/relatorio", json={"texto": rel["rascunho"] + "\nObservação do técnico revisada."}), 201)
    assert r["versao"] == 1 and r["origem"] == "REVISADO"
    pdf = client.get(f"{API}/ordens/{o['id']}/relatorio.pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF") and pdf.headers["content-type"] == "application/pdf"
    voz = _ok(client.post(f"{API}/ordens/{o['id']}/relatorio/voz", json={"audio_base64": base64.b64encode(b"audio-falso").decode()}))
    assert voz["simulado"] is True and "simulada" in voz["texto"]
    _erro(client.post(f"{API}/ordens/{o['id']}/relatorio/voz", json={"audio_base64": "@@@@"}), "inválido")


def test_ser03_fila_offline_reenvio_nao_duplica(client):
    tec = _tecnico(client)
    s = _servico(client, codigo="OFF-01")
    o = _os(client, servico_id=s["id"])
    dia = _dia_util(client, tec["id"])
    _ok(_agendar(client, o["id"], tec["id"], dia))
    _ok(client.post(f"{API}/ordens/{o['id']}/campo/despachar"))
    url = f"{API}/ordens/{o['id']}/acoes-offline"
    acao = {"chave": "tec1-os-entrada-0001", "tipo": "ENTRADA", "dados": {"latitude": -23.5, "longitude": -46.6}}
    a1 = _ok(client.post(url, json=acao))
    assert a1["estado"] == "OK" and a1["repetida"] is False
    a2 = _ok(client.post(url, json=acao))  # reenvio da fila: mesma chave
    assert a2["estado"] == "OK" and a2["repetida"] is True
    assert len(_ok(client.get(f"{API}/ordens/{o['id']}/campo"))["visitas"]) == 1
    # uma ação que a regra recusa volta como ERRO registrado (não derruba a sincronização)
    ruim = _ok(client.post(url, json={"chave": "tec1-os-entrada-0002", "tipo": "ENTRADA", "dados": {}}))
    assert ruim["estado"] == "ERRO" and "sem saída" in ruim["detalhe"]
    assert client.post(url, json={"chave": "x", "tipo": "ENTRADA"}).status_code == 422


def test_f03_liberacao_tecnica_abre_tarefas_de_servicos_e_logistica_uma_vez(client):
    from app.database import SessionLocal
    from app.modules.servicos import reacoes as _  # noqa: F401  registra a reação
    from app.modules.servicos.v10_os import abrir_tarefas_liberacao
    ev = {"event_id": "evt-f03-1", "company_id": 1, "data": {"contrato": "CT-77", "ambiente": "Cozinha", "revisao": 2}}
    with SessionLocal() as db:
        assert len(abrir_tarefas_liberacao(db, ev)) == 2
        assert abrir_tarefas_liberacao(db, ev) == []  # idempotente pelo evento
        db.commit()
    ts = [t for t in _ok(client.get(f"{API}/tarefas-liberacao?estado=ABERTA")) if t["contrato"] == "CT-77"]
    assert {t["setor"] for t in ts} == {"SERVICOS", "LOGISTICA"} and "Cozinha" in ts[0]["descricao"]
    assert _ok(client.post(f"{API}/tarefas-liberacao/{ts[0]['id']}/concluir"))["estado"] == "CONCLUIDA"
    _erro(client.post(f"{API}/tarefas-liberacao/{ts[0]['id']}/concluir"), "já concluída")
    assert client.post(f"{API}/tarefas-liberacao/999999/concluir").status_code == 404


def test_ser05_alerta_de_sla_ordenado_por_criticidade_e_recorrencia(client):
    prod = _produto(client)
    base = _ok(client.get(f"{API}/sla/painel"))["chamados"]
    baixa = _chamado(client, produto_id=prod, numero_serie="SN-ORD", assunto="Ruído leve", prioridade="BAIXA")
    ant = _chamado(client, produto_id=prod, numero_serie="SN-ORD", assunto="Ruído de novo", prioridade="BAIXA")
    crit = _chamado(client, assunto="Parado", prioridade="CRITICA")
    linhas = _ok(client.get(f"{API}/sla/painel"))["chamados"]
    por = {c["id"]: c for c in linhas}
    assert por[ant["id"]]["alerta"]["reincidente"] is True and por[ant["id"]]["alerta"]["recorrencia"] >= 15
    assert por[baixa["id"]]["alerta"]["recorrencia"] == 0
    pont = [c["alerta"]["pontuacao"] for c in linhas]
    assert pont == sorted(pont, reverse=True)
    assert por[crit["id"]]["alerta"]["criticidade"] > por[ant["id"]]["alerta"]["criticidade"]
    assert len(linhas) == len(base) + 3


def test_aut012_ambiente_apto_vem_da_leitura_da_engenharia(client):
    from tests.test_engenharia import E, _ambientes
    s = _servico(client, codigo="AGE-ENG")
    _tecnico(client, nome="Técnico Eng")
    cli = _cliente(client)
    c = _ok(client.post(f"{E}/contratos", json={"cliente_id": cli, "em_obra": False, "quantidade_ambientes": 2}), 201)
    item = c["checklist"][0]["id"]
    c = _ambientes(client, c, ("Cozinha", "Sala"), respostas=[{"item_id": item, "resposta": "NAO"}])
    o = _os(client, servico_id=s["id"])
    sug = _ok(client.get(f"{API}/ordens/{o['id']}/sugestoes-agenda"))
    eng = sug["ambiente_engenharia"]
    assert eng["contrato_id"] == c["id"] and eng["apto"] is False and sug["ambiente_apto"] is False
    assert {a["nome"] for a in eng["ambientes"]} == {"Cozinha", "Sala"} and eng["ambientes"][0]["impedimentos"]
    assert _ok(client.get(f"{API}/ordens/{o['id']}/sugestoes-agenda", params={"ambiente": "cozinha"}))["ambiente_engenharia"]["ambientes"][0]["nome"] == "Cozinha"
    _erro(client.get(f"{API}/ordens/{o['id']}/sugestoes-agenda", params={"ambiente": "Varanda"}), "não existe no contrato")
    _erro(client.get(f"{API}/ordens/{o['id']}/sugestoes-agenda", params={"contrato_id": 999999}), "não encontrado")
