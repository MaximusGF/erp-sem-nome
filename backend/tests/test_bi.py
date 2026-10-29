"""BI analytics e inteligência (Atlas ERP-0384 a ERP-0396): painel executivo com rastreio até o documento, KPIs com
metas e desvios, construtor de relatórios, dashboards, aging, margem, projeção de caixa, previsão estatística,
anomalias, alertas gerenciais, relatórios agendados e auditoria de dados.

Os números são conferidos contra dados criados no próprio teste (por diferença, quando a carga de demonstração
já tem movimento na mesma métrica)."""
from datetime import date, datetime, timedelta

from app import agendador
from app.database import SessionLocal
from tests.test_comercial_crm import _nota, _pedido
from tests.test_nfe import _id

API = "/api/bi"
HOJE = date.today()


def _admin_id(client):
    return next(u["id"] for u in client.get(f"{API}/usuarios").json() if u["email"] == "admin@erp.local")


def _metrica(client, codigo, inicio=None, fim=None):
    params = {"inicio": str(inicio or HOJE.replace(day=1)), "fim": str(fim or HOJE)}
    r = client.get(f"{API}/metricas/{codigo}/documentos", params=params)
    assert r.status_code == 200, r.text
    return r.json()


def _titulo(client, tipo="PAGAR", valor=1000, numero="BI-001", vencimento=None, emissao=None, **extra):
    filtro = "eh_fornecedor" if tipo == "PAGAR" else "eh_cliente"
    parceiro = client.get(f"/api/cadastros/parceiros?{filtro}=true").json()[0]
    vencimento = vencimento or HOJE
    r = client.post("/api/financeiro/titulos", json={
        "tipo": tipo, "numero": numero, "parceiro_id": parceiro["id"],
        "emissao": str(emissao or min(vencimento, HOJE) - timedelta(days=10)), "vencimento": str(vencimento),
        "valor": valor, "confirmar_duplicidade": True, **extra})
    assert r.status_code == 201, r.text
    return r.json()


def _estoque(client, quantidade=500):
    tipo = _id(client, "/api/movimentos/tipos", "codigo", "3.1.01")
    produto = _id(client, "/api/cadastros/produtos", "codigo", "1001")
    mov = client.post("/api/movimentos", json={"tipo_id": tipo, "itens": [
        {"produto_id": produto, "quantidade": quantidade, "preco_unitario": 30}]}).json()
    assert client.post(f"/api/movimentos/{mov['id']}/concluir").status_code == 200


def _mover_nota(nota_id: int, data: date):
    with SessionLocal() as db:
        from app.modules.movimentos.models import Movimento
        m = db.get(Movimento, nota_id)
        m.data_emissao = m.data_entrada_saida = data
        db.commit()


# ---- painel executivo e rastreio até o documento (ERP-0384) ----------------------------------------------------

def test_painel_executivo_rastreia_faturamento_ate_a_nota(client):
    _estoque(client)
    antes = _metrica(client, "FATURAMENTO")["valor"]
    nota = _nota(client, 10)
    depois = _metrica(client, "FATURAMENTO")
    assert round(depois["valor"] - antes, 2) == round(nota["valor_total"], 2)
    doc = next(d for d in depois["documentos"] if d["id"] == nota["id"])
    assert doc["link"] == f"/movimentos/{nota['id']}" and doc["valor"] == nota["valor_total"]
    assert depois["confere"] is True  # a soma dos documentos reproduz o número

    painel = client.get(f"{API}/executivo").json()
    vendas = next(m for m in painel["modulos"] if m["modulo"] == "VENDAS")
    fat = next(x for x in vendas["metricas"] if x["codigo"] == "FATURAMENTO")
    assert fat["valor"] == depois["valor"]
    assert len(painel["serie_faturamento"]) == 12 and painel["serie_faturamento"][-1]["valor"] == depois["valor"]
    assert {m["modulo"] for m in painel["modulos"]} >= {"VENDAS", "FINANCEIRO", "CONTABIL", "ESTOQUE", "RH"}

    r = client.get(f"{API}/executivo", params={"inicio": str(HOJE), "fim": str(HOJE - timedelta(days=1))})
    assert r.status_code == 422 and "anterior à inicial" in r.json()["detail"]
    assert client.get(f"{API}/metricas/NAO_EXISTE/documentos").status_code == 422


