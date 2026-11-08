"""Patrimônio e ativo imobilizado (Atlas ERP-0220 a ERP-0231): parâmetros, aquisição e incorporação (nota, avulsa e
obra) com aprovação segregada, plano de depreciação/amortização/exaustão, cálculo, transferência com aceite,
inventário patrimonial, ajustes e reavaliações, baixa e alienação, manutenção do bem, seguros, painel, relatórios
e importação de bens com saldo de abertura."""
from datetime import date, datetime, timedelta

from app.modules.fiscal.nfe import montar_chave

HOJE = date.today()
INICIO_MES_ANTERIOR = (HOJE.replace(day=1) - timedelta(days=1)).replace(day=1)


# ---- auxiliares -----------------------------------------------------------------------------------------------

def _ok(r, status=200):
    assert r.status_code == status, r.text
    return r.json()


def _erro(r, trecho):
    assert r.status_code == 422, r.text
    detalhe = str(r.json()["detail"])
    assert trecho.lower() in detalhe.lower(), detalhe
    return detalhe


def _segundo(client, email="patrimonio2@erp.local"):
    u = _ok(client.post("/api/usuarios", json={"nome": "Controladoria", "email": email, "senha": "Teste@1234",
                                               "admin": True, "trocar_senha": False}), 201)
    token = client.post("/api/auth/login", data={"username": email, "password": "Teste@1234"}).json()["access_token"]
    return u["id"], {"Authorization": f"Bearer {token}"}


def _id(client, path, campo, valor):
    return next(x["id"] for x in client.get(path).json() if x[campo] == valor)


def _conta(client, codigo):
    return _id(client, "/api/contabil/contas", "codigo", codigo)


def _nova_conta(client, codigo, descricao, natureza, grupo):
    return _ok(client.post("/api/contabil/contas", json={"codigo": codigo, "descricao": descricao, "tipo": "ANALITICA",
                                                         "natureza": natureza, "grupo": grupo}), 201)["id"]


def _fornecedor(client):
    return _id(client, "/api/cadastros/parceiros", "nome", "Distribuidora Beta Ltda")


def _parametros(client):
    contas = {
        "conta_contrapartida_aquisicao_id": _nova_conta(client, "1.2.01.010", "Bens a incorporar", "DEVEDORA", "ATIVO"),
        "conta_obras_andamento_id": _nova_conta(client, "1.2.01.011", "Obras em andamento", "DEVEDORA", "ATIVO"),
        "conta_reserva_reavaliacao_id": _nova_conta(client, "3.2.02", "Ajustes de avaliação patrimonial", "CREDORA",
                                                    "PATRIMONIO_LIQUIDO"),
        "conta_perda_valor_id": _conta(client, "6.1.06"),
        "conta_receita_alienacao_id": _nova_conta(client, "4.3.03", "Receita na alienação de imobilizado", "CREDORA",
                                                  "RECEITA"),
        "dias_alerta_seguro": 30, "exige_segregacao": True}
    return _ok(client.put("/api/patrimonio/parametros", json=contas))


def _bem(client, plaqueta, valor=12000, aquisicao=INICIO_MES_ANTERIOR, grupo="01", localizacao="Sala 1"):
    return _ok(client.post("/api/patrimonio/bens", json={
        "plaqueta": plaqueta, "descricao": f"Bem {plaqueta}", "grupo_id": _id(client, "/api/patrimonio/grupos",
                                                                              "codigo", grupo),
        "data_aquisicao": str(aquisicao), "valor_aquisicao": valor, "localizacao": localizacao}), 201)


def _lancamentos(client, origem):
    return client.get(f"/api/contabil/lancamentos?origem={origem}").json()


def _comprar(client, quantidade=2, preco=1500, numero=4512):
    """Pedido de compra → aprovação → NF de entrada (concluída) de 2001 (tinta)."""
    tipo = lambda c: _id(client, "/api/movimentos/tipos", "codigo", c)  # noqa: E731
    pedido = _ok(client.post("/api/movimentos", json={
        "tipo_id": tipo("1.1.01"), "parceiro_id": _fornecedor(client),
        "condicao_pagamento_id": _id(client, "/api/cadastros/condicoes-pagamento", "codigo", "003"),
        "itens": [{"produto_id": _id(client, "/api/cadastros/produtos", "codigo", "2001"), "quantidade": quantidade,
                   "preco_unitario": preco}]}), 201)
    _ok(client.post(f"/api/movimentos/{pedido['id']}/aprovar"))
    chave = montar_chave("SP", datetime.now(), "12345678000195", "55", "1", numero)
    return _ok(client.post(f"/api/movimentos/{pedido['id']}/faturar",
                           json={"numero": numero, "serie": "1", "chave_acesso": chave}), 201)


