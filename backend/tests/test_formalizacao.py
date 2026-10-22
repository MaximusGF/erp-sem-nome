"""Central de Formalizações IJP: dossiê multimarca, fluxo por marca e a matriz de validações do briefing."""
from datetime import date, timedelta

HOJE = date.today()
PRAZO = HOJE + timedelta(days=30)


def _cliente(client):
    return client.get("/api/cadastros/parceiros").json()[0]


def _produto(client):
    return client.get("/api/cadastros/produtos").json()[0]


def _condicao(client):
    return client.get("/api/cadastros/condicoes-pagamento").json()[0]


def _marca(client, codigo):
    return next(m for m in client.get("/api/comercial/marcas").json() if m["codigo"] == codigo)


def _dossie(client, **extra):
    corpo = {"cliente_id": _cliente(client)["id"], "nome_projeto": "Cobertura Higienópolis",
             "tipo_projeto": "RESIDENCIAL", "endereco_obra": "Rua Itacolomi, 500", "uf": "SP",
             "ambientes": [{"ordem": 1, "nome": "Cozinha", "area_m2": 20},
                           {"ordem": 2, "nome": "Sala", "area_m2": 35}]}
    corpo.update(extra)
    r = client.post("/api/comercial/dossies", json=corpo)
    assert r.status_code == 201, r.text
    return r.json()


def _item(client, **extra):
    produto = _produto(client)
    corpo = {"produto_id": produto["id"], "quantidade": 10, "preco_tabela": 100, "preco_negociado": 95,
             "custo_unitario": 50, "origem_atendimento": "ESTOQUE"}
    corpo.update(extra)
    return corpo


def _formalizacao(client, marca_codigo="ARTEFACTO", dossie=None, itens=None, **extra):
    dossie = dossie or _dossie(client)
    marca = _marca(client, marca_codigo)
    corpo = {"dossie_id": dossie["dossie"]["id"], "marca_id": marca["id"],
             "cliente_id": dossie["dossie"]["cliente_id"],
             "condicao_pagamento_id": _condicao(client)["id"], "data_necessidade": str(PRAZO),
             "itens": itens if itens is not None else [_item(client)]}
    corpo.update(extra)
    r = client.post("/api/comercial/formalizacoes", json=corpo)
    assert r.status_code == 201, r.text
    return r.json()


# ---- estrutura ----------------------------------------------------------------------

def test_fluxos_trazem_a_matriz_por_linha_de_negocio(client):
    fluxos = {f["codigo"]: f for f in client.get("/api/comercial/fluxos").json()}
    assert set(fluxos) == {"REVESTIMENTO", "PLANEJADOS", "MOBILIARIO", "DECORACAO", "METAIS", "SOB_MEDIDA"}
    assert fluxos["PLANEJADOS"]["exige_revisao_tecnica"] is True
    assert fluxos["PLANEJADOS"]["entrada_antes_da_compra"] is True
    assert fluxos["REVESTIMENTO"]["exige_conferencia_lote"] is True
    assert fluxos["SOB_MEDIDA"]["exige_medidas_item"] is True
    assert "Revisão técnica dos ambientes" in fluxos["PLANEJADOS"]["caminho"]
    assert "REVISAO_TECNICA" in fluxos["PLANEJADOS"]["setores"]


def test_marcas_da_demonstracao_e_sobrescrita_do_fluxo(client):
    marcas = {m["codigo"]: m for m in client.get("/api/comercial/marcas").json()}
    assert {"PORTOBELLO", "BONTEMPO", "ARTEFACTO", "SMART_DESIGN", "VALLVE", "HUNTER_DOUGLAS"} <= set(marcas)
    assert marcas["BONTEMPO"]["fluxo"] == "PLANEJADOS"

    regra = client.get(f"/api/comercial/marcas/{marcas['ARTEFACTO']['id']}/fluxo").json()
    assert regra["permite_mostruario"] is True and regra["exige_revisao_tecnica"] is False

    # a marca pode exigir montagem mesmo o fluxo da categoria não exigindo
    atualizada = client.put(f"/api/comercial/marcas/{marcas['ARTEFACTO']['id']}",
                            json={**{k: marcas["ARTEFACTO"][k] for k in
                                     ("codigo", "nome", "fluxo", "coligada_id")},
                                  "exige_montagem": True}).json()
    assert atualizada["exige_montagem"] is True
    assert client.get(f"/api/comercial/marcas/{marcas['ARTEFACTO']['id']}/fluxo").json()["exige_montagem"]