def test_painel_respeita_a_filial_e_a_permissao_do_modulo(client):
    _estoque(client)
    nota = _nota(client, 5)
    outra = client.get(f"{API}/metricas/FATURAMENTO/documentos", headers={"X-Filial-Id": "999999"})
    assert outra.status_code == 403  # filial sem acesso
    # usuário só com o painel do BI não vê o faturamento (falta MOV_VENDA)
    perfil = client.post("/api/perfis", json={"codigo": "BIPAINEL", "nome": "Só painel BI", "sistema": "GLOBAIS",
                                              "permissoes": [{"recurso": "BI_PAINEL", "acoes": ["consultar"]}]})
    assert perfil.status_code == 201, perfil.text
    u = client.post("/api/usuarios", json={"nome": "Analista BI", "email": "analista.bi@erp.local",
                                           "senha": "Teste@1234", "trocar_senha": False})
    assert u.status_code == 201, u.text
    coligada = client.get("/api/coligadas").json()[0]["id"]
    acesso = client.put(f"/api/usuarios/{u.json()['id']}/acessos", json={
        "acessos": [{"coligada_id": coligada, "sistema": "GLOBAIS", "perfil_id": perfil.json()["id"],
                     "supervisor": False}], "filiais": []})
    assert acesso.status_code == 200, acesso.text
    token = client.post("/api/auth/login", data={"username": "analista.bi@erp.local",
                                                 "password": "Teste@1234"}).json()["access_token"]
    h = {"Authorization": f"Bearer {token}"}
    painel = client.get(f"{API}/executivo", headers=h)
    assert painel.status_code == 200, painel.text
    assert all(m["modulo"] != "VENDAS" for m in painel.json()["modulos"])
    assert client.get(f"{API}/metricas/FATURAMENTO/documentos", headers=h).status_code == 403
    assert nota["id"]


# ---- KPIs com metas e desvios ----------------------------------------------------------------------------------

def test_indicador_com_formula_meta_desvio_e_rastreio(client):
    _estoque(client)
    _nota(client, 10)
    rl = _metrica(client, "RECEITA_LIQUIDA")["valor"]
    mb = _metrica(client, "MARGEM_BRUTA")["valor"]
    r = client.post(f"{API}/indicadores", json={
        "codigo": "MARGEM_PCT", "nome": "Margem bruta %", "modulo": "VENDAS",
        "formula": "MARGEM_BRUTA / RECEITA_LIQUIDA * 100", "unidade": "PERCENTUAL", "meta": 90, "sentido": "MAIOR",
        "tolerancia_percentual": 5})
    assert r.status_code == 201, r.text
    ind = r.json()
    linha = next(i for i in client.get(f"{API}/indicadores/desvios").json()["indicadores"] if i["codigo"] == "MARGEM_PCT")
    esperado = round(mb / rl * 100, 2)
    assert linha["valor"] == esperado
    assert linha["desvio"] == round(esperado - 90, 2)
    assert linha["situacao"] == ("OK" if esperado >= 90 else "ATENCAO" if esperado >= 90 * 0.95 else "CRITICO")
    rastreio = client.get(f"{API}/indicadores/{ind['id']}/rastreio").json()
    assert {x["metrica"] for x in rastreio["rastreio"]} == {"MARGEM_BRUTA", "RECEITA_LIQUIDA"}
    assert all(x["documentos"] for x in rastreio["rastreio"])
    hist = client.get(f"{API}/indicadores/{ind['id']}/historico", params={"meses": 3}).json()
    assert len(hist) == 3 and hist[-1]["valor"] == esperado
    assert client.post(f"{API}/indicadores/padrao").json()["criados"]


