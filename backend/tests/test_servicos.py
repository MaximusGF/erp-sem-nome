"""Serviços e assistência técnica: catálogo, SLA em horas úteis, chamados (kanban), triagem, orçamento, OS com peças
do estoque, agenda de técnicos, execução com checklist, aceite com garantia, faturamento (NFS-e e recibo) e portal."""
from datetime import date, datetime, timedelta

from tests.test_nfe import _emitir_nf, _entrada_estoque, _id, _subir_certificado

API = "/api/servicos"
HOJE = date.today()


def _cliente(client, nome="Construtora Alfa Ltda"):
    return _id(client, "/api/cadastros/parceiros", "nome", nome)


def _produto(client, codigo="1001"):
    return _id(client, "/api/cadastros/produtos", "codigo", codigo)


def _saldo(client, codigo="1001"):
    return sum(s["quantidade"] for s in client.get("/api/estoque/saldos", params={"q": codigo}).json()
               if s["produto_codigo"] == codigo)


def _checklist(client):
    r = client.post(f"{API}/checklists", json={"descricao": "Checklist de manutenção", "itens": [
        {"criterio": "Teste de funcionamento", "exige_evidencia": True},
        {"criterio": "Tensão de saída", "tipo": "MEDICAO", "minimo": 210, "maximo": 230, "unidade": "V"}]})
    assert r.status_code == 201, r.text
    return r.json()


def _servico(client, codigo="MAN-01", **extra):
    corpo = {"codigo": codigo, "descricao": "Manutenção corretiva de equipamento", "categoria": "MANUTENCAO_CORRETIVA",
             "prazo_padrao_horas": 2, "garantia_dias": 90, "preco_base": 300, "codigo_tributacao_nacional": "140101",
             "aliquota_iss": 5, **extra}
    r = client.post(f"{API}/catalogo", json=corpo)
    assert r.status_code == 201, r.text
    return r.json()


def _tecnico(client, **extra):
    r = client.post(f"{API}/tecnicos", json={"nome": "Carlos Técnico", "regiao_ufs": "SP",
                                             "habilidades": "MANUTENCAO_CORRETIVA,INSTALACAO", "jornada_inicio": "08:00",
                                             "jornada_fim": "17:00", "deslocamento_padrao_min": 30, **extra})
    assert r.status_code == 201, r.text
    return r.json()


def _dia_util(client, tecnico_id, depois=1):
    for n in range(depois, depois + 15):
        d = HOJE + timedelta(days=n)
        if client.get(f"{API}/tecnicos/{tecnico_id}/disponibilidade", params={"data": str(d)}).json()["util"]:
            return d
    raise AssertionError("sem dia útil")


def _chamado(client, **extra):
    corpo = {"cliente_id": _cliente(client), "assunto": "Equipamento sem ligar", "descricao": "Não liga após queda de energia",
             "prioridade": "ALTA", **extra}
    r = client.post(f"{API}/chamados", json=corpo)
    assert r.status_code == 201, r.text
    return r.json()


def _executar_os(client, os_id, tecnico_id, dia, inicio="09:00", fim="11:00", consumir=None):
    r = client.post(f"{API}/ordens/{os_id}/agendar", json={"tecnico_id": tecnico_id, "inicio": f"{dia}T{inicio}:00",
                                                           "fim": f"{dia}T{fim}:00"})
    assert r.status_code == 200, r.text
    e = client.post(f"{API}/ordens/{os_id}/iniciar", json={}).json()
    if consumir:
        r = client.post(f"{API}/ordens/{os_id}/consumir", json={"itens": consumir})
        assert r.status_code == 200, r.text
    itens = [{"id": i["id"], "resultado": "OK", "evidencia": "foto.jpg"} if i["tipo"] == "OK_NOK"
             else {"id": i["id"], "valor_medido": 220} for i in e["itens"]]
    r = client.put(f"{API}/execucoes/{e['id']}", json={"chegada": f"{dia}T{inicio}:00", "saida": f"{dia}T{fim}:00",
                                                     "procedimentos": "Troca de componente", "itens": itens})
    assert r.status_code == 200, r.text
    r = client.post(f"{API}/execucoes/{e['id']}/concluir")
    assert r.status_code == 200, r.text
    return r.json()