# ---- dossiê multimarca --------------------------------------------------------------

def test_dossie_agrupa_marcas_e_empresas_sem_misturar_formalizacoes(client):
    dossie = _dossie(client)
    assert dossie["dossie"]["codigo"].startswith("IJP-")
    assert len(dossie["ambientes"]) == 2

    _formalizacao(client, "ARTEFACTO", dossie=dossie)
    _formalizacao(client, "PORTOBELLO", dossie=dossie, itens=[_item(
        client, quantidade=24, quantidade_por_embalagem=12, lote="L-998", tonalidade="A")])
    carteira = client.get(f"/api/comercial/dossies/{dossie['dossie']['id']}").json()
    assert sorted(carteira["marcas_participantes"]) == ["ARTEFACTO", "PORTOBELLO"]
    assert len(carteira["formalizacoes"]) == 2
    assert carteira["valor_total"] > 0
    assert carteira["status_consolidado"] == "EM_NEGOCIACAO"
    # cada venda é de uma marca: o dossiê agrega, não mistura
    assert len({f["marca"] for f in carteira["formalizacoes"]}) == 2


# ---- matriz de validações -----------------------------------------------------------

def test_revestimento_valida_embalagem_lote_e_tonalidade(client):
    f = _formalizacao(client, "PORTOBELLO", itens=[_item(client, quantidade=25,
                                                          quantidade_por_embalagem=12)])
    validacao = client.get(f"/api/comercial/formalizacoes/{f['formalizacao']['id']}/validar").json()
    assert any("não fecha caixa" in b for b in validacao["bloqueios"])
    assert any("lote não informado" in a for a in validacao["avisos"])
    assert validacao["pode_avancar"] is False

    f2 = _formalizacao(client, "PORTOBELLO", itens=[_item(client, quantidade=24,
                                                           quantidade_por_embalagem=12, lote="L-1",
                                                           tonalidade="B")])
    validacao = client.get(f"/api/comercial/formalizacoes/{f2['formalizacao']['id']}/validar").json()
    assert validacao["pode_avancar"] is True


def test_sob_medida_exige_medidas_aprovadas_e_medicao(client):
    item = _item(client, largura_cm=120, altura_cm=220, acionamento="MOTORIZADO")
    f = _formalizacao(client, "HUNTER_DOUGLAS", itens=[item])
    validacao = client.get(f"/api/comercial/formalizacoes/{f['formalizacao']['id']}/validar").json()
    assert any("medidas precisam ser aprovadas" in b for b in validacao["bloqueios"])
    assert any("medição em obra" in b for b in validacao["bloqueios"])

    f_id = f["formalizacao"]["id"]
    client.post(f"/api/comercial/formalizacoes/{f_id}/medicoes",
                json={"situacao": "APROVADA", "responsavel": "Técnico Hunter",
                      "medidas": {"janela_sala": "120x220"}})
    # com a medição feita, as medidas do item passam a ser aprovadas
    atualizado = client.put(f"/api/comercial/formalizacoes/{f_id}", json={
        "dossie_id": f["formalizacao"]["dossie_id"], "marca_id": _marca(client, "HUNTER_DOUGLAS")["id"],
        "cliente_id": _cliente(client)["id"], "condicao_pagamento_id": _condicao(client)["id"],
        "itens": [{**item, "medidas_aprovadas": True}]})
    assert atualizado.status_code == 200, atualizado.text
    validacao = client.get(f"/api/comercial/formalizacoes/{f_id}/validar").json()
    assert not [b for b in validacao["bloqueios"] if "medidas" in b]


def test_item_sem_custo_bloqueia_a_margem(client):
    """Item sem produto cadastrado não tem de onde herdar custo — e aí a margem não é aprovável."""
    f = _formalizacao(client, "ARTEFACTO", itens=[{
        "descricao": "Peça importada sob consulta", "quantidade": 1, "preco_tabela": 5000,
        "preco_negociado": 4800, "origem_atendimento": "ENCOMENDA"}])
    validacao = client.get(f"/api/comercial/formalizacoes/{f['formalizacao']['id']}/validar").json()
    assert any("custo ausente" in b for b in validacao["bloqueios"])