def test_indicador_com_formula_invalida_e_recusado(client):
    base = {"codigo": "RUIM", "nome": "Ruim", "unidade": "NUMERO", "sentido": "MAIOR"}
    r = client.post(f"{API}/indicadores", json={**base, "formula": "FATURAMENTO / / 2"})
    assert r.status_code == 422 and "Fórmula inválida" in r.json()["detail"]
    r = client.post(f"{API}/indicadores", json={**base, "formula": "FATURAMENTO * LUCRO_MAGICO"})
    assert r.status_code == 422 and "Métrica desconhecida na fórmula: LUCRO_MAGICO" in r.json()["detail"]
    r = client.post(f"{API}/indicadores", json={**base, "formula": "__import__('os').system('x')"})
    assert r.status_code == 422 and "Fórmula inválida" in r.json()["detail"]


# ---- construtor de relatórios (ERP-0385) -----------------------------------------------------------------------

def test_construtor_monta_consulta_sobre_o_cubo_e_exporta(client):
    _estoque(client)
    nota = _nota(client, 10)
    fat = _metrica(client, "FATURAMENTO", HOJE, HOJE)["valor"]
    corpo = {"nome": "Faturamento por cliente", "dataset": "faturamento", "campos": ["parceiro"],
             "metricas": ["valor_total", "quantidade"], "filtros": [], "ordenacao": "-valor_total",
             "limite_linhas": 100, "periodo": "HOJE", "exportacao_autorizada": True}
    r = client.post(f"{API}/relatorios", json=corpo)
    assert r.status_code == 201, r.text
    rel = r.json()
    res = client.post(f"{API}/relatorios/{rel['id']}/executar").json()
    assert round(res["totais"]["valor_total"], 2) == round(fat, 2)
    assert res["linhas"] == sorted(res["linhas"], key=lambda x: -x["valor_total"])
    filtrado = client.post(f"{API}/relatorios/previa", json={**corpo, "filtros": [
        {"campo": "documento", "operador": "=", "valor": nota["numero"], "tipo": "NUMERO"}]}).json()
    assert round(filtrado["totais"]["valor_total"], 2) == round(nota["valor_total"], 2)
    arq = client.post(f"{API}/relatorios/{rel['id']}/exportar", params={"formato": "csv"})
    assert arq.status_code == 200 and arq.content.decode("utf-8-sig").startswith("Cliente;Valor total;Quantidade")


def test_construtor_recusa_campo_fora_do_dataset_e_exportacao_nao_autorizada(client):
    corpo = {"nome": "Ruim", "dataset": "faturamento", "campos": ["conta"], "metricas": ["valor_total"],
             "periodo": "MES_ATUAL"}
    r = client.post(f"{API}/relatorios", json=corpo)
    assert r.status_code == 422 and "não pertence ao dataset" in r.json()["detail"]
    ok = client.post(f"{API}/relatorios", json={**corpo, "campos": ["parceiro"], "exportacao_autorizada": False})
    r = client.post(f"{API}/relatorios/{ok.json()['id']}/exportar", params={"formato": "xlsx"})
    assert r.status_code == 422 and "Exportação não autorizada" in r.json()["detail"]


# ---- dashboards configuráveis (ERP-0388) -----------------------------------------------------------------------

def test_dashboard_com_widgets_de_metrica_kpi_e_relatorio(client):
    _estoque(client)
    _nota(client, 4)
    client.post(f"{API}/indicadores", json={"codigo": "FAT_KPI", "nome": "Faturamento", "formula": "FATURAMENTO",
                                            "unidade": "MOEDA", "meta": 1000, "sentido": "MAIOR"})
    r = client.post(f"{API}/dashboards", json={
        "nome": "Diretoria", "layout": 3, "periodicidade_atualizacao": "5MIN", "periodo": "MES_ATUAL",
        "compartilhamento": "COLIGADA", "cards": [
            {"titulo": "Faturamento", "tipo_grafico": "NUMERO", "metrica": "FATURAMENTO", "posicao": 1},
            {"titulo": "Meta de faturamento", "tipo_grafico": "MEDIDOR", "metrica": "KPI:FAT_KPI", "posicao": 2},
            {"titulo": "Evolução", "tipo_grafico": "LINHA", "metrica": "FATURAMENTO", "posicao": 3, "largura": 2,
             "filtros": {"meses": 6}},
            {"titulo": "A receber", "tipo_grafico": "TABELA", "metrica": "CONTAS_RECEBER", "posicao": 4}]})
    assert r.status_code == 201, r.text
    dados = client.get(f"{API}/dashboards/{r.json()['id']}/dados").json()
    cards = {c["titulo"]: c for c in dados["cards"]}
    fat = _metrica(client, "FATURAMENTO")["valor"]
    assert cards["Faturamento"]["valor"] == fat
    assert cards["Meta de faturamento"]["valor"] == fat and cards["Meta de faturamento"]["meta"] == 1000
    assert len(cards["Evolução"]["serie"]) == 6 and cards["Evolução"]["serie"][-1]["valor"] == fat
    assert cards["A receber"]["documentos"]


