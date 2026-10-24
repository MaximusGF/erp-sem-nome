"""Plataforma: fila de resolução cadastral, trace distribuído, central de parâmetros, motor de regras, tabelas de
referência, linha do tempo, organograma, reinício de sequência, ficha técnica/variantes e carrinho do portal."""
from datetime import date, timedelta

from tests.test_integracoes import _chave, _filial_e_fornecedor, _sistema, _titulo_payload

HOJE = date.today()


def test_fila_de_resolucao_cadastral_cadastra_mapeia_e_reprocessa(client):
    sistema = _sistema(client)
    credencial, _ = _chave(client, sistema["id"])
    filial, _ = _filial_e_fornecedor(client)
    corpo = _titulo_payload(filial, {"cpf_cnpj": "19131243000197"}, "EXT-RES-1", naturezaId="DESP-ANTIGA", documento="FAT-RES-1")
    r = client.post("/api/v1/financeiro/titulos-pagar", json=corpo, headers={"X-API-Key": credencial, "Idempotency-Key": "res-1"})
    assert r.status_code == 201 and r.json()["estado"] == "PENDENTE"
    corpo2 = _titulo_payload(filial, {"cpf_cnpj": "19131243000197"}, "EXT-RES-2", naturezaId="DESP-ANTIGA", documento="FAT-RES-2")
    client.post("/api/v1/financeiro/titulos-pagar", json=corpo2, headers={"X-API-Key": credencial, "Idempotency-Key": "res-2"})
    fila = client.get("/api/integracoes/pendencias-cadastrais").json()
    assert len(fila) == 1 and fila[0]["entidade"] == "PARCEIRO" and fila[0]["aguardando"] == 2
    assert fila[0]["sugestao"] == {"documento": "19131243000197", "papel": "FORNECEDOR"}
    # cadastrar resolve o parceiro; as operações seguem pendentes, agora pela natureza
    r = client.post(f"/api/integracoes/pendencias-cadastrais/{fila[0]['id']}/cadastrar",
                    json={"nome": "Fornecedor do Legado Ltda", "uf": "AM", "cidade": "Manaus"})
    assert r.status_code == 200, r.text
    assert all(x["estado"] == "PENDENTE" and "Natureza" in x["erro"] for x in r.json()["reprocessadas"])
    fila = client.get("/api/integracoes/pendencias-cadastrais").json()
    assert [p["entidade"] for p in fila] == ["NATUREZA"] and fila[0]["id_externo"] == "DESP-ANTIGA"
    natureza = next(n["id"] for n in client.get("/api/cadastros/naturezas").json() if n["codigo"] == "2.02")
    assert client.post(f"/api/integracoes/pendencias-cadastrais/{fila[0]['id']}/mapear", json={"registro_id": 999999}).status_code == 422
    r = client.post(f"/api/integracoes/pendencias-cadastrais/{fila[0]['id']}/mapear", json={"registro_id": natureza})
    assert r.status_code == 200, r.text
    r = r.json()
    assert [x["estado"] for x in r["reprocessadas"]] == ["CONCLUIDA", "CONCLUIDA"]
    assert client.get("/api/integracoes/pendencias-cadastrais").json() == []
    assert len(client.get("/api/integracoes/pendencias-cadastrais?estado=RESOLVIDA").json()) == 2
    # o mapeamento fica: a próxima operação com o mesmo código entra direto
    corpo3 = _titulo_payload(filial, {"cpf_cnpj": "19131243000197"}, "EXT-RES-3", naturezaId="DESP-ANTIGA", documento="FAT-RES-3")
    r = client.post("/api/v1/financeiro/titulos-pagar", json=corpo3, headers={"X-API-Key": credencial, "Idempotency-Key": "res-3"})
    assert r.json()["estado"] == "CONCLUIDA"
    # descartar rejeita as operações que esperavam
    corpo4 = _titulo_payload(filial, {"cpf_cnpj": "19131243000197"}, "EXT-RES-4", centroCustoId="CC-NAO-EXISTE", documento="FAT-RES-4")
    client.post("/api/v1/financeiro/titulos-pagar", json=corpo4, headers={"X-API-Key": credencial, "Idempotency-Key": "res-4"})
    p = client.get("/api/integracoes/pendencias-cadastrais").json()[0]
    r = client.post(f"/api/integracoes/pendencias-cadastrais/{p['id']}/descartar", json={"motivo": "Centro extinto na origem"}).json()
    assert r["operacoes_rejeitadas"] == 1