# ---- ERP-0222 aquisição e incorporação -------------------------------------------------------------------------

def test_parametros_e_aquisicao_avulsa_obra_e_nota(client):
    _, h2 = _segundo(client)
    grupo = _id(client, "/api/patrimonio/grupos", "codigo", "01")
    _erro(client.put("/api/patrimonio/parametros", json={"conta_obras_andamento_id": _conta(client, "1.2.01")}),
          "sintética")
    _parametros(client)

    base = {"tipo": "AVULSA", "descricao": "Cadeira giratória", "plaqueta": "CAD-100", "quantidade": 2,
            "grupo_id": grupo, "fornecedor_id": _fornecedor(client), "data_incorporacao": str(INICIO_MES_ANTERIOR),
            "valor_residual": 200, "localizacao": "Sala 1", "responsavel": "Ana"}
    custos = [{"tipo": "MERCADORIA", "documento": "NF 900", "valor": 10000},
              {"tipo": "FRETE", "documento": "CT-e 55", "valor": 400},
              {"tipo": "IMPOSTO_RECUPERAVEL", "documento": "NF 900", "valor": 1200, "elegivel": False}]
    _erro(client.post("/api/patrimonio/aquisicoes", json={**base, "custos": custos}), "documento fiscal")
    assert client.post("/api/patrimonio/aquisicoes", json={
        **base, "nota_fiscal": "900", "custos": [{"tipo": "IMPOSTO_RECUPERAVEL", "documento": "NF 900",
                                                  "valor": 1200}]}).status_code == 422  # recuperável fora do custo
    aq = _ok(client.post("/api/patrimonio/aquisicoes", json={**base, "nota_fiscal": "900", "custos": custos}), 201)
    assert aq["status"] == "RASCUNHO" and aq["custo_aquisicao"] == 10400 and aq["frete_capitalizavel"] == 400
    assert aq["custos_nao_elegiveis"] == 1200 and aq["plaquetas"] == ["CAD-100-001", "CAD-100-002"]
    aq = _ok(client.post(f"/api/patrimonio/aquisicoes/{aq['id']}/enviar", json={}))  # a tela manda corpo vazio
    assert aq["status"] == "EM_APROVACAO"
    _erro(client.post(f"/api/patrimonio/aquisicoes/{aq['id']}/aprovar", json={}), "usuário diferente")
    aq = _ok(client.post(f"/api/patrimonio/aquisicoes/{aq['id']}/aprovar", json={}, headers=h2))
    assert aq["status"] == "INCORPORADA" and [b["valor_aquisicao"] for b in aq["bens"]] == [5200, 5200]
    lanc = _lancamentos(client, "PAT_AQUISICAO")
    assert lanc and lanc[0]["valor"] == 10400
    ficha = _ok(client.get(f"/api/patrimonio/bens/{aq['bens'][0]['id']}/ficha"))
    assert ficha["responsavel"] == "Ana" and ficha["valor_residual"] == 100 and ficha["historico_valor"][0]["tipo"] == "AQUISICAO"
    assert client.post(f"/api/patrimonio/aquisicoes/{aq['id']}/estornar", json={}).status_code == 422  # exige motivo
    estornada = _ok(client.post(f"/api/patrimonio/aquisicoes/{aq['id']}/estornar", json={"motivo": "Lançada em dobro"}))
    assert estornada["status"] == "ESTORNADA" and estornada["bens"] == []

    # incorporação por obra: custos vão a obras em andamento e a conclusão transfere ao imobilizado
    obra = _ok(client.post("/api/patrimonio/aquisicoes", json={
        "tipo": "OBRA", "descricao": "Galpão de apoio", "plaqueta": "OBR-1", "grupo_id": grupo,
        "data_incorporacao": str(HOJE)}), 201)
    assert obra["status"] == "EM_ANDAMENTO"
    _erro(client.post(f"/api/patrimonio/aquisicoes/{obra['id']}/enviar"), "custo capitalizável")
    for tipo, valor in (("MATERIAL", 3000), ("MAO_DE_OBRA", 2000)):
        obra = _ok(client.post(f"/api/patrimonio/aquisicoes/{obra['id']}/custos", json={
            "tipo": tipo, "documento": f"Etapa {tipo}", "valor": valor}))
    assert all(c["lancado"] for c in obra["custos"]) and len(_lancamentos(client, "PAT_OBRA_CUSTO")) == 2
    _ok(client.post(f"/api/patrimonio/aquisicoes/{obra['id']}/enviar"))
    obra = _ok(client.post(f"/api/patrimonio/aquisicoes/{obra['id']}/aprovar", headers=h2))
    assert obra["status"] == "INCORPORADA" and obra["bens"][0]["valor_aquisicao"] == 5000

    # aquisição pela nota de entrada: custos sugeridos do item (ICMS creditado fora) e baixa do estoque
    _comprar(client)
    item = next(i for i in _ok(client.get("/api/patrimonio/notas-disponiveis")) if i["nota_fiscal"] == "4512")
    assert any(c["tipo"] == "IMPOSTO_RECUPERAVEL" and not c["elegivel"] for c in item["custos"])
    local = _id(client, "/api/estoque/locais", "codigo", "01")
    nota = {"tipo": "NOTA", "descricao": "Tinta para obra (lote)", "plaqueta": "NF-1", "quantidade": 1,
            "grupo_id": grupo, "movimento_item_id": item["movimento_item_id"], "data_incorporacao": str(HOJE),
            "baixar_estoque": True, "local_id": local}
    _erro(client.post("/api/patrimonio/aquisicoes", json={**nota, "quantidade": 3}), "maior que a do item")
    aq = _ok(client.post("/api/patrimonio/aquisicoes", json=nota), 201)
    assert abs(aq["custo_aquisicao"] - item["custo_elegivel"] / 2) <= 0.03 and aq["nota_fiscal"] == "4512"  # arredonda por custo
    _ok(client.post(f"/api/patrimonio/aquisicoes/{aq['id']}/enviar"))
    aq = _ok(client.post(f"/api/patrimonio/aquisicoes/{aq['id']}/aprovar", headers=h2))
    assert aq["status"] == "INCORPORADA" and aq["custo_estoque_unitario"] is not None
    _erro(client.post("/api/patrimonio/aquisicoes", json={**nota, "plaqueta": "NF-2"}), "já foi incorporado")