# ---- catálogo (ERP-0279) ------------------------------------------------------------------------------

def test_catalogo_valida_custo_tributacao_e_exclusao_com_uso(client):
    componentes = [{"tipo": "MATERIAL", "produto_id": _produto(client), "quantidade": 2},
                   {"tipo": "MAO_OBRA", "descricao": "Técnico nível 2", "quantidade": 1, "custo_unitario": 50}]
    corpo = {"codigo": "INS-01", "descricao": "Instalação de equipamento", "categoria": "INSTALACAO",
             "codigo_tributacao_nacional": "140601", "preco_base": 100, "componentes": componentes}
    r = client.post(f"{API}/catalogo", json=corpo)
    assert r.status_code == 422 and "abaixo do custo dos componentes (110.00)" in r.json()["detail"]
    r = client.post(f"{API}/catalogo", json={**corpo, "codigo_tributacao_nacional": "14.06A", "preco_base": 250})
    assert r.status_code == 422 and "cTribNac" in r.json()["detail"]
    r = client.post(f"{API}/catalogo", json={**corpo, "preco_base": 250})
    assert r.status_code == 201, r.text
    s = r.json()
    assert s["custo_componentes"] == 110 and round(s["margem_percentual"]) == 56
    r = client.put(f"{API}/catalogo/{s['id']}", json={**corpo, "preco_base": 260, "ativo": True})
    assert r.json()["preco_base"] == 260
    _chamado(client, servico_id=s["id"])
    r = client.delete(f"{API}/catalogo/{s['id']}")
    assert r.status_code == 422 and "inative" in r.json()["detail"]


# ---- SLA, chamados e kanban (ERP-0280, ERP-0289) ---------------------------------------------------------

def _politica(client, **extra):
    regras = [{"prioridade": "CRITICA", "resposta_horas": 1, "resolucao_horas": 4},
              {"prioridade": "ALTA", "resposta_horas": 2, "resolucao_horas": 10},
              {"prioridade": "MEDIA", "resposta_horas": 4, "resolucao_horas": 24},
              {"prioridade": "BAIXA", "resposta_horas": 8, "resolucao_horas": 48}]
    corpo = {"codigo": "GOLD", "descricao": "Contrato Gold", "contrato": "CT-2026/01", "regras": regras,
             "niveis": [{"nivel": 1, "percentual": 50, "responsavel": "Coordenação"},
                        {"nivel": 2, "percentual": 100, "responsavel": "Gerência"}], **extra}
    r = client.post(f"{API}/sla/politicas", json=corpo)
    assert r.status_code == 201, r.text
    return r.json()