def test_trace_distribuido_da_api_ate_o_webhook(client):
    from app.database import SessionLocal
    from app.modules.integracoes import service
    sistema = _sistema(client)
    credencial, _ = _chave(client, sistema["id"])
    filial, fornecedor = _filial_e_fornecedor(client)
    client.post("/api/integracoes/webhooks", json={"sistema_id": sistema["id"], "url": "https://assinante.exemplo/hook",
                                                   "eventos": ["titulo.criado"], "segredo": "segredo-de-teste-123"})
    trace_id = "4bf92f3577b34da6a3ce929d0e0e4736"
    r = client.post("/api/v1/financeiro/titulos-pagar", json=_titulo_payload(filial, fornecedor, "EXT-TRACE-1"),
                    headers={"X-API-Key": credencial, "Idempotency-Key": "tr-1",
                             "traceparent": f"00-{trace_id}-00f067aa0ba902b7-01"})
    assert r.status_code == 201
    assert r.headers["x-trace-id"] == trace_id and r.headers["traceparent"].startswith(f"00-{trace_id}-")
    assert r.json()["correlationId"] == trace_id  # a operação usa o trace como correlação
    enviados = []
    with SessionLocal() as db:
        service.entregar_pendentes(db, enviar=lambda url, corpo, cab, t: (enviados.append(cab), (200, "ok"))[1])
        db.commit()
    assert enviados and all(c["traceparent"].startswith(f"00-{trace_id}-") for c in enviados)
    arvore = client.get(f"/api/integracoes/traces/{trace_id}").json()
    raiz = arvore["raiz"]
    assert len(raiz) == 1 and raiz[0]["tipo"] == "HTTP_ENTRADA" and raiz[0]["parent_span_id"] == "00f067aa0ba902b7"
    tipos = set()

    def andar(n):
        tipos.add(n["tipo"])
        for f in n["filhos"]:
            andar(f)
    andar(raiz[0])
    assert {"HTTP_ENTRADA", "OPERACAO", "EVENTO", "WEBHOOK"} <= tipos
    assert any(t["trace_id"] == trace_id for t in client.get("/api/integracoes/traces").json())
    # sem traceparent, o ERP abre um trace novo; traceparent inválido é ignorado
    r = client.get("/api/v1/financeiro/titulos?externalId=EXT-TRACE-1", headers={"X-API-Key": credencial, "traceparent": "lixo"})
    assert len(r.headers["x-trace-id"]) == 32 and r.headers["x-trace-id"] != trace_id


def test_central_de_parametros_com_historico(client):
    secoes = {s["secao"]: s for s in client.get("/api/plataforma/parametros").json()}
    assert {"FINANCEIRO", "CONTABIL", "CREDITO", "FISCAL", "SISTEMA"} <= set(secoes)
    assert any(i["chave"] == "FISCAL_SEFAZ_MODO" and not i["editavel"] for i in secoes["FISCAL"]["itens"])
    assert client.put("/api/plataforma/parametros/FINANCEIRO/juros_mes_padrao", json={"valor": "abc"}).status_code == 422
    r = client.put("/api/plataforma/parametros/FINANCEIRO/juros_mes_padrao", json={"valor": "1,5", "motivo": "Nova política"})
    assert r.status_code == 200 and r.json()["valor_novo"] == "1.5"
    assert client.put("/api/plataforma/parametros/FINANCEIRO/juros_mes_padrao", json={"valor": "1.5"}).status_code == 422  # igual
    r = client.put("/api/plataforma/parametros/CONTABIL/JUROS_PAGOS", json={"valor": "6.2.02"})
    assert r.status_code == 200 and r.json()["valor_anterior"] == "6.2.01"
    assert client.put("/api/plataforma/parametros/CONTABIL/JUROS_PAGOS", json={"valor": "6.2"}).status_code == 422  # sintética
    assert client.put("/api/plataforma/parametros/CREDITO/exigir_limite", json={"valor": "sim"}).status_code == 200
    assert client.put("/api/plataforma/parametros/FISCAL/FISCAL_AMBIENTE", json={"valor": "1"}).status_code == 422
    hist = client.get("/api/plataforma/parametros/historico").json()
    assert [h["chave"] for h in hist][:3] == ["exigir_limite", "JUROS_PAGOS", "juros_mes_padrao"] and hist[0]["usuario"]
    assert float(client.get("/api/financeiro/parametros").json()["juros_mes_padrao"]) == 1.5