# ---- ERP-0223 plano e ERP-0224 cálculo ---------------------------------------------------------------------------

def test_plano_de_depreciacao_amortizacao_exaustao_e_calculo(client):
    bem = _bem(client, "MAQ-1", valor=12000)
    mina = _bem(client, "JAZ-1", valor=50000)
    base = {"bem_id": bem["id"], "metodo": "LINEAR", "data_inicio": str(INICIO_MES_ANTERIOR), "vida_util_meses": 60}
    _erro(client.post("/api/patrimonio/planos", json={**base, "natureza": "EXAUSTAO", "metodo": "SOMA_DIGITOS"}),
          "Exaustão usa")
    plano = _ok(client.post("/api/patrimonio/planos", json=base), 201)
    assert plano["base_depreciavel"] == 12000 and plano["parcelas"][0]["valor"] == 200
    assert plano["parcelas"][0]["situacao"] == "PROJETADA" and len(plano["parcelas"]) == 60
    _erro(client.post("/api/patrimonio/planos", json=base), "já tem plano")
    exaustao = _ok(client.post("/api/patrimonio/planos", json={
        "bem_id": mina["id"], "natureza": "EXAUSTAO", "metodo": "UNIDADES", "data_inicio": str(INICIO_MES_ANTERIOR),
        "vida_util_meses": 120, "unidades_totais": 1000}), 201)
    _erro(client.post(f"/api/patrimonio/planos/{exaustao['id']}/apontamentos", json={
        "ano": INICIO_MES_ANTERIOR.year, "mes": INICIO_MES_ANTERIOR.month, "unidades": 1200}), "passam do total")
    _ok(client.post(f"/api/patrimonio/planos/{exaustao['id']}/apontamentos", json={
        "ano": INICIO_MES_ANTERIOR.year, "mes": INICIO_MES_ANTERIOR.month, "unidades": 100}))

    calc = _ok(client.post("/api/patrimonio/calculos", json={"ano": INICIO_MES_ANTERIOR.year,
                                                             "mes": INICIO_MES_ANTERIOR.month}))
    assert calc["valor_total"] == 200 + 5000  # linear 12.000/60 + exaustão 50.000 × 100/1.000
    lanc = _lancamentos(client, "DEPRECIACAO")
    assert lanc and lanc[0]["valor"] == 5200
    plano = _ok(client.get(f"/api/patrimonio/planos/{plano['id']}"))
    assert plano["parcelas"][0]["situacao"] == "REALIZADA" and plano["parcelas"][0]["lancamento_contabil"]
    _erro(client.put(f"/api/patrimonio/planos/{plano['id']}", json={**base, "vida_util_meses": 48}), "só muda por ajuste")
    _erro(client.post(f"/api/patrimonio/planos/{exaustao['id']}/apontamentos", json={
        "ano": INICIO_MES_ANTERIOR.year, "mes": INICIO_MES_ANTERIOR.month, "unidades": 50}), "já calculada")
    mapa = _ok(client.get(f"/api/patrimonio/relatorios/depreciacao?ano={INICIO_MES_ANTERIOR.year}"))
    assert sum(x["total"] for x in mapa) == 5200


