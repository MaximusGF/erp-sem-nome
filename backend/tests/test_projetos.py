"""Projetos e obras (Atlas ERP-0232 a ERP-0243): cadastro e ciclo do projeto, EAP com dependências e caminho
crítico, marcos, alocação semanal, apontamento de horas com aprovação segregada, despesas com título a pagar,
consumo de material com baixa no estoque, requisição de compra, medição com boletim e título a receber,
mudança de escopo com análise de impacto, riscos, entrega com termo de aceite, encerramento e importação."""
from datetime import date, timedelta

HOJE = date.today()
INICIO = HOJE - timedelta(days=10)
FIM = HOJE + timedelta(days=120)


# ---- auxiliares -----------------------------------------------------------------------------------------------

def _ok(r, status=200):
    assert r.status_code == status, r.text
    return r.json()


def _erro(r, trecho):
    assert r.status_code == 422, r.text
    detalhe = str(r.json()["detail"])
    assert trecho.lower() in detalhe.lower(), detalhe
    return detalhe


def _eu(client):
    return client.get("/api/auth/me").json()["usuario"]["id"]


def _segundo(client, email="gestor2@erp.local"):
    u = _ok(client.post("/api/usuarios", json={"nome": "Segundo Gestor", "email": email, "senha": "Teste@1234",
                                               "admin": True, "trocar_senha": False}), 201)
    token = client.post("/api/auth/login", data={"username": email, "password": "Teste@1234"}).json()["access_token"]
    return u["id"], {"Authorization": f"Bearer {token}"}


def _funcionarios(client):
    return {f["matricula"]: f["id"] for f in client.get("/api/folha/funcionarios").json()}


def _cliente(client):
    return client.get("/api/cadastros/parceiros?eh_cliente=true").json()[0]["id"]


def _fornecedor(client):
    return next(p["id"] for p in client.get("/api/cadastros/parceiros?eh_fornecedor=true").json()
                if p["cpf_cnpj"] == "12345678000195")


def _produto(client, codigo):
    return next(p["id"] for p in client.get("/api/cadastros/produtos").json() if p["codigo"] == codigo)


def _entrada(client, produto, local, quantidade, custo=10):
    """Entrada avulsa → conferência cega → armazenagem (estoque)."""
    ent = _ok(client.post("/api/estoque/entradas", json={
        "tipo_entrada": "AVULSA", "local_id": local, "documento_origem": "Saldo inicial",
        "linhas": [{"produto_id": produto, "quantidade": quantidade, "custo_unitario": custo}]}), 201)
    ent = _ok(client.post(f"/api/estoque/entradas/{ent['id']}/conferir"))
    conf = _ok(client.get(f"/api/estoque/conferencias/{ent['conferencia_id']}"))
    _ok(client.post(f"/api/estoque/conferencias/{conf['id']}/contagens", json={"contagens": [
        {"item_id": conf["itens"][0]["id"], "quantidade": quantidade}]}))
    _ok(client.post(f"/api/estoque/conferencias/{conf['id']}/finalizar"))
    _ok(client.post(f"/api/estoque/entradas/{ent['id']}/armazenar"))


def _cc(client, codigo="OBRA1"):
    return _ok(client.post("/api/contabil/centros-custo", json={"codigo": codigo, "descricao": f"Centro {codigo}"}),
               201)["id"]


def _corpo_projeto(client, **extra):
    func = _funcionarios(client)
    return {"codigo": "OB-001", "nome": "Loja Shopping Norte", "tipo_projeto": "OBRA", "cliente_id": _cliente(client),
            "patrocinador": "Diretoria de Expansão", "gerente_id": _eu(client), "objetivo": "Montar a loja",
            "data_inicio": str(INICIO), "fim_previsto": str(FIM), "local_execucao": "Shopping Norte, loja 12",
            "orcamento": 100000, "valor_contratado": 150000, "prioridade": "ALTA", "centro_custo_id": _cc(client),
            "equipe": [{"funcionario_id": func["0001"], "funcao": "Encarregado", "dedicacao_percentual": 50,
                        "inicio": str(INICIO)}]} | extra


def _atividade(client, projeto_id, codigo, custo, **extra):
    return _ok(client.post("/api/projetos/atividades", json={
        "projeto_id": projeto_id, "codigo": codigo, "descricao": f"Atividade {codigo}", "entregavel": f"Entrega {codigo}",
        "custo_previsto": custo, "inicio_previsto": str(INICIO), "fim_previsto": str(INICIO + timedelta(days=20))}
        | extra), 201)