def test_mostruario_exige_condicao_da_peca_e_autorizacao(client):
    f = _formalizacao(client, "ARTEFACTO", itens=[_item(client, origem_atendimento="MOSTRUARIO")])
    validacao = client.get(f"/api/comercial/formalizacoes/{f['formalizacao']['id']}/validar").json()
    assert any("condição da peça" in b for b in validacao["bloqueios"])
    assert any("autorização registrada" in b for b in validacao["bloqueios"])

    # marca que não permite mostruário recusa de saída
    f2 = _formalizacao(client, "PORTOBELLO", itens=[_item(
        client, quantidade=12, quantidade_por_embalagem=12, lote="L", tonalidade="A",
        origem_atendimento="MOSTRUARIO", condicao_peca="Exposição 6 meses",
        autorizacao_mostruario="Gerente da loja")])
    validacao = client.get(f"/api/comercial/formalizacoes/{f2['formalizacao']['id']}/validar").json()
    assert any("não permite venda de mostruário" in b for b in validacao["bloqueios"])


def test_margem_abaixo_da_minima_exige_aprovacao_de_excecao(client):
    # preço negociado quase no custo: margem abaixo da mínima da marca
    f = _formalizacao(client, "ARTEFACTO", itens=[_item(client, preco_negociado=52, custo_unitario=50)])
    f_id = f["formalizacao"]["id"]
    validacao = client.get(f"/api/comercial/formalizacoes/{f_id}/validar").json()
    assert any("abaixo da mínima" in b for b in validacao["bloqueios"])
    r = client.post(f"/api/comercial/formalizacoes/{f_id}/enviar")
    assert r.status_code == 422 and "bloqueios" in r.json()["detail"]

    client.post(f"/api/comercial/formalizacoes/{f_id}/aprovar-margem",
                json={"justificativa": "Cliente estratégico, autorizado pela diretoria comercial"})
    validacao = client.get(f"/api/comercial/formalizacoes/{f_id}/validar").json()
    assert validacao["pode_avancar"] is True
    assert any("aprovada por exceção" in a for a in validacao["avisos"])


# ---- fluxo completo: mobiliário (pronta entrega) ------------------------------------