# ---- ERP-0225 transferência -------------------------------------------------------------------------------------

def test_transferencia_com_aceite_da_origem_e_do_destino(client):
    _, h2 = _segundo(client)
    bem = _bem(client, "MOV-7", localizacao="Sala 1")
    _erro(client.post("/api/patrimonio/transferencias", json={
        "bens": [bem["id"]], "data_efetiva": str(HOJE), "local_destino": "Sala 1", "motivo": "Reorganização"}),
        "igual à origem")
    t = _ok(client.post("/api/patrimonio/transferencias", json={
        "bens": [bem["id"]], "data_efetiva": str(HOJE), "local_destino": "Sala 2", "responsavel_destino": "Maria",
        "termo_transferencia": "Recebo o bem em perfeitas condições", "motivo": "Reorganização"}), 201)
    _erro(client.post("/api/patrimonio/transferencias", json={
        "bens": [bem["id"]], "data_efetiva": str(HOJE), "local_destino": "Sala 3", "motivo": "Outra"}), "em aberto")
    t = _ok(client.post(f"/api/patrimonio/transferencias/{t['id']}/enviar"))
    assert t["status"] == "ENVIADA" and t["aceites"][0]["papel"] == "ORIGEM"
    _erro(client.post(f"/api/patrimonio/transferencias/{t['id']}/aceitar"), "usuário diferente")
    t = _ok(client.post(f"/api/patrimonio/transferencias/{t['id']}/aceitar", headers=h2))
    assert t["status"] == "EFETIVADA" and len(t["aceites"]) == 2 and len(t["aceites"][1]["assinatura"]) == 64
    ficha = _ok(client.get(f"/api/patrimonio/bens/{bem['id']}/ficha"))
    assert ficha["localizacao"] == "Sala 2" and ficha["responsavel"] == "Maria"
    assert ficha["transferencias"][0]["status"] == "EFETIVADA"


# ---- ERP-0226 inventário ----------------------------------------------------------------------------------------