def test_sla_horas_uteis_escalonamento_e_kanban(client):
    # política inválida: prioridade crítica com prazo maior que a alta
    regras = [{"prioridade": p, "resposta_horas": 1, "resolucao_horas": h}
              for p, h in (("CRITICA", 20), ("ALTA", 10), ("MEDIA", 24), ("BAIXA", 48))]
    r = client.post(f"{API}/sla/politicas", json={"codigo": "X", "descricao": "Inválida", "regras": regras})
    assert r.status_code == 422 and "CRITICA não pode ter prazo maior que ALTA" in r.json()["detail"]

    util = _politica(client, codigo="UTIL")
    # sexta 13/11/2026 17h + 2h úteis (08–18h) → segunda 16/11 09h (15/11 é domingo e feriado)
    r = client.get(f"{API}/sla/simular", params={"a_partir": "2026-11-13T17:00:00", "horas": 2, "politica_id": util["id"]})
    assert r.json()["prazo"] == "2026-11-16T09:00:00", r.text

    corrido = _politica(client, codigo="24X7", usa_calendario=False, cliente_id=_cliente(client))
    aberto = (datetime.now() - timedelta(hours=6)).replace(microsecond=0)
    c = _chamado(client, aberto_em=aberto.isoformat())
    assert c["politica_id"] == corrido["id"]  # política do cliente vence a padrão
    assert c["prazo_resolucao"] == (aberto + timedelta(hours=10)).isoformat()
    assert c["sla"]["violacao_resposta"] is True  # 6h sem resposta, prazo de 2h
    assert 59 <= c["sla"]["percentual_consumido"] <= 61

    r = client.post(f"{API}/chamados/{c['id']}/mover", json={"estado": "RESOLVIDO", "observacao": "x"})
    assert r.status_code == 422 and "não permitida" in r.json()["detail"]

    rodada = client.post("/api/workflow/rotinas/sla_chamados/executar").json()  # a mesma verificação, pelo agendador
    assert rodada["sucesso"] and rodada["resultado"].startswith("1 chamado"), rodada
    hist = client.get(f"{API}/chamados/{c['id']}").json()
    assert hist["nivel_escalonamento"] == 1
    assert client.post(f"{API}/sla/verificar").json()["escalonados"] == []  # não repete o nível

    c = client.post(f"{API}/chamados/{c['id']}/mover", json={"estado": "EM_TRIAGEM"}).json()
    assert c["primeira_resposta_em"] is not None
    c = client.post(f"{API}/chamados/{c['id']}/mover", json={"estado": "AGUARDANDO_CLIENTE"}).json()
    assert c["sla"]["pausado"] is True and c["pausado_desde"]
    c = client.post(f"{API}/chamados/{c['id']}/mover", json={"estado": "EM_ATENDIMENTO"}).json()
    assert c["pausado_desde"] is None
    kanban = client.get(f"{API}/chamados/kanban").json()
    coluna = next(k for k in kanban["colunas"] if k["estado"] == "EM_ATENDIMENTO")
    assert [x["id"] for x in coluna["cards"]] == [c["id"]] and kanban["transicoes"]["ABERTO"] == ["EM_TRIAGEM", "CANCELADO"]
    r = client.post(f"{API}/chamados/{c['id']}/mover", json={"estado": "RESOLVIDO", "observacao": "Reset do equipamento"})
    assert r.json()["estado"] == "RESOLVIDO"
    detalhe = client.get(f"{API}/chamados/{c['id']}").json()
    assert [e["tipo"] for e in detalhe["eventos"]].count("ESCALONAMENTO") == 1
    assert detalhe["escalonamentos"][0]["automatico"] is True
    painel = client.get(f"{API}/sla/painel").json()
    assert all(x["id"] != c["id"] for x in painel["chamados"])


def test_chamado_valida_nota_fiscal_de_origem(client):
    nf = _emitir_nf(client)  # venda para a Construtora Alfa
    maria = _cliente(client, "Maria da Silva")
    r = client.post(f"{API}/chamados", json={"cliente_id": maria, "assunto": "Produto avariado",
                                             "descricao": "Saco rasgado na entrega", "nf_origem_id": nf["id"]})
    assert r.status_code == 422 and "outro cliente" in r.json()["detail"]
    r = client.post(f"{API}/chamados", json={"cliente_id": _cliente(client), "assunto": "Produto avariado",
                                             "descricao": "Item não consta", "nf_origem_id": nf["id"],
                                             "produto_id": _produto(client, "2001")})
    assert r.status_code == 422 and "não consta na nota" in r.json()["detail"]
    c = _chamado(client, nf_origem_id=nf["id"], produto_id=_produto(client))
    # NF com menos de 90 dias: garantia legal (CDC) torna a triagem elegível
    t = client.post(f"{API}/triagens", json={"chamado_id": c["id"], "sintoma": "Produto empedrado"}).json()
    assert t["elegivel_garantia"] is True and len(t["criterios"]) == 4


# ---- fluxo completo: triagem → orçamento → OS → agenda → execução → aceite → NFS-e → garantia ----------------