def _em_andamento(client, **extra):
    p = _ok(client.post("/api/projetos/projetos", json=_corpo_projeto(client, **extra)), 201)
    a1 = _atividade(client, p["id"], "A1", 30000)
    _ok(client.post(f"/api/projetos/projetos/{p['id']}/iniciar"))
    return p, a1


# ---- ERP-0232/0233 cadastro, ciclo e portfólio -----------------------------------------------------------------

def test_cadastro_ciclo_e_portfolio(client):
    corpo = _corpo_projeto(client)
    _erro(client.post("/api/projetos/projetos", json=corpo | {"local_execucao": None}), "local de execução")
    _erro(client.post("/api/projetos/projetos", json=corpo | {"fim_previsto": str(INICIO - timedelta(days=1))}),
          "fim previsto anterior")
    p = _ok(client.post("/api/projetos/projetos", json=corpo), 201)
    assert p["status"] == "PLANEJAMENTO" and len(p["equipe"]) == 1 and p["gerente"]
    _erro(client.post("/api/projetos/projetos", json=corpo), "já existe projeto")
    _erro(client.post(f"/api/projetos/projetos/{p['id']}/iniciar"), "monte a eap")
    _atividade(client, p["id"], "A1", 40000)
    _erro(client.put(f"/api/projetos/projetos/{p['id']}", json=corpo | {"orcamento": 30000}), "ultrapassa o orçamento")
    p = _ok(client.post(f"/api/projetos/projetos/{p['id']}/iniciar"))
    assert p["status"] == "EM_ANDAMENTO"
    _erro(client.put(f"/api/projetos/projetos/{p['id']}", json=corpo | {"orcamento": 120000}), "mudança de escopo")
    p = _ok(client.post(f"/api/projetos/projetos/{p['id']}/suspender", json={"motivo": "Aguardando liberação"}))
    assert p["status"] == "SUSPENSO"
    p = _ok(client.post(f"/api/projetos/projetos/{p['id']}/retomar"))
    port = _ok(client.get("/api/projetos/portfolio"))
    linha = next(x for x in port["projetos"] if x["id"] == p["id"])
    assert port["projetos_ativos"] >= 1 and linha["orcamento"] == 100000 and linha["receita"] == 150000
    assert client.get("/api/projetos/projetos/999999").status_code == 404


# ---- ERP-0234/0235 EAP, cronograma e marcos ---------------------------------------------------------------------

def test_eap_dependencias_caminho_critico_e_marcos(client):
    p = _ok(client.post("/api/projetos/projetos", json=_corpo_projeto(client)), 201)
    a1 = _atividade(client, p["id"], "A1", 20000)
    a2 = _atividade(client, p["id"], "A2", 20000, inicio_previsto=str(INICIO + timedelta(days=21)),
                    fim_previsto=str(INICIO + timedelta(days=40)),
                    dependencias=[{"antecessora_id": a1["id"], "tipo": "FS"}])
    _erro(client.put(f"/api/projetos/atividades/{a1['id']}", json={
        "projeto_id": p["id"], "codigo": "A1", "descricao": "Atividade A1", "entregavel": "Entrega A1",
        "custo_previsto": 20000, "dependencias": [{"antecessora_id": a2["id"], "tipo": "FS"}]}), "ciclo")
    _erro(client.post("/api/projetos/atividades", json={
        "projeto_id": p["id"], "codigo": "A3", "descricao": "Antes da A1", "entregavel": "Entrega A3", "custo_previsto": 0,
        "inicio_previsto": str(INICIO + timedelta(days=5)), "fim_previsto": str(INICIO + timedelta(days=8)),
        "dependencias": [{"antecessora_id": a1["id"], "tipo": "FS"}]}), "anterior ao permitido")
    cron = _ok(client.get(f"/api/projetos/projetos/{p['id']}/cronograma"))
    assert cron["caminho_critico"] == ["A1", "A2"]
    marco = _ok(client.post("/api/projetos/marcos", json={
        "projeto_id": p["id"], "atividade_id": a1["id"], "descricao": "Fundação pronta",
        "data_alvo": str(INICIO + timedelta(days=20)), "criterio_aceite": "Laudo do engenheiro"}), 201)
    _ok(client.post(f"/api/projetos/projetos/{p['id']}/iniciar"))
    _erro(client.post(f"/api/projetos/atividades/{a2['id']}/iniciar", json={}), "antecessora a1")
    _erro(client.post(f"/api/projetos/marcos/{marco['id']}/atingir", json={"evidencia": "laudo.pdf"}),
          "ainda não foi concluída")
    _ok(client.post(f"/api/projetos/atividades/{a1['id']}/iniciar", json={"data": str(INICIO)}))
    a = _ok(client.post(f"/api/projetos/atividades/{a1['id']}/progresso", json={"percentual_concluido": 60}))
    assert a["percentual_concluido"] == 60
    _erro(client.post(f"/api/projetos/atividades/{a1['id']}/progresso", json={"percentual_concluido": 40}),
          "não regride")
    _ok(client.post(f"/api/projetos/atividades/{a1['id']}/concluir", json={"data": str(HOJE)}))
    m = _ok(client.post(f"/api/projetos/marcos/{marco['id']}/atingir", json={"evidencia": "laudo.pdf"}))
    assert m["status"] == "ATINGIDO"
    assert _ok(client.post(f"/api/projetos/atividades/{a2['id']}/iniciar", json={}))["status"] == "EM_EXECUCAO"


