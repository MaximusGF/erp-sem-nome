"""Produção e MRP (Atlas ERP-0244 a ERP-0257): centros, ficha técnica com versões e explosão, roteiro, custo padrão,
parâmetros de planejamento, MPS e MRP com conversão em OP e requisição de compra, ordem de produção com reserva,
requisição de materiais, apontamento com ponto de controle, inspeção em processo, paradas, entrada do acabado no
estoque, custos adicionais e rateio, custeio real × padrão, retrabalho com aprovação segregada e encerramento da OP
com variação."""
from datetime import date, datetime, timedelta

HOJE = date.today()


# ---- auxiliares -----------------------------------------------------------------------------------------------

def _ok(r, status=200):
    assert r.status_code == status, r.text
    return r.json()


def _erro(r, trecho):
    assert r.status_code == 422, r.text
    detalhe = str(r.json()["detail"])
    assert trecho.lower() in detalhe.lower(), detalhe
    return detalhe


def _segundo(client, email="producao2@erp.local"):
    u = _ok(client.post("/api/usuarios", json={"nome": "Segundo Supervisor", "email": email, "senha": "Teste@1234",
                                               "admin": True, "trocar_senha": False}), 201)
    token = client.post("/api/auth/login", data={"username": email, "password": "Teste@1234"}).json()["access_token"]
    return u["id"], {"Authorization": f"Bearer {token}"}


def _produto(client, codigo):
    return next(p["id"] for p in client.get("/api/cadastros/produtos").json() if p["codigo"] == codigo)


def _local(client):
    return next(l["id"] for l in client.get("/api/estoque/locais").json() if l["codigo"] == "01")


def _saldo(client, produto, local):
    for l in client.get("/api/estoque/saldos?somente_com_saldo=false").json():
        if l["produto_id"] == produto and l["local_id"] == local:
            return l
    return {"quantidade": 0, "disponivel": 0}


def _entrada(client, produto, local, quantidade, custo):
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


def _engenharia(client):
    """Acabado 3001 = 0,1 de 1001 + 0,5 de 1002 por unidade; roteiro mistura (10) → cura com inspeção (20)."""
    acabado, c1, c2 = _produto(client, "3001"), _produto(client, "1001"), _produto(client, "1002")
    centro = _ok(client.post("/api/producao/centros", json={
        "codigo": "MIX", "descricao": "Misturador", "horas_dia": 8, "recursos": 1, "eficiencia": 100,
        "custo_hora": 40, "custo_indireto_hora": 10}), 201)
    ficha = _ok(client.post("/api/producao/fichas", json={
        "produto_id": acabado, "validade_inicio": str(HOJE - timedelta(days=30)), "quantidade_base": 1,
        "itens": [{"componente_id": c1, "quantidade": "0.1"}, {"componente_id": c2, "quantidade": "0.5"}]}), 201)
    ficha = _ok(client.post(f"/api/producao/fichas/{ficha['id']}/ativar"))
    roteiro = _ok(client.post("/api/producao/roteiros", json={
        "produto_id": acabado, "validade_inicio": str(HOJE - timedelta(days=30)), "quantidade_referencia": 10,
        "operacoes": [{"sequencia": 10, "descricao": "Mistura", "centro_trabalho_id": centro["id"], "tempo_ciclo": 1},
                      {"sequencia": 20, "descricao": "Cura", "centro_trabalho_id": centro["id"], "tempo_ciclo": 1,
                       "inspecao": True}]}), 201)
    roteiro = _ok(client.post(f"/api/producao/roteiros/{roteiro['id']}/ativar"))
    return {"acabado": acabado, "c1": c1, "c2": c2, "centro": centro, "ficha": ficha, "roteiro": roteiro}


def _ordem(client, eng, quantidade=10):
    local = _local(client)
    op = _ok(client.post("/api/producao/ordens", json={
        "produto_id": eng["acabado"], "quantidade": quantidade, "data_inicio_prevista": str(HOJE),
        "data_fim_prevista": str(HOJE + timedelta(days=5)), "local_origem_id": local, "local_destino_id": local}), 201)
    op = _ok(client.post(f"/api/producao/ordens/{op['id']}/firmar"))
    return _ok(client.post(f"/api/producao/ordens/{op['id']}/liberar", json={}))