def test_fluxo_completo_de_assistencia_com_nfse_e_garantia(client):
    _subir_certificado(client)
    _entrada_estoque(client)
    saldo_inicial = _saldo(client)
    chk = _checklist(client)
    s = _servico(client, checklist_id=chk["id"])
    tec = _tecnico(client)
    peca = _produto(client)
    c = _chamado(client, servico_id=s["id"], produto_id=peca, numero_serie="SN-001")

    # triagem (ERP-0281)
    criterios = [{"validacao": "Produto/serviço identificado", "resultado": "OK"},
                 {"validacao": "Dentro do prazo de garantia", "resultado": "NOK"},
                 {"validacao": "Sem sinais de mau uso", "resultado": "OK"},
                 {"validacao": "Peças disponíveis", "resultado": "PENDENTE"}]
    t = client.post(f"{API}/triagens", json={"chamado_id": c["id"], "sintoma": "Não liga", "diagnostico_inicial": "Fonte queimada",
                                             "pecas": [{"produto_id": peca, "quantidade": 2}], "criterios": criterios,
                                             "tecnico_id": tec["id"]}).json()
    assert t["elegivel_garantia"] is False and "resolução 16h" in t["sla_contratado"]
    r = client.post(f"{API}/triagens/{t['id']}/concluir", json={"decisao": "ORCAMENTO"})
    assert r.status_code == 422 and "Peças disponíveis" in r.json()["detail"]
    criterios[3]["resultado"] = "OK"
    t = client.put(f"{API}/triagens/{t['id']}", json={"sintoma": "Não liga", "diagnostico_inicial": "Fonte queimada",
                                                      "pecas": [{"produto_id": peca, "quantidade": 2}], "criterios": criterios}).json()
    r = client.post(f"{API}/triagens/{t['id']}/concluir", json={"decisao": "GARANTIA"})
    assert r.status_code == 422 and "Sem garantia vigente" in r.json()["detail"]
    t = client.post(f"{API}/triagens/{t['id']}/concluir", json={"decisao": "ORCAMENTO"}).json()
    assert t["estado"] == "CONCLUIDA" and t["orcamento_id"]
    assert client.get(f"{API}/chamados/{c['id']}").json()["estado"] == "AGUARDANDO_CLIENTE"

    # orçamento (ERP-0282)
    orc = client.get(f"{API}/orcamentos/{t['orcamento_id']}").json()
    assert orc["subtotal"] == 385.8 and orc["valor_iss"] == 15.0  # 300 de serviço + 2 × 42,90; ISS 5% do serviço
    corpo = {"cliente_id": orc["cliente_id"], "chamado_id": c["id"], "validade": str(HOJE + timedelta(days=10)),
             "desconto": 500, "itens": [{"tipo": i["tipo"], "servico_id": i["servico_id"], "produto_id": i["produto_id"],
                                         "quantidade": i["quantidade"], "preco_unitario": i["preco_unitario"]}
                                        for i in orc["itens"]]}
    r = client.put(f"{API}/orcamentos/{orc['id']}", json=corpo)
    assert r.status_code == 422 and "maior que o subtotal" in r.json()["detail"]
    orc = client.put(f"{API}/orcamentos/{orc['id']}", json={**corpo, "desconto": 35.8}).json()
    assert orc["total"] == 350
    assert client.post(f"{API}/orcamentos/{orc['id']}/enviar").json()["estado"] == "ENVIADO"
    aprovado = client.post(f"{API}/orcamentos/{orc['id']}/aprovar").json()
    os_id = aprovado["os"]["id"]
    assert client.get(f"{API}/chamados/{c['id']}").json()["estado"] == "EM_ATENDIMENTO"

    # agenda (ERP-0284)
    dia = _dia_util(client, tec["id"])
    r = client.post(f"{API}/ordens/{os_id}/agendar", json={"tecnico_id": tec["id"], "inicio": f"{dia}T08:10:00",
                                                           "fim": f"{dia}T10:00:00"})
    assert r.status_code == 422 and "antes da jornada" in r.json()["detail"]
    r = client.post(f"{API}/ordens/{os_id}/agendar", json={"tecnico_id": tec["id"], "inicio": f"{dia}T09:00:00",
                                                           "fim": f"{dia}T11:00:00"})
    assert r.json()["estado"] == "AGENDADA", r.text
    r = client.post(f"{API}/visitas", json={"tecnico_id": tec["id"], "cliente_id": c["cliente_id"],
                                            "inicio": f"{dia}T11:10:00", "fim": f"{dia}T12:00:00"})
    assert r.status_code == 422 and "Conflito com a visita das 09:00" in r.json()["detail"]
    disp = client.get(f"{API}/tecnicos/{tec['id']}/disponibilidade", params={"data": str(dia)}).json()
    assert [(x["inicio"][11:16], x["fim"][11:16]) for x in disp["livres"]] == [("08:00", "08:30"), ("11:00", "17:00")]

    # execução com checklist e consumo de peças (ERP-0283, ERP-0285)
    e = client.post(f"{API}/ordens/{os_id}/iniciar", json={}).json()
    assert len(e["itens"]) == 2
    r = client.post(f"{API}/ordens/{os_id}/consumir", json={"itens": [{"produto_id": peca, "quantidade": 2}]})
    assert r.status_code == 200 and _saldo(client) == saldo_inicial - 2
    r = client.post(f"{API}/ordens/{os_id}/devolver-material", json={"produto_id": peca, "quantidade": 3})
    assert r.status_code == 422 and "maior que o consumido" in r.json()["detail"]
    ok, medicao = e["itens"]
    client.put(f"{API}/execucoes/{e['id']}", json={"chegada": f"{dia}T09:00:00", "saida": f"{dia}T11:00:00",
                                                 "procedimentos": "Troca da fonte", "itens": [
                                                     {"id": ok["id"], "resultado": "OK"}, {"id": medicao["id"], "valor_medido": 240}]})
    r = client.post(f"{API}/execucoes/{e['id']}/concluir")
    assert r.status_code == 422 and "Evidência obrigatória em: Teste de funcionamento" in r.json()["detail"]
    e = client.put(f"{API}/execucoes/{e['id']}", json={"itens": [{"id": ok["id"], "evidencia": "foto-depois.jpg"}]}).json()
    assert next(i for i in e["itens"] if i["id"] == medicao["id"])["resultado"] == "NOK"  # 240 V fora de 210–230
    r = client.post(f"{API}/execucoes/{e['id']}/concluir")
    assert r.status_code == 422 and "reprovado no checklist: Tensão de saída" in r.json()["detail"]
    client.put(f"{API}/execucoes/{e['id']}", json={"itens": [{"id": medicao["id"], "valor_medido": 221.5}]})
    os_ = client.post(f"{API}/execucoes/{e['id']}/concluir").json()
    assert os_["estado"] == "CONCLUIDA" and os_["atividades"][0]["horas_realizadas"] == 2
    r = client.post(f"{API}/faturamentos", json={"os_id": os_id})
    assert r.status_code == 422 and "aceita pelo cliente" in r.json()["detail"]

    # aceite gera garantia e resolve o chamado
    os_ = client.post(f"{API}/ordens/{os_id}/aceitar", json={"responsavel_cliente": "João Cliente",
                                                             "assinatura": "data:image/png;base64,AAAA"}).json()
    assert os_["estado"] == "ACEITA"
    assert client.get(f"{API}/chamados/{c['id']}").json()["estado"] == "RESOLVIDO"
    garantias = client.get(f"{API}/garantias", params={"cliente_id": c["cliente_id"]}).json()
    assert len(garantias) == 1 and garantias[0]["situacao"] == "VIGENTE" and garantias[0]["prazo_dias"] == 90

    # faturamento com NFS-e (ERP-0287): retenção de PIS/COFINS/CSLL; IRRF abaixo de R$ 10 dispensado
    f = client.post(f"{API}/faturamentos", json={"os_id": os_id, "documento": "NFSE"}).json()
    assert (f["valor_servicos"], f["desconto"], f["retencao_irrf"], f["retencao_pis"], f["retencao_cofins"],
            f["retencao_csll"], f["valor_iss"], f["valor_liquido"]) == (385.8, 35.8, 0, 2.28, 10.5, 3.5, 17.5, 333.72)
    f = client.post(f"{API}/faturamentos/{f['id']}/emitir").json()
    assert f["estado"] == "EMITIDO" and f["nfse"]["estado"] == "AUTORIZADO", f
    titulo = client.get(f"/api/financeiro/titulos/{f['titulos'][0]}").json()
    assert titulo["valor"] == 333.72 and titulo["origem"] == "NFSE"
    assert client.get(f"{API}/ordens/{os_id}").json()["estado"] == "FATURADA"
    r = client.post(f"{API}/faturamentos", json={"os_id": os_id})
    assert r.status_code == 422

    # novo defeito: a garantia do serviço cobre, sem faturamento
    c2 = _chamado(client, servico_id=s["id"], produto_id=peca, numero_serie="SN-001", assunto="Voltou a falhar")
    t2 = client.post(f"{API}/triagens", json={"chamado_id": c2["id"], "sintoma": "Desliga sozinho", "criterios": [
        {"validacao": v, "resultado": "OK"} for v in ("Produto/serviço identificado", "Dentro do prazo de garantia",
                                                      "Sem sinais de mau uso", "Peças disponíveis")]}).json()
    assert t2["elegivel_garantia"] is True and t2["garantia_id"] == garantias[0]["id"]
    t2 = client.post(f"{API}/triagens/{t2['id']}/concluir", json={"decisao": "GARANTIA"}).json()
    os2 = client.get(f"{API}/ordens/{t2['os_id']}").json()
    assert os2["tipo"] == "GARANTIA" and os2["em_garantia"] is True
    g = client.get(f"{API}/garantias/{garantias[0]['id']}").json()
    assert g["ocorrencias"][0]["decisao"] == "COBERTA"
    _executar_os(client, os2["id"], tec["id"], dia, "13:00", "14:00")
    os2 = client.post(f"{API}/ordens/{os2['id']}/aceitar", json={"responsavel_cliente": "João Cliente",
                                                                 "assinatura": "assinado"}).json()
    assert os2["estado"] == "ENCERRADA"
    r = client.post(f"{API}/faturamentos", json={"os_id": os2["id"]})
    assert r.status_code == 422 and "garantia não é faturada" in r.json()["detail"]