def test_motor_de_regras_bloqueia_avisa_e_exige_aprovacao(client):
    fornecedor = client.get("/api/cadastros/parceiros?eh_fornecedor=true").json()[0]
    assert client.post("/api/plataforma/regras", json={"codigo": "x", "descricao": "Campo inválido", "evento": "TITULO_INCLUIR",
                                                       "condicoes": [{"campo": "nao_existe", "operador": "=", "valor": 1}],
                                                       "acao": "BLOQUEAR", "mensagem": "x"}).status_code == 422
    r = client.post("/api/plataforma/regras", json={
        "codigo": "pagar-alto", "descricao": "Pagar acima de 50 mil vai para aprovação", "evento": "TITULO_INCLUIR",
        "condicoes": [{"campo": "tipo", "operador": "=", "valor": "PAGAR"}, {"campo": "valor", "operador": ">", "valor": 50000}],
        "acao": "EXIGIR_APROVACAO", "mensagem": "Valor alto"})
    assert r.status_code == 201, r.text
    client.post("/api/plataforma/regras", json={
        "codigo": "BLOQ-HIST", "descricao": "Histórico proibido", "evento": "TITULO_INCLUIR",
        "condicoes": [{"campo": "historico", "operador": "contem", "valor": "teste"}], "acao": "BLOQUEAR",
        "mensagem": "Não lance títulos de teste em produção"})

    def titulo(valor, historico="Compra", numero="RG-1"):
        return client.post("/api/financeiro/titulos", json={"tipo": "PAGAR", "numero": numero, "parceiro_id": fornecedor["id"],
                                                            "vencimento": str(HOJE + timedelta(days=10)), "valor": valor,
                                                            "historico": historico})
    r = titulo(100, "Título de TESTE")
    assert r.status_code == 422 and "BLOQ-HIST" in r.text
    alto = titulo(60000, numero="RG-2")
    assert alto.status_code == 201 and alto.json()["status"] == "APROVACAO"
    normal = titulo(100, numero="RG-3")
    assert normal.json()["status"] == "ABERTO"
    sim = client.post("/api/plataforma/regras/simular", json={"evento": "TITULO_INCLUIR", "contexto": {"tipo": "PAGAR", "valor": 70000}}).json()
    assert sim["exige_aprovacao"] is True and not sim["bloqueia"]
    regras = {r["codigo"]: r for r in client.get("/api/plataforma/regras").json()}
    # bloqueio desfaz a transação (fica na auditoria da requisição); aviso e aprovação ficam na trilha da regra
    execucoes = client.get(f"/api/plataforma/regras/{regras['PAGAR-ALTO']['id']}/execucoes").json()
    assert len(execucoes) == 1 and execucoes[0]["acao"] == "EXIGIR_APROVACAO" and float(execucoes[0]["contexto"]["valor"]) == 60000
    # tabela de referência na condição: forma de pagamento fora da lista bloqueia a baixa
    client.post("/api/plataforma/tabelas", json={"codigo": "FORMAS_OK", "descricao": "Formas aceitas em baixa manual"})
    for f in ("PIX", "TED"):
        client.post("/api/plataforma/tabelas/FORMAS_OK/itens", json={"chave": f, "descricao": f})
    client.post("/api/plataforma/regras", json={"codigo": "FORMA", "descricao": "Só Pix e TED", "evento": "BAIXA_INCLUIR",
                                                "condicoes": [{"campo": "forma_pagamento", "operador": "fora_tabela", "valor": "FORMAS_OK"}],
                                                "acao": "BLOQUEAR", "mensagem": "Forma de pagamento não aceita"})
    banco = next(c for c in client.get("/api/financeiro/contas").json() if c["descricao"] == "Banco do Brasil")
    r = client.post(f"/api/financeiro/titulos/{normal.json()['id']}/baixas", json={"conta_bancaria_id": banco["id"], "valor": 50,
                                                                                   "forma_pagamento": "DINHEIRO"})
    assert r.status_code == 422 and "FORMA" in r.text
    r = client.post(f"/api/financeiro/titulos/{normal.json()['id']}/baixas", json={"conta_bancaria_id": banco["id"], "valor": 50,
                                                                                   "forma_pagamento": "PIX"})
    assert r.status_code in (200, 201), r.text
    # lançamento manual
    client.post("/api/plataforma/regras", json={"codigo": "CAIXA", "descricao": "Caixa só até mil", "evento": "LANCAMENTO_MANUAL",
                                                "condicoes": [{"campo": "contas", "operador": "em", "valor": "1.1.01.001"},
                                                              {"campo": "valor", "operador": ">", "valor": 1000}],
                                                "acao": "BLOQUEAR", "mensagem": "Lançamento manual em caixa acima de mil"})
    contas = {c["codigo"]: c["id"] for c in client.get("/api/contabil/contas").json()}
    r = client.post("/api/contabil/lancamentos", json={"data": str(HOJE), "historico": "Ajuste", "partidas": [
        {"conta_id": contas["1.1.01.001"], "tipo": "D", "valor": 5000}, {"conta_id": contas["3.2.01"], "tipo": "C", "valor": 5000}]})
    assert r.status_code == 422 and "CAIXA" in r.text