def _apontar(client, op, operacao, boa, finaliza=False, **extra):
    inicio = datetime.combine(HOJE, datetime.min.time()) + timedelta(hours=8)
    return client.post("/api/producao/apontamentos", json={
        "ordem_id": op["id"], "operacao_id": operacao["id"], "operador": "João", "data_inicio": inicio.isoformat(),
        "data_fim": (inicio + timedelta(hours=1)).isoformat(), "quantidade_boa": boa, "finaliza_operacao": finaliza}
        | extra)


def _op_produzida(client, eng, quantidade=10):
    """OP liberada → requisição atendida → apontamentos das duas operações (com inspeção) → entrada no estoque."""
    op = _ordem(client, eng, quantidade)
    comps = {c["produto_id"]: c for c in op["componentes"]}
    req = _ok(client.post("/api/producao/requisicoes", json={"ordem_id": op["id"], "itens": [
        {"componente_id": comps[eng["c1"]]["id"], "quantidade": quantidade * 0.1},
        {"componente_id": comps[eng["c2"]]["id"], "quantidade": quantidade * 0.5}]}), 201)
    _ok(client.post(f"/api/producao/requisicoes/{req['id']}/atender"))
    o10, o20 = op["operacoes"]
    _ok(_apontar(client, op, o10, quantidade, True), 201)
    insp = _ok(client.post("/api/producao/inspecoes", json={
        "ordem_id": op["id"], "operacao_id": o20["id"], "ponto_controle": "Resistência", "medicoes": [
            {"caracteristica": "MPa", "limite_inferior": 4, "limite_superior": 10}]}), 201)
    _ok(client.post(f"/api/producao/inspecoes/{insp['id']}/registrar", json={
        "inspetor": "Ana", "valores": [{"medicao_id": insp["medicoes"][0]["id"], "valor": 6}]}))
    _ok(_apontar(client, op, o20, quantidade, True), 201)
    _ok(client.post("/api/producao/entradas", json={"ordem_id": op["id"], "quantidade": quantidade}), 201)
    return _ok(client.get(f"/api/producao/ordens/{op['id']}"))


def _estoque_componentes(client, eng, qtd1=50, qtd2=100):
    local = _local(client)
    _entrada(client, eng["c1"], local, qtd1, 20)
    _entrada(client, eng["c2"], local, qtd2, 8)
    return local


# ---- ERP-0245/0246/0255 engenharia e custo padrão --------------------------------------------------------------

def test_engenharia_ficha_roteiro_e_custo_padrao(client):
    eng = _engenharia(client)
    _erro(client.post("/api/producao/centros", json={"codigo": "MIX", "descricao": "Duplicado"}), "mix")
    _erro(client.post("/api/producao/fichas", json={
        "produto_id": eng["acabado"], "validade_inicio": str(HOJE), "itens": [
            {"componente_id": eng["acabado"], "quantidade": 1}]}), "componente de si mesmo")
    _erro(client.put(f"/api/producao/fichas/{eng['ficha']['id']}", json={
        "produto_id": eng["acabado"], "validade_inicio": str(HOJE), "itens": [
            {"componente_id": eng["c1"], "quantidade": 1}]}), "rascunho")
    ficha = _ok(client.get(f"/api/producao/fichas/{eng['ficha']['id']}"))
    assert ficha["status"] == "ATIVA" and {x["componente_id"] for x in ficha["explosao"]} == {eng["c1"], eng["c2"]}
    nova = _ok(client.post(f"/api/producao/fichas/{ficha['id']}/nova-versao"), 201)
    assert nova["versao"] == 2 and nova["status"] == "RASCUNHO"
    assert len(_ok(client.get(f"/api/producao/roteiros/{eng['roteiro']['id']}"))["operacoes"]) == 2
    local = _estoque_componentes(client, eng)
    cp = _ok(client.post("/api/producao/custos-padrao", json={"produto_id": eng["acabado"], "local_id": local}), 201)
    # material 0,1 × 20 + 0,5 × 8 = 6; 2 h por 10 un = 0,2 h × 40 = 8 de MO e 0,2 × 10 = 2 de CIF
    assert cp["custo_material"] == 6 and cp["custo_mao_obra"] == 8 and cp["custo_indireto"] == 2
    cp = _ok(client.post(f"/api/producao/custos-padrao/{cp['id']}/aprovar"))
    assert cp["status"] == "VIGENTE" and cp["custo_unitario"] == 16
    _erro(client.post(f"/api/producao/custos-padrao/{cp['id']}/aprovar"), "vigente")
    assert _ok(client.get(f"/api/producao/rollup?produto_id={eng['acabado']}&local_id={local}"))["custo_unitario"] == 16
    assert client.get("/api/producao/fichas/999999").status_code == 404


