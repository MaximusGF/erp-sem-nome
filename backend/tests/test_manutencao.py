"""Manutenção e facilities (Atlas ERP-0269 a ERP-0278): equipamento ligado ao bem patrimonial, plano preventivo com
calendário e geração de OS, solicitação → OS → execução com reserva e consumo de peças pelo estoque (bem em
manutenção no patrimônio), paradas, peças com reposição pelo serviço de compras, contrato com chamados e medição no
financeiro, inspeção de facilities que abre solicitação e indicadores (MTBF, MTTR, disponibilidade)."""
from datetime import date, datetime, timedelta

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


def _agora(horas=0):
    return (datetime.now().replace(second=0, microsecond=0) + timedelta(hours=horas)).isoformat()


def _id(client, path, campo, valor):
    return next(x["id"] for x in client.get(path).json() if x[campo] == valor)


def _produto(client, codigo):
    return _id(client, "/api/cadastros/produtos", "codigo", codigo)


def _local(client):
    return _id(client, "/api/estoque/locais", "codigo", "01")


def _fornecedor(client):
    return _id(client, "/api/cadastros/parceiros", "nome", "Distribuidora Beta Ltda")


def _nova_conta(client, codigo, descricao, natureza, grupo):
    return _ok(client.post("/api/contabil/contas", json={"codigo": codigo, "descricao": descricao, "tipo": "ANALITICA",
                                                         "natureza": natureza, "grupo": grupo}), 201)["id"]


def _saldo(client, produto, local):
    for l in client.get("/api/estoque/saldos?somente_com_saldo=false").json():
        if l["produto_id"] == produto and l["local_id"] == local:
            return l
    return {"quantidade": 0, "disponivel": 0}


def _entrada(client, produto, local, quantidade, custo=30):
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


def _bem(client, plaqueta):
    return _ok(client.post("/api/patrimonio/bens", json={
        "plaqueta": plaqueta, "descricao": f"Compressor {plaqueta}",
        "grupo_id": _id(client, "/api/patrimonio/grupos", "codigo", "01"),
        "data_aquisicao": str(INICIO_MES_ANTERIOR), "valor_aquisicao": 15000, "localizacao": "Galpão 2"}), 201)


def _equipamento(client, codigo="EQ-01", **extra):
    corpo = {"codigo": codigo, "descricao": f"Equipamento {codigo}", "localizacao": "Linha 1",
             "unidade_fisica": "Fábrica", "criticidade": "B"} | extra
    return _ok(client.post("/api/manutencao/equipamentos", json=corpo), 201)


def _coligada2(client):
    col = client.post("/api/coligadas", json={"codigo": 2, "razao_social": "Coligada Dois Ltda",
                                              "cnpj": "45678123000114"}).json()
    fil = client.post(f"/api/coligadas/{col['id']}/filiais", json={
        "coligada_id": col["id"], "codigo": "01", "razao_social": "Coligada Dois Ltda", "cnpj": "45678123000203",
        "cidade": "Manaus", "uf": "AM", "codigo_ibge": "1302603"}).json()
    return {"X-Coligada-Id": str(col["id"]), "X-Filial-Id": str(fil["id"])}


# ---- ERP-0269 equipamento ligado ao bem patrimonial -------------------------------------------------------------