# ---- ERP-0236/0237 alocação e apontamento de horas ----------------------------------------------------------------

def test_alocacao_apontamento_aprovado_por_outro(client):
    _, h2 = _segundo(client)
    p, a1 = _em_andamento(client)
    func = _funcionarios(client)
    segunda = HOJE - timedelta(days=HOJE.weekday())
    corpo = {"projeto_id": p["id"], "atividade_id": a1["id"], "papel": "Encarregado", "funcionario_id": func["0001"],
             "horas_previstas": 40, "taxa_custo": 50, "semanas": [{"semana": str(segunda), "horas": 30}]}
    _erro(client.post("/api/projetos/alocacoes", json=corpo), "diferente das horas previstas")
    aloc = _ok(client.post("/api/projetos/alocacoes", json=corpo | {"semanas": [
        {"semana": str(segunda), "horas": 20}, {"semana": str(segunda + timedelta(days=7)), "horas": 20}]}), 201)
    assert _ok(client.post(f"/api/projetos/alocacoes/{aloc['id']}/confirmar"))["status"] == "CONFIRMADA"
    apt = {"projeto_id": p["id"], "atividade_id": a1["id"], "funcionario_id": func["0001"],
           "data_trabalho": str(HOJE), "horas_efetivas": 8, "atividade_executada": "Marcação do piso",
           "eventos": [{"horas": 5, "descricao": "Marcação"}, {"horas": 2, "descricao": "Limpeza"}]}
    _erro(client.post("/api/projetos/apontamentos", json=apt), "diferente das horas efetivas")
    _erro(client.post("/api/projetos/apontamentos", json=apt | {"funcionario_id": func["0002"], "eventos": []}),
          "não está na equipe")
    a = _ok(client.post("/api/projetos/apontamentos", json=apt | {"eventos": []}), 201)
    assert a["taxa_aprovada"] == 50 and a["valor"] == 400
    _ok(client.post(f"/api/projetos/apontamentos/{a['id']}/enviar"))
    _erro(client.post(f"/api/projetos/apontamentos/{a['id']}/aprovar"), "aprovação segregada")
    a = _ok(client.post(f"/api/projetos/apontamentos/{a['id']}/aprovar", headers=h2))
    assert a["status"] == "APROVADO"
    custos = _ok(client.get(f"/api/projetos/projetos/{p['id']}/custos"))
    mao = next(c for c in custos["categorias"] if c["categoria"] == "MAO_DE_OBRA")
    assert mao["realizado"] == 400 and custos["horas_aprovadas"] == 8


# ---- ERP-0238 despesas, consumo de material e requisição de compra -------------------------------------------------

