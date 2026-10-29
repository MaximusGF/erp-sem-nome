"""Comercial, CRM e vendas: leads, oportunidades (kanban), carteira, orçamento interno com versões, política de
descontos com alçada, simulador de margem, reserva com prazo, separação, faturamento agrupado, expedição (carga e
romaneio), trocas, contratos (reajuste e renovação), garantia por item, metas, comissões, catálogo B2B e RevOps."""
from datetime import date, timedelta

from tests.test_nfe import _id

API = "/api/crm"
HOJE = date.today()


def _cliente(client, nome="Construtora Alfa Ltda"):
    return _id(client, "/api/cadastros/parceiros", "nome", nome)


def _produto(client, codigo="1001"):
    return _id(client, "/api/cadastros/produtos", "codigo", codigo)


def _cond(client, codigo="003"):
    return _id(client, "/api/cadastros/condicoes-pagamento", "codigo", codigo)


def _vendedor(client):
    return _id(client, "/api/cadastros/vendedores", "nome", "João Vendedor")


def _local(client, codigo="01"):
    return _id(client, "/api/estoque/locais", "codigo", codigo)


def _estoque(client, codigo="1001", quantidade=100):
    tipo = _id(client, "/api/movimentos/tipos", "codigo", "3.1.01")
    mov = client.post("/api/movimentos", json={"tipo_id": tipo, "itens": [
        {"produto_id": _produto(client, codigo), "quantidade": quantidade, "preco_unitario": 30}]}).json()
    assert client.post(f"/api/movimentos/{mov['id']}/concluir").status_code == 200


def _pedido(client, quantidade=10, cliente=None, cond="003", codigo="1001", aprovar=True, vendedor=True):
    corpo = {"tipo_id": _id(client, "/api/movimentos/tipos", "codigo", "2.1.01"),
             "parceiro_id": cliente or _cliente(client), "condicao_pagamento_id": _cond(client, cond),
             "itens": [{"produto_id": _produto(client, codigo), "quantidade": quantidade, "preco_unitario": 42.90}]}
    if vendedor:
        corpo["vendedor_id"] = _vendedor(client)
    r = client.post("/api/movimentos", json=corpo)
    assert r.status_code == 201, r.text
    if aprovar:
        assert client.post(f"/api/movimentos/{r.json()['id']}/aprovar").status_code == 200
    return r.json()


def _nota(client, quantidade=10):
    pedido = _pedido(client, quantidade)
    r = client.post(f"/api/movimentos/{pedido['id']}/faturar")
    assert r.status_code == 201, r.text
    return r.json()


# ---- canais e equipes ----------------------------------------------------------------------------------------

def test_equipes_e_canais(client):
    canal = client.post(f"{API}/canais", json={"codigo": "loja", "nome": "Loja Jardins", "tipo": "LOJA"})
    assert canal.status_code == 201 and canal.json()["codigo"] == "LOJA"
    vend = _vendedor(client)
    r = client.post(f"{API}/equipes", json={"codigo": "SP1", "nome": "Equipe SP", "canal_id": canal.json()["id"],
                                            "membros": [{"vendedor_id": vend, "papel": "LIDER"}]})
    assert r.status_code == 201 and r.json()["membros"][0]["vendedor"] == "João Vendedor"
    r = client.post(f"{API}/equipes", json={"codigo": "SP2", "nome": "Equipe SP 2", "membros": [{"vendedor_id": vend}]})
    assert r.status_code == 422 and "já está na equipe SP1" in r.json()["detail"]


# ---- leads (ERP-0181) ------------------------------------------------------------------------------------------

