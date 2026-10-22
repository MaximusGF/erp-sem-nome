"""Portal do solicitante: da necessidade do colaborador até o pagamento, com a linha do tempo."""
from datetime import date, timedelta

HOJE = date.today()
PRECISA = HOJE + timedelta(days=15)


def _filial(client):
    return client.get("/api/filiais").json()[0]


def _produto(client):
    return client.get("/api/cadastros/produtos").json()[0]


def _fornecedor(client):
    return client.get("/api/cadastros/parceiros?eh_fornecedor=true").json()[0]


def _natureza(client, tipo="DESPESA"):
    return next(n for n in client.get("/api/cadastros/naturezas").json() if n["tipo"] == tipo)


def _processo(client, codigo, aprovador_id, valor_minimo=0):
    r = client.post("/api/workflow/processos", json={
        "codigo": codigo, "descricao": f"Fluxo {codigo}", "entidade": "SOLICITACAO",
        "niveis": [{"sequencia": 1, "descricao": "Gestor", "aprovador_id": aprovador_id,
                    "valor_minimo": valor_minimo}]})
    assert r.status_code == 201, r.text
    return r.json()


def _gestor(client):
    perfil = client.post("/api/perfis", json={
        "sistema": "GLOBAIS", "codigo": "GESTOR", "nome": "Gestor aprovador",
        "permissoes": [{"recurso": "WKF_TAREFAS", "acoes": ["consultar", "aprovar"]}]}).json()
    usuario = client.post("/api/usuarios", json={"nome": "Gestor Portal", "email": "gestor@erp.local",
                                                 "senha": "Teste@1234", "admin": False,
                                                 "trocar_senha": False}).json()
    client.put(f"/api/usuarios/{usuario['id']}/acessos", json={
        "acessos": [{"coligada_id": 1, "sistema": "GLOBAIS", "perfil_id": perfil["id"],
                     "supervisor": False}], "filiais": []})
    token = client.post("/api/auth/login", data={"username": "gestor@erp.local",
                                                 "password": "Teste@1234"}).json()["access_token"]
    return usuario, {"Authorization": f"Bearer {token}"}


def _solicitacao_compra(client, **extra):
    produto = _produto(client)
    corpo = {
        "tipo": "COMPRA", "titulo": "Cadeiras para o escritório",
        "justificativa": "Cadeiras atuais quebradas, risco ergonômico para a equipe",
        "data_necessidade": str(PRECISA), "endereco_entrega": "Matriz, recepção",
        "itens": [{"produto_id": produto["id"], "quantidade": 4, "valor_estimado": 450,
                   "marca_preferida": "Qualquer", "observacao": "Com regulagem de altura"}]}
    corpo.update(extra)
    r = client.post("/api/portal/solicitacoes", json=corpo)
    assert r.status_code == 201, r.text
    return r.json()


def test_rascunho_valida_item_sem_produto_nem_descricao(client):
    r = client.post("/api/portal/solicitacoes", json={
        "tipo": "COMPRA", "titulo": "Material diverso", "justificativa": "Necessidade do setor operacional",
        "itens": [{"quantidade": 1}]})
    assert r.status_code == 422 and "descreva o item" in r.text.lower()


def test_envio_consulta_estoque_e_identifica_alcada(client):
    gestor, _ = _gestor(client)
    _processo(client, "SOLICITACAO_COMPRA", gestor["id"])
    s = _solicitacao_compra(client)
    assert s["estado"] == "RASCUNHO" and s["valor_estimado"] == 1800

    r = client.post(f"/api/portal/solicitacoes/{s['id']}/enviar")
    assert r.status_code == 200, r.text
    resultado = r.json()
    assert resultado["estado"] == "EM_APROVACAO"
    assert resultado["estoque"][0]["quantidade_solicitada"] == 4
    assert "saldo_disponivel" in resultado["estoque"][0]
    assert resultado["alcadas"][0]["etapa"] == "Gestor"
    assert resultado["solicitacao"]["itens"][0]["saldo_disponivel"] is not None