def test_inventario_patrimonial_coleta_e_divergencias(client):
    a, b = _bem(client, "INV-1", localizacao="Sala 1"), _bem(client, "INV-2", localizacao="Sala 1")
    inv = _ok(client.post("/api/patrimonio/inventarios", json={
        "campanha": "Inventário anual", "data_corte": str(HOJE), "equipe_conferente": "Ana e Bruno",
        "localizacao_filtro": "Sala"}), 201)
    _erro(client.post(f"/api/patrimonio/inventarios/{inv['id']}/coletas", json={
        "coletas": [{"tombo": "INV-1", "local_fisico": "Sala 1"}]}), "em contagem")
    inv = _ok(client.post(f"/api/patrimonio/inventarios/{inv['id']}/iniciar"))
    assert inv["bens_esperados"] == 2 and inv["status"] == "EM_CONTAGEM"
    _erro(client.post(f"/api/patrimonio/inventarios/{inv['id']}/coletas", json={
        "coletas": [{"tombo": "INV-2", "local_fisico": "Sala 1", "avariado": True}]}), "evidência")
    inv = _ok(client.post(f"/api/patrimonio/inventarios/{inv['id']}/coletas", json={"coletas": [
        {"tombo": "inv-1", "local_fisico": "Sala 1"}, {"tombo": "INV-2", "local_fisico": "Depósito", "evidencia": "foto-deposito-inv2.jpg"},
        {"tombo": "XYZ-999", "local_fisico": "Sala 1"}]}))
    _erro(client.post(f"/api/patrimonio/inventarios/{inv['id']}/coletas", json={
        "coletas": [{"tombo": "INV-1", "local_fisico": "Sala 1"}]}), "já coletado")
    inv = _ok(client.post(f"/api/patrimonio/inventarios/{inv['id']}/concluir", json={"aplicar_localizacao": True}))
    situacoes = {i["tombo"]: i["situacao"] for i in inv["itens"]}
    assert situacoes == {"INV-1": "LOCALIZADO", "INV-2": "LOCAL_DIVERGENTE", "XYZ-999": "NAO_CADASTRADO"}
    assert inv["divergencias"] == 2 and inv["bens_localizados"] == 2
    assert _ok(client.get(f"/api/patrimonio/bens/{b['id']}/ficha"))["localizacao"] == "Depósito"
    assert _ok(client.get(f"/api/patrimonio/bens/{a['id']}/ficha"))["localizacao"] == "Sala 1"
    assert _ok(client.get("/api/patrimonio/painel"))["divergencias_inventario"] == 2


# ---- ERP-0227 ajustes e ERP-0228 baixa --------------------------------------------------------------------------

def test_reavaliacao_reducao_reversao_e_alienacao(client):
    _, h2 = _segundo(client)
    _parametros(client)
    bem = _bem(client, "REA-1", valor=10000)

    def ajuste(tipo, proposto, laudo="Laudo 12/2026"):
        a = _ok(client.post("/api/patrimonio/ajustes", json={
            "bem_id": bem["id"], "tipo_alteracao": tipo, "data_vigencia": str(HOJE), "laudo": laudo,
            "justificativa": "Avaliação de mercado", "valor_proposto": proposto}), 201)
        _ok(client.post(f"/api/patrimonio/ajustes/{a['id']}/enviar"))
        return a

    _erro(client.post("/api/patrimonio/ajustes", json={
        "bem_id": bem["id"], "tipo_alteracao": "REAVALIACAO", "data_vigencia": str(HOJE),
        "justificativa": "Avaliação de mercado", "valor_proposto": 12000}), "laudo")
    a = ajuste("REAVALIACAO", 12000)
    _erro(client.post(f"/api/patrimonio/ajustes/{a['id']}/aprovar"), "usuário diferente")
    a = _ok(client.post(f"/api/patrimonio/ajustes/{a['id']}/aprovar", headers=h2))
    assert a["status"] == "APROVADO" and a["delta"] == 2000 and a["historicos_valor"][-1]["tipo"] == "REAVALIACAO"
    _ok(client.post(f"/api/patrimonio/ajustes/{ajuste('IMPAIRMENT', 11000)['id']}/aprovar", headers=h2))
    _erro(client.post("/api/patrimonio/ajustes", json={
        "bem_id": bem["id"], "tipo_alteracao": "REVERSAO_IMPAIRMENT", "data_vigencia": str(HOJE),
        "justificativa": "Recuperação", "valor_proposto": 12500}), "não pode passar")
    sobra = _ok(client.post("/api/patrimonio/ajustes", json={  # campo de outro tipo não é gravado
        "bem_id": bem["id"], "tipo_alteracao": "IMPAIRMENT", "data_vigencia": str(HOJE), "laudo": "L2",
        "justificativa": "Teste de campos", "valor_proposto": 10000, "novo_valor_residual": 1000,
        "nova_vida_util_meses": 12}), 201)
    assert sobra["novo_valor_residual"] is None and sobra["nova_vida_util_meses"] is None
    _ok(client.post(f"/api/patrimonio/ajustes/{sobra['id']}/cancelar", json={"motivo": "Só teste"}))
    _ok(client.post(f"/api/patrimonio/ajustes/{ajuste('REVERSAO_IMPAIRMENT', 11500)['id']}/aprovar", headers=h2))
    assert len(_lancamentos(client, "PAT_AJUSTE")) == 3
    assert _ok(client.get(f"/api/patrimonio/bens/{bem['id']}/ficha"))["valor_contabil"] == 11500

    comprador = _id(client, "/api/cadastros/parceiros", "nome", "Construtora Alfa Ltda")
    venda = {"bem_id": bem["id"], "tipo_baixa": "VENDA", "data_baixa": str(HOJE), "preco_venda": 9000,
             "documento_fiscal": "NF 123", "gerar_titulo": True, "vencimento": str(HOJE + timedelta(days=30)),
             "motivo": "Renovação da frota"}
    _erro(client.post("/api/patrimonio/baixas", json={**venda, "comprador_id": None}), "comprador")
    _erro(client.post("/api/patrimonio/baixas", json={**venda, "tipo_baixa": "FURTO", "comprador_id": comprador}),
          "valor de recebimento")
    b = _ok(client.post("/api/patrimonio/baixas", json={**venda, "comprador_id": comprador}), 201)
    assert b["valor_contabil_liquido"] == 11500 and b["resultado"] == -2500 and "perda" in b["tratamento_contabil"]
    _ok(client.post(f"/api/patrimonio/baixas/{b['id']}/enviar"))
    b = _ok(client.post(f"/api/patrimonio/baixas/{b['id']}/aprovar", headers=h2))
    assert b["status"] == "BAIXADA" and b["titulo_id"] and len(b["contabilizacoes"]) >= 4
    assert _ok(client.get(f"/api/patrimonio/bens/{bem['id']}/ficha"))["status"] == "BAIXADO"
    _erro(client.post("/api/patrimonio/ajustes", json={
        "bem_id": bem["id"], "tipo_alteracao": "REAVALIACAO", "data_vigencia": str(HOJE), "laudo": "L",
        "justificativa": "Avaliação de mercado", "valor_proposto": 1}), "baixado")
    b = _ok(client.post(f"/api/patrimonio/baixas/{b['id']}/estornar", json={"motivo": "Venda desfeita"}))
    assert b["status"] == "ESTORNADA"
    assert _ok(client.get(f"/api/patrimonio/bens/{bem['id']}/ficha"))["status"] == "ATIVO"