def test_despesa_titulo_consumo_e_requisicao(client):
    _, h2 = _segundo(client)
    p, a1 = _em_andamento(client)
    forn = _fornecedor(client)
    desp = {"projeto_id": p["id"], "atividade_id": a1["id"], "origem": "Locação de andaime", "categoria": "SERVICO",
            "data_competencia": str(HOJE), "itens": [{"documento": "NF 120", "tipo": "SERVICO", "valor": 2500}]}
    _erro(client.post("/api/projetos/despesas", json=desp), "fornecedor é obrigatório")
    d = _ok(client.post("/api/projetos/despesas", json=desp | {"fornecedor_id": forn, "documento_fiscal": "NF 120"}), 201)
    _erro(client.post(f"/api/projetos/despesas/{d['id']}/aprovar"), "aprovação segregada")
    d = _ok(client.post(f"/api/projetos/despesas/{d['id']}/aprovar", headers=h2))
    assert d["status"] == "APROVADA" and d["valor_comprometido"] == 2500
    d = _ok(client.post(f"/api/projetos/despesas/{d['id']}/lancar"))
    assert d["status"] == "LANCADA" and d["titulo_id"]
    titulo = _ok(client.get(f"/api/financeiro/titulos/{d['titulo_id']}"))
    assert titulo["tipo"] == "PAGAR" and titulo["valor"] == 2500

    produto = _produto(client, "1001")
    local = next(l["id"] for l in client.get("/api/estoque/locais").json() if l["codigo"] == "01")
    _entrada(client, produto, local, 20)
    cons = {"projeto_id": p["id"], "atividade_id": a1["id"], "local_id": local, "data": str(HOJE),
            "responsavel": "Mestre de obras", "linhas": [{"produto_id": produto, "quantidade": 999999}]}
    c = _ok(client.post("/api/projetos/consumos", json=cons), 201)
    _erro(client.post(f"/api/projetos/consumos/{c['id']}/baixar"), "estoque insuficiente")
    _ok(client.post(f"/api/projetos/consumos/{c['id']}/cancelar", json={"motivo": "Quantidade errada"}))
    c = _ok(client.post("/api/projetos/consumos", json=cons | {"linhas": [{"produto_id": produto, "quantidade": 1}]}), 201)
    c = _ok(client.post(f"/api/projetos/consumos/{c['id']}/baixar"))
    assert c["status"] == "BAIXADO" and c["valor_total"] > 0

    _erro(client.post(f"/api/projetos/projetos/{p['id']}/requisicoes", json={
        "justificativa": "Material elétrico", "itens": [{"descricao": "Cabo", "quantidade": 1, "valor_estimado": 999999}]}),
        "ultrapassa o saldo do orçamento")
    r = _ok(client.post(f"/api/projetos/projetos/{p['id']}/requisicoes", json={
        "atividade_id": a1["id"], "justificativa": "Material elétrico",
        "itens": [{"descricao": "Cabo 2,5mm", "unidade": "M", "quantidade": 100, "valor_estimado": 3}]}), 201)
    assert r["requisicao_id"] and r["valor_estimado"] == 300
    assert len(_ok(client.get(f"/api/projetos/projetos/{p['id']}/requisicoes"))) == 1


# ---- ERP-0239 medição com boletim e faturamento --------------------------------------------------------------------

def test_medicao_fiscal_boletim_e_titulo_a_receber(client):
    segundo_id, h2 = _segundo(client)
    p, a1 = _em_andamento(client)
    med = {"projeto_id": p["id"], "atividade_id": a1["id"], "periodo_inicio": str(INICIO), "periodo_fim": str(HOJE),
           "percentual_fisico_medido": 30, "fiscal_responsavel_id": segundo_id,
           "itens": [{"servico": "Alvenaria", "unidade": "M2", "qtd_contratada": 500, "qtd_medida": 150,
                      "preco_unitario": 100}]}
    _erro(client.post("/api/projetos/medicoes", json=med | {"itens": [med["itens"][0] | {"qtd_medida": 600}]}),
          "alvenaria")
    m = _ok(client.post("/api/projetos/medicoes", json=med), 201)
    assert m["valor_medicao"] == 15000
    _erro(client.post(f"/api/projetos/medicoes/{m['id']}/enviar"), "evidência")
    _ok(client.put(f"/api/projetos/medicoes/{m['id']}", json=med | {"evidencia": "diario-obra-sem1.pdf"}))
    _ok(client.post(f"/api/projetos/medicoes/{m['id']}/enviar"))
    _erro(client.post(f"/api/projetos/medicoes/{m['id']}/aprovar"), "fiscal responsável")
    m = _ok(client.post(f"/api/projetos/medicoes/{m['id']}/aprovar", headers=h2))
    assert m["status"] == "APROVADA"
    m = _ok(client.post(f"/api/projetos/medicoes/{m['id']}/faturar", json={}))
    assert m["status"] == "FATURADA" and m["titulo_id"]
    assert _ok(client.get(f"/api/financeiro/titulos/{m['titulo_id']}"))["tipo"] == "RECEBER"
    b = _ok(client.get(f"/api/projetos/medicoes/{m['id']}/boletim"))
    assert b["itens"][0]["saldo"] == 350 and b["saldo_contrato"] == 135000
    _erro(client.post("/api/projetos/medicoes", json=med | {"percentual_fisico_medido": 20}), "não pode regredir")