def test_lead_qualifica_e_vira_oportunidade(client):
    r = client.post(f"{API}/leads", json={"nome": "Ana Souza", "empresa": "Studio Ana", "email": "Ana@Studio.com",
                                          "origem": "ARQUITETO", "interesse": "Revestimento da cozinha",
                                          "valor_estimado": 18000})
    assert r.status_code == 201, r.text
    lead = r.json()
    assert lead["estado"] == "NOVO" and lead["email"] == "ana@studio.com" and lead["pontuacao"] > 0
    r = client.post(f"{API}/leads/{lead['id']}/qualificar")
    assert r.status_code == 422 and "contato realizado" in r.json()["detail"]
    r = client.post(f"{API}/leads/{lead['id']}/atividades", json={
        "tipo": "LIGACAO", "assunto": "Primeiro contato", "data_realizada": str(HOJE), "resultado": "Pediu visita"})
    assert r.status_code == 201
    assert client.get(f"{API}/leads/{lead['id']}").json()["estado"] == "EM_QUALIFICACAO"
    assert client.post(f"{API}/leads/{lead['id']}/qualificar").json()["estado"] == "QUALIFICADO"
    r = client.post(f"{API}/leads/{lead['id']}/converter", json={})
    assert r.status_code == 422 and "Informe o cliente" in r.json()["detail"]
    r = client.post(f"{API}/leads/{lead['id']}/converter", json={"cliente_id": _cliente(client)})
    assert r.status_code == 201, r.text
    op = r.json()
    assert op["lead_id"] == lead["id"] and float(op["valor_estimado"]) == 18000
    detalhe = client.get(f"{API}/leads/{lead['id']}").json()
    assert detalhe["estado"] == "CONVERTIDO" and detalhe["oportunidade_id"] == op["id"]
    assert [e["acao"] for e in detalhe["eventos"]] == ["CRIAR", "CONTATO", "QUALIFICAR", "CONVERTER"]


def test_lead_duplicado_e_recusado(client):
    assert client.post(f"{API}/leads", json={"nome": "Carlos", "email": "c@x.com.br"}).status_code == 201
    r = client.post(f"{API}/leads", json={"nome": "Carlos Silva", "email": "C@X.com.br"})
    assert r.status_code == 422 and "aberto com este e-mail" in r.json()["detail"]
    r = client.post(f"{API}/leads", json={"nome": "Sem contato"})
    assert r.status_code == 422 and "e-mail ou telefone" in r.json()["detail"]


# ---- oportunidades em kanban (ERP-0182) ---------------------------------------------------------------------

def test_oportunidade_no_kanban_ganha_gera_pedido_de_venda(client):
    estagios = client.get(f"{API}/estagios").json()
    assert [e["nome"] for e in estagios][:2] == ["Prospecção", "Qualificação"]
    r = client.post(f"{API}/oportunidades", json={
        "titulo": "Obra Alfa — cimento", "cliente_id": _cliente(client), "vendedor_id": _vendedor(client),
        "produtos": [{"produto_id": _produto(client), "quantidade": 100, "desconto_percentual": 5}]})
    assert r.status_code == 201, r.text
    op = r.json()
    assert float(op["valor_estimado"]) == round(100 * 42.90 * 0.95, 2) and op["estagio"] == "Prospecção"
    proposta = next(e for e in estagios if e["nome"] == "Proposta")
    assert client.post(f"{API}/oportunidades/{op['id']}/mover", json={"estagio_id": proposta["id"]}).status_code == 200
    ganho = next(e for e in estagios if e["tipo"] == "GANHO")
    r = client.post(f"{API}/oportunidades/{op['id']}/mover", json={"estagio_id": ganho["id"]})
    assert r.status_code == 422 and "ganhar" in r.json()["detail"]
    kanban = client.get(f"{API}/oportunidades/kanban").json()
    coluna = next(c for c in kanban["colunas"] if c["nome"] == "Proposta")
    assert coluna["quantidade"] == 1 and coluna["ponderado"] == round(op["valor_estimado"] * 0.5, 2)
    r = client.post(f"{API}/oportunidades/{op['id']}/ganhar", json={"condicao_pagamento_id": _cond(client)})
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "GANHA"
    pedido = client.get(f"/api/movimentos/{r.json()['pedido_id']}").json()
    assert pedido["tipo_codigo"] == "2.1.01" and pedido["status"] == "ABERTO"
    assert pedido["itens"][0]["desconto_percentual"] == 5


def test_oportunidade_sem_produtos_nao_e_ganha(client):
    op = client.post(f"{API}/oportunidades", json={"titulo": "Sem itens", "cliente_id": _cliente(client),
                                                   "valor_estimado": 1000}).json()
    r = client.post(f"{API}/oportunidades/{op['id']}/ganhar", json={"condicao_pagamento_id": _cond(client)})
    assert r.status_code == 422 and "Inclua os produtos" in r.json()["detail"]
    r = client.post(f"{API}/oportunidades/{op['id']}/perder", json={"motivo": "Preço do concorrente"})
    assert r.status_code == 200 and r.json()["estado"] == "PERDIDA"


# ---- carteira do vendedor (ERP-0183) ----------------------------------------------------------------------