def test_dashboard_recusa_medidor_sem_meta_e_linha_de_posicao(client):
    base = {"nome": "Ruim", "layout": 2, "periodicidade_atualizacao": "MANUAL", "periodo": "MES_ATUAL",
            "compartilhamento": "PRIVADO"}
    r = client.post(f"{API}/dashboards", json={**base, "cards": [
        {"titulo": "Estoque", "tipo_grafico": "LINHA", "metrica": "ESTOQUE_VALOR", "posicao": 1}]})
    assert r.status_code == 422 and "posição atual" in r.json()["detail"]
    r = client.post(f"{API}/dashboards", json={**base, "cards": []})
    assert r.status_code == 422 and "1 a 24 widgets" in r.json()["detail"]


# ---- aging (ERP-0389) ------------------------------------------------------------------------------------------

def test_aging_por_faixas_configuraveis_na_data_de_corte(client):
    base = client.get(f"{API}/aging", params={"tipo": "PAGAR", "faixas": "15,45"}).json()
    _titulo(client, valor=1000, numero="AG-1", vencimento=HOJE - timedelta(days=20), juros_mes=3, multa_percentual=2)
    _titulo(client, valor=500, numero="AG-2", vencimento=HOJE + timedelta(days=5))
    t3 = _titulo(client, valor=800, numero="AG-3", vencimento=HOJE - timedelta(days=60))
    conta = client.get("/api/financeiro/contas").json()[0]
    r = client.post(f"/api/financeiro/titulos/{t3['id']}/baixas", json={
        "data": str(HOJE), "valor": 300, "conta_bancaria_id": conta["id"]})
    assert r.status_code == 201, r.text
    res = client.get(f"{API}/aging", params={"tipo": "PAGAR", "faixas": "15,45"}).json()
    faixas = {f["faixa"]: f for f in res["faixas"]}
    antes = {f["faixa"]: f for f in base["faixas"]}
    assert round(faixas["16 a 45"]["saldo"] - antes["16 a 45"]["saldo"], 2) == 1000
    assert round(faixas["A vencer"]["saldo"] - antes["A vencer"]["saldo"], 2) == 500
    assert round(faixas["Acima de 45"]["saldo"] - antes["Acima de 45"]["saldo"], 2) == 500  # 800 − baixa de 300
    t1 = next(t for t in res["titulos"] if t["documento"].startswith("AG-1"))
    assert t1["atraso"] == 20 and t1["multa"] == 20 and t1["juros"] == 20  # 2% e 3% a.m. × 20/30
    assert t1["saldo_atualizado"] == 1040
    # na véspera da baixa, o AG-3 ainda tinha os 800
    ontem = client.get(f"{API}/aging", params={"tipo": "PAGAR", "faixas": "15,45",
                                               "data_corte": str(HOJE - timedelta(days=1))}).json()
    assert next(t for t in ontem["titulos"] if t["documento"].startswith("AG-3"))["saldo"] == 800


def test_aging_recusa_faixas_fora_de_ordem(client):
    r = client.get(f"{API}/aging", params={"faixas": "60,30"})
    assert r.status_code == 422 and "ordem crescente" in r.json()["detail"]


# ---- margem e rentabilidade (ERP-0390) -------------------------------------------------------------------------