# ---- ERP-0229 manutenção ----------------------------------------------------------------------------------------

def test_manutencao_preventiva_com_servicos_e_benfeitoria(client):
    bem = _bem(client, "EMP-1", valor=20000)
    base = {"bem_id": bem["id"], "tipo": "PREVENTIVA", "equipe": "Oficina interna", "data_programada": str(HOJE),
            "custo_estimado": 900, "pecas_previstas": "Filtro, óleo",
            "servicos": [{"tarefa": "Trocar óleo", "responsavel": "Carlos"},
                         {"tarefa": "Revisar freios", "responsavel": "Carlos", "prazo": str(HOJE + timedelta(days=2))}]}
    _erro(client.post("/api/patrimonio/manutencoes", json=base), "exige a periodicidade")
    m = _ok(client.post("/api/patrimonio/manutencoes", json={**base, "periodicidade": "TRIMESTRAL"}), 201)
    assert m["status"] == "PROGRAMADA" and m["proxima_execucao"] == str(_mais_meses(HOJE, 3))
    _erro(client.post("/api/patrimonio/manutencoes", json={**base, "periodicidade": "TRIMESTRAL"}), "já tem a manutenção")
    m = _ok(client.post(f"/api/patrimonio/manutencoes/{m['id']}/iniciar"))
    resumo = next(b for b in _ok(client.get("/api/patrimonio/bens-resumo")) if b["id"] == bem["id"])
    assert resumo["situacao_uso"] == "EM_MANUTENCAO"
    concluir = {"data_conclusao": str(HOJE), "custo_real": 800, "resultado": "Revisão feita; freio novo",
                "valor_capitalizar": 0}
    _erro(client.post(f"/api/patrimonio/manutencoes/{m['id']}/concluir", json=concluir), "pendentes")
    s1, s2 = (s["id"] for s in m["servicos"])
    _erro(client.post(f"/api/patrimonio/manutencoes/{m['id']}/servicos", json={"servicos": [
        {"id": s1, "status": "CONCLUIDO"}, {"id": s2, "status": "CANCELADO"}]}), "exige observação")
    _ok(client.post(f"/api/patrimonio/manutencoes/{m['id']}/servicos", json={"servicos": [
        {"id": s1, "status": "CONCLUIDO"}, {"id": s2, "status": "CONCLUIDO"}]}))
    _erro(client.post(f"/api/patrimonio/manutencoes/{m['id']}/concluir", json={**concluir, "valor_capitalizar": 1000}),
          "não pode passar")
    m = _ok(client.post(f"/api/patrimonio/manutencoes/{m['id']}/concluir", json={**concluir, "valor_capitalizar": 500}))
    assert m["status"] == "CONCLUIDA" and m["ajuste"]["status"] == "RASCUNHO"
    ajuste = _ok(client.get(f"/api/patrimonio/ajustes/{m['ajuste']['id']}"))
    assert ajuste["tipo_alteracao"] == "BENFEITORIA" and ajuste["origem"] == "MANUTENCAO" and ajuste["delta"] == 500
    lista = _ok(client.get(f"/api/patrimonio/manutencoes?bem_id={bem['id']}"))
    proxima = next(x for x in lista if x["status"] == "PROGRAMADA")
    assert proxima["data_programada"] == str(_mais_meses(HOJE, 3)) and len(proxima["servicos"]) == 2
    resumo = next(b for b in _ok(client.get("/api/patrimonio/bens-resumo")) if b["id"] == bem["id"])
    assert resumo["situacao_uso"] == "EM_USO"
    _ok(client.post("/api/patrimonio/manutencoes", json={**base, "tipo": "CORRETIVA", "servicos": base["servicos"][:1],
                                                         "data_programada": str(HOJE + timedelta(days=5))}), 201)
    painel = _ok(client.get("/api/patrimonio/painel"))
    assert [x["tipo"] for x in painel["proximas_manutencoes"]] == ["CORRETIVA"]
    assert len(_ok(client.get(f"/api/patrimonio/bens/{bem['id']}/ficha"))["manutencoes"]) == 3