def test_carteira_do_vendedor(client):
    _estoque(client)
    _nota(client, 10)
    r = client.post(f"{API}/carteira", json={"vendedor_id": _vendedor(client), "cliente_id": _cliente(client)})
    assert r.status_code == 201, r.text
    visao = client.get(f"{API}/carteira", params={"vendedor_id": _vendedor(client)}).json()
    linha = visao["clientes"][0]
    assert linha["cliente"] == "Construtora Alfa Ltda" and linha["faturamento_12m"] == 429.0
    assert linha["situacao"] == "ATIVO" and linha["dias_sem_compra"] == 0
    r = client.post(f"{API}/carteira", json={"vendedor_id": _vendedor(client), "cliente_id": _cliente(client)})
    assert r.status_code == 422 and "transferência" in r.json()["detail"]


# ---- política de descontos com alçada + orçamento interno com versões (ERP-0184) -------------------------------

def _politica(client):
    r = client.post(f"{API}/politicas-desconto", json={"nome": "Geral", "desconto_livre": 5, "desconto_maximo": 20,
                                                       "margem_minima": 10})
    assert r.status_code == 201, r.text
    r = client.post(f"{API}/alcadas-desconto", json={"nivel": 1, "descricao": "Gerente", "ate_percentual": 15})
    assert r.status_code == 201
    assert client.post(f"{API}/alcadas-desconto", json={"nivel": 2, "descricao": "Diretor",
                                                        "ate_percentual": 20}).status_code == 201


def test_politica_de_descontos_avalia_alcada(client):
    _politica(client)
    base = {"produto_id": _produto(client), "vendedor_id": _vendedor(client)}
    assert client.post(f"{API}/politicas-desconto/avaliar", json={**base, "desconto_percentual": 3}).json()[
        "situacao"] == "LIVRE"
    r = client.post(f"{API}/politicas-desconto/avaliar", json={**base, "desconto_percentual": 12}).json()
    assert r["situacao"] == "ALCADA" and r["nivel"] == 1
    assert client.post(f"{API}/politicas-desconto/avaliar", json={**base, "desconto_percentual": 25}).json()[
        "situacao"] == "BLOQUEADO"
    r = client.post(f"{API}/politicas-desconto", json={"nome": "Outra geral", "desconto_livre": 1,
                                                       "desconto_maximo": 2})
    assert r.status_code == 422 and "mesmo alvo" in r.json()["detail"]


def test_orcamento_com_alcada_versao_e_conversao(client):
    _politica(client)
    corpo = {"cliente_id": _cliente(client), "vendedor_id": _vendedor(client), "condicao_pagamento_id": _cond(client),
             "validade": str(HOJE + timedelta(days=10)),
             "itens": [{"produto_id": _produto(client), "quantidade": 20, "desconto_percentual": 12}]}
    r = client.post(f"{API}/orcamentos", json=corpo)
    assert r.status_code == 201, r.text
    o = r.json()
    assert o["nivel_alcada"] == 1 and o["itens"][0]["situacao_desconto"] == "ALCADA"
    assert o["valor_total"] == round(20 * round(42.90 * 0.88, 4), 2)
    assert client.post(f"{API}/orcamentos/{o['id']}/enviar").json()["estado"] == "EM_APROVACAO"
    assert client.post(f"{API}/orcamentos/{o['id']}/aprovar").json()["estado"] == "ENVIADO"
    # o cliente pede outra condição: nova versão, a anterior fica substituída
    r = client.post(f"{API}/orcamentos/{o['id']}/nova-versao")
    assert r.status_code == 201, r.text
    v2 = r.json()
    assert v2["versao"] == 2 and v2["numero"] == o["numero"] and v2["estado"] == "RASCUNHO"
    assert client.get(f"{API}/orcamentos/{o['id']}").json()["estado"] == "SUBSTITUIDO"
    r = client.put(f"{API}/orcamentos/{v2['id']}", json={**corpo, "itens": [
        {"produto_id": _produto(client), "quantidade": 20, "desconto_percentual": 4}]})
    assert r.status_code == 200 and r.json()["nivel_alcada"] == 0
    assert client.post(f"{API}/orcamentos/{v2['id']}/enviar").json()["estado"] == "ENVIADO"
    r = client.post(f"{API}/orcamentos/{v2['id']}/converter", json={})
    assert r.status_code == 422 and "aceito" in r.json()["detail"]
    assert client.post(f"{API}/orcamentos/{v2['id']}/aceitar").json()["estado"] == "ACEITO"
    r = client.post(f"{API}/orcamentos/{v2['id']}/converter", json={})
    assert r.status_code == 201, r.text
    assert r.json()["estado"] == "CONVERTIDO"
    pedido = client.get(f"/api/movimentos/{r.json()['pedido_id']}").json()
    assert pedido["status"] == "ABERTO" and pedido["itens"][0]["desconto_percentual"] == 4
    assert [v["versao"] for v in r.json()["versoes"]] == [1, 2]