def test_margem_de_contribuicao_por_sku_confere_com_os_itens(client):
    _estoque(client)
    nota = _nota(client, 10)
    res = client.get(f"{API}/margem", params={"inicio": str(HOJE), "fim": str(HOJE), "agrupar": "NOTA"}).json()
    g = next(x for x in res["grupos"] if x["chave"] == f"NF {nota['numero']}")
    item = client.get(f"/api/movimentos/{nota['id']}").json()["itens"][0]
    receita = round(item["valor_bruto"] - item["valor_desconto"] - item["valor_icms"] - item["valor_pis"]
                    - item["valor_cofins"], 2)
    cmv = round(item["quantidade"] * item["custo_unitario"], 2)
    assert g["receita_liquida"] == receita and g["cmv"] == cmv
    comissao = round((item["valor_bruto"] - item["valor_desconto"]) * 0.03, 2) if g["comissoes"] else 0
    assert g["margem_contribuicao"] == round(receita - cmv - g["frete"] - g["comissoes"], 2)
    assert g["comissoes"] >= 0 and comissao >= 0
    sku = client.get(f"{API}/margem", params={"inicio": str(HOJE), "fim": str(HOJE), "agrupar": "SKU"}).json()
    assert round(sum(x["margem_contribuicao"] for x in sku["grupos"]), 2) == sku["totais"]["margem_contribuicao"]
    r = client.get(f"{API}/margem", params={"agrupar": "COR"})
    assert r.status_code == 422 and "Agrupamento inválido" in r.json()["detail"]


# ---- projeção de fluxo de caixa (ERP-0391) ---------------------------------------------------------------------

def test_projecao_de_caixa_aplica_probabilidade_e_alerta_saldo_minimo(client):
    _titulo(client, "RECEBER", 2000, "FX-R", vencimento=HOJE + timedelta(days=3))
    _titulo(client, "PAGAR", 1500, "FX-P", vencimento=HOJE + timedelta(days=5))
    cheio = client.post(f"{API}/fluxo/projecao", json={"horizonte_dias": 10, "probabilidade_recebimento": 100,
                                                      "incluir_pedidos": False, "incluir_recorrentes": False}).json()
    meio = client.post(f"{API}/fluxo/projecao", json={"horizonte_dias": 10, "probabilidade_recebimento": 50,
                                                     "incluir_pedidos": False, "incluir_recorrentes": False,
                                                     "saldo_minimo": 10_000_000}).json()
    dia = str(HOJE + timedelta(days=3))
    e_cheio = next(d for d in cheio["dias"] if d["dia"] == dia)["entradas"]
    e_meio = next(d for d in meio["dias"] if d["dia"] == dia)["entradas"]
    assert e_cheio >= 2000 and round(e_meio, 2) == round(e_cheio / 2, 2)
    assert round(cheio["saldo_final"] - meio["saldo_final"], 2) == round(cheio["entradas"] - meio["entradas"], 2)
    assert meio["alertas"] and any(t["documento"].startswith("FX-R") for t in meio["titulos_previstos"])
    r = client.post(f"{API}/fluxo/projecao", json={"horizonte_dias": 400})
    assert r.status_code == 422 and "Horizonte entre 1 e 365" in r.json()["detail"]


# ---- previsão estatística (ERP-0392) ---------------------------------------------------------------------------

def test_previsao_por_tendencia_linear_sobre_o_faturamento(client):
    _estoque(client, 2000)
    valores = []
    for i, qtd in enumerate((10, 20, 30, 40)):  # 4 meses com faturamento crescendo em linha reta
        a, m = HOJE.year, HOJE.month - (4 - i)
        while m <= 0:
            a, m = a - 1, m + 12
        nota = _nota(client, qtd)
        _mover_nota(nota["id"], date(a, m, 10))
        valores.append(nota["valor_total"])
    r = client.post(f"{API}/previsoes", json={"nome": "Faturamento 3 meses", "variavel_alvo": "FATURAMENTO",
                                             "metodo": "TENDENCIA_LINEAR", "janela_treinamento": 4, "horizonte": 2,
                                             "confianca": 95, "premissas": "Sem mudança de preço"})
    assert r.status_code == 201, r.text
    p = r.json()
    previstos = [x for x in p["pontos"] if x["tipo"] == "PREVISTO"]
    historico = [x["valor"] for x in p["pontos"] if x["tipo"] == "HISTORICO"]
    assert historico == valores and p["periodos_usados"] == 4
    passo = valores[1] - valores[0]
    assert abs(previstos[0]["valor"] - (valores[-1] + passo)) < 0.05
    assert abs(previstos[1]["valor"] - (valores[-1] + 2 * passo)) < 0.05
    assert previstos[0]["inferior"] <= previstos[0]["valor"] <= previstos[0]["superior"]
    assert p["mape"] is not None and p["mape"] < 1