# ---- ERP-0248/0247 plano mestre e MRP -------------------------------------------------------------------------

def test_mps_mrp_e_conversao(client):
    eng = _engenharia(client)
    local = _local(client)
    _erro(client.put(f"/api/producao/planejamento/{eng['acabado']}", json={"politica_lote": "FIXO"}),
          "quantidade do lote")
    _ok(client.put(f"/api/producao/planejamento/{eng['acabado']}", json={"origem": "FABRICAR", "lead_time_dias": 2}))
    _ok(client.put(f"/api/producao/planejamento/{eng['c1']}", json={"origem": "COMPRAR", "lead_time_dias": 5}))
    semana = HOJE + timedelta(days=7 - HOJE.weekday())
    mps = {"produto_id": eng["acabado"], "local_id": local, "semanas": [
        {"semana": str(semana), "demanda_prevista": 20, "quantidade_fabricar": 20},
        {"semana": str(semana), "demanda_prevista": 5, "quantidade_fabricar": 5}]}
    _erro(client.post("/api/producao/mps", json=mps), "semana repetida")
    m = _ok(client.post("/api/producao/mps", json=mps | {"semanas": mps["semanas"][:1]}), 201)
    m = _ok(client.post(f"/api/producao/mps/{m['id']}/firmar"))
    assert m["status"] == "FIRME"
    _erro(client.post(f"/api/producao/mps/{m['id']}/firmar"), "firme")
    _erro(client.post("/api/producao/mrp", json={"local_id": local, "considerar_mps": False, "considerar_pedidos": False}),
          "sem demanda")
    mrp = _ok(client.post("/api/producao/mrp", json={"local_id": local, "horizonte_dias": 30}), 201)
    recs = {r["produto_id"]: r for r in mrp["recomendacoes"]}
    assert recs[eng["acabado"]]["origem"] == "FABRICAR" and recs[eng["acabado"]]["quantidade_sugerida"] == 20
    assert recs[eng["c1"]]["origem"] == "COMPRAR" and recs[eng["c1"]]["necessidade_bruta"] == 2
    mrp = _ok(client.post(f"/api/producao/mrp/{mrp['id']}/converter", json={}))
    assert mrp["status"] == "CONVERTIDO" and mrp["requisicao_id"]
    op_id = next(r["ordem_id"] for r in mrp["recomendacoes"] if r["produto_id"] == eng["acabado"])
    op = _ok(client.get(f"/api/producao/ordens/{op_id}"))
    assert op["status"] == "PLANEJADA" and op["origem"] == "MRP" and op["quantidade"] == 20
    _erro(client.post(f"/api/producao/mrp/{mrp['id']}/converter", json={}), "convertido")


# ---- ERP-0249/0250/0251/0253/0254 execução da OP ------------------------------------------------------------------

def test_ordem_requisicao_apontamento_inspecao_e_entrada(client):
    eng = _engenharia(client)
    local = _estoque_componentes(client, eng)
    op = _ordem(client, eng, 10)
    assert op["status"] == "LIBERADA" and op["custo_padrao_unitario"] > 0
    comps = {c["produto_id"]: c for c in op["componentes"]}
    assert comps[eng["c1"]]["quantidade_reservada"] == 1
    assert _saldo(client, eng["c1"], local)["disponivel"] == 49
    _erro(client.post("/api/producao/requisicoes", json={"ordem_id": op["id"], "itens": [
        {"componente_id": comps[eng["c1"]]["id"], "quantidade": 5}]}), "justificativa do excesso")
    req = _ok(client.post("/api/producao/requisicoes", json={"ordem_id": op["id"], "itens": [
        {"componente_id": comps[eng["c1"]]["id"], "quantidade": 1},
        {"componente_id": comps[eng["c2"]]["id"], "quantidade": 5}]}), 201)
    req = _ok(client.post(f"/api/producao/requisicoes/{req['id']}/atender"))
    assert req["status"] == "ATENDIDA" and req["valor_total"] == 60
    assert _saldo(client, eng["c1"], local)["quantidade"] == 49
    o10, o20 = op["operacoes"]
    _erro(_apontar(client, op, o20, 5), "acima da que saiu da operação 10")
    _erro(_apontar(client, op, o10, 8, quantidade_refugo=2), "justificativa da perda")
    _ok(_apontar(client, op, o10, 10, True), 201)
    _erro(_apontar(client, op, o20, 10, True), "exige inspeção em processo aprovada")
    insp = _ok(client.post("/api/producao/inspecoes", json={
        "ordem_id": op["id"], "operacao_id": o20["id"], "ponto_controle": "Resistência", "medicoes": [
            {"caracteristica": "MPa", "limite_inferior": 4, "limite_superior": 10}]}), 201)
    _erro(client.post(f"/api/producao/inspecoes/{insp['id']}/registrar", json={
        "inspetor": "Ana", "valores": [{"medicao_id": insp["medicoes"][0]["id"], "valor": 2}]}), "exige evidência")
    insp = _ok(client.post(f"/api/producao/inspecoes/{insp['id']}/registrar", json={
        "inspetor": "Ana", "valores": [{"medicao_id": insp["medicoes"][0]["id"], "valor": 6}]}))
    assert insp["resultado"] == "APROVADO"
    _ok(_apontar(client, op, o20, 10, True), 201)
    _erro(client.post("/api/producao/entradas", json={"ordem_id": op["id"], "quantidade": 11}), "acima do produzido")
    ent = _ok(client.post("/api/producao/entradas", json={"ordem_id": op["id"], "quantidade": 10}), 201)
    assert ent["custo_unitario"] == op["custo_padrao_unitario"]
    assert _ok(client.get(f"/api/producao/ordens/{op['id']}"))["status"] == "CONCLUIDA"
    assert _saldo(client, eng["acabado"], local)["quantidade"] >= 10
    assert client.get("/api/producao/ordens/999999").status_code == 404