def test_orcamento_acima_do_maximo_e_recusado(client):
    _politica(client)
    r = client.post(f"{API}/orcamentos", json={
        "cliente_id": _cliente(client), "validade": str(HOJE + timedelta(days=5)),
        "itens": [{"produto_id": _produto(client), "quantidade": 1, "desconto_percentual": 25}]})
    assert r.status_code == 422 and "acima do máximo da política (20.00%)" in r.json()["detail"]


# ---- simulador de margem (ERP-0185) --------------------------------------------------------------------------

def test_simulador_compara_cenarios(client):
    r = client.post(f"{API}/simulacoes", json={"descricao": "Cimento para obra Alfa", "vendedor_id": _vendedor(client),
                                               "cenarios": [
        {"nome": "Tabela", "produto_id": _produto(client), "quantidade": 100, "aliquota_tributos": 10},
        {"nome": "Desconto 15%", "produto_id": _produto(client), "quantidade": 100, "desconto_percentual": 15,
         "aliquota_tributos": 10, "frete": 50}]})
    assert r.status_code == 201, r.text
    sim = r.json()
    tabela, desconto = sim["cenarios"]
    # receita 4290, tributos 429, comissão 3% 128,70, custo 3000
    assert tabela["receita"] == 4290 and tabela["tributos"] == 429 and tabela["comissao"] == 128.7
    assert tabela["margem_valor"] == round(4290 - 429 - 128.7 - 3000, 2)
    assert desconto["margem_valor"] < tabela["margem_valor"] and sim["melhor_cenario_id"] == tabela["id"]
    r = client.post(f"{API}/simulacoes/{sim['id']}/escolher/{desconto['id']}")
    assert r.status_code == 200 and r.json()["cenario_escolhido_id"] == desconto["id"]


def test_simulador_recusa_preco_zero(client):
    r = client.post(f"{API}/simulacoes", json={"descricao": "Brinde", "cenarios": [
        {"nome": "Grátis", "produto_id": _produto(client), "quantidade": 1, "preco_unitario": 0}]})
    assert r.status_code == 422 and "preço deve ser maior que zero" in r.json()["detail"]


# ---- reserva com prazo (ERP-0189) ------------------------------------------------------------------------------

def test_reserva_com_prazo_respeita_disponivel(client):
    _estoque(client, quantidade=100)
    base = {"cliente_id": _cliente(client), "produto_id": _produto(client), "local_id": _local(client)}
    r = client.post(f"{API}/reservas", json={**base, "quantidade": 60, "validade": str(HOJE + timedelta(days=5))})
    assert r.status_code == 201, r.text
    reserva = r.json()
    assert reserva["estado"] == "ATIVA" and reserva["dias_restantes"] == 5
    d = client.get(f"{API}/reservas/disponibilidade", params={"produto_id": base["produto_id"],
                                                               "local_id": base["local_id"]}).json()
    assert d["reservado"] == 60 and d["disponivel"] == 40
    r = client.post(f"{API}/reservas", json={**base, "quantidade": 50, "validade": str(HOJE + timedelta(days=5))})
    assert r.status_code == 422 and "Disponível de 1001 no local é 40" in r.json()["detail"]
    r = client.post(f"{API}/reservas", json={**base, "quantidade": 1, "validade": str(HOJE + timedelta(days=45))})
    assert r.status_code == 422 and "no máximo 30 dias" in r.json()["detail"]
    r = client.post(f"{API}/reservas/{reserva['id']}/prorrogar", json={"validade": str(HOJE + timedelta(days=20)),
                                                                        "motivo": "Cliente pediu mais prazo"})
    assert r.status_code == 200 and r.json()["prorrogacoes"] == 1
    r = client.post(f"{API}/reservas/{reserva['id']}/cancelar", json={"motivo": "Cliente desistiu"})
    assert r.json()["estado"] == "CANCELADA"