def test_previsao_recusa_historico_insuficiente(client):
    r = client.post(f"{API}/previsoes", json={"nome": "Sazonal", "variavel_alvo": "COMPRAS", "metodo": "SAZONAL",
                                             "janela_treinamento": 24, "horizonte": 3})
    assert r.status_code == 422 and "Histórico insuficiente" in r.json()["detail"]
    r = client.post(f"{API}/previsoes", json={"nome": "Posição", "variavel_alvo": "CONTAS_RECEBER",
                                             "metodo": "MEDIA_MOVEL"})
    assert r.status_code == 422 and "posição atual" in r.json()["detail"]


# ---- detecção de anomalias (ERP-0393) --------------------------------------------------------------------------

def test_anomalias_zscore_e_duplicidade_com_decisao(client):
    admin = _admin_id(client)
    for i in range(6):
        _titulo(client, valor=100, numero=f"AN-{i}", emissao=HOJE - timedelta(days=i))
    _titulo(client, valor=50000, numero="AN-X", emissao=HOJE)
    r = client.post(f"{API}/anomalias/regras", json={"nome": "Pagamentos atípicos", "processo": "PAGAMENTOS",
                                                    "metodo": "ZSCORE", "limite_sensibilidade": 2,
                                                    "janela_dias": 7, "responsavel_id": admin})
    assert r.status_code == 201, r.text
    res = client.post(f"{API}/anomalias/regras/{r.json()['id']}/executar").json()
    assert res["novos"] >= 1
    alerta = next(a for a in client.get(f"{API}/anomalias").json() if a["documento"].startswith("Título AN-X"))
    assert alerta["motivo"] == "VALOR_ATIPICO" and alerta["valor"] == 50000 and alerta["score"] >= 2
    # rodar de novo não duplica
    assert client.post(f"{API}/anomalias/regras/{r.json()['id']}/executar").json()["novos"] == 0
    dup = client.post(f"{API}/anomalias/regras", json={"nome": "Duplicados", "processo": "PAGAMENTOS",
                                                      "metodo": "DUPLICIDADE", "limite_sensibilidade": 3,
                                                      "janela_dias": 7, "responsavel_id": admin}).json()
    assert client.post(f"{API}/anomalias/regras/{dup['id']}/executar").json()["novos"] >= 5
    r = client.post(f"{API}/anomalias/{alerta['id']}/decidir", json={"decisao": "PROCEDENTE", "justificativa": "ok"})
    assert r.status_code == 422 and "Justifique" in r.json()["detail"]
    r = client.post(f"{API}/anomalias/{alerta['id']}/decidir",
                    json={"decisao": "IMPROCEDENTE", "justificativa": "Compra de máquina aprovada em ata"})
    assert r.status_code == 200 and r.json()["estado"] == "ENCERRADO"
    r = client.post(f"{API}/anomalias/{alerta['id']}/decidir",
                    json={"decisao": "PROCEDENTE", "justificativa": "Mudança de ideia sem motivo"})
    assert r.status_code == 422 and "já encerrado" in r.json()["detail"]
    notifs = client.get("/api/workflow/notificacoes").json()["itens"]
    assert any(n["tipo"] == "ANOMALIA" for n in notifs)


def test_regra_de_anomalia_recusa_sensibilidade_invalida(client):
    r = client.post(f"{API}/anomalias/regras", json={"nome": "Ruim", "processo": "VENDAS", "metodo": "ZSCORE",
                                                    "limite_sensibilidade": 0.2, "janela_dias": 30,
                                                    "responsavel_id": _admin_id(client)})
    assert r.status_code == 422 and "Sensibilidade do z-score" in r.json()["detail"]