def test_fluxo_mobiliario_do_rascunho_ao_aceite(client):
    f = _formalizacao(client, "ARTEFACTO")
    f_id = f["formalizacao"]["id"]
    assert f["formalizacao"]["estado"] == "RASCUNHO"
    assert f["formalizacao"]["valor_liquido"] == 950

    enviada = client.post(f"/api/comercial/formalizacoes/{f_id}/enviar").json()
    assert enviada["estado"] == "EM_CONFERENCIA"
    pendencias = client.get("/api/comercial/pendencias").json()
    assert any(p["setor"] == "COMERCIAL" and p["tipo"] == "CONFERENCIA_COMERCIAL" for p in pendencias)

    conferida = client.post(f"/api/comercial/formalizacoes/{f_id}/conferir",
                            json={"documentacao_ok": True}).json()
    assert conferida["formalizacao"]["estado"] == "APROVACAO_COMERCIAL"

    aprovada = client.post(f"/api/comercial/formalizacoes/{f_id}/aprovar-comercial",
                           json={"parecer": "Desconto dentro da política"}).json()
    assert aprovada["formalizacao"]["estado"] == "APROVACAO_FINANCEIRA"

    liberada = client.post(f"/api/comercial/formalizacoes/{f_id}/aprovar-financeira",
                           json={"parecer": "Crédito aprovado"}).json()
    assert liberada["formalizacao"]["estado"] == "AGUARDANDO_ASSINATURA"

    client.post(f"/api/comercial/formalizacoes/{f_id}/contrato",
                json={"numero": "CT-2026-001", "modelo": "Venda de mobiliário", "sistema_dono": "ERP",
                      "assinantes": "Cliente e gerente da loja"})
    assinada = client.post(f"/api/comercial/formalizacoes/{f_id}/assinar", json={}).json()
    assert assinada["formalizacao"]["estado"] == "LIBERADA"  # sem revisão técnica nesta marca

    client.post(f"/api/comercial/formalizacoes/{f_id}/reservar")
    liberada = client.post(f"/api/comercial/formalizacoes/{f_id}/liberar-producao").json()
    assert liberada["formalizacao"]["estado"] == "EM_SUPRIMENTOS"  # já liberada na assinatura
    assert liberada["itens"][0]["reservada"] == 10

    pedido = client.post(f"/api/comercial/formalizacoes/{f_id}/pedido-venda", json={})
    assert pedido.status_code == 201, pedido.text
    assert pedido.json()["movimento_id"]
    detalhe = client.get(f"/api/comercial/formalizacoes/{f_id}").json()
    assert detalhe["formalizacao"]["estado"] == "EM_EXPEDICAO"
    assert any(d["tipo"] == "MOVIMENTO" for d in detalhe["documentos"])

    agenda = client.post(f"/api/comercial/formalizacoes/{f_id}/agendamentos",
                         json={"tipo": "ENTREGA", "data_prevista": str(HOJE + timedelta(days=3)),
                               "janela": "manhã", "prestador": "Transportadora própria"}).json()
    # entrega parcial: 4 de 10
    parcial = client.post(f"/api/comercial/execucoes/{agenda['execucao_id']}/executar", json={
        "itens": [{"item": 1, "quantidade_entregue": 4, "quantidade_aceita": 4}]}).json()
    assert parcial["itens"][0]["entregue"] == 4 and parcial["itens"][0]["saldo"] == 6

    aceite = client.post(f"/api/comercial/execucoes/{agenda['execucao_id']}/aceite",
                         json={"aceite_cliente": "Maria da Silva"}).json()
    assert aceite["formalizacao"]["estado"] == "EM_ENTREGA"  # ainda falta saldo

    agenda2 = client.post(f"/api/comercial/formalizacoes/{f_id}/agendamentos",
                          json={"tipo": "ENTREGA", "etapa": 2,
                                "data_prevista": str(HOJE + timedelta(days=10))}).json()
    client.post(f"/api/comercial/execucoes/{agenda2['execucao_id']}/executar", json={
        "itens": [{"item": 1, "quantidade_entregue": 6, "quantidade_aceita": 6}]})
    final = client.post(f"/api/comercial/execucoes/{agenda2['execucao_id']}/aceite",
                        json={"aceite_cliente": "Maria da Silva", "evidencia": "foto-entrega.jpg"}).json()
    assert final["formalizacao"]["estado"] == "CONCLUIDA"

    etapas = [e["etapa"] for e in final["timeline"]]
    for esperada in ("ENVIAR", "CONFERIR", "APROVAR_COMERCIAL", "APROVAR_FINANCEIRA", "ASSINAR",
                     "PEDIDO_VENDA", "ACEITE", "CONCLUIR"):
        assert esperada in etapas, esperada


# ---- fluxo dos planejados: contrato assinado não libera a fábrica -------------------

def _planejado_ate_assinatura(client):
    dossie = _dossie(client)
    ambiente = dossie["ambientes"][0]["id"]
    item = _item(client, quantidade=1, preco_tabela=40000, preco_negociado=38000, custo_unitario=22000,
                 ambiente_id=ambiente, origem_atendimento="FABRICA")
    f = _formalizacao(client, "BONTEMPO", dossie=dossie, itens=[item], valor_entrada=11400)
    f_id = f["formalizacao"]["id"]
    client.post(f"/api/comercial/formalizacoes/{f_id}/medicoes",
                json={"situacao": "APROVADA", "responsavel": "Projetista Bontempo",
                      "ambiente_id": ambiente})
    client.post(f"/api/comercial/formalizacoes/{f_id}/enviar")
    client.post(f"/api/comercial/formalizacoes/{f_id}/conferir", json={"documentacao_ok": True})
    client.post(f"/api/comercial/formalizacoes/{f_id}/aprovar-comercial", json={})
    return f_id, ambiente