def test_equipamento_ligado_ao_bem_e_isolamento_por_coligada(client):
    bem = _bem(client, "MQ-001")
    _erro(client.post("/api/manutencao/equipamentos", json={
        "codigo": "CMP-01", "bem_id": bem["id"], "criticidade": "A"}), "exige fabricante")
    _erro(client.post("/api/manutencao/equipamentos", json={
        "codigo": "CMP-01", "descricao": "Compressor", "localizacao": "Galpão", "pecas": [
            {"produto_id": _produto(client, "1001"), "quantidade_ideal": 2}]}), "lead time")
    disponiveis = _ok(client.get("/api/manutencao/bens-disponiveis"))
    assert bem["id"] in [b["id"] for b in disponiveis]

    e = _ok(client.post("/api/manutencao/equipamentos", json={
        "codigo": "cmp-01", "bem_id": bem["id"], "criticidade": "A", "fabricante": "Atlas", "modelo": "GA-30",
        "manual_tecnico": "manual-ga30.pdf", "garantia_fim": str(HOJE + timedelta(days=10)),
        "pecas": [{"produto_id": _produto(client, "1001"), "quantidade_ideal": 2, "lead_time_dias": 5}]}), 201)
    assert e["codigo"] == "CMP-01" and e["descricao"] == "Compressor MQ-001" and e["localizacao"] == "Galpão 2"
    assert e["bem"].startswith("MQ-001") and e["garantia"] == "A_VENCER" and e["status"] == "ATIVO"
    assert len(e["pecas"]) == 1
    _erro(client.post("/api/manutencao/equipamentos", json={"codigo": "CMP-02", "bem_id": bem["id"]}),
          "já é o equipamento CMP-01")
    assert bem["id"] not in [b["id"] for b in _ok(client.get("/api/manutencao/bens-disponiveis"))]
    # o bem ligado a equipamento não some no estorno da aquisição (uso fora do patrimônio)
    from app.database import SessionLocal
    from app.modules.patrimonio import integracoes
    with SessionLocal() as db:
        assert "CMP-01" in integracoes.uso_externo(db, bem["id"])

    # outra coligada não vê nem altera
    h2 = _coligada2(client)
    assert client.get(f"/api/manutencao/equipamentos/{e['id']}", headers=h2).status_code == 404
    assert client.get("/api/manutencao/equipamentos", headers=h2).json() == []
    assert client.put(f"/api/manutencao/equipamentos/{e['id']}", headers=h2, json={
        "codigo": "X", "descricao": "x", "localizacao": "x"}).status_code == 404

    inativo = _ok(client.post(f"/api/manutencao/equipamentos/{e['id']}/inativar", json={"motivo": "Desativado"}))
    assert inativo["status"] == "INATIVO"
    _erro(client.put(f"/api/manutencao/equipamentos/{e['id']}", json={"codigo": "CMP-01", "bem_id": bem["id"]}),
          "inativo")


# ---- ERP-0270 plano preventivo, calendário e geração da OS -------------------------------------------------------

def test_plano_preventivo_calendario_e_geracao_da_os(client):
    e = _equipamento(client)
    corpo = {"equipamento_id": e["id"], "descricao": "Lubrificação e inspeção", "periodicidade": "MENSAL",
             "proxima_execucao": str(HOJE + timedelta(days=3)), "tempo_padrao_horas": 3, "tecnico_equipe": "Equipe A",
             "checklist": "Óleo, correias, ruído", "tarefas": [
                 {"etapa": 1, "descricao": "Trocar óleo", "tempo_horas": 2, "criterio_aceite": "Nível no visor"},
                 {"etapa": 2, "descricao": "Inspecionar correias", "tempo_horas": 2, "criterio_aceite": "Sem trinca"}]}
    _erro(client.post("/api/manutencao/planos", json=corpo), "difere do tempo padrão")
    corpo["tarefas"][1]["tempo_horas"] = 1
    p = _ok(client.post("/api/manutencao/planos", json=corpo), 201)
    assert p["status"] == "RASCUNHO" and len(p["proximas"]) == 4
    p = _ok(client.post(f"/api/manutencao/planos/{p['id']}/ativar"))
    assert p["status"] == "ATIVO"

    cal = _ok(client.get(f"/api/manutencao/calendario?inicio={HOJE}&fim={HOJE + timedelta(days=70)}"))
    previstas = [x for x in cal["eventos"] if x["tipo"] == "PREVENTIVA"]
    assert len(previstas) >= 2 and previstas[0]["data"] == str(HOJE + timedelta(days=3))
    _erro(client.get(f"/api/manutencao/calendario?inicio={HOJE}&fim={HOJE - timedelta(days=1)}"), "anterior")

    geradas = _ok(client.post("/api/manutencao/planos/gerar", json={"plano_id": p["id"]}))
    assert len(geradas) == 1
    os_ = _ok(client.get(f"/api/manutencao/ordens/{geradas[0]['id']}"))
    assert os_["tipo"] == "PREVENTIVA" and os_["origem"] == "PLANO" and len(os_["operacoes"]) == 2
    assert os_["horas_previstas"] == 3 and os_["plano_numero"] == p["numero"]
    p = _ok(client.get(f"/api/manutencao/planos/{p['id']}"))
    assert p["proxima_execucao"] > str(HOJE + timedelta(days=27))
    _erro(client.post("/api/manutencao/planos/gerar", json={"plano_id": p["id"]}), "Nada a gerar")
    cal = _ok(client.get(f"/api/manutencao/calendario?inicio={HOJE}&fim={HOJE + timedelta(days=70)}"))
    assert any(x["tipo"] == "OS" and x["documento_id"] == os_["id"] for x in cal["eventos"])
    _erro(client.post(f"/api/manutencao/planos/{p['id']}/encerrar", json={"motivo": "Troca do equipamento"}),
          "em aberto")
    _ok(client.post(f"/api/manutencao/ordens/{os_['id']}/cancelar", json={"motivo": "Reprogramada"}))
    assert _ok(client.post(f"/api/manutencao/planos/{p['id']}/encerrar",
                           json={"motivo": "Troca do equipamento"}))["status"] == "ENCERRADO"