# ---- recibo, cancelamento de OS com retorno de peças e agenda ------------------------------------------------------

def test_os_avulsa_cancelada_devolve_pecas_e_recibo_gera_parcelas(client):
    _entrada_estoque(client)
    saldo_inicial = _saldo(client)
    s = _servico(client, codigo="HORA-01", unidade_cobranca="HORA", preco_base=100, garantia_dias=0)
    tec = _tecnico(client)
    peca = _produto(client)
    cliente = _cliente(client)
    corpo = {"cliente_id": cliente, "servico_id": s["id"], "descricao_escopo": "Revisão geral",
             "atividades": [{"tarefa": "Revisão", "servico_id": s["id"], "horas_previstas": 3}],
             "materiais": [{"produto_id": peca, "quantidade_prevista": 500}]}
    os_ = client.post(f"{API}/ordens", json=corpo).json()
    dia = _dia_util(client, tec["id"])
    r = client.post(f"{API}/ordens/{os_['id']}/agendar", json={"tecnico_id": tec["id"], "inicio": f"{dia}T09:00:00",
                                                               "fim": f"{dia}T12:00:00"})
    assert r.status_code == 422 and "Material indisponível" in r.json()["detail"]
    corpo["materiais"][0]["quantidade_prevista"] = 5
    assert client.put(f"{API}/ordens/{os_['id']}", json=corpo).status_code == 200
    r = client.post(f"{API}/ordens/{os_['id']}/agendar", json={"tecnico_id": tec["id"], "inicio": f"{dia}T09:00:00",
                                                               "fim": f"{dia}T12:00:00"})
    assert r.status_code == 200, r.text
    assert client.post(f"{API}/ordens/{os_['id']}/iniciar", json={}).status_code == 200
    r = client.post(f"{API}/ordens/{os_['id']}/consumir", json={"itens": [{"produto_id": peca, "quantidade": 5}]})
    assert r.status_code == 200, r.text
    assert _saldo(client) == saldo_inicial - 5
    r = client.post(f"{API}/ordens/{os_['id']}/cancelar", json={"motivo": "Cliente desistiu"})
    assert r.json()["estado"] == "CANCELADA" and _saldo(client) == saldo_inicial
    assert client.get(f"{API}/visitas", params={"tecnico_id": tec["id"]}).json()[0]["estado"] == "CANCELADA"

    # nova OS, faturada por recibo em 3 parcelas
    os2 = client.post(f"{API}/ordens", json={**corpo, "materiais": []}).json()
    os2 = _executar_os(client, os2["id"], tec["id"], dia, "13:00", "15:30")
    assert os2["atividades"][0]["horas_realizadas"] == 2.5
    r = client.post(f"{API}/ordens/{os2['id']}/aceitar", json={"responsavel_cliente": "Gerente", "assinatura": "assinado"})
    assert r.json()["estado"] == "ACEITA", r.text
    assert client.get(f"{API}/garantias").json() == []  # serviço sem garantia
    r = client.post(f"{API}/faturamentos", json={"os_id": os2["id"], "documento": "RECIBO"})
    assert r.status_code == 422 and "condição de pagamento" in r.json()["detail"]
    cond = _id(client, "/api/cadastros/condicoes-pagamento", "codigo", "004")
    f = client.post(f"{API}/faturamentos", json={"os_id": os2["id"], "documento": "RECIBO", "condicao_pagamento_id": cond,
                                                 "aplicar_retencoes": False}).json()
    assert f["valor_servicos"] == 250 and f["valor_liquido"] == 250  # 2,5 h × R$ 100
    f = client.post(f"{API}/faturamentos/{f['id']}/emitir").json()
    assert f["estado"] == "EMITIDO" and len(f["titulos"]) == 3
    r = client.post(f"{API}/faturamentos/{f['id']}/cancelar", json={"motivo": "Emitido com valor errado"})
    assert r.json()["estado"] == "CANCELADO"
    assert all(client.get(f"/api/financeiro/titulos/{t}").json()["status"] == "CANCELADO" for t in f["titulos"])
    assert client.get(f"{API}/ordens/{os2['id']}").json()["estado"] == "ACEITA"