def test_planejados_entrada_e_revisao_tecnica_antes_da_fabrica(client):
    f_id, ambiente = _planejado_ate_assinatura(client)

    # a liberação financeira depende da entrada confirmada neste fluxo
    r = client.post(f"/api/comercial/formalizacoes/{f_id}/aprovar-financeira", json={})
    assert r.status_code == 422 and "entrada" in r.json()["detail"].lower()
    liberada = client.post(f"/api/comercial/formalizacoes/{f_id}/aprovar-financeira",
                           json={"entrada_confirmada": True, "parecer": "Entrada conferida"}).json()
    assert liberada["formalizacao"]["estado"] == "AGUARDANDO_ASSINATURA"

    client.post(f"/api/comercial/formalizacoes/{f_id}/contrato",
                json={"numero": "CT-BON-77", "sistema_dono": "FOCCO"})
    assinada = client.post(f"/api/comercial/formalizacoes/{f_id}/assinar", json={}).json()
    # a regra central: assinatura leva para revisão técnica, não para a fábrica
    assert assinada["formalizacao"]["estado"] == "REVISAO_TECNICA"
    assert any(p["setor"] == "REVISAO_TECNICA" for p in assinada["pendencias"])

    r = client.post(f"/api/comercial/formalizacoes/{f_id}/liberar-producao")
    assert r.status_code == 422
    assert "revisão técnica" in r.json()["detail"]

    revisoes = client.get(f"/api/comercial/formalizacoes/{f_id}/revisoes").json()
    assert len(revisoes) == 1 and revisoes[0]["situacao"] == "PENDENTE"

    # divergência que exige contrato complementar bloqueia a liberação
    client.post(f"/api/comercial/revisoes/{revisoes[0]['id']}/concluir", json={
        "situacao": "DIVERGENTE", "divergencias": "Medida da bancada difere do projeto em 12 cm",
        "valor_divergencia": 1800, "exige_aditivo": True})
    r = client.post(f"/api/comercial/formalizacoes/{f_id}/liberar-producao")
    assert r.status_code == 422 and "complementar" in r.json()["detail"]

    aditivo = client.post(f"/api/comercial/formalizacoes/{f_id}/aditivo"
                          f"?revisao_id={revisoes[0]['id']}",
                          json={"motivo": "Ajuste de bancada apontado na revisão"})
    assert aditivo.status_code == 201, aditivo.text
    assert aditivo.json()["formalizacao"]["tipo_documento"] == "ADITIVO"
    assert aditivo.json()["formalizacao"]["versao"] == 2

    # com o complementar criado e a revisão aprovada, a fábrica é liberada
    client.post(f"/api/comercial/revisoes/{revisoes[0]['id']}/concluir", json={
        "situacao": "APROVADA", "divergencias": "Resolvido pelo aditivo"})
    liberada = client.post(f"/api/comercial/formalizacoes/{f_id}/liberar-producao").json()
    assert liberada["formalizacao"]["estado"] == "LIBERADA"
    assert any(p["setor"] == "COMPRAS" for p in liberada["pendencias"])

    pedido = client.post(f"/api/comercial/formalizacoes/{f_id}/pedido-fornecedor", json={
        "item": 1, "identificador": "OF-FABRICA-9001", "sistema_dono": "FOCCO", "quantidade": 1,
        "previsao": str(HOJE + timedelta(days=45))}).json()
    assert pedido["quantidade_comprada"] == 1
    detalhe = client.get(f"/api/comercial/formalizacoes/{f_id}").json()
    assert detalhe["formalizacao"]["estado"] == "EM_SUPRIMENTOS"
    assert any(d["tipo"] == "PEDIDO_COMPRA" and d["sistema_dono"] == "FOCCO"
               for d in detalhe["documentos"])


def test_cancelamento_com_pedido_de_fabrica_exige_autorizacao(client):
    f_id, _ = _planejado_ate_assinatura(client)
    client.post(f"/api/comercial/formalizacoes/{f_id}/aprovar-financeira",
                json={"entrada_confirmada": True})
    client.post(f"/api/comercial/formalizacoes/{f_id}/contrato",
                json={"numero": "CT-BON-78", "sistema_dono": "FOCCO"})
    client.post(f"/api/comercial/formalizacoes/{f_id}/assinar", json={})
    revisoes = client.get(f"/api/comercial/formalizacoes/{f_id}/revisoes").json()
    client.post(f"/api/comercial/revisoes/{revisoes[0]['id']}/concluir", json={"situacao": "APROVADA"})
    client.post(f"/api/comercial/formalizacoes/{f_id}/liberar-producao")
    client.post(f"/api/comercial/formalizacoes/{f_id}/pedido-fornecedor", json={
        "item": 1, "identificador": "OF-FABRICA-9002", "sistema_dono": "FOCCO", "quantidade": 1})

    r = client.post(f"/api/comercial/formalizacoes/{f_id}/cancelar",
                    json={"motivo": "Cliente desistiu da compra"})
    assert r.status_code == 422 and "autorização" in r.json()["detail"]

    cancelada = client.post(f"/api/comercial/formalizacoes/{f_id}/cancelar", json={
        "motivo": "Cliente desistiu da compra", "autorização": None,
        "autorizacao": "Diretoria comercial · multa de 20% acordada"}).json()
    assert cancelada["formalizacao"]["estado"] == "CANCELADA"
    assert all(p["estado"] == "ESTORNADA" for p in cancelada["participantes"])