# ---- ERP-0271 a ERP-0273 solicitação → OS → execução com peças ---------------------------------------------------

def test_solicitacao_ordem_e_execucao_com_pecas_e_bem_em_manutencao(client):
    despesa = _nova_conta(client, "6.1.90", "Despesa de manutenção", "DEVEDORA", "DESPESA")
    estoque_conta = _nova_conta(client, "1.1.90", "Estoque de peças", "DEVEDORA", "ATIVO")
    _ok(client.put("/api/manutencao/parametros", json={"custo_hora_padrao": 50, "conta_despesa_id": despesa,
                                                       "conta_estoque_id": estoque_conta}))
    bem = _bem(client, "MQ-010")
    e = _equipamento(client, "CMP-10", bem_id=bem["id"], descricao=None, localizacao=None)
    produto, local = _produto(client, "1001"), _local(client)
    _entrada(client, produto, local, 10, custo=30)

    corpo = {"local": "Galpão 2", "equipamento_id": e["id"], "descricao_defeito": "Compressor não parte",
             "impacto_operacao": "PARADO", "prioridade": "EMERGENCIA", "prazo_desejado": str(HOJE)}
    _erro(client.post("/api/manutencao/solicitacoes", json=corpo), "foto")
    s = _ok(client.post("/api/manutencao/solicitacoes", json=corpo | {"evidencias": [
        {"arquivo": "painel.jpg", "categoria": "FOTO", "data": str(HOJE)}]}), 201)
    _erro(client.post("/api/manutencao/solicitacoes", json=corpo | {"evidencias": [
        {"arquivo": "x.jpg", "categoria": "FOTO", "data": str(HOJE)}]}), "em aberto")
    s = _ok(client.post(f"/api/manutencao/solicitacoes/{s['id']}/aprovar"))
    assert s["status"] == "APROVADA" and s["parada_id"]
    assert _ok(client.get(f"/api/manutencao/equipamentos/{e['id']}"))["status"] == "PARADO"

    o = _ok(client.post(f"/api/manutencao/solicitacoes/{s['id']}/gerar-ordem", json={
        "equipe_designada": "Mecânica", "inicio_previsto": _agora(), "fim_previsto": _agora(4)}), 201)
    assert o["origem"] == "SOLICITACAO" and o["solicitacao_numero"] == s["numero"]
    _erro(client.post(f"/api/manutencao/ordens/{o['id']}/liberar"), "ao menos uma operação")
    o = _ok(client.put(f"/api/manutencao/ordens/{o['id']}", json={
        "tipo": "CORRETIVA", "equipamento_id": e["id"], "solicitacao_id": s["id"], "descricao_servico": o["descricao_servico"],
        "equipe_designada": "Mecânica", "prioridade": "EMERGENCIA", "inicio_previsto": _agora(),
        "fim_previsto": _agora(4), "operacoes": [
            {"atividade": "Diagnóstico elétrico", "tecnico": "João", "horas": 1},
            {"atividade": "Troca do pressostato", "tecnico": "João", "horas": 2}],
        "pecas": [{"produto_id": produto, "local_id": local, "quantidade": 4}]}))
    o = _ok(client.post(f"/api/manutencao/ordens/{o['id']}/liberar"))
    assert o["status"] == "PLANEJADA" and o["pecas"][0]["reserva_id"]
    assert _saldo(client, produto, local)["disponivel"] == 6

    o = _ok(client.post(f"/api/manutencao/ordens/{o['id']}/iniciar"))
    assert o["status"] == "EM_EXECUCAO"
    ficha = _ok(client.get(f"/api/patrimonio/bens/{bem['id']}/ficha"))
    assert ficha["info"]["situacao_uso"] == "EM_MANUTENCAO"
    assert any(m["origem"] == "MANUTENCAO" and m["numero"] == o["numero"] for m in ficha["manutencoes"])

    os_id = o["id"]
    inicio = datetime.fromisoformat(o["iniciada_em"])  # o técnico aponta a partir do início da execução
    apontamento = {"tecnico": "João", "check_in": inicio.isoformat(),
                   "check_out": (inicio - timedelta(minutes=10)).isoformat(),
                   "diagnostico": "Pressostato queimado", "servico_executado": "Troca do pressostato"}
    _erro(client.post(f"/api/manutencao/ordens/{os_id}/apontamentos", json=apontamento), "posterior ao check-in")
    fim = (inicio + timedelta(minutes=2)).isoformat()
    _erro(client.post(f"/api/manutencao/ordens/{os_id}/apontamentos", json=apontamento | {
        "check_out": fim, "horas_trabalhadas": 2}), "passam do intervalo")
    _erro(client.post(f"/api/manutencao/ordens/{os_id}/apontamentos", json=apontamento | {
        "check_out": fim, "consumos": [{"produto_id": produto, "local_id": local, "quantidade": 20}]}),
        "insuficiente")
    assert _ok(client.get(f"/api/manutencao/ordens/{os_id}"))["apontamentos"] == []  # recusa desfaz tudo
    o = _ok(client.post(f"/api/manutencao/ordens/{os_id}/apontamentos", json=apontamento | {
        "check_out": fim, "consumos": [{"produto_id": produto, "local_id": local, "quantidade": 3}]}), 201)
    ap = o["apontamentos"][0]
    assert ap["valor_pecas"] == 90 and ap["contabilizado"] is True
    lanc = client.get("/api/contabil/lancamentos?origem=MAN_CONSUMO").json()
    assert len(lanc) == 1

    _erro(client.post(f"/api/manutencao/ordens/{os_id}/concluir", json={"resultado": "Compressor operando"}),
          "pendentes")
    ops = [{"id": x["id"], "status": "CONCLUIDA"} for x in o["operacoes"]]
    _erro(client.post(f"/api/manutencao/ordens/{os_id}/concluir", json={"resultado": "Compressor operando", "operacoes": ops}),
          "teste funcional")
    o = _ok(client.post(f"/api/manutencao/ordens/{os_id}/concluir", json={"resultado": "Compressor operando",
                                                                          "operacoes": ops, "teste_funcional_ok": True,
                                                                          "inspecao_final": "Pressão e vazamentos conferidos"}))
    assert o["status"] == "CONCLUIDA" and o["custo_pecas"] == 90
    assert o["custo_mao_obra"] == round(ap["horas_trabalhadas"] * 50, 2)
    assert o["custo_total"] == o["custo_pecas"] + o["custo_mao_obra"]
    assert _saldo(client, produto, local)["disponivel"] == 7  # a reserva não consumida foi liberada
    assert _ok(client.get(f"/api/manutencao/equipamentos/{e['id']}"))["status"] == "ATIVO"
    assert _ok(client.get(f"/api/manutencao/paradas/{s['parada_id']}"))["status"] == "ENCERRADA"
    assert _ok(client.get(f"/api/manutencao/solicitacoes/{s['id']}"))["status"] == "ATENDIDA"
    assert _ok(client.get(f"/api/patrimonio/bens/{bem['id']}/ficha"))["info"]["situacao_uso"] == "EM_USO"