def test_reserva_do_orcamento_passa_para_o_pedido(client):
    _estoque(client, quantidade=50)
    o = client.post(f"{API}/orcamentos", json={
        "cliente_id": _cliente(client), "condicao_pagamento_id": _cond(client),
        "validade": str(HOJE + timedelta(days=7)),
        "itens": [{"produto_id": _produto(client), "quantidade": 30}]}).json()
    r = client.post(f"{API}/orcamentos/{o['id']}/reservar", json={"local_id": _local(client)})
    assert r.status_code == 201 and r.json()[0]["origem"] == "ORCAMENTO"
    client.post(f"{API}/orcamentos/{o['id']}/enviar")
    client.post(f"{API}/orcamentos/{o['id']}/aceitar")
    pedido_id = client.post(f"{API}/orcamentos/{o['id']}/converter", json={}).json()["pedido_id"]
    reservas = client.get(f"{API}/reservas", params={"estado": "ATIVA"}).json()
    assert reservas[0]["origem"] == "PEDIDO" and reservas[0]["origem_id"] == pedido_id


# ---- separação (ERP-0190) e expedição com carga e romaneio (ERP-0192) -------------------------------------------

def _separar_e_faturar(client, quantidade=10):
    pedido = _pedido(client, quantidade)
    s = client.post(f"{API}/separacoes", json={"movimento_id": pedido["id"], "separador": "Pedro"}).json()
    item = s["itens"][0]["id"]
    r = client.post(f"{API}/separacoes/{s['id']}/apontar", json={"itens": [{"item_id": item, "quantidade": quantidade}]})
    assert r.status_code == 200 and r.json()["estado"] == "SEPARADA"
    r = client.post(f"{API}/separacoes/{s['id']}/conferir", json={"conferente": "pedro",
                                                                   "itens": [{"item_id": item, "quantidade": quantidade}]})
    assert r.status_code == 422 and "outra pessoa" in r.json()["detail"]
    r = client.post(f"{API}/separacoes/{s['id']}/conferir", json={"conferente": "Lucia",
                                                                   "itens": [{"item_id": item, "quantidade": quantidade}]})
    assert r.json()["estado"] == "CONFERIDA"
    r = client.post(f"{API}/separacoes/{s['id']}/faturar")
    assert r.status_code == 201, r.text
    return pedido, r.json()


def test_separacao_confere_e_fatura(client):
    _estoque(client)
    pedido, s = _separar_e_faturar(client)
    assert s["estado"] == "FATURADA" and len(s["nota_chave"]) == 44
    assert client.get(f"/api/movimentos/{pedido['id']}").json()["status"] == "ATENDIDO"


def test_separacao_acima_do_saldo_e_recusada(client):
    _estoque(client, quantidade=5)
    pedido = _pedido(client, 10)
    s = client.post(f"{API}/separacoes", json={"movimento_id": pedido["id"]}).json()
    r = client.post(f"{API}/separacoes/{s['id']}/apontar",
                    json={"itens": [{"item_id": s["itens"][0]["id"], "quantidade": 10}]})
    assert r.status_code == 422 and "disponível no local é 5" in r.json()["detail"]
    r = client.post(f"{API}/separacoes", json={"movimento_id": pedido["id"]})
    assert r.status_code == 422 and "já tem a separação" in r.json()["detail"]


def test_carga_com_romaneio_expede_e_entrega(client):
    _estoque(client)
    _, s = _separar_e_faturar(client)
    nota_id = s["nota_id"]
    corpo = {"data_prevista": str(HOJE), "veiculo": "ABC1D23", "motorista": "José", "capacidade_kg": 400,
             "notas": [{"nota_id": nota_id, "volumes": 2, "peso": 500}]}
    r = client.post(f"{API}/cargas", json=corpo)
    assert r.status_code == 422 and "capacidade do veículo" in r.json()["detail"]
    r = client.post(f"{API}/cargas", json={**corpo, "notas": [{"nota_id": nota_id, "volumes": 2, "peso": 300}]})
    assert r.status_code == 201, r.text
    carga = r.json()
    r = client.post(f"{API}/cargas/{carga['id']}/expedir", json={"conferencias": [{"nota_id": nota_id,
                                                                                   "volumes_conferidos": 1}]})
    assert r.status_code == 422 and "conferidos 1 de 2" in r.json()["detail"]
    r = client.post(f"{API}/cargas/{carga['id']}/expedir", json={"lacre": "L-77", "conferencias": [
        {"nota_id": nota_id, "volumes_conferidos": 2}]})
    assert r.json()["estado"] == "EXPEDIDA"
    rom = client.get(f"{API}/cargas/{carga['id']}/romaneio").json()
    assert rom["notas"][0]["cliente"] == "Construtora Alfa Ltda" and rom["lacre"] == "L-77"
    r = client.post(f"{API}/cargas/{carga['id']}/entregar", json={"nota_id": nota_id, "recebedor": "Mestre de obras"})
    assert r.json()["estado"] == "ENTREGUE"