def _mais_meses(d: date, meses: int) -> date:
    from app.modules.patrimonio.gestao import somar_meses
    return somar_meses(d, meses)


# ---- ERP-0230 seguros -------------------------------------------------------------------------------------------

def test_seguro_com_coberturas_titulos_conflito_e_renovacao(client):
    a, b = _bem(client, "SEG-1"), _bem(client, "SEG-2")
    seguradora = _id(client, "/api/cadastros/parceiros", "nome", "Distribuidora Beta Ltda")
    apolice = {"apolice": "AP-2026-1", "seguradora": "Seguradora Exemplo", "seguradora_id": seguradora,
               "inicio_vigencia": str(HOJE - timedelta(days=10)), "fim_vigencia": str(HOJE + timedelta(days=20)),
               "franquia": 500, "premio_total": 1200, "parcelas": 3, "cobertura": "Incêndio e roubo",
               "gerar_titulos": True, "primeiro_vencimento": str(HOJE + timedelta(days=5)),
               "coberturas": [{"bem_id": a["id"], "valor_segurado": 12000, "risco": "Incêndio"},
                              {"bem_id": b["id"], "valor_segurado": 12000, "risco": "Roubo", "franquia": 300}]}
    assert client.post("/api/patrimonio/seguros", json={**apolice, "fim_vigencia": str(HOJE - timedelta(days=20))}
                       ).status_code == 422
    _erro(client.post("/api/patrimonio/seguros", json={**apolice, "coberturas": apolice["coberturas"] * 2}),
          "repetida")
    s = _ok(client.post("/api/patrimonio/seguros", json=apolice), 201)
    s = _ok(client.post(f"/api/patrimonio/seguros/{s['id']}/ativar"))
    assert s["situacao"] == "VIGENTE" and len(s["titulos"]) == 3 and sum(t["valor"] for t in s["titulos"]) == 1200
    outra = _ok(client.post("/api/patrimonio/seguros", json={**apolice, "apolice": "AP-2026-2", "gerar_titulos": False,
                                                             "coberturas": apolice["coberturas"][:1]}), 201)
    _erro(client.post(f"/api/patrimonio/seguros/{outra['id']}/ativar"), "já coberto")
    painel = _ok(client.get("/api/patrimonio/painel"))
    assert painel["seguros_vencendo"][0]["apolice"] == "AP-2026-1" and painel["bens_sem_seguro"] == 0
    nova = _ok(client.post(f"/api/patrimonio/seguros/{s['id']}/renovar", json={"apolice": "AP-2027-1"}), 201)
    assert nova["status"] == "RASCUNHO" and nova["inicio_vigencia"] == str(HOJE + timedelta(days=21))
    assert len(nova["coberturas"]) == 2
    s = _ok(client.post(f"/api/patrimonio/seguros/{s['id']}/cancelar", json={"motivo": "Troca de seguradora"}))
    assert s["situacao"] == "CANCELADA" and all(t["status"] == "CANCELADO" for t in s["titulos"])