def test_urgencia_exige_motivo_e_justificativa_minima(client):
    s = _solicitacao_compra(client, prioridade="URGENTE")
    r = client.post(f"/api/portal/solicitacoes/{s['id']}/enviar")
    assert r.status_code == 422 and "motivo da urgência" in r.json()["detail"]

    client.put(f"/api/portal/solicitacoes/{s['id']}", json={
        "tipo": "COMPRA", "titulo": s["titulo"], "justificativa": "Parada de produção iminente no setor",
        "prioridade": "URGENTE", "motivo_urgencia": "Equipamento parado desde ontem",
        "data_necessidade": str(HOJE + timedelta(days=2)),
        "itens": [{"produto_id": _produto(client)["id"], "quantidade": 1, "valor_estimado": 100}]})
    assert client.post(f"/api/portal/solicitacoes/{s['id']}/enviar").status_code == 200


def test_jornada_completa_de_compra_com_timeline(client):
    gestor, h_gestor = _gestor(client)
    _processo(client, "SOLICITACAO_COMPRA", gestor["id"])
    s = _solicitacao_compra(client)
    client.post(f"/api/portal/solicitacoes/{s['id']}/enviar")

    # o gestor aprova na central de tarefas
    tarefas = client.get("/api/workflow/tarefas", headers=h_gestor).json()
    nossa = next(t for t in tarefas if t["documento_tipo"] == "SOLICITACAO"
                 and t["documento_id"] == s["id"])
    assert nossa["valor"] == 1800
    client.post(f"/api/workflow/tarefas/{nossa['tarefa_id']}/decidir",
                json={"decisao": "APROVAR", "comentario": "Aprovado, prioridade normal"}, headers=h_gestor)

    detalhe = client.get(f"/api/portal/solicitacoes/{s['id']}").json()
    assert detalhe["estado"] == "APROVADA"

    # aprovada, vira requisição de compra
    req = client.post(f"/api/portal/solicitacoes/{s['id']}/gerar-requisicao").json()
    assert req["valor_estimado"] == 1800
    detalhe = client.get(f"/api/portal/solicitacoes/{s['id']}").json()
    assert detalhe["estado"] == "EM_COMPRAS" and detalhe["requisicao_id"] == req["requisicao_id"]
    r = client.post(f"/api/portal/solicitacoes/{s['id']}/gerar-requisicao")
    assert r.status_code == 422 and "já gerou a requisição" in r.json()["detail"]

    # o solicitante acompanha sem abrir o módulo de compras
    acompanhamento = client.get(f"/api/portal/solicitacoes/{s['id']}/acompanhamento").json()
    etapas = [e["etapa"] for e in acompanhamento["timeline"]]
    assert "Solicitação registrada" in etapas
    assert any(e.startswith("Aprovação · Gestor") for e in etapas)
    assert any(e.startswith("Requisição") for e in etapas)

    # recebimento parcial: divergência exige observação
    r = client.post(f"/api/portal/solicitacoes/{s['id']}/recebimento", json={
        "item": 1, "quantidade_entregue": 2, "quantidade_aceita": 1, "quantidade_avariada": 1})
    assert r.status_code == 422 and "Divergência exige observação" in r.json()["detail"]

    recebido = client.post(f"/api/portal/solicitacoes/{s['id']}/recebimento", json={
        "item": 1, "quantidade_entregue": 2, "quantidade_aceita": 1, "quantidade_avariada": 1,
        "observacao_divergencia": "Uma cadeira chegou com o pistão amassado",
        "evidencia": "foto-recebimento-01.jpg"}).json()
    assert recebido["resultado"] == "DIVERGENTE"
    assert recebido["solicitacao"]["estado"] == "RECEBIDA"
    assert recebido["solicitacao"]["itens"][0]["quantidade_recebida"] == 2
    assert recebido["solicitacao"]["itens"][0]["quantidade_avariada"] == 1

    # entrega acima do pendente é recusada
    r = client.post(f"/api/portal/solicitacoes/{s['id']}/recebimento", json={
        "item": 1, "quantidade_entregue": 5, "quantidade_aceita": 5})
    assert r.status_code == 422 and "maior que o pendente" in r.json()["detail"]