# ---- faturamento agrupado (ERP-0191) ----------------------------------------------------------------------------

def test_faturamento_agrupado_uma_nota_para_varios_pedidos(client):
    _estoque(client)
    p1, p2 = _pedido(client, 10), _pedido(client, 5)
    grupos = client.get(f"{API}/faturamento/agrupaveis").json()
    assert any(g["agrupavel"] and {p1["id"], p2["id"]} <= {p["id"] for p in g["pedidos"]} for g in grupos)
    r = client.post(f"{API}/faturamento/agrupado", json={"pedidos": [p1["id"], p2["id"]]})
    assert r.status_code == 201, r.text
    nota = client.get(f"/api/movimentos/{r.json()['nota_id']}").json()
    assert nota["status"] == "CONCLUIDO" and len(nota["itens"]) == 2 and nota["valor_produtos"] == 15 * 42.90
    for p in (p1, p2):
        assert client.get(f"/api/movimentos/{p['id']}").json()["status"] == "ATENDIDO"
    # cancelar a nota agrupada devolve o saldo aos dois pedidos
    r = client.post(f"/api/movimentos/{nota['id']}/cancelar", json={"motivo": "Erro de digitação no faturamento"})
    assert r.status_code == 200, r.text
    for p in (p1, p2):
        assert client.get(f"/api/movimentos/{p['id']}").json()["status"] == "APROVADO"


def test_faturamento_agrupado_recusa_clientes_diferentes(client):
    _estoque(client)
    p1 = _pedido(client, 2)
    p2 = _pedido(client, 2, cliente=_cliente(client, "Maria da Silva"), cond="001")
    r = client.post(f"{API}/faturamento/agrupado", json={"pedidos": [p1["id"], p2["id"]]})
    assert r.status_code == 422 and "cliente diferente" in r.json()["detail"]


# ---- trocas com nova entrega (ERP-0193) --------------------------------------------------------------------------

def test_troca_devolve_e_entrega_outro_produto(client):
    _estoque(client)
    _estoque(client, "1002", 50)
    nota = _nota(client, 10)
    item = nota["itens"][0]["id"]
    r = client.post(f"{API}/trocas", json={"nota_origem_id": nota["id"], "motivo": "Cliente quer argamassa",
                                           "itens": [{"item_origem_id": item, "quantidade": 20,
                                                      "produto_novo_id": _produto(client, "1002"),
                                                      "quantidade_nova": 4}]})
    assert r.status_code == 422 and "maior que o saldo 10" in r.json()["detail"]
    r = client.post(f"{API}/trocas", json={"nota_origem_id": nota["id"], "motivo": "Cliente quer argamassa",
                                           "itens": [{"item_origem_id": item, "quantidade": 2,
                                                      "produto_novo_id": _produto(client, "1002"),
                                                      "quantidade_nova": 4}]})
    assert r.status_code == 201, r.text
    troca = r.json()
    assert troca["valor_novo"] == round(4 * 19.90, 2)
    r = client.post(f"{API}/trocas/{troca['id']}/executar")
    assert r.status_code == 422 and "aprovada" in r.json()["detail"]
    assert client.post(f"{API}/trocas/{troca['id']}/aprovar").json()["estado"] == "APROVADA"
    r = client.post(f"{API}/trocas/{troca['id']}/executar")
    assert r.status_code == 200, r.text
    t = r.json()
    assert t["estado"] == "CONCLUIDA" and t["devolucao_id"] and t["nota_nova_id"]
    origem = client.get(f"/api/movimentos/{nota['id']}").json()
    assert origem["itens"][0]["quantidade_devolvida"] == 2
    nova = client.get(f"/api/movimentos/{t['nota_nova_id']}").json()
    assert nova["status"] == "CONCLUIDO" and nova["itens"][0]["produto_codigo"] == "1002"


# ---- contratos comerciais: reajuste e renovação (ERP-0195) -----------------------------------------------------------