# ---- integração com Salesforce / Focco ----------------------------------------------

def _payload_focco(client, external_id="FOCCO-Q-100", versao="1", valor=38000):
    cliente = _cliente(client)
    produto = _produto(client)
    return {
        "externalQuoteId": external_id, "versao": versao, "externalProjectId": "PRJ-556",
        "externalAccountId": "ACC-9", "clienteDocumento": cliente["cpf_cnpj"],
        "clienteNome": cliente["nome"], "marca": "BONTEMPO", "vendedorExterno": "Vendedor Focco",
        "valorTotal": valor, "projeto": "Cozinha e dormitório", "parcelas": 10, "valorEntrada": 11400,
        "ambientes": [{"externalId": "AMB-1", "nome": "Cozinha", "areaM2": 18},
                      {"externalId": "AMB-2", "nome": "Dormitório", "areaM2": 14}],
        "itens": [{"externalLineId": "L1", "sku": produto["codigo"], "descricao": "Cozinha planejada",
                   "quantidade": 1, "precoTabela": 40000, "precoNegociado": valor, "custo": 22000,
                   "ambienteExternalId": "AMB-1", "origemAtendimento": "FABRICA"}],
        "documentos": [{"tipo": "CONTRATO", "identificador": "CT-FOCCO-5001", "valor": valor,
                        "situacao": "ASSINADO", "data": str(HOJE)},
                       {"tipo": "TITULO", "identificador": "TIT-FOCCO-1", "valor": 11400}],
    }


def test_importa_orcamento_do_focco_sem_redigitar_e_sem_duplicar(client):
    payload = _payload_focco(client)
    r = client.post("/api/comercial/orcamentos-externos", json={"origem": "FOCCO", "payload": payload})
    assert r.status_code == 201, r.text
    orcamento = r.json()
    assert orcamento["reaproveitado"] is False and orcamento["sync_status"] == "SINCRONIZADO"
    assert orcamento["cliente_id"] and orcamento["marca_id"]

    # reimportar a mesma versão devolve o mesmo registro
    repetido = client.post("/api/comercial/orcamentos-externos",
                           json={"origem": "FOCCO", "payload": payload}).json()
    assert repetido["reaproveitado"] is True and repetido["id"] == orcamento["id"]

    rascunho = client.post(f"/api/comercial/orcamentos-externos/{orcamento['id']}/rascunho",
                           json={"condicao_pagamento_id": _condicao(client)["id"]})
    assert rascunho.status_code == 201, rascunho.text
    detalhe = rascunho.json()
    assert detalhe["formalizacao"]["origem"] == "FOCCO"
    assert detalhe["itens"][0]["descricao"] == "Cozinha planejada"
    assert detalhe["itens"][0]["ambiente_id"]  # ambiente do Focco virou ambiente do dossiê
    # contrato e título do Focco entram como vínculo, não como documento novo
    tipos = {(d["tipo"], d["sistema_dono"]) for d in detalhe["documentos"]}
    assert ("CONTRATO", "FOCCO") in tipos and ("TITULO", "FOCCO") in tipos
    assert ("ORCAMENTO", "FOCCO") in tipos

    # o mesmo orçamento não gera uma segunda formalização
    r = client.post(f"/api/comercial/orcamentos-externos/{orcamento['id']}/rascunho", json={})
    assert r.status_code == 422 and "já gerou a formalização" in r.json()["detail"]


def test_titulo_do_focco_nao_e_duplicado_no_erp(client):
    payload = _payload_focco(client, external_id="FOCCO-Q-200")
    orcamento = client.post("/api/comercial/orcamentos-externos",
                            json={"origem": "FOCCO", "payload": payload}).json()
    detalhe = client.post(f"/api/comercial/orcamentos-externos/{orcamento['id']}/rascunho",
                          json={"condicao_pagamento_id": _condicao(client)["id"]}).json()
    f_id = detalhe["formalizacao"]["id"]
    r = client.post(f"/api/comercial/formalizacoes/{f_id}/titulos")
    assert r.status_code == 422
    assert "já existe em FOCCO" in r.json()["detail"]