def test_reprovacao_do_gestor_para_a_solicitacao(client):
    gestor, h_gestor = _gestor(client)
    _processo(client, "SOLICITACAO_COMPRA", gestor["id"])
    s = _solicitacao_compra(client)
    client.post(f"/api/portal/solicitacoes/{s['id']}/enviar")
    tarefa = next(t for t in client.get("/api/workflow/tarefas", headers=h_gestor).json()
                  if t["documento_id"] == s["id"])
    client.post(f"/api/workflow/tarefas/{tarefa['tarefa_id']}/decidir",
                json={"decisao": "REJEITAR", "comentario": "Sem orçamento neste trimestre"},
                headers=h_gestor)
    detalhe = client.get(f"/api/portal/solicitacoes/{s['id']}").json()
    assert detalhe["estado"] == "REPROVADA" and detalhe["motivo_recusa"] == "Sem orçamento neste trimestre"
    r = client.post(f"/api/portal/solicitacoes/{s['id']}/gerar-requisicao")
    assert r.status_code == 422 and "só uma aprovada gera requisição" in r.json()["detail"]


def test_devolucao_permite_corrigir_e_reenviar(client):
    gestor, h_gestor = _gestor(client)
    _processo(client, "SOLICITACAO_COMPRA", gestor["id"])
    s = _solicitacao_compra(client)
    client.post(f"/api/portal/solicitacoes/{s['id']}/enviar")
    tarefa = next(t for t in client.get("/api/workflow/tarefas", headers=h_gestor).json()
                  if t["documento_id"] == s["id"])
    client.post(f"/api/workflow/tarefas/{tarefa['tarefa_id']}/decidir",
                json={"decisao": "DEVOLVER", "comentario": "Inclua o orçamento do fornecedor"},
                headers=h_gestor)
    detalhe = client.get(f"/api/portal/solicitacoes/{s['id']}").json()
    assert detalhe["estado"] == "DEVOLVIDA"

    corrigida = client.put(f"/api/portal/solicitacoes/{s['id']}", json={
        "tipo": "COMPRA", "titulo": s["titulo"],
        "justificativa": "Cadeiras quebradas; segue orçamento anexo do fornecedor homologado",
        "data_necessidade": str(PRECISA), "observacao": "Orçamento anexado",
        "itens": [{"produto_id": _produto(client)["id"], "quantidade": 4, "valor_estimado": 450}]})
    assert corrigida.status_code == 200
    assert client.post(f"/api/portal/solicitacoes/{s['id']}/enviar").json()["estado"] == "EM_APROVACAO"


def test_atendimento_pelo_estoque_encerra_sem_compra(client):
    produto = _produto(client)
    local = client.get("/api/estoque/locais").json()[0]
    tipo_entrada = next(t for t in client.get("/api/movimentos/tipos").json() if t["codigo"] == "3.1.01")
    r = client.post("/api/movimentos", json={
        "tipo_id": tipo_entrada["id"], "local_destino_id": local["id"],
        "itens": [{"produto_id": produto["id"], "quantidade": 10, "preco_unitario": 100}]})
    assert r.status_code == 201, r.text
    assert client.post(f"/api/movimentos/{r.json()['id']}/concluir").status_code in (200, 201)

    s = _solicitacao_compra(client, itens=[{"produto_id": produto["id"], "quantidade": 2,
                                            "valor_estimado": 100}])
    client.post(f"/api/portal/solicitacoes/{s['id']}/enviar")  # sem processo cadastrado: aprovada direto
    detalhe = client.get(f"/api/portal/solicitacoes/{s['id']}").json()
    assert detalhe["estado"] == "APROVADA"

    atendida = client.post(f"/api/portal/solicitacoes/{s['id']}/atender-estoque?local_id={local['id']}")
    assert atendida.status_code == 200, atendida.text
    assert atendida.json()["estado"] == "ATENDIDA"
    assert atendida.json()["atendida_por_estoque"] is True
    assert atendida.json()["itens"][0]["quantidade_aceita"] == 2