def test_tecnico_jornada_regiao_e_dia_util(client):
    r = client.post(f"{API}/tecnicos", json={"nome": "Turno errado", "jornada_inicio": "18:00", "jornada_fim": "08:00"})
    assert r.status_code == 422 and "Jornada" in r.json()["detail"]
    tec = _tecnico(client, regiao_ufs="RJ")
    dia = _dia_util(client, tec["id"])
    r = client.post(f"{API}/visitas", json={"tecnico_id": tec["id"], "cliente_id": _cliente(client),
                                            "inicio": f"{dia}T10:00:00", "fim": f"{dia}T11:00:00"})
    assert r.status_code == 422 and "não atende a UF SP" in r.json()["detail"]
    sabado = HOJE + timedelta(days=(5 - HOJE.weekday()) % 7 or 7)
    tec2 = _tecnico(client, nome="Ana Técnica")
    r = client.post(f"{API}/visitas", json={"tecnico_id": tec2["id"], "cliente_id": _cliente(client),
                                            "inicio": f"{sabado}T10:00:00", "fim": f"{sabado}T11:00:00"})
    assert r.status_code == 422 and "não é dia útil" in r.json()["detail"]
    v = client.post(f"{API}/visitas", json={"tecnico_id": tec2["id"], "cliente_id": _cliente(client),
                                            "inicio": f"{dia}T10:00:00", "fim": f"{dia}T11:00:00"})
    assert v.status_code == 201 and v.json()["deslocamento_min"] == 30