def test_cliente_desconhecido_vira_pendencia_de_cadastro(client):
    payload = _payload_focco(client, external_id="FOCCO-Q-300")
    payload["clienteDocumento"] = "19131243000197"  # não cadastrado
    payload["externalAccountId"] = "ACC-NOVA"
    orcamento = client.post("/api/comercial/orcamentos-externos",
                            json={"origem": "FOCCO", "payload": payload}).json()
    assert orcamento["sync_status"] == "PENDENTE"
    assert "não encontrado no cadastro" in orcamento["pendencias_cadastro"]
    r = client.post(f"/api/comercial/orcamentos-externos/{orcamento['id']}/rascunho", json={})
    assert r.status_code == 422 and "Resolva o cadastro do cliente" in r.json()["detail"]


def test_nova_versao_do_orcamento_depois_da_aprovacao_exige_aditivo(client):
    payload = _payload_focco(client, external_id="FOCCO-Q-400")
    orcamento = client.post("/api/comercial/orcamentos-externos",
                            json={"origem": "FOCCO", "payload": payload}).json()
    detalhe = client.post(f"/api/comercial/orcamentos-externos/{orcamento['id']}/rascunho",
                          json={"condicao_pagamento_id": _condicao(client)["id"]}).json()
    f_id = detalhe["formalizacao"]["id"]

    # enquanto é rascunho, a nova versão só avisa
    nova = client.post("/api/comercial/orcamentos-externos/sincronizar", json={
        "origem": "FOCCO", "payload": _payload_focco(client, "FOCCO-Q-400", "2", 39500)}).json()
    assert nova["acao"] == "RASCUNHO_PODE_SER_ATUALIZADO"

    client.post(f"/api/comercial/formalizacoes/{f_id}/medicoes", json={"situacao": "APROVADA"})
    client.post(f"/api/comercial/formalizacoes/{f_id}/enviar")
    client.post(f"/api/comercial/formalizacoes/{f_id}/conferir", json={"documentacao_ok": True})
    client.post(f"/api/comercial/formalizacoes/{f_id}/aprovar-comercial", json={})

    depois = client.post("/api/comercial/orcamentos-externos/sincronizar", json={
        "origem": "FOCCO", "payload": _payload_focco(client, "FOCCO-Q-400", "3", 41000)}).json()
    assert depois["acao"] == "EXIGE_ADITIVO"
    pendencias = client.get("/api/comercial/pendencias").json()
    assert any(p["tipo"] == "NOVA_VERSAO_ORCAMENTO" and p["criticidade"] == "CRITICA" for p in pendencias)

    # e o documento aprovado não pode ser editado direto
    r = client.put(f"/api/comercial/formalizacoes/{f_id}", json={
        "dossie_id": detalhe["formalizacao"]["dossie_id"],
        "marca_id": _marca(client, "BONTEMPO")["id"], "cliente_id": _cliente(client)["id"],
        "itens": [_item(client)]})
    assert r.status_code == 422 and "aditivo" in r.json()["detail"]


def test_divergencia_entre_orcamento_e_formalizacao(client):
    payload = _payload_focco(client, external_id="FOCCO-Q-500")
    orcamento = client.post("/api/comercial/orcamentos-externos",
                            json={"origem": "FOCCO", "payload": payload}).json()
    detalhe = client.post(f"/api/comercial/orcamentos-externos/{orcamento['id']}/rascunho",
                          json={"condicao_pagamento_id": _condicao(client)["id"]}).json()
    f_id = detalhe["formalizacao"]["id"]
    conferencia = client.get(f"/api/comercial/formalizacoes/{f_id}/divergencias").json()
    assert conferencia["divergencias"] == []

    atual = client.get(f"/api/comercial/formalizacoes/{f_id}").json()
    alterada = client.put(f"/api/comercial/formalizacoes/{f_id}", json={
        "dossie_id": atual["formalizacao"]["dossie_id"], "marca_id": _marca(client, "BONTEMPO")["id"],
        "cliente_id": _cliente(client)["id"], "condicao_pagamento_id": _condicao(client)["id"],
        "itens": [_item(client, quantidade=1, preco_tabela=40000, preco_negociado=36000,
                        custo_unitario=22000, external_quote_line_id="L1",
                        ambiente_id=atual["itens"][0]["ambiente_id"])]})
    assert alterada.status_code == 200, alterada.text
    conferencia = client.get(f"/api/comercial/formalizacoes/{f_id}/divergencias").json()
    assert conferencia["sync_status"] == "DIVERGENTE"
    assert any("preço" in d["campo"] for d in conferencia["divergencias"])
    assert any(p["tipo"] == "DIVERGENCIA_ORCAMENTO" for p in client.get("/api/comercial/pendencias").json())