# ---- ERP-0240/0241 mudança de escopo e riscos --------------------------------------------------------------------

def test_mudanca_de_escopo_e_riscos(client):
    segundo_id, h2 = _segundo(client)
    p, a1 = _em_andamento(client)
    mud = {"projeto_id": p["id"], "solicitante": "Cliente", "descricao": "Incluir mezanino",
           "justificativa": "Pedido do lojista", "itens": [{"entregavel": "Mezanino", "atividade_id": a1["id"],
                                                             "custo_delta": 20000, "prazo_delta": 15}]}
    m = _ok(client.post("/api/projetos/mudancas", json=mud), 201)
    assert m["analise"]["orcamento_novo"] == 120000 and m["analise"]["pode_aprovar"]
    _ok(client.post(f"/api/projetos/mudancas/{m['id']}/submeter"))
    _erro(client.post(f"/api/projetos/mudancas/{m['id']}/aprovar", headers=h2), "aprovação do patrocinador")
    _ok(client.post(f"/api/projetos/mudancas/{m['id']}/reprovar", json={"motivo": "Falta patrocinador"}))
    m = _ok(client.post("/api/projetos/mudancas", json=mud | {"aprovacao_patrocinador": "Diretor, e-mail de 10/10"}), 201)
    _ok(client.post(f"/api/projetos/mudancas/{m['id']}/submeter"))
    _erro(client.post(f"/api/projetos/mudancas/{m['id']}/aprovar"), "aprovação segregada")
    m = _ok(client.post(f"/api/projetos/mudancas/{m['id']}/aprovar", headers=h2))
    assert m["status"] == "APROVADA"
    proj = _ok(client.get(f"/api/projetos/projetos/{p['id']}"))
    assert proj["orcamento"] == 120000 and proj["fim_previsto"] == str(FIM + timedelta(days=15))

    risco = {"projeto_id": p["id"], "titulo": "Atraso do fornecedor de vidros", "categoria": "FORNECEDOR",
             "probabilidade": 4, "impacto": 5, "responsavel_id": segundo_id, "plano_resposta": "Segundo fornecedor",
             "prazo_acao": str(HOJE + timedelta(days=10))}
    r = _ok(client.post("/api/projetos/riscos", json=risco), 201)
    assert r["exposicao"] == 20 and r["alto"]
    _erro(client.post(f"/api/projetos/riscos/{r['id']}/tratar"), "ao menos uma ação")
    r = _ok(client.put(f"/api/projetos/riscos/{r['id']}", json=risco | {"planos": [
        {"acao": "Cotar segundo fornecedor", "responsavel_id": segundo_id, "prazo": str(HOJE + timedelta(days=5))}]}))
    r = _ok(client.post(f"/api/projetos/riscos/{r['id']}/tratar"))
    _erro(client.post(f"/api/projetos/riscos/{r['id']}/mitigar", json={"motivo": "Contratado"}), "ações do plano em aberto")
    _erro(client.put(f"/api/projetos/riscos/{r['id']}", json=risco | {"planos": [
        {"acao": "Cotar segundo fornecedor", "responsavel_id": segundo_id, "prazo": str(HOJE), "concluido": True}]}),
        "exige evidência")
    _ok(client.put(f"/api/projetos/riscos/{r['id']}", json=risco | {"planos": [
        {"acao": "Cotar segundo fornecedor", "responsavel_id": segundo_id, "prazo": str(HOJE), "concluido": True,
         "evidencia": "cotacao-vidros.pdf"}]}))
    assert _ok(client.post(f"/api/projetos/riscos/{r['id']}/mitigar", json={"motivo": "Contratado"}))["status"] == "MITIGADO"


# ---- ERP-0242/0243 entrega, aceite e encerramento ------------------------------------------------------------------