# ---- ERP-0274 paradas e ERP-0275 peças com reposição pelo serviço de compras ------------------------------------

def test_paradas_e_pecas_com_reposicao_por_compras(client):
    e = _equipamento(client, "PRS-01", criticidade="A", fabricante="Schuler", modelo="P-200",
                     manual_tecnico="manual.pdf")
    parada = {"equipamento_id": e["id"], "inicio": _agora(-5), "causa_provavel": "Vazamento hidráulico",
              "impacto_servico": "Linha de prensas parada"}
    p = _ok(client.post("/api/manutencao/paradas", json=parada), 201)
    assert p["status"] == "ABERTA"
    assert _ok(client.get(f"/api/manutencao/equipamentos/{e['id']}"))["status"] == "PARADO"
    _erro(client.post("/api/manutencao/paradas", json=parada | {"inicio": _agora(-3)}), "sobreposto")
    _erro(client.post(f"/api/manutencao/paradas/{p['id']}/encerrar", json={"fim": _agora(-1)}), "produção perdida")
    p = _ok(client.post(f"/api/manutencao/paradas/{p['id']}/encerrar", json={"fim": _agora(-1),
                                                                             "producao_perdida": 120}))
    assert p["status"] == "ENCERRADA" and p["duracao_horas"] == 4
    assert _ok(client.get(f"/api/manutencao/equipamentos/{e['id']}"))["status"] == "ATIVO"

    tinta, bloco, local = _produto(client, "2001"), _produto(client, "3001"), _local(client)
    _erro(client.post("/api/manutencao/pecas", json={"produto_id": tinta, "local_id": local, "estoque_minimo": 5}),
          "equipamento de aplicação")
    peca = _ok(client.post("/api/manutencao/pecas", json={"produto_id": tinta, "local_id": local, "estoque_minimo": 5,
                                                           "equipamento_id": e["id"], "quantidade_reposicao": 8}), 201)
    assert peca["abaixo_minimo"] is True and peca["quantidade_disponivel"] == 0
    peca = _ok(client.post(f"/api/manutencao/pecas/{peca['id']}/requisitar", json={}))
    assert peca["requisicao_numero"] and peca["reposicao_prevista"]
    req = _ok(client.get(f"/api/compras/requisicoes/{peca['requisicao_id']}"))
    assert req["setor"] == "Manutenção" and float(req["itens"][0]["quantidade"]) == 8
    _erro(client.post(f"/api/manutencao/pecas/{peca['id']}/requisitar", json={}), "em andamento")

    _entrada(client, bloco, local, 50, custo=1)
    folgada = _ok(client.post("/api/manutencao/pecas", json={"tipo": "FERRAMENTA", "produto_id": bloco,
                                                             "local_id": local, "estoque_minimo": 10}), 201)
    assert folgada["abaixo_minimo"] is False
    _erro(client.post(f"/api/manutencao/pecas/{folgada['id']}/requisitar", json={}), "não está abaixo do mínimo")