# ---- ERP-0252 paradas e perdas -------------------------------------------------------------------------------------

def test_paradas_ocorrencias_tratativa(client):
    eng = _engenharia(client)
    inicio = datetime.combine(HOJE, datetime.min.time()) + timedelta(hours=9)
    corpo = {"centro_trabalho_id": eng["centro"]["id"], "inicio": inicio.isoformat(),
             "fim": (inicio + timedelta(minutes=30)).isoformat(), "motivo_parada": "QUEBRA",
             "ocorrencias": [{"motivo": "Correia", "duracao_minutos": 40}]}
    _erro(client.post("/api/producao/paradas", json=corpo), "maior que a duração")
    p = _ok(client.post("/api/producao/paradas", json=corpo | {"fim": None, "ocorrencias": []}), 201)
    assert p["status"] == "ABERTA"
    _erro(client.post(f"/api/producao/paradas/{p['id']}/tratar", json={
        "responsavel_tratamento": "Manutenção", "tratativa": "Troca da correia"}), "encerrada")
    p = _ok(client.post(f"/api/producao/paradas/{p['id']}/encerrar", json={
        "fim": (inicio + timedelta(minutes=90)).isoformat()}))
    # 1,5 h × (40 + 10) por hora do centro
    assert p["duracao_minutos"] == 90 and p["custo"] == 75
    p = _ok(client.post(f"/api/producao/paradas/{p['id']}/tratar", json={
        "responsavel_tratamento": "Manutenção", "tratativa": "Troca da correia"}))
    assert p["status"] == "TRATADA"


# ---- ERP-0255/0256/0257 custeio, retrabalho e encerramento ---------------------------------------------------------