def test_tabelas_de_referencia_e_linha_do_tempo(client):
    tabelas = {t["codigo"]: t for t in client.get("/api/plataforma/tabelas").json()}
    assert {"NAT_BC_CRED", "CST_IBS_CBS", "MEIO_PAGAMENTO", "MOTIVO_DESONERACAO"} <= set(tabelas)
    assert tabelas["NAT_BC_CRED"]["sistema"] is True and tabelas["NAT_BC_CRED"]["total_itens"] >= 10
    assert client.delete("/api/plataforma/tabelas/NAT_BC_CRED").status_code == 422
    r = client.post("/api/plataforma/tabelas", json={"codigo": "regioes", "descricao": "Regiões comerciais", "colunas": ["gerente"]})
    assert r.status_code == 201 and r.json()["codigo"] == "REGIOES"
    assert client.post("/api/plataforma/tabelas/REGIOES/itens", json={"chave": "N", "descricao": "Norte",
                                                                      "valores": {"x": 1}}).status_code == 422  # coluna não prevista
    client.post("/api/plataforma/tabelas/REGIOES/itens", json={"chave": "N", "descricao": "Norte", "valores": {"gerente": "Ana"},
                                                              "vigencia_inicio": "2020-01-01", "vigencia_fim": "2025-12-31"})
    assert client.post("/api/plataforma/tabelas/REGIOES/itens", json={"chave": "N", "descricao": "Norte",
                                                                      "vigencia_inicio": "2025-06-01"}).status_code == 422  # sobrepõe
    client.post("/api/plataforma/tabelas/REGIOES/itens", json={"chave": "N", "descricao": "Norte (nova)", "valores": {"gerente": "Bia"},
                                                              "vigencia_inicio": "2026-01-01"})
    vig = client.get(f"/api/plataforma/tabelas/REGIOES?vigente_em={HOJE}").json()
    assert [(i["chave"], i["valores"]["gerente"]) for i in vig["itens"]] == [("N", "Bia")]
    assert len(client.get("/api/plataforma/tabelas/REGIOES?todos=true").json()["itens"]) == 2

    fornecedor = client.get("/api/cadastros/parceiros?eh_fornecedor=true").json()[0]
    t = client.post("/api/financeiro/titulos", json={"tipo": "PAGAR", "numero": "LT-1", "parceiro_id": fornecedor["id"],
                                                     "natureza_id": next(n["id"] for n in client.get("/api/cadastros/naturezas").json() if n["codigo"] == "2.02"),
                                                     "vencimento": str(HOJE + timedelta(days=5)), "valor": 300}).json()
    banco = next(c for c in client.get("/api/financeiro/contas").json() if c["descricao"] == "Banco do Brasil")
    client.post(f"/api/financeiro/titulos/{t['id']}/baixas", json={"conta_bancaria_id": banco["id"], "valor": 100})
    linha = client.get(f"/api/plataforma/linha-do-tempo/TITULO/{t['id']}").json()
    tipos = [e["tipo"] for e in linha]
    assert "BAIXA" in tipos and "CONTABIL" in tipos
    assert linha == sorted(linha, key=lambda e: e["data"])
    assert client.get("/api/plataforma/linha-do-tempo/NADA/1").status_code == 422