# ---- pendências entre setores e comissões ------------------------------------------

def test_painel_de_pendencias_entre_setores(client):
    f = _formalizacao(client, "PORTOBELLO", itens=[_item(
        client, quantidade=24, quantidade_por_embalagem=12, lote="L", tonalidade="A",
        origem_atendimento="ENCOMENDA", fornecedor_id=None)])
    f_id = f["formalizacao"]["id"]
    client.post(f"/api/comercial/formalizacoes/{f_id}/enviar")

    pendencias = client.get("/api/comercial/pendencias").json()
    setores = {p["setor"] for p in pendencias}
    assert {"COMERCIAL", "ESTOQUE", "COMPRAS"} <= setores
    compras = next(p for p in pendencias if p["setor"] == "COMPRAS")
    assert compras["criticidade"] == "ALTA" and compras["proxima_acao"]

    assumida = client.post(f"/api/comercial/pendencias/{compras['pendencia_id']}/assumir").json()
    assert assumida["estado"] == "EM_ANDAMENTO"
    resolvida = client.post(f"/api/comercial/pendencias/{compras['pendencia_id']}/resolver", json={
        "resolucao": "Fornecedor confirmou 30 dias", "devolver_para": "COMERCIAL"}).json()
    assert resolvida["estado"] == "RESOLVIDA" and resolvida["devolvida_para"] == "COMERCIAL"
    assert any(p["tipo"] == "DEVOLVIDA_DE_COMPRAS" for p in client.get("/api/comercial/pendencias").json())

    filtradas = client.get("/api/comercial/pendencias?setor=ESTOQUE").json()
    assert filtradas and all(p["setor"] == "ESTOQUE" for p in filtradas)


def test_comissoes_apuram_por_gatilho_e_estornam_no_cancelamento(client):
    f = _formalizacao(client, "ARTEFACTO")
    f_id = f["formalizacao"]["id"]
    participantes = f["participantes"]
    assert any(p["papel"] == "VENDEDOR" and p["percentual"] == 2.5 for p in participantes)
    assert participantes[0]["previsto"] == 950 * 0.025

    client.post(f"/api/comercial/formalizacoes/{f_id}/enviar")
    apuradas = client.post(f"/api/comercial/formalizacoes/{f_id}/comissoes/apurar"
                           f"?gatilho=FORMALIZACAO").json()
    assert apuradas["apurados"][0]["valor"] == 950 * 0.025

    cancelada = client.post(f"/api/comercial/formalizacoes/{f_id}/cancelar",
                            json={"motivo": "Cliente desistiu antes da entrega"}).json()
    assert all(p["estado"] == "ESTORNADA" and p["apurado"] == 0 for p in cancelada["participantes"])


def test_painel_consolidado_do_comercial(client):
    _formalizacao(client, "ARTEFACTO")
    dossie = _dossie(client)
    f = _formalizacao(client, "BONTEMPO", dossie=dossie, itens=[_item(
        client, quantidade=1, preco_tabela=20000, preco_negociado=19000, custo_unitario=11000,
        origem_atendimento="FABRICA", ambiente_id=dossie["ambientes"][0]["id"])])
    f_id = f["formalizacao"]["id"]
    client.post(f"/api/comercial/formalizacoes/{f_id}/medicoes", json={"situacao": "APROVADA"})
    enviada = client.post(f"/api/comercial/formalizacoes/{f_id}/enviar")
    assert enviada.status_code == 200, enviada.text
    painel = client.get("/api/comercial/painel").json()
    assert painel["formalizacoes"] >= 2
    assert painel["carteira_aberta"] > 0
    assert painel["pendencias_abertas"] >= 1
    assert any(bloco["marca"] == "BONTEMPO" for bloco in painel["por_marca"])
    assert painel["por_estado"].get("RASCUNHO", 0) >= 1