# ---- garantias (ERP-0288) ------------------------------------------------------------------------------------

def test_garantia_expirada_nao_cobre_e_cancelamento_exige_decisao(client):
    cliente, peca = _cliente(client), _produto(client)
    vencida = client.post(f"{API}/garantias", json={"cliente_id": cliente, "produto_id": peca,
                                                    "data_inicio": str(HOJE - timedelta(days=100)), "prazo_dias": 30,
                                                    "cobertura": "Defeito de fabricação"}).json()
    assert vencida["situacao"] == "EXPIRADA"
    o = client.post(f"{API}/garantias/{vencida['id']}/ocorrencias", json={"problema": "Peça trincou"}).json()
    assert o["decisao"] == "NAO_COBERTA"
    r = client.post(f"{API}/garantias/{vencida['id']}/ocorrencias/{o['id']}/decidir", json={"decisao": "COBERTA"})
    assert r.status_code == 422 and "Garantia expirada" in r.json()["detail"]
    ativa = client.post(f"{API}/garantias", json={"cliente_id": cliente, "produto_id": peca, "numero_serie": "SN-9",
                                                  "data_inicio": str(HOJE), "prazo_dias": 365,
                                                  "cobertura": "Peças e mão de obra"}).json()
    eleg = client.get(f"{API}/garantias/elegibilidade", params={"cliente_id": cliente, "numero_serie": "SN-9"}).json()
    assert eleg["elegivel"] is True and eleg["garantia_id"] == ativa["id"]
    o = client.post(f"{API}/garantias/{ativa['id']}/ocorrencias", json={"problema": "Ruído excessivo"}).json()
    r = client.post(f"{API}/garantias/{ativa['id']}/cancelar", json={"motivo": "Revenda"})
    assert r.status_code == 422 and "em análise" in r.json()["detail"]
    client.post(f"{API}/garantias/{ativa['id']}/ocorrencias/{o['id']}/decidir",
                json={"decisao": "NAO_COBERTA", "justificativa": "Uso inadequado"})
    assert client.post(f"{API}/garantias/{ativa['id']}/cancelar", json={"motivo": "Revenda"}).json()["situacao"] == "CANCELADA"