# ---- alertas gerenciais (ERP-0394) -----------------------------------------------------------------------------

def test_alerta_dispara_notifica_escala_e_resolve(client):
    admin = _admin_id(client)
    base = _metrica(client, "CONTAS_PAGAR")["valor"]
    _titulo(client, valor=1234.56, numero="AL-1")
    r = client.post(f"{API}/alertas", json={
        "evento": "Contas a pagar acima do limite", "indicador": "CONTAS_PAGAR", "operador": ">",
        "valor_limite": base + 1000, "janela_avaliacao": "MES_ATUAL", "destinatarios": [admin], "canal": "SISTEMA",
        "escalonar_para_id": admin, "escalonar_apos_horas": 1})
    assert r.status_code == 201, r.text
    alerta = r.json()
    av = client.post(f"{API}/alertas/{alerta['id']}/avaliar").json()
    assert av["disparou"] is True and av["valor"] == round(base + 1234.56, 2)
    notif = client.get(f"{API}/alertas/notificacoes", params={"alerta_id": alerta["id"]}).json()[0]
    assert notif["status"] == "DISPARADO" and notif["destinatarios"] == 1
    assert any(n["tipo"] == "ALERTA" and "Contas a pagar" in n["titulo"]
               for n in client.get("/api/workflow/notificacoes").json()["itens"])
    with SessionLocal() as db:  # passou uma hora sem reconhecimento
        from app.modules.bi.models import NotificacaoAlertaBI
        db.get(NotificacaoAlertaBI, notif["id"]).data = datetime.now() - timedelta(hours=2)
        db.commit()
    client.post(f"{API}/alertas/{alerta['id']}/avaliar")
    assert client.get(f"{API}/alertas/notificacoes", params={"alerta_id": alerta["id"]}).json()[0]["escalonado"]
    assert client.post(f"{API}/alertas/notificacoes/{notif['id']}/reconhecer").json()["status"] == "RECONHECIDO"
    client.put(f"{API}/alertas/{alerta['id']}", json={**alerta, "valor_limite": base + 99999})
    assert client.post(f"{API}/alertas/{alerta['id']}/avaliar").json()["disparou"] is False
    assert client.get(f"{API}/alertas/notificacoes", params={"alerta_id": alerta["id"]}).json()[0]["status"] == "RESOLVIDO"
    assert "alertas gerenciais" in agendador.executar("bi_alertas")["resultado"]


def test_alerta_recusa_indicador_desconhecido_e_sem_destinatario(client):
    base = {"evento": "Alerta ruim", "operador": ">", "valor_limite": 1, "janela_avaliacao": "MES_ATUAL", "canal": "SISTEMA"}
    r = client.post(f"{API}/alertas", json={**base, "indicador": "LUCRO_MAGICO", "destinatarios": [1]})
    assert r.status_code == 422 and "Métrica desconhecida" in r.json()["detail"]
    r = client.post(f"{API}/alertas", json={**base, "indicador": "FATURAMENTO", "destinatarios": []})
    assert r.status_code == 422 and "destinatário" in r.json()["detail"]


# ---- relatórios agendados (ERP-0395) ---------------------------------------------------------------------------