def test_contrato_reajusta_e_renova(client):
    inicio = date(HOJE.year - 1, HOJE.month, 1) - timedelta(days=31)
    r = client.post(f"{API}/contratos", json={
        "cliente_id": _cliente(client), "objeto": "Manutenção mensal de showroom", "valor_mensal": 1000,
        "inicio": str(inicio), "fim": str(HOJE + timedelta(days=20)), "indice": "FIXO", "percentual_fixo": 5,
        "aviso_previo_dias": 30})
    assert r.status_code == 201, r.text
    c = r.json()
    r = client.post(f"{API}/contratos/{c['id']}/reajustar", json={})
    assert r.status_code == 200, r.text
    assert r.json()["valor_mensal"] == 1050 and r.json()["reajustes"][0]["percentual"] == 5
    r = client.post(f"{API}/contratos/{c['id']}/reajustar", json={})
    assert r.status_code == 422 and "Reajuste só a partir de" in r.json()["detail"]
    r = client.post(f"{API}/contratos/{c['id']}/renovar", json={"meses": 12})
    assert r.status_code == 201, r.text
    nova = r.json()
    assert nova["versao"] == 2 and nova["valor_mensal"] == 1050 and nova["inicio"] == str(HOJE + timedelta(days=21))
    assert client.get(f"{API}/contratos/{c['id']}").json()["estado"] == "RENOVADO"


def test_contrato_por_indice_sem_serie_e_recusado(client):
    inicio = date(HOJE.year - 1, HOJE.month, 1) - timedelta(days=31)
    c = client.post(f"{API}/contratos", json={
        "cliente_id": _cliente(client), "objeto": "Locação de expositores", "valor_mensal": 500,
        "inicio": str(inicio), "fim": str(HOJE + timedelta(days=200)), "indice": "IGPM"}).json()
    r = client.post(f"{API}/contratos/{c['id']}/reajustar", json={})
    assert r.status_code == 422 and "IGPM" in r.json()["detail"]
    r = client.post(f"{API}/contratos/{c['id']}/renovar", json={})
    assert r.status_code == 422 and "Renovação só a partir de" in r.json()["detail"]


# ---- pós-venda e garantia por item (ERP-0196) ------------------------------------------------------------------------

def test_garantia_por_item_da_nota(client):
    _estoque(client)
    nota = _nota(client, 3)
    r = client.post(f"{API}/politicas-garantia", json={"produto_id": _produto(client), "prazo_dias": 365,
                                                       "cobertura": "Defeito de fabricação"})
    assert r.status_code == 201, r.text
    r = client.post(f"{API}/garantias/gerar", json={"nota_id": nota["id"]})
    assert r.status_code == 201 and r.json()["geradas"] == 1
    g = client.get(f"{API}/garantias", params={"nota_id": nota["id"]}).json()[0]
    assert g["situacao"] == "VIGENTE" and g["prazo_dias"] == 365 and g["data_fim"] == str(HOJE + timedelta(days=365))
    r = client.post(f"{API}/garantias/{g['id']}/acionar", json={"problema": "Saco rasgado na entrega"})
    assert r.status_code == 201 and r.json()["decisao"] == "EM_ANALISE"
    r = client.post(f"{API}/garantias/gerar", json={"nota_id": nota["id"]})
    assert r.status_code == 422 and "já foram geradas" in r.json()["detail"]


# ---- metas (caderno) -------------------------------------------------------------------------------------------------

def test_metas_com_realizado_pelas_notas(client):
    _estoque(client)
    _nota(client, 10)
    comp = f"{HOJE:%Y-%m}"
    r = client.post(f"{API}/metas", json={"competencia": comp, "vendedor_id": _vendedor(client), "valor_meta": 858})
    assert r.status_code == 201, r.text
    painel = client.get(f"{API}/metas", params={"competencia": comp}).json()
    assert painel[0]["realizado"] == 429 and painel[0]["atingimento"] == 50
    r = client.post(f"{API}/metas", json={"competencia": comp, "vendedor_id": _vendedor(client), "valor_meta": 1})
    assert r.status_code == 422 and "Já existe meta" in r.json()["detail"]


# ---- extrato e pagamento de comissão (caderno) ------------------------------------------------------------------------