def test_custos_retrabalho_e_encerramento_com_variacao(client):
    segundo_id, h2 = _segundo(client)
    eng = _engenharia(client)
    _estoque_componentes(client, eng)
    op = _op_produzida(client, eng, 10)
    assert op["status"] == "CONCLUIDA"
    _erro(client.post("/api/producao/custos", json={"ordem_id": 999999, "natureza": "ENERGIA", "valor": 10}),
          "não encontrada")
    _ok(client.post("/api/producao/custos", json={"ordem_id": op["id"], "natureza": "ENERGIA", "valor": 30}), 201)
    op2 = _ordem(client, eng, 5)
    _erro(client.post("/api/producao/custos/rateio", json={"natureza": "TERCEIROS", "valor": 100,
                                                           "ordens": [op2["id"]]}), "sem base para ratear")
    _ok(_apontar(client, op2, op2["operacoes"][0], 5), 201)
    linhas = _ok(client.post("/api/producao/custos/rateio", json={
        "natureza": "TERCEIROS", "valor": 100, "ordens": [op["id"], op2["id"]]}), 201)
    # horas: OP 1 = 2 h (duas operações), OP 2 = 1 h
    assert [x["valor"] for x in linhas] == [66.67, 33.33]
    cus = _ok(client.get(f"/api/producao/ordens/{op['id']}/custeio"))
    assert cus["custos_adicionais"] == 96.67 and cus["horas_aplicadas"] == 2
    assert cus["custo_total"] == cus["custo_materiais"] + cus["custo_mao_de_obra"] + cus["custos_indiretos"]

    ret = {"ordem_origem_id": op["id"], "quantidade": 2, "motivo_retrabalho": "Bolhas na superfície",
           "plano_correcao": "Lixar e recobrir", "aprovador_id": segundo_id, "etapas": [
               {"sequencia": 1, "etapa": "Lixar", "equipe": "Acabamento", "centro_trabalho_id": eng["centro"]["id"],
                "horas_previstas": 1}]}
    _erro(client.post("/api/producao/retrabalhos", json=ret | {"aprovador_id": client.get("/api/auth/me").json()[
        "usuario"]["id"]}), "aprovação segregada")
    _erro(client.post("/api/producao/retrabalhos", json=ret | {"quantidade": 50}), "acima da produzida")
    r = _ok(client.post("/api/producao/retrabalhos", json=ret), 201)
    _erro(client.post(f"/api/producao/retrabalhos/{r['id']}/decidir", json={"aprovar": True}), "aprovador designado")
    r = _ok(client.post(f"/api/producao/retrabalhos/{r['id']}/decidir", json={"aprovar": True}, headers=h2))
    assert r["status"] == "APROVADO"
    r = _ok(client.post(f"/api/producao/retrabalhos/{r['id']}/etapas", json={"etapas": [
        {"etapa_id": r["etapas"][0]["id"], "horas_realizadas": 1, "resultado": "Superfície lixada"}]}))
    assert r["custo_real"] == 50
    _erro(client.post(f"/api/producao/retrabalhos/{r['id']}/concluir", json={"quantidade_recuperada": 2}),
          "inspeção final")
    r = _ok(client.post(f"/api/producao/retrabalhos/{r['id']}/concluir", json={
        "resultado_inspecao": "APROVADO", "quantidade_recuperada": 1, "quantidade_sucata": 1}))
    assert r["status"] == "CONCLUIDO" and r["valor_sucata"] > 0

    req = _ok(client.post("/api/producao/requisicoes", json={"ordem_id": op2["id"], "itens": [
        {"componente_id": op2["componentes"][0]["id"], "quantidade": "0.5"}]}), 201)
    _erro(client.post("/api/producao/encerramentos", json={"ordem_id": op2["id"], "aprovacao_producao": "Supervisor"}),
          "sem produto acabado")
    prev = _ok(client.get(f"/api/producao/ordens/{op['id']}/encerramento"))
    assert prev["pendencias_bloqueantes"] == [] and prev["variacao"] == round(prev["custo_final"]
                                                                              - prev["custo_padrao_absorvido"], 2)
    enc = _ok(client.post("/api/producao/encerramentos", json={"ordem_id": op["id"], "aprovacao_producao": "Supervisor"}),
              201)
    assert enc["status"] == "ENCERRADO" and enc["variacao"] == prev["variacao"] and enc["variacao"] > 0
    assert _ok(client.get(f"/api/producao/ordens/{op['id']}"))["status"] == "ENCERRADA"
    _erro(client.post(f"/api/producao/custos", json={"ordem_id": op["id"], "natureza": "ENERGIA", "valor": 5}),
          "não recebe custo")
    enc = _ok(client.post(f"/api/producao/encerramentos/{enc['id']}/reabrir", json={"motivo": "Custo faltante"}))
    assert enc["status"] == "ESTORNADO"
    assert _ok(client.get(f"/api/producao/ordens/{op['id']}"))["status"] == "CONCLUIDA"
    _ok(client.post(f"/api/producao/requisicoes/{req['id']}/cancelar", json={"motivo": "Desnecessária"}))


# ---- ERP-0244 painel ------------------------------------------------------------------------------------------------

def test_painel_da_producao(client):
    eng = _engenharia(client)
    _estoque_componentes(client, eng)
    _op_produzida(client, eng, 10)
    p = _ok(client.get("/api/producao/painel"))
    assert p["ordens_por_status"]["CONCLUIDA"] == 1 and p["quantidade_boa"] == 20 and p["horas_apontadas"] == 2
    assert p["producao_quantidade"] == 10 and p["custo_industrial"] > 0
    centro = next(c for c in p["centros"] if c["centro_trabalho_id"] == eng["centro"]["id"])
    assert centro["capacidade"] > 0
    _erro(client.get(f"/api/producao/painel?inicio={HOJE}&fim={HOJE - timedelta(days=1)}"), "anterior ao início")