# ---- ERP-0276 contrato com chamados, SLA e medição no financeiro -------------------------------------------------

def test_contrato_com_chamados_medicao_e_titulo_a_pagar(client):
    e = _equipamento(client, "ELV-01", descricao="Elevador social")
    corpo = {"prestador_id": _fornecedor(client), "escopo": "Manutenção preventiva e corretiva dos elevadores",
             "unidades_cobertas": "Sede", "modalidade": "MISTO", "sla_resposta_horas": 4, "sla_solucao_horas": 24,
             "vigencia_inicio": str(HOJE.replace(day=1)), "vigencia_fim": str(HOJE.replace(day=1) + timedelta(days=365)),
             "valor_fixo": 1000, "equipamentos": [e["id"]]}
    _erro(client.post("/api/manutencao/contratos", json=corpo), "valor por chamado")
    c = _ok(client.post("/api/manutencao/contratos", json=corpo | {"valor_chamado": 200}), 201)
    _erro(client.post(f"/api/manutencao/contratos/{c['id']}/chamados", json={"ticket": "T1", "abertura": _agora()}),
          "contrato vigente")
    c = _ok(client.post(f"/api/manutencao/contratos/{c['id']}/ativar"))
    assert c["status"] == "VIGENTE"
    outro = _ok(client.post("/api/manutencao/contratos", json=corpo | {"valor_chamado": 150}), 201)
    _erro(client.post(f"/api/manutencao/contratos/{outro['id']}/ativar"), "já coberto")

    c = _ok(client.post(f"/api/manutencao/contratos/{c['id']}/chamados", json={"ticket": "t-100",
                                                                                "abertura": _agora(-2)}), 201)
    ch = c["chamados"][0]
    assert ch["ticket"] == "T-100" and ch["dentro_sla"] is None
    _erro(client.put(f"/api/manutencao/contratos/{c['id']}/chamados/{ch['id']}", json={"solucao_em": _agora(-3)}),
          "anterior")
    c = _ok(client.put(f"/api/manutencao/contratos/{c['id']}/chamados/{ch['id']}", json={
        "resposta_em": _agora(-1), "solucao_em": _agora()}))
    assert c["chamados"][0]["dentro_sla"] is True

    competencia = f"{HOJE:%Y-%m}"
    c = _ok(client.post(f"/api/manutencao/contratos/{c['id']}/medicoes", json={
        "competencia": competencia, "vencimento": str(HOJE + timedelta(days=10))}), 201)
    m = c["medicoes"][0]
    assert m["valor_fixo"] == 1000 and m["chamados"] == 1 and m["valor_total"] == 1200
    titulo = _ok(client.get(f"/api/financeiro/titulos/{m['titulo_id']}"))
    assert titulo["tipo"] == "PAGAR" and titulo["valor"] == 1200
    _erro(client.post(f"/api/manutencao/contratos/{c['id']}/medicoes", json={
        "competencia": competencia, "vencimento": str(HOJE + timedelta(days=10))}), "já medida")
    c = _ok(client.post(f"/api/manutencao/contratos/{c['id']}/medicoes/{m['id']}/cancelar",
                        json={"motivo": "Valor revisto"}))
    assert c["medicoes"][0]["status"] == "CANCELADA" and c["chamados"][0]["medicao_id"] is None
    assert _ok(client.get(f"/api/financeiro/titulos/{m['titulo_id']}"))["status"] == "CANCELADO"