def test_organograma_com_hierarquia_de_chefias(client):
    admin = client.get("/api/auth/me").json()["usuario"]["id"]
    outro = client.post("/api/usuarios", json={"nome": "Gerente Financeiro", "email": "gerente.fin@erp.local", "senha": "Teste@1234",
                                               "admin": False, "trocar_senha": False}).json()["id"]
    pres = client.post("/api/corporativo/organograma", json={"codigo": "pres", "nome": "Presidência", "tipo": "PRESIDENCIA",
                                                             "chefe_id": admin})
    assert pres.status_code == 201, pres.text
    pres = pres.json()
    assert client.post("/api/corporativo/organograma", json={"codigo": "OUTRO-TOPO", "nome": "Outro topo",
                                                             "tipo": "DIRETORIA"}).status_code == 422
    dir_fin = client.post("/api/corporativo/organograma", json={"codigo": "DFIN", "nome": "Diretoria financeira", "tipo": "DIRETORIA",
                                                                "pai_id": pres["id"]}).json()
    ger = client.post("/api/corporativo/organograma", json={"codigo": "GFIN", "nome": "Gerência financeira", "tipo": "GERENCIA",
                                                            "pai_id": dir_fin["id"], "chefe_id": outro, "departamento_id": 1}).json()
    # ciclo é recusado
    r = client.put(f"/api/corporativo/organograma/{pres['id']}", json={"codigo": "PRES", "nome": "Presidência", "tipo": "PRESIDENCIA",
                                                                        "pai_id": ger["id"], "chefe_id": admin})
    assert r.status_code == 422 and "subordinada" in r.text
    arvore = client.get("/api/corporativo/organograma").json()
    assert len(arvore) == 1 and arvore[0]["filhos"][0]["filhos"][0]["codigo"] == "GFIN"
    assert arvore[0]["pessoas_total"] >= arvore[0]["filhos"][0]["filhos"][0]["pessoas"] >= 1
    assert arvore[0]["filhos"][0]["sem_chefe"] is True
    cadeia = client.get(f"/api/corporativo/organograma/{ger['id']}/cadeia").json()
    assert [c["area"] for c in cadeia] == ["Gerência financeira", "Diretoria financeira", "Presidência"]
    sup = client.get(f"/api/corporativo/organograma/superior/{outro}").json()
    assert sup["responsavel_id"] == admin and sup["area"] == "Presidência"  # a diretoria está sem chefe
    assert client.put(f"/api/corporativo/organograma/{dir_fin['id']}", json={"codigo": "DFIN", "nome": "Diretoria financeira",
                                                                             "tipo": "DIRETORIA", "pai_id": pres["id"],
                                                                             "ativo": False}).status_code == 422


def test_sequencia_reinicia_por_exercicio(client):
    from app.database import SessionLocal
    from app.modules.core.service import proximo_numero_coligada
    with SessionLocal() as db:
        proximo_numero_coligada(db, 1, "LCT")
        db.commit()
    assert client.put("/api/corporativo/sequencias/C1:LCT/config", json={"reinicio": "ANUAL"}).status_code == 200
    with SessionLocal() as db:
        a = proximo_numero_coligada(db, 1, "LCT")
        b = proximo_numero_coligada(db, 1, "LCT")
        from app.modules.core.service import _proximo
        prox_ano = _proximo(db, "C1:LCT", date(HOJE.year + 1, 1, 2))
        db.commit()
    assert (a, b, prox_ano) == (1, 2, 1)
    seqs = {s["escopo"]: s for s in client.get("/api/corporativo/sequencias").json()}
    assert seqs[f"C1:LCT#{HOJE.year}"]["periodo"] == str(HOJE.year) and seqs[f"C1:LCT#{HOJE.year}"]["reinicio"] == "ANUAL"
    assert f"exercício {HOJE.year + 1}" in seqs[f"C1:LCT#{HOJE.year + 1}"]["documento"]
    # NF-e não reinicia
    from tests.test_nfe import _emitir_nf
    _emitir_nf(client)
    nfe = next(s["escopo"] for s in client.get("/api/corporativo/sequencias").json() if ":NFE-" in s["escopo"])
    r = client.put(f"/api/corporativo/sequencias/{nfe}/config", json={"reinicio": "ANUAL"})
    assert r.status_code == 422 and "contínua" in r.text