# ---- portal (ERP-0290) -------------------------------------------------------------------------------------

def test_portal_do_cliente_mostra_chamados_garantias_e_faturas(client):
    cliente = _cliente(client)
    r = client.post(f"{API}/portal/{cliente}/chamados", json={"assunto": "Dúvida de uso",
                                                             "descricao": "Como faço a limpeza do filtro?"})
    assert r.status_code == 201 and r.json()["status"] == "ABERTO"
    assert client.get(f"{API}/chamados/{r.json()['id']}").json()["canal"] == "PORTAL"
    client.post(f"{API}/garantias", json={"cliente_id": cliente, "produto_id": _produto(client), "data_inicio": str(HOJE),
                                          "prazo_dias": 30, "cobertura": "Defeito de fabricação"})
    t = client.post("/api/financeiro/titulos", json={"tipo": "RECEBER", "numero": "SRV-1", "parceiro_id": cliente,
                                                     "emissao": str(HOJE), "vencimento": str(HOJE), "valor": 120})
    assert t.status_code == 201, t.text
    p = client.get(f"{API}/portal/{cliente}").json()
    assert p["chamados"][0]["assunto"] == "Dúvida de uso" and len(p["garantias_ativas"]) == 1
    assert [f["saldo"] for f in p["faturas_pendentes"]] == [120]
    r = client.post(f"{API}/portal/999999/chamados", json={"assunto": "Teste", "descricao": "Cliente inexistente"})
    assert r.status_code == 422 and "Cliente não encontrado" in r.json()["detail"]
    assert client.get(f"{API}/portal/999999").status_code == 404