# ---- ERP-0277 inspeção de facilities e ERP-0278 indicadores -------------------------------------------------------

def test_inspecao_de_facilities_abre_solicitacao_e_indicadores(client):
    e = _equipamento(client, "QGB-01", descricao="Quadro geral de baixa tensão")
    i = _ok(client.post("/api/manutencao/inspecoes", json={
        "unidade": "Sede", "local": "Subsolo", "equipamento_id": e["id"], "checklist": "NR-10 quadros elétricos",
        "tecnico": "Maria", "data": str(HOJE), "itens": [{"criterio": "Aterramento"}, {"criterio": "Sinalização"}]}),
        201)
    aterr, sinal = i["itens"]
    resultados = [{"id": aterr["id"], "resultado": "NAO_CONFORME"}, {"id": sinal["id"], "resultado": "CONFORME"}]
    _erro(client.post(f"/api/manutencao/inspecoes/{i['id']}/concluir", json={"itens": resultados}), "exige foto")
    resultados[0]["foto"] = "aterramento.jpg"
    _erro(client.post(f"/api/manutencao/inspecoes/{i['id']}/concluir", json={"itens": resultados}),
          "classifique o risco")
    _erro(client.post(f"/api/manutencao/inspecoes/{i['id']}/concluir", json={
        "itens": resultados, "risco_detectado": "ALTO"}), "plano de adequação")
    i = _ok(client.post(f"/api/manutencao/inspecoes/{i['id']}/concluir", json={
        "itens": resultados, "risco_detectado": "ALTO", "plano_de_adequacao": "Refazer a malha de aterramento"}))
    assert i["status"] == "REALIZADA" and i["solicitacao_numero"] and i["nao_conformes"] == 1
    s = _ok(client.get(f"/api/manutencao/solicitacoes/{i['solicitacao_id']}"))
    assert s["prioridade"] == "ALTA" and s["evidencias"][0]["arquivo"] == "aterramento.jpg"

    _ok(client.post("/api/manutencao/paradas", json={
        "equipamento_id": e["id"], "inicio": _agora(-3), "fim": _agora(-1), "causa_provavel": "Disjuntor desarmou",
        "impacto_servico": "Iluminação do subsolo"}), 201)
    ind = _ok(client.get(f"/api/manutencao/indicadores?inicio={HOJE - timedelta(days=1)}&fim={HOJE}"))
    linha = next(x for x in ind["equipamentos"] if x["equipamento_id"] == e["id"])
    assert linha["falhas"] == 1 and linha["mttr_horas"] == 2 and linha["horas_parado"] == 2
    assert linha["disponibilidade"] < 100 and linha["mtbf_horas"] > 0
    assert ind["falhas"] >= 1
    _erro(client.get(f"/api/manutencao/indicadores?inicio={HOJE}&fim={HOJE - timedelta(days=2)}"), "anterior")