def test_solicitacao_de_pagamento_gera_titulo_a_pagar(client):
    natureza = _natureza(client)
    fornecedor = _fornecedor(client)
    r = client.post("/api/portal/solicitacoes", json={
        "tipo": "PAGAMENTO", "titulo": "Fatura de telefonia móvel",
        "justificativa": "Fatura mensal do plano corporativo, vencimento próximo",
        "natureza_id": natureza["id"], "fornecedor_sugerido_id": fornecedor["id"],
        "documento_numero": "FAT-55521", "vencimento": str(HOJE + timedelta(days=10)),
        "valor_estimado": 1280.45, "comprovante": "fatura-telefonia.pdf"})
    assert r.status_code == 201, r.text
    s = r.json()
    enviada = client.post(f"/api/portal/solicitacoes/{s['id']}/enviar").json()
    assert enviada["estado"] == "APROVADA"  # sem processo configurado para o tipo

    titulo = client.post(f"/api/portal/solicitacoes/{s['id']}/gerar-titulo", json={}).json()
    assert titulo["numero"] == "FAT-55521" and titulo["valor"] == 1280.45
    detalhe = client.get(f"/api/portal/solicitacoes/{s['id']}").json()
    assert detalhe["estado"] == "EM_FINANCEIRO" and detalhe["titulo_financeiro_id"] == titulo["titulo_id"]

    # o título existe no contas a pagar e aparece na linha do tempo do solicitante
    titulos = client.get("/api/financeiro/titulos?tipo=PAGAR").json()
    assert any(t["numero"] == "FAT-55521" for t in titulos)
    timeline = client.get(f"/api/portal/solicitacoes/{s['id']}/acompanhamento").json()["timeline"]
    assert any(e["etapa"].startswith("Título") for e in timeline)


def test_pagamento_e_reembolso_exigem_comprovante_e_natureza(client):
    natureza = _natureza(client)
    s = client.post("/api/portal/solicitacoes", json={
        "tipo": "REEMBOLSO", "titulo": "Táxi para visita técnica",
        "justificativa": "Deslocamento para atendimento emergencial no cliente",
        "natureza_id": natureza["id"], "valor_estimado": 85.90,
        "data_ocorrencia": str(HOJE)}).json()
    r = client.post(f"/api/portal/solicitacoes/{s['id']}/enviar")
    assert r.status_code == 422 and "comprovante" in r.json()["detail"]

    s2 = client.post("/api/portal/solicitacoes", json={
        "tipo": "DESPESA", "titulo": "Material de limpeza",
        "justificativa": "Reposição mensal do estoque de limpeza da filial",
        "valor_estimado": 300}).json()
    r = client.post(f"/api/portal/solicitacoes/{s2['id']}/enviar")
    assert r.status_code == 422 and "natureza financeira" in r.json()["detail"]


def test_rateio_deve_somar_cem_por_cento(client):
    centros = client.get("/api/contabil/centros-custo").json()
    if len(centros) < 2:
        return
    r = client.post("/api/portal/solicitacoes", json={
        "tipo": "DESPESA", "titulo": "Rateio errado", "justificativa": "Teste de rateio inconsistente",
        "valor_estimado": 100, "natureza_id": _natureza(client)["id"],
        "rateios": [{"centro_custo_id": centros[0]["id"], "percentual": 40},
                    {"centro_custo_id": centros[1]["id"], "percentual": 40}]})
    assert r.status_code == 422 and "somar 100%" in r.text


def test_painel_e_catalogo_do_colaborador(client):
    s = _solicitacao_compra(client)
    client.post(f"/api/portal/solicitacoes/{s['id']}/enviar")
    painel = client.get("/api/portal/painel").json()
    assert painel["total"] >= 1 and painel["ultimas"][0]["numero"] == s["numero"]

    catalogo = client.get("/api/portal/catalogo?limite=5").json()
    assert catalogo and "saldo_disponivel" in catalogo[0] and "preco_referencia" in catalogo[0]


def test_cancelamento_so_antes_de_gerar_documento(client):
    s = _solicitacao_compra(client)
    cancelada = client.post(f"/api/portal/solicitacoes/{s['id']}/cancelar",
                            json={"motivo": "Necessidade resolvida internamente"}).json()
    assert cancelada["estado"] == "CANCELADA"

    s2 = _solicitacao_compra(client)
    client.post(f"/api/portal/solicitacoes/{s2['id']}/enviar")
    client.post(f"/api/portal/solicitacoes/{s2['id']}/gerar-requisicao")
    r = client.post(f"/api/portal/solicitacoes/{s2['id']}/cancelar", json={"motivo": "Mudança de planos"})
    assert r.status_code == 422 and "já gerou documento" in r.json()["detail"]