def test_portal_ficha_tecnica_variantes_e_carrinho(client):
    produtos = {p["codigo"]: p for p in client.get("/api/cadastros/produtos").json()}
    modelo, v1, v2 = produtos["1001"], produtos["1002"], produtos["2001"]
    r = client.put(f"/api/cadastros/produtos/{modelo['id']}/ficha-tecnica", json=[
        {"grupo": "Dimensões", "nome": "Peso", "valor": "50", "unidade": "kg"},
        {"grupo": "Normas", "nome": "Norma", "valor": "NBR 16697"}])
    assert r.status_code == 200 and len(r.json()["ficha"]) == 2
    assert client.put(f"/api/cadastros/produtos/{modelo['id']}/ficha-tecnica", json=[
        {"nome": "Peso", "valor": "1"}, {"nome": "peso", "valor": "2"}]).status_code == 422
    r = client.post(f"/api/cadastros/produtos/{modelo['id']}/variantes", json={"produto_id": v1["id"], "atributos": {"Embalagem": "Saco 20kg"}})
    assert r.status_code == 201, r.text
    assert client.post(f"/api/cadastros/produtos/{modelo['id']}/variantes",
                       json={"produto_id": v2["id"], "atributos": {"cor": "cinza"}}).status_code == 422  # eixo diferente
    client.post(f"/api/cadastros/produtos/{modelo['id']}/variantes", json={"produto_id": v2["id"], "atributos": {"embalagem": "Saco 25kg"}})
    assert client.post(f"/api/cadastros/produtos/{v1['id']}/variantes",
                       json={"produto_id": modelo["id"], "atributos": {"embalagem": "x"}}).status_code == 422
    detalhe = client.get(f"/api/portal/catalogo/{modelo['id']}").json()
    assert detalhe["eixos"] == ["embalagem"] and len(detalhe["variantes"]) == 2 and detalhe["ficha"][0]["nome"] == "Peso"
    cat = {p["produto_id"]: p for p in client.get("/api/portal/catalogo").json()}
    assert cat[modelo["id"]]["variantes"] == 2 and cat[v1["id"]]["variante_de"] == modelo["id"]

    assert client.post("/api/portal/carrinho/itens", json={"quantidade": 1}).status_code == 422
    client.post("/api/portal/carrinho/itens", json={"produto_id": v1["id"], "quantidade": 3})
    client.post("/api/portal/carrinho/itens", json={"produto_id": v1["id"], "quantidade": 2})  # soma
    c = client.post("/api/portal/carrinho/itens", json={"descricao": "Luva de raspa", "unidade": "PAR", "quantidade": 10,
                                                        "valor_estimado": 12}).json()
    assert c["quantidade_itens"] == 2 and next(i for i in c["itens"] if i["produto_id"] == v1["id"])["quantidade"] == 5
    item_luva = next(i for i in c["itens"] if i["produto_id"] is None)
    c = client.put(f"/api/portal/carrinho/itens/{item_luva['id']}", json={"quantidade": 4}).json()
    assert next(i for i in c["itens"] if i["id"] == item_luva["id"])["quantidade"] == 4
    # o carrinho persiste entre sessões (nova consulta traz os mesmos itens)
    assert client.get("/api/portal/carrinho").json()["quantidade_itens"] == 2
    s = client.post("/api/portal/carrinho/finalizar", json={"titulo": "Materiais da obra", "justificativa": "Reposição para a obra do centro"})
    assert s.status_code == 201, s.text
    s = s.json()
    assert s["tipo"] == "COMPRA" and len(s["itens"]) == 2
    assert client.get("/api/portal/carrinho").json()["quantidade_itens"] == 0
    assert client.post("/api/portal/carrinho/finalizar", json={"titulo": "Vazio", "justificativa": "Não tem nada aqui"}).status_code == 422