def test_comissao_apura_extrato_e_paga_no_financeiro(client):
    _estoque(client)
    nota = _nota(client, 10)
    comp = f"{HOJE:%Y-%m}"
    r = client.post(f"{API}/comissoes/apurar", json={"competencia": comp})
    assert r.status_code == 200 and r.json()["lancamentos_criados"] == 1
    assert client.post(f"{API}/comissoes/apurar", json={"competencia": comp}).json()["lancamentos_criados"] == 0
    extrato = client.get(f"{API}/comissoes/extrato", params={"competencia": comp}).json()
    joao = extrato[0]
    assert joao["beneficiario"] == "João Vendedor" and joao["a_pagar"] == round(nota["valor_produtos"] * 0.03, 2)
    lanc = joao["lancamentos"][0]["id"]
    corpo = {"lancamentos": [lanc], "vencimento": str(HOJE + timedelta(days=10))}
    r = client.post(f"{API}/comissoes/pagamentos", json={**corpo, "favorecido_id": _cliente(client)})
    assert r.status_code == 422 and "fornecedor" in r.json()["detail"]
    beta = _id(client, "/api/cadastros/parceiros", "nome", "Distribuidora Beta Ltda")
    r = client.post(f"{API}/comissoes/pagamentos", json={**corpo, "favorecido_id": beta})
    assert r.status_code == 201, r.text
    pagamentos = client.get(f"{API}/comissoes/pagamentos").json()
    assert pagamentos[0]["titulos"][0]["valor"] == joao["a_pagar"]
    r = client.post(f"{API}/comissoes/pagamentos", json={**corpo, "favorecido_id": beta})
    assert r.status_code == 422 and "PAGA" in r.json()["detail"]
    r = client.post(f"{API}/comissoes/pagamentos/{pagamentos[0]['id']}/cancelar", json={"motivo": "Valor a revisar"})
    assert r.status_code == 200
    assert client.get(f"{API}/comissoes/extrato").json()[0]["lancamentos"][0]["estado"] == "A_PAGAR"


# ---- catálogo B2B (caderno) -------------------------------------------------------------------------------------------

def test_catalogo_b2b_publica_e_gera_pedido(client):
    _estoque(client)
    corpo = {"codigo": "b2b-obras", "nome": "Catálogo construtoras", "condicao_pagamento_id": _cond(client),
             "pedido_minimo": 100, "clientes": [_cliente(client)],
             "itens": [{"produto_id": _produto(client), "preco": 40, "quantidade_minima": 5, "multiplo": 5}]}
    r = client.post(f"{API}/catalogos", json=corpo)
    assert r.status_code == 201, r.text
    cat = r.json()
    assert client.post(f"{API}/catalogos/{cat['id']}/publicar").json()["estado"] == "PUBLICADO"
    v = client.get(f"{API}/catalogos/{cat['id']}/vitrine", params={"cliente_id": _cliente(client)}).json()
    assert v["itens"][0]["preco"] == 40 and v["itens"][0]["disponivel"] == 100
    r = client.post(f"{API}/catalogos/{cat['id']}/pedidos", json={"cliente_id": _cliente(client), "itens": [
        {"produto_id": _produto(client), "quantidade": 7}]})
    assert r.status_code == 422 and "múltipla de 5" in r.json()["detail"]
    r = client.post(f"{API}/catalogos/{cat['id']}/pedidos", json={"cliente_id": _cliente(client), "itens": [
        {"produto_id": _produto(client), "quantidade": 10}]})
    assert r.status_code == 201, r.text
    pedido = client.get(f"/api/movimentos/{r.json()['movimento_id']}").json()
    assert pedido["itens"][0]["preco_unitario"] == 40 and pedido["tipo_codigo"] == "2.1.01"


# ---- revenue operations e relatórios (caderno) ---------------------------------------------------------------------

def test_revops_e_relatorios(client):
    _estoque(client)
    _nota(client, 10)
    op = client.post(f"{API}/oportunidades", json={"titulo": "Pipeline", "cliente_id": _cliente(client),
                                                   "valor_estimado": 1000}).json()
    assert op["probabilidade"] == 10
    r = client.get(f"{API}/revops")
    assert r.status_code == 200, r.text
    dados = r.json()
    assert dados["vendas"]["receita"] == 429 and dados["vendas"]["margem"] == 129
    assert dados["pipeline"]["aberto"] == 1000 and dados["pipeline"]["ponderado"] == 100
    rel = client.get(f"{API}/relatorios/vendedor").json()
    assert rel["linhas"][0]["nome"] == "João Vendedor" and rel["linhas"][0]["participacao"] == 100
    abc = client.get(f"{API}/relatorios/abc").json()
    assert abc["linhas"][0]["classe"] == "A"
    r = client.get(f"{API}/revops", params={"de": str(HOJE), "ate": str(HOJE - timedelta(days=1))})
    assert r.status_code == 422 and "Período inválido" in r.json()["detail"]


def test_registro_de_outra_coligada_ou_inexistente_responde_404(client):
    assert client.get(f"{API}/orcamentos/999999").status_code == 404
    assert client.get(f"{API}/leads/999999").status_code == 404