def test_relatorio_agendado_gera_arquivo_protegido_e_avisa(client):
    admin = _admin_id(client)
    _titulo(client, "RECEBER", 700, "AGD-1", vencimento=HOJE - timedelta(days=40))
    rel = client.post(f"{API}/relatorios", json={"nome": "Aging a receber", "tipo": "AGING", "periodo": "HOJE",
                                                 "parametros": {"tipo": "RECEBER", "faixas": [30, 60]}}).json()
    r = client.post(f"{API}/agendamentos", json={"relatorio_id": rel["id"], "nome": "Aging diário",
                                                "destinatarios": [admin], "formato": "csv", "periodicidade": "SEMANAL",
                                                "horario": "07:30", "dia_semana": 1, "validade_link_dias": 3})
    assert r.status_code == 201, r.text
    ag = r.json()
    assert ag["cron"] == "30 7 * * 1"
    prox = datetime.fromisoformat(ag["proxima_execucao"])
    assert prox > datetime.now()
    with SessionLocal() as db:  # chegou a hora
        from app.modules.bi.models import AgendamentoBI
        db.get(AgendamentoBI, ag["id"]).proxima_execucao = datetime.now() - timedelta(minutes=1)
        db.commit()
    res = agendador.executar("bi_relatorios_agendados")
    assert res["sucesso"] and "1 gerado" in res["resultado"]
    ex = client.get(f"{API}/execucoes", params={"agendamento_id": ag["id"]}).json()[0]
    assert ex["status"] == "SUCESSO" and ex["notificados"] == 1 and ex["linhas"] >= 1
    arq = client.get(f"/api{ex['url_protegida']}")
    assert arq.status_code == 200 and "AGD-1" in arq.content.decode("utf-8-sig")
    assert client.get(f"{API}/execucoes/{ex['id']}/arquivo", params={"token": "errado"}).status_code == 403
    novo = client.get(f"{API}/agendamentos").json()[0]
    assert datetime.fromisoformat(novo["proxima_execucao"]) > datetime.now()
    assert any(n["tipo"] == "RELATORIO" for n in client.get("/api/workflow/notificacoes").json()["itens"])


def test_agendamento_recusa_cron_invalido(client):
    rel = client.post(f"{API}/relatorios", json={"nome": "KPIs", "tipo": "INDICADORES", "periodo": "MES_ATUAL"}).json()
    r = client.post(f"{API}/agendamentos", json={"relatorio_id": rel["id"], "nome": "Errado",
                                                "destinatarios": [_admin_id(client)], "periodicidade": "CRON",
                                                "cron": "61 7 * * *"})
    assert r.status_code == 422 and "Expressão cron inválida" in r.json()["detail"]


# ---- auditoria de dados (ERP-0396) -----------------------------------------------------------------------------

def test_auditoria_encontra_saldo_divergente_e_trata(client):
    t = _titulo(client, valor=900, numero="AUD-1")
    with SessionLocal() as db:  # corrompe o saldo por fora das regras
        from app.modules.financeiro.models import Titulo
        db.get(Titulo, t["id"]).saldo = 850
        db.commit()
    r = client.post(f"{API}/auditorias", json={"entidade": "TITULOS", "regra": "SALDO_TITULO", "severidade": "ALTA"})
    assert r.status_code == 201, r.text
    a = r.json()
    inc = next(i for i in a["inconsistencias"] if i["documento_id"] == t["id"])
    assert inc["campo"] == "saldo" and inc["encontrado"] == "850.00" and inc["esperado"] == "900.00"
    assert inc["diferenca"] == -50 and a["divergencia_monetaria"] >= 50 and a["estado"] == "ABERTA"
    r = client.post(f"{API}/inconsistencias/{inc['id']}/tratar", json={"observacao": "Saldo corrigido no financeiro"})
    assert r.status_code == 200
    r = client.post(f"{API}/inconsistencias/{inc['id']}/tratar", json={"observacao": "De novo"})
    assert r.status_code == 422 and "já tratada" in r.json()["detail"]


def test_auditoria_recusa_regra_de_outra_entidade(client):
    r = client.post(f"{API}/auditorias", json={"entidade": "ESTOQUE", "regra": "SALDO_TITULO"})
    assert r.status_code == 422 and "não se aplica a ESTOQUE" in r.json()["detail"]


def test_auditoria_sem_achado_nos_dados_de_demonstracao(client):
    for entidade, regras in (("TITULOS", ("SALDO_TITULO", "STATUS_TITULO", "VENCIMENTO_EMISSAO", "TITULO_ORFAO")),
                             ("MOVIMENTOS", ("TOTAL_PRODUTOS", "NOTA_SEM_TITULO")), ("CONTABIL", ("PARTIDAS_DOBRADAS",)),
                             ("ESTOQUE", ("SALDO_NEGATIVO",))):
        for regra in regras:
            r = client.post(f"{API}/auditorias", json={"entidade": entidade, "regra": regra})
            assert r.status_code == 201, r.text
            assert r.json()["registros_invalidos"] == 0, (regra, r.json()["inconsistencias"][:3])