# ---- ERP-0220 painel, ERP-0231 relatórios e importação ----------------------------------------------------------

def test_painel_relatorios_e_importacao_de_bens(client):
    grupo = _id(client, "/api/patrimonio/grupos", "codigo", "01")
    corte = HOJE.replace(day=1) - timedelta(days=1)
    csv = ("plaqueta;descricao;grupo;data_aquisicao;valor_aquisicao;depreciacao_acumulada;data_corte;localizacao;"
           "responsavel\n"
           f"IMP-1;Mesa de reunião;01;2024-01-10;6000,00;1200,00;{corte};Sala 3;Ana\n"
           "IMP-2;Armário;01;2025-05-02;2.400,00;;;;\n"
           "IMP-3;Sem grupo;99;2025-05-02;100;;;;\n")
    _erro(client.post("/api/patrimonio/importacoes", json={"conteudo": "plaqueta;descricao\nX;Y\n"}),
          "Colunas obrigatórias ausentes")
    sim = _ok(client.post("/api/patrimonio/importacoes", json={"conteudo": csv, "simular": True}), 201)
    assert (sim["criadas"], sim["rejeitadas"]) == (2, 1) and "grupo 99" in sim["resultado"][2]["erro"]
    assert not [b for b in _ok(client.get("/api/patrimonio/bens-resumo")) if b["plaqueta"].startswith("IMP")]
    _ok(client.post("/api/patrimonio/importacoes", json={"conteudo": csv, "simular": False}), 201)
    bens = {b["plaqueta"]: b for b in _ok(client.get("/api/patrimonio/bens-resumo"))}
    assert bens["IMP-1"]["depreciacao_acumulada"] == 1200 and bens["IMP-1"]["valor_contabil"] == 4800
    assert bens["IMP-1"]["responsavel"] == "Ana" and bens["IMP-2"]["valor_bruto"] == 2400
    assert len(_ok(client.get("/api/patrimonio/importacoes"))) == 2
    assert client.get("/api/patrimonio/importacoes/modelo").text.startswith("plaqueta;descricao;grupo")
    _ok(client.put(f"/api/patrimonio/bens/{bens['IMP-2']['id']}/info", json={"situacao_uso": "OCIOSO"}))

    painel = _ok(client.get("/api/patrimonio/painel"))
    assert painel["bens_total"] == 2 and painel["bens_ociosos"] == 1 and painel["ativos_em_uso"] == 1
    assert painel["valor_bruto_total"] == 8400 and painel["depreciacao_acumulada"] == 1200
    assert painel["bens_sem_localizacao"] == 1 and painel["indicadores"][0]["valor"] == 7200

    pos = _ok(client.get(f"/api/patrimonio/relatorios/posicao?grupo_id={grupo}"))
    assert pos["totais"] == {"valor_original": 8400, "depreciacao": 1200, "valor_liquido": 7200}
    assert [b["plaqueta"] for b in pos["bens_sem_localizacao"]] == ["IMP-2"]
    r = client.get("/api/patrimonio/relatorios/posicao?formato=csv")
    assert r.status_code == 200 and "IMP-1" in r.text
    contas = _ok(client.get("/api/patrimonio/relatorios/contas"))
    assert contas[0]["saldo"] == 8400 and contas[0]["diferenca"] == 8400 - contas[0]["saldo_contabil"]
    mov = _ok(client.get(f"/api/patrimonio/relatorios/movimentacao?inicio={HOJE - timedelta(days=30)}&fim={HOJE}"))
    assert mov["aquisicoes"] == [] and mov["depreciacao_periodo"] == 0
    assert client.get(f"/api/patrimonio/relatorios/movimentacao?inicio={HOJE}&fim={HOJE - timedelta(days=1)}"
                      ).status_code == 422