def test_entrega_aceite_e_encerramento(client):
    segundo_id, h2 = _segundo(client)
    p, a1 = _em_andamento(client)
    ent = {"projeto_id": p["id"], "atividade_id": a1["id"], "entregavel": "Loja montada", "versao": "1",
           "data_entrega": str(HOJE), "responsavel_entrega_id": _eu(client), "aceitador": "Lojista",
           "criterio_aceite": "Vistoria sem pendências",
           "checkpoints": [{"criterio": "Elétrica", "evidencia": "laudo-eletrica.pdf"},
                           {"criterio": "Acabamento", "evidencia": "fotos.zip"}]}
    e = _ok(client.post("/api/projetos/entregas", json=ent), 201)
    e = _ok(client.post(f"/api/projetos/entregas/{e['id']}/registrar"))
    cps = e["checkpoints"]
    _erro(client.post(f"/api/projetos/entregas/{e['id']}/aceitar", json={"resultados": [
        {"id": c["id"], "resultado": "CONFORME"} for c in cps]}), "termo de entrega assinado")
    _erro(client.post(f"/api/projetos/entregas/{e['id']}/aceitar", json={"termo_assinado": "termo-1.pdf", "resultados": [
        {"id": cps[0]["id"], "resultado": "CONFORME"}, {"id": cps[1]["id"], "resultado": "NAO_CONFORME"}]}),
        "aceite só com ressalva")
    e = _ok(client.post(f"/api/projetos/entregas/{e['id']}/aceitar", json={
        "termo_assinado": "termo-1.pdf", "com_ressalva": True, "pendencias": "Rejunte do piso",
        "resultados": [{"id": cps[0]["id"], "resultado": "CONFORME"}, {"id": cps[1]["id"], "resultado": "NAO_CONFORME"}]}))
    assert e["status"] == "ACEITA_COM_RESSALVA"
    assert "ACEITO COM RESSALVAS" in _ok(client.get(f"/api/projetos/entregas/{e['id']}/termo"))["texto"]

    enc = {"projeto_id": p["id"], "pendencias": "Nenhuma", "termo_encerramento": "termo-encerramento.pdf",
           "data_encerramento": str(HOJE), "resultados_entregues": "Loja inaugurada", "aprovador_id": _eu(client),
           "licoes": [{"tema": "Fornecedores", "ocorrencia": "Atraso de vidros", "acao_futura": "Dois fornecedores"}]}
    _erro(client.post("/api/projetos/encerramentos", json=enc), "outro usuário")
    x = _ok(client.post("/api/projetos/encerramentos", json=enc | {"aprovador_id": segundo_id}), 201)
    _ok(client.post(f"/api/projetos/encerramentos/{x['id']}/submeter"))
    _erro(client.post(f"/api/projetos/encerramentos/{x['id']}/aprovar", headers=h2), "atividade(s) da eap em aberto")
    _ok(client.post(f"/api/projetos/atividades/{a1['id']}/iniciar", json={"data": str(INICIO)}))
    _ok(client.post(f"/api/projetos/atividades/{a1['id']}/concluir", json={"data": str(HOJE)}))
    _erro(client.post(f"/api/projetos/encerramentos/{x['id']}/aprovar"), "aprovador designado")
    x = _ok(client.post(f"/api/projetos/encerramentos/{x['id']}/aprovar", headers=h2))
    assert x["status"] == "APROVADO" and x["status_projeto"] == "ENCERRADO"


# ---- importação de projetos e EAP ----------------------------------------------------------------------------------

def test_importacao_simulada_e_efetiva(client):
    email = client.get("/api/auth/me").json()["usuario"]["email"]
    csv = ("codigo;nome;tipo_projeto;patrocinador;gerente_email;objetivo;data_inicio;fim_previsto;orcamento;area_solicitante\n"
           f"IMP-1;Implantação ERP;IMPLANTACAO;Diretoria;{email};Implantar;{INICIO};{FIM};50000;TI\n"
           f"IMP-2;Sem fim;IMPLANTACAO;Diretoria;{email};Implantar;{INICIO};{INICIO - timedelta(days=1)};50000;TI\n")
    log = _ok(client.post("/api/projetos/importacoes", json={"entidade": "PROJETOS", "conteudo": csv}), 201)
    assert log["simulacao"] and log["criadas"] == 1 and log["rejeitadas"] == 1
    assert not [x for x in client.get("/api/projetos/projetos").json() if x["codigo"] == "IMP-1"]
    _ok(client.post("/api/projetos/importacoes", json={"entidade": "PROJETOS", "conteudo": csv, "simular": False}), 201)
    assert [x for x in client.get("/api/projetos/projetos").json() if x["codigo"] == "IMP-1"]
    _erro(client.post("/api/projetos/importacoes", json={"entidade": "PROJETOS", "conteudo": "a;b\n1;2\n"}), "colunas")
