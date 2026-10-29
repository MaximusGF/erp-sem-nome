"""Qualidade e conformidade (Atlas ERP-0258 a ERP-0268): plano de controle com revisão, inspeção em estoque que
bloqueia o lote pelo estoque e abre NC/quarentena, quarentena com liberação segregada, CAPA com verificação de
eficácia, inspeção de recebimento reaproveitada do estoque, auditoria interna, homologação de fornecedor,
calibração que bloqueia o instrumento, reclamação de cliente e indicadores com plano de melhoria."""
from datetime import date, timedelta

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


def _produto(client, codigo):
    return next(p["id"] for p in client.get("/api/cadastros/produtos").json() if p["codigo"] == codigo)


def _local(client):
    return next(l["id"] for l in client.get("/api/estoque/locais").json() if l["codigo"] == "01")


def _segundo(client, email="qualidade2@erp.local"):
    u = _ok(client.post("/api/usuarios", json={"nome": "Segundo Inspetor", "email": email, "senha": "Teste@1234",
                                               "admin": True, "trocar_senha": False}), 201)
    token = client.post("/api/auth/login", data={"username": email, "password": "Teste@1234"}).json()["access_token"]
    return u["id"], {"Authorization": f"Bearer {token}"}


def _eu(client):
    return client.get("/api/auth/me").json()["usuario"]["id"]


def _saldo(client, produto, local):
    for l in client.get("/api/estoque/saldos?somente_com_saldo=false").json():
        if l["produto_id"] == produto and l["local_id"] == local:
            return l
    return {"quantidade": 0, "disponivel": 0, "bloqueado": 0}


def _entrar_lote(client, produto, quantidade, lote, custo=20):
    """Entrada avulsa com lote → conferência cega → armazenagem (estoque)."""
    local = _local(client)
    ent = _ok(client.post("/api/estoque/entradas", json={
        "tipo_entrada": "AVULSA", "local_id": local, "documento_origem": "Saldo inicial",
        "linhas": [{"produto_id": produto, "quantidade": quantidade, "custo_unitario": custo, "lote": lote}]}), 201)
    ent = _ok(client.post(f"/api/estoque/entradas/{ent['id']}/conferir"))
    conf = _ok(client.get(f"/api/estoque/conferencias/{ent['conferencia_id']}"))
    _ok(client.post(f"/api/estoque/conferencias/{conf['id']}/contagens", json={"contagens": [
        {"item_id": conf["itens"][0]["id"], "quantidade": quantidade}]}))
    _ok(client.post(f"/api/estoque/conferencias/{conf['id']}/finalizar"))
    ent = _ok(client.post(f"/api/estoque/entradas/{ent['id']}/armazenar"))
    lote_id = next(l["id"] for l in client.get(f"/api/estoque/lotes?q={lote}").json() if l["numero"] == lote.upper())
    return ent, lote_id


def _lote(client, lote_id):
    return _ok(client.get(f"/api/estoque/lotes/{lote_id}"))


def _plano(client, produto, codigo="PC-01", tipo="ESTOQUE", **extra):
    corpo = {"codigo": codigo, "descricao": "Controle de umidade do cimento", "tipo": tipo, "produto_id": produto,
             "etapa_inspecao": "Armazenagem", "caracteristica": "Umidade e peso", "metodo_ensaio": "DIMENSIONAL",
             "tamanho_amostra": 2, "criterio_aceite": "Todas as amostras dentro dos limites",
             "frequencia": "POR_LOTE", "parametros": [
                 {"variavel": "Umidade", "unidade": "%", "limite_superior": 1.5},
                 {"variavel": "Peso", "unidade": "kg", "nominal": 50, "limite_inferior": 49.5,
                  "limite_superior": 50.5}], **extra}
    return _ok(client.post("/api/qualidade/planos", json=corpo), 201)


def _instrumento(client, codigo="BAL-01", tolerancia=0.05):
    return _ok(client.post("/api/qualidade/instrumentos", json={
        "codigo": codigo, "descricao": "Balança de plataforma", "tipo": "Balança", "tolerancia": tolerancia,
        "periodicidade_meses": 12}), 201)


def _calibrar(client, instrumento_id, medido=50.02, **extra):
    c = _ok(client.post("/api/qualidade/calibracoes", json={
        "instrumento_id": instrumento_id, "tipo_calibracao": "INTERNA", "laboratorio": "Metrologia interna",
        "data_execucao": str(HOJE), "certificado": "CERT-2026-001.pdf",
        "pontos": [{"grandeza": "Massa 50 kg", "valor_padrao": 50, "valor_medido": medido}], **extra}), 201)
    return _ok(client.post(f"/api/qualidade/calibracoes/{c['id']}/efetivar"))


# ---- ERP-0258 plano de controle -----------------------------------------------------------------------------

def test_plano_de_controle_aprovacao_e_revisao(client):
    produto = _produto(client, "1001")
    _erro(client.post("/api/qualidade/planos", json={
        "codigo": "X", "descricao": "Plano ruim", "tipo": "ESTOQUE", "produto_id": produto, "etapa_inspecao": "A",
        "caracteristica": "Cor", "metodo_ensaio": "VISUAL", "tamanho_amostra": 1, "criterio_aceite": "Sem manchas",
        "frequencia": "POR_LOTE", "parametros": [{"variavel": "Cor", "unidade": "un", "limite_inferior": 3,
                                                   "limite_superior": 1}]}), "limite inferior maior")
    _erro(client.post("/api/qualidade/planos", json={
        "codigo": "X", "descricao": "Ensaio de laboratório", "tipo": "ESTOQUE", "produto_id": produto,
        "etapa_inspecao": "A", "caracteristica": "Resistência", "metodo_ensaio": "LABORATORIAL",
        "tamanho_amostra": 1, "criterio_aceite": "≥ 25 MPa", "frequencia": "POR_LOTE"}), "norma aplicável")
    _erro(client.post("/api/qualidade/planos", json={
        "codigo": "Y", "descricao": "Processo sem origem", "tipo": "PROCESSO", "etapa_inspecao": "Mistura",
        "caracteristica": "Tempo", "metodo_ensaio": "FUNCIONAL", "tamanho_amostra": 1, "criterio_aceite": "ok ok",
        "frequencia": "TURNO"}), "processo de origem")
    p = _plano(client, produto)
    assert p["status"] == "RASCUNHO" and p["versao"] == 1 and len(p["parametros"]) == 2
    p = _ok(client.post(f"/api/qualidade/planos/{p['id']}/aprovar"))
    assert p["status"] == "VIGENTE"
    _erro(client.put(f"/api/qualidade/planos/{p['id']}", json={**p, "parametros": p["parametros"]}), "revisão")
    v2 = _ok(client.post(f"/api/qualidade/planos/{p['id']}/revisar"), 201)
    assert v2["versao"] == 2 and v2["status"] == "RASCUNHO"
    _erro(client.post(f"/api/qualidade/planos/{p['id']}/revisar"), "já existe revisão")
    _ok(client.post(f"/api/qualidade/planos/{v2['id']}/aprovar"))
    assert _ok(client.get(f"/api/qualidade/planos/{p['id']}"))["status"] == "OBSOLETO"
    assert [x["status"] for x in client.get("/api/qualidade/planos?status=VIGENTE").json()] == ["VIGENTE"]


# ---- ERP-0260/0261/0262 inspeção em estoque → NC → quarentena -----------------------------------------------

def test_inspecao_em_estoque_bloqueia_lote_reprova_e_quarentena_libera(client):
    segundo_id, segundo = _segundo(client)
    produto, local = _produto(client, "1001"), _local(client)
    _ok(client.put(f"/api/estoque/produtos-wms/{produto}", json={"controla_lote": True}))
    _, lote_id = _entrar_lote(client, produto, 100, "E1")
    plano = _ok(client.post(f"/api/qualidade/planos/{_plano(client, produto)['id']}/aprovar"))
    instr = _instrumento(client)
    _erro(client.post("/api/qualidade/inspecoes", json={"produto_id": produto, "local_id": local,
                                                       "motivo": "PERIODICA", "plano_id": plano["id"],
                                                       "instrumento_id": instr["id"]}),
          "exige o depósito e o lote")
    _erro(client.post("/api/qualidade/inspecoes", json={"produto_id": produto, "local_id": local, "lote_id": lote_id,
                                                       "motivo": "PERIODICA", "plano_id": plano["id"],
                                                       "instrumento_id": instr["id"]}), "calibração vencida")
    _calibrar(client, instr["id"])
    insp = _ok(client.post("/api/qualidade/inspecoes", json={
        "produto_id": produto, "local_id": local, "lote_id": lote_id, "motivo": "PERIODICA", "plano_id": plano["id"],
        "instrumento_id": instr["id"]}), 201)
    assert insp["status"] == "ABERTA" and insp["tamanho_amostra"] == 2 and insp["localizacao"]
    insp = _ok(client.post(f"/api/qualidade/inspecoes/{insp['id']}/iniciar"))
    assert insp["bloqueou_lote"] and _lote(client, lote_id)["status"] == "BLOQUEADO"
    s = _saldo(client, produto, local)
    assert (s["bloqueado"], s["disponivel"]) == (100, 0)
    _erro(client.post(f"/api/qualidade/inspecoes/{insp['id']}/amostras", json={"amostras": [
        {"codigo_amostra": "A1", "parametro": "Cor", "medida": 1}]}), "fora do plano")
    insp = _ok(client.post(f"/api/qualidade/inspecoes/{insp['id']}/amostras", json={"amostras": [
        {"codigo_amostra": "A1", "parametro": "Umidade", "medida": 1.9}]}))
    assert insp["amostras"][0]["status"] == "NAO_CONFORME"
    _erro(client.post(f"/api/qualidade/inspecoes/{insp['id']}/concluir", json={}), "abaixo do plano")
    _ok(client.post(f"/api/qualidade/inspecoes/{insp['id']}/amostras", json={"amostras": [
        {"codigo_amostra": "A1", "parametro": "Umidade", "medida": 1.9},
        {"codigo_amostra": "A2", "parametro": "Peso", "medida": 50.1}]}))
    insp = _ok(client.post(f"/api/qualidade/inspecoes/{insp['id']}/concluir", json={"severidade": "ALTA"}))
    assert insp["status"] == "REPROVADA" and insp["nao_conformidade_id"]

    nc = _ok(client.get(f"/api/qualidade/nao-conformidades/{insp['nao_conformidade_id']}"))
    assert nc["origem"] == "ESTOQUE" and nc["bloqueio_estoque"] and nc["quarentena_status"] == "RETIDA"
    assert _lote(client, lote_id)["status"] == "BLOQUEADO"  # a quarentena assume o bloqueio da inspeção
    quar = _ok(client.get(f"/api/qualidade/quarentenas/{nc['quarentena_id']}"))
    assert float(quar["quantidade_bloqueada"]) == 100
    _erro(client.post(f"/api/qualidade/quarentenas/{quar['id']}/cancelar", json={"motivo": "desistência"}),
          "decidida, não cancelada")
    corpo = {"itens": [{"item_id": quar["itens"][0]["id"], "destino": "LIBERAR"}]}
    _erro(client.post(f"/api/qualidade/quarentenas/{quar['id']}/decidir", json=corpo), "usuário diferente")
    _erro(client.post(f"/api/qualidade/quarentenas/{quar['id']}/decidir", json=corpo, headers=segundo), "laudo")
    quar = _ok(client.post(f"/api/qualidade/quarentenas/{quar['id']}/decidir", headers=segundo,
                           json={**corpo, "laudo": "LAUDO-77: reensaio de umidade aprovado"}))
    assert quar["status"] == "LIBERADA" and quar["autorizado_por"] == segundo_id
    assert _lote(client, lote_id)["status"] == "LIBERADO"
    assert _saldo(client, produto, local)["disponivel"] == 100

    # inspeção aprovada devolve o lote ao disponível
    insp2 = _ok(client.post("/api/qualidade/inspecoes", json={
        "produto_id": produto, "local_id": local, "lote_id": lote_id, "motivo": "ROTINA", "tamanho_amostra": 1,
        "plano_amostragem": "1 saco por lote"}), 201)
    _ok(client.post(f"/api/qualidade/inspecoes/{insp2['id']}/iniciar"))
    assert _lote(client, lote_id)["status"] == "BLOQUEADO"
    _erro(client.post(f"/api/qualidade/inspecoes/{insp2['id']}/amostras", json={"amostras": [
        {"codigo_amostra": "B1"}]}), "informe a medida")
    _ok(client.post(f"/api/qualidade/inspecoes/{insp2['id']}/amostras", json={"amostras": [
        {"codigo_amostra": "B1", "status": "CONFORME"}]}))
    insp2 = _ok(client.post(f"/api/qualidade/inspecoes/{insp2['id']}/concluir", json={}))
    assert insp2["status"] == "APROVADA" and _lote(client, lote_id)["status"] == "LIBERADO"


def test_quarentena_manual_rejeita_e_mantem_bloqueio(client):
    _, segundo = _segundo(client)
    produto, local = _produto(client, "1001"), _local(client)
    _ok(client.put(f"/api/estoque/produtos-wms/{produto}", json={"controla_lote": True}))
    _, lote_id = _entrar_lote(client, produto, 30, "M1")
    corpo = {"local_quarentena": "Gaiola Q", "motivo": "Embalagem rasgada", "documento_qualidade": "RNC-10",
             "itens": [{"lote_id": lote_id, "quantidade": 40}]}
    _erro(client.post("/api/qualidade/quarentenas", json=corpo), "maior que o saldo")
    _erro(client.post("/api/qualidade/quarentenas", json={**corpo, "quantidade_bloqueada": 10,
                                                          "itens": [{"lote_id": lote_id, "quantidade": 30}]}),
          "difere da soma")
    quar = _ok(client.post("/api/qualidade/quarentenas", json={**corpo, "itens": [
        {"lote_id": lote_id, "quantidade": 30}]}), 201)
    assert _saldo(client, produto, local)["disponivel"] == 0
    item = quar["itens"][0]["id"]
    _erro(client.post(f"/api/qualidade/quarentenas/{quar['id']}/decidir", headers=segundo, json={
        "itens": [{"item_id": item, "destino": "DEVOLVER"}]}), "justificativa")
    quar = _ok(client.post(f"/api/qualidade/quarentenas/{quar['id']}/decidir", headers=segundo, json={
        "itens": [{"item_id": item, "destino": "DEVOLVER"}], "observacao": "Devolução ao fornecedor pela NF 123"}))
    assert quar["status"] == "REJEITADA" and _lote(client, lote_id)["status"] == "BLOQUEADO"


# ---- ERP-0261/0263 não conformidade e CAPA ------------------------------------------------------------------

def test_nao_conformidade_capa_eficaz_e_encerramento(client):
    segundo_id, _ = _segundo(client)
    eu = _eu(client)
    produto = _produto(client, "1001")
    _ok(client.put(f"/api/estoque/produtos-wms/{produto}", json={"controla_lote": True}))
    _, lote_id = _entrar_lote(client, produto, 10, "C1")
    _erro(client.post("/api/qualidade/nao-conformidades", json={
        "origem": "INTERNA", "descricao": "Lote com contaminação visível", "severidade": "CRITICA",
        "produto_id": produto, "lote_id": lote_id, "responsavel_id": eu}), "exige o bloqueio do estoque")
    _erro(client.post("/api/qualidade/nao-conformidades", json={
        "origem": "FORNECEDOR", "descricao": "Fornecedor entregou fora do padrão", "severidade": "BAIXA",
        "responsavel_id": eu}), "exige o fornecedor")
    corpo = {"origem": "INTERNA", "descricao": "Falha de vedação recorrente na linha 2", "severidade": "ALTA",
             "responsavel_id": eu, "servico_afetado": "Linha 2", "custo": 350}
    nc = _ok(client.post("/api/qualidade/nao-conformidades", json=corpo), 201)
    assert nc["status"] == "ABERTA" and nc["numero"] >= 1
    _erro(client.post(f"/api/qualidade/nao-conformidades/{nc['id']}/encerrar", json={"disposicao": "RETRABALHO"}),
          "analise")
    capa_corpo = {"tipo": "CORRETIVA", "nao_conformidade_id": nc["id"], "titulo": "Vedação da linha 2",
                  "causa_raiz": "Desgaste do anel de vedação sem troca preventiva", "metodo_analise": "CINCO_PORQUES",
                  "acao_imediata": "Troca do anel", "acao_corretiva": "Incluir troca no plano preventivo",
                  "dono_id": segundo_id, "data_limite": str(HOJE + timedelta(days=20)),
                  "criterio_eficacia": "Zero falhas em 30 dias",
                  "acoes": [{"descricao": "Atualizar plano preventivo", "responsavel_id": segundo_id,
                             "prazo": str(HOJE + timedelta(days=10))}]}
    _erro(client.post("/api/qualidade/capas", json=capa_corpo), "antes da ação corretiva")
    nc = _ok(client.post(f"/api/qualidade/nao-conformidades/{nc['id']}/analisar",
                         json={"causa_provavel": "Desgaste do anel"}))
    assert nc["status"] == "EM_ANALISE"
    _erro(client.post("/api/qualidade/capas", json={**capa_corpo, "acoes": [
        {**capa_corpo["acoes"][0], "prazo": str(HOJE + timedelta(days=30))}]}), "depois da data limite")
    capa = _ok(client.post("/api/qualidade/capas", json=capa_corpo), 201)
    assert _ok(client.get(f"/api/qualidade/nao-conformidades/{nc['id']}"))["status"] == "EM_TRATAMENTO"
    capa = _ok(client.post(f"/api/qualidade/capas/{capa['id']}/executar"))
    capa = _ok(client.post(f"/api/qualidade/capas/{capa['id']}/acoes/{capa['acoes'][0]['id']}/concluir",
                           json={"evidencia": "PM-2026-v3.pdf"}))
    assert capa["status"] == "EM_VERIFICACAO"
    _erro(client.post(f"/api/qualidade/nao-conformidades/{nc['id']}/encerrar", json={"disposicao": "RETRABALHO"}),
          "em andamento")
    capa = _ok(client.post(f"/api/qualidade/capas/{capa['id']}/verificar", json={
        "eficaz": False, "verificacao": "Nova falha registrada na semana 2",
        "nova_acao": {"descricao": "Trocar fornecedor do anel", "responsavel_id": segundo_id,
                      "prazo": str(HOJE + timedelta(days=15))}}))
    assert capa["status"] == "EM_EXECUCAO" and len(capa["acoes"]) == 2
    capa = _ok(client.post(f"/api/qualidade/capas/{capa['id']}/acoes/{capa['acoes'][1]['id']}/concluir",
                           json={"evidencia": "OC 455 novo fornecedor"}))
    capa = _ok(client.post(f"/api/qualidade/capas/{capa['id']}/verificar", json={
        "eficaz": True, "verificacao": "Trinta dias sem falha de vedação"}))
    assert capa["status"] == "ENCERRADA" and capa["eficaz"]
    _erro(client.post(f"/api/qualidade/nao-conformidades/{nc['id']}/encerrar", json={"disposicao": "RETRABALHO"}),
          "evidência")
    _ok(client.put(f"/api/qualidade/nao-conformidades/{nc['id']}", json={**corpo, "causa_provavel": "Desgaste",
        "evidencias": [{"arquivo": "foto-vedacao.jpg", "tipo": "FOTO", "coletado_em": str(HOJE)}]}))
    nc = _ok(client.post(f"/api/qualidade/nao-conformidades/{nc['id']}/encerrar", json={"disposicao": "RETRABALHO"}))
    assert nc["status"] == "ENCERRADA" and nc["capas"][0]["eficaz"]
    assert client.get("/api/qualidade/nao-conformidades/999999").status_code == 404


def test_capa_verificada_pelo_dono_e_recusada(client):
    eu = _eu(client)
    capa = _ok(client.post("/api/qualidade/capas", json={
        "tipo": "PREVENTIVA", "titulo": "Prevenir mistura de lotes", "causa_raiz": "Endereços sem identificação",
        "metodo_analise": "ISHIKAWA", "acao_imediata": "Etiquetar", "acao_corretiva": "Padronizar etiquetas",
        "dono_id": eu, "data_limite": str(HOJE + timedelta(days=5)), "criterio_eficacia": "Auditoria sem achado",
        "acoes": [{"descricao": "Etiquetar endereços", "responsavel_id": eu, "prazo": str(HOJE)}]}), 201)
    _ok(client.post(f"/api/qualidade/capas/{capa['id']}/executar"))
    _ok(client.post(f"/api/qualidade/capas/{capa['id']}/acoes/{capa['acoes'][0]['id']}/concluir",
                    json={"evidencia": "fotos.zip"}))
    _erro(client.post(f"/api/qualidade/capas/{capa['id']}/verificar", json={
        "eficaz": True, "verificacao": "Tudo etiquetado conforme"}), "não é o dono")


# ---- ERP-0259 inspeção de recebimento (estoque) -------------------------------------------------------------

def test_recebimento_reaproveita_a_inspecao_do_estoque(client):
    produto = _produto(client, "1001")
    plano = _ok(client.post("/api/estoque/planos-inspecao", json={
        "codigo": "rec", "descricao": "Recebimento cimento", "amostra_percentual": 10,
        "criterios": [{"criterio": "Umidade", "unidade": "%", "maximo": 1.5}]}), 201)
    _ok(client.put(f"/api/estoque/produtos-wms/{produto}", json={"controla_lote": True, "exige_inspecao": True,
                                                                  "plano_inspecao_id": plano["id"]}))
    ent, _ = _entrar_lote(client, produto, 50, "R1")
    insp_id = ent["inspecoes"][0]["id"]
    linha = next(x for x in client.get("/api/qualidade/recebimento").json() if x["id"] == insp_id)
    assert float(linha["quantidade_recebida"]) == 50 and float(linha["quantidade_inspecionada"]) == 5
    assert linha["lote_status"] == "QUARENTENA" and linha["criterios"][0]["item"] == "UMIDADE"
    _erro(client.post(f"/api/qualidade/recebimento/{insp_id}/nao-conformidade", json={}), "sem reprovação")
    _ok(client.post(f"/api/estoque/inspecoes/{insp_id}/resultado", json={"ensaios": [
        {"criterio": "Umidade", "valor_medido": 2.2}]}))
    nc = _ok(client.post(f"/api/qualidade/recebimento/{insp_id}/nao-conformidade", json={"severidade": "ALTA"}), 201)
    assert nc["origem"] == "RECEBIMENTO" and not nc["bloqueio_estoque"] and "UMIDADE" in nc["descricao"]
    _erro(client.post(f"/api/qualidade/recebimento/{insp_id}/nao-conformidade", json={}), "já tem")
    linha = _ok(client.get(f"/api/qualidade/recebimento/{insp_id}"))
    assert linha["defeitos"] == 1 and linha["nc_numero"] == nc["numero"]


# ---- ERP-0264 auditoria interna -----------------------------------------------------------------------------

def test_auditoria_interna_abre_nc_dos_achados(client):
    corpo = {"programa_auditoria": "Programa 2026", "norma_criterio": "ISO 9001:2015", "processo": "Almoxarifado",
             "auditor": "Ana Auditora", "auditado": "ana auditora", "data_prevista": str(HOJE + timedelta(days=3)),
             "escopo": "Recebimento, armazenagem e expedição"}
    _erro(client.post("/api/qualidade/auditorias", json=corpo), "independência")
    corpo["auditado"] = "Carlos Almoxarife"
    achados = [{"requisito": "7.5.3", "descricao": "Registros de recebimento sem assinatura",
                "evidencia": "Amostra de 10 NFs", "gravidade": "NC_MAIOR"},
               {"requisito": "8.5.4", "descricao": "Paletes encostados na parede", "evidencia": "Foto 3",
                "gravidade": "OBSERVACAO"}]
    _erro(client.post("/api/qualidade/auditorias", json={**corpo, "achados": achados}), "durante a execução")
    aud = _ok(client.post("/api/qualidade/auditorias", json=corpo), 201)
    _ok(client.post(f"/api/qualidade/auditorias/{aud['id']}/iniciar"))
    aud = _ok(client.put(f"/api/qualidade/auditorias/{aud['id']}", json={**corpo, "achados": achados}))
    assert len(aud["achados"]) == 2
    _erro(client.post(f"/api/qualidade/auditorias/{aud['id']}/concluir",
                      json={"achados_resumo": "Uma NC maior e uma observação"}), "plano de tratamento")
    aud = _ok(client.post(f"/api/qualidade/auditorias/{aud['id']}/concluir", json={
        "achados_resumo": "Uma NC maior e uma observação", "plano_tratamento": "Treinar conferentes até o dia 30"}))
    assert aud["status"] == "CONCLUIDA"
    nc_id = aud["achados"][0]["nao_conformidade_id"]
    assert nc_id and aud["achados"][1]["nao_conformidade_id"] is None
    nc = _ok(client.get(f"/api/qualidade/nao-conformidades/{nc_id}"))
    assert nc["origem"] == "AUDITORIA" and nc["severidade"] == "ALTA" and nc["evidencias"]
    _erro(client.post(f"/api/qualidade/auditorias/{aud['id']}/encerrar"), "ainda em tratamento")
    _ok(client.post(f"/api/qualidade/nao-conformidades/{nc_id}/cancelar", json={"motivo": "Registro duplicado"}))
    assert _ok(client.post(f"/api/qualidade/auditorias/{aud['id']}/encerrar"))["status"] == "ENCERRADA"


# ---- ERP-0265 homologação de fornecedor ---------------------------------------------------------------------

def test_homologacao_de_fornecedor_pontua_e_decide(client):
    forn = next(p["id"] for p in client.get("/api/cadastros/parceiros").json()
                if p["cpf_cnpj"] == "12345678000195")
    criterios = [{"criterio": "Qualidade", "peso": 50, "nota": 9}, {"criterio": "Prazo", "peso": 30, "nota": 8},
                 {"criterio": "Documentação", "peso": 20, "nota": 7}]
    corpo = {"fornecedor_id": forn, "categoria": "MATERIAL", "criticidade": "MEDIA", "criterios": criterios}
    _erro(client.post("/api/qualidade/homologacoes", json={**corpo, "criterios": criterios[:2]}), "soma dos pesos")
    _erro(client.post("/api/qualidade/homologacoes", json={**corpo, "criticidade": "ALTA"}), "certificação")
    _erro(client.post("/api/qualidade/homologacoes", json={**corpo, "criterios": [
        {**criterios[0], "nota": 3}, *criterios[1:]]}), "exige evidência")
    h = _ok(client.post("/api/qualidade/homologacoes", json=corpo), 201)
    assert float(h["pontuacao"]) == 83 and h["status"] == "EM_AVALIACAO"
    _erro(client.post("/api/qualidade/homologacoes", json=corpo), "já tem homologação em avaliação")
    h = _ok(client.post(f"/api/qualidade/homologacoes/{h['id']}/avaliar", json={}))
    assert h["status"] == "HOMOLOGADO" and h["vigente"] and h["validade"]

    baixo = _ok(client.post("/api/qualidade/homologacoes", json={**corpo, "categoria": "SERVICO", "criterios": [
        {"criterio": "Qualidade", "peso": 100, "nota": 4, "evidencia": "Relatório de visita"}]}), 201)
    _erro(client.post(f"/api/qualidade/homologacoes/{baixo['id']}/avaliar", json={}), "justificativa")
    baixo = _ok(client.post(f"/api/qualidade/homologacoes/{baixo['id']}/avaliar",
                            json={"justificativa": "Sem estrutura para atender a demanda"}))
    assert baixo["status"] == "REPROVADO" and not baixo["vigente"]
    h = _ok(client.post(f"/api/qualidade/homologacoes/{h['id']}/suspender", json={"motivo": "Três NC no trimestre"}))
    assert h["status"] == "SUSPENSO"


# ---- ERP-0266 calibração --------------------------------------------------------------------------------------

def test_calibracao_reprovada_bloqueia_instrumento(client):
    instr = _instrumento(client, "PAQ-01", tolerancia=0.02)
    assert instr["situacao"] == "VENCIDO"
    base = {"instrumento_id": instr["id"], "laboratorio": "Lab Metrologia RBC", "data_execucao": str(HOJE),
            "pontos": [{"grandeza": "25 mm", "valor_padrao": 25, "valor_medido": 25.05}]}
    _erro(client.post("/api/qualidade/calibracoes", json={**base, "tipo_calibracao": "EXTERNA",
                                                          "acreditacao": "CAL 0123"}), "incerteza")
    _erro(client.post("/api/qualidade/calibracoes", json={**base, "tipo_calibracao": "INTERNA",
                                                          "data_execucao": str(HOJE + timedelta(days=1))}),
          "não pode ser futura")
    cal = _ok(client.post("/api/qualidade/calibracoes", json={**base, "tipo_calibracao": "INTERNA"}), 201)
    assert cal["resultado"] == "REPROVADO" and float(cal["pontos"][0]["desvio"]) == 0.05
    _erro(client.post(f"/api/qualidade/calibracoes/{cal['id']}/efetivar"), "certificado")
    _ok(client.put(f"/api/qualidade/calibracoes/{cal['id']}", json={**base, "tipo_calibracao": "INTERNA",
                                                                    "certificado": "CERT-PAQ-1.pdf"}))
    cal = _ok(client.post(f"/api/qualidade/calibracoes/{cal['id']}/efetivar"))
    assert cal["status"] == "REPROVADA"
    instr = _ok(client.get(f"/api/qualidade/instrumentos/{instr['id']}"))
    assert instr["situacao"] == "BLOQUEADO"
    _erro(client.post(f"/api/qualidade/instrumentos/{instr['id']}/bloqueio", json={"bloquear": False}),
          "sem calibração válida")
    cal = _calibrar(client, instr["id"], medido=25.01, tipo_calibracao="EXTERNA", acreditacao="CAL 0123",
                    incerteza=0.005, pontos=[{"grandeza": "25 mm", "valor_padrao": 25, "valor_medido": 25.01}])
    assert cal["status"] == "APROVADA"
    instr = _ok(client.get(f"/api/qualidade/instrumentos/{instr['id']}"))
    assert instr["situacao"] == "ATIVO" and instr["proxima_validade"] > str(HOJE)


# ---- ERP-0267 reclamação de cliente -----------------------------------------------------------------------------

def test_reclamacao_procedente_abre_nc_e_encerra_com_aceite(client):
    cliente = next(p["id"] for p in client.get("/api/cadastros/parceiros").json() if p.get("eh_cliente"))
    produto = _produto(client, "2001")
    corpo = {"cliente_id": cliente, "produto_id": produto, "nota_venda": "000123", "severidade": "ALTA",
             "descricao_falha": "Tinta descascando após 10 dias da aplicação"}
    r = _ok(client.post("/api/qualidade/reclamacoes", json=corpo), 201)
    assert r["prazo_resposta"] == str(HOJE + timedelta(days=3))
    _erro(client.post(f"/api/qualidade/reclamacoes/{r['id']}/responder", json={
        "tratativa": "TROCA", "tratativa_descricao": "Troca do galão"}), "antes de responder")
    _erro(client.post(f"/api/qualidade/reclamacoes/{r['id']}/analisar", json={
        "procedente": True, "analise": "Falha de aderência confirmada"}), "exige evidência")
    _ok(client.put(f"/api/qualidade/reclamacoes/{r['id']}", json={**corpo, "evidencias": [
        {"tipo": "FOTO", "referencia": "foto-parede.jpg"}, {"tipo": "TESTE", "referencia": "ensaio aderência 2B"}]}))
    r = _ok(client.post(f"/api/qualidade/reclamacoes/{r['id']}/analisar", json={
        "procedente": True, "analise": "Falha de aderência confirmada em laboratório", "custo": 180}))
    assert r["status"] == "EM_ANALISE" and r["nc_numero"]
    nc = _ok(client.get(f"/api/qualidade/nao-conformidades/{r['nao_conformidade_id']}"))
    assert nc["origem"] == "CLIENTE" and nc["cliente_id"] == cliente
    _erro(client.post(f"/api/qualidade/reclamacoes/{r['id']}/responder", json={
        "tratativa": "IMPROCEDENTE", "tratativa_descricao": "Uso incorreto"}), "procedente exige")
    r = _ok(client.post(f"/api/qualidade/reclamacoes/{r['id']}/responder", json={
        "tratativa": "TROCA", "tratativa_descricao": "Troca de 2 galões e visita técnica"}))
    assert r["status"] == "RESPONDIDA"
    _erro(client.post(f"/api/qualidade/reclamacoes/{r['id']}/encerrar", json={"aceite": False}), "recusa")
    r = _ok(client.post(f"/api/qualidade/reclamacoes/{r['id']}/encerrar", json={"aceite": True}))
    assert r["status"] == "ENCERRADA" and r["aceite_cliente"]


# ---- ERP-0268 indicadores e painel ------------------------------------------------------------------------------

def test_indicador_apura_e_exige_plano_de_melhoria(client):
    eu = _eu(client)
    _ok(client.post("/api/qualidade/nao-conformidades", json={
        "origem": "INTERNA", "descricao": "Etiqueta de lote ilegível", "severidade": "BAIXA", "responsavel_id": eu,
        "custo": 120}), 201)
    ind = _ok(client.post("/api/qualidade/indicadores", json={
        "codigo": "nc-mes", "indicador": "NCs registradas no mês", "processo": "Qualidade",
        "metrica": "NC_REGISTRADAS", "unidade": "un", "sentido": "MENOR_MELHOR", "meta": 0}), 201)
    _erro(client.post(f"/api/qualidade/indicadores/{ind['id']}/apurar",
                      json={"competencia": str(HOJE.replace(day=1) + timedelta(days=40))}), "futura")
    ind = _ok(client.post(f"/api/qualidade/indicadores/{ind['id']}/apurar", json={"competencia": str(HOJE)}))
    linha = ind["serie"][0]
    assert float(linha["valor"]) == 1 and linha["resultado"] == "NAO_ATINGIDO" and ind["pendente_plano"] == 1
    assert float(linha["custo_nao_qualidade"]) == 120
    _erro(client.post(f"/api/qualidade/indicadores/{ind['id']}/serie/{linha['id']}/plano",
                      json={"plano_melhoria": "curto"}), "plano de melhoria")
    ind = _ok(client.post(f"/api/qualidade/indicadores/{ind['id']}/serie/{linha['id']}/plano", json={
        "plano_melhoria": "Trocar impressora de etiquetas e treinar o turno B", "abrir_capa": True}))
    assert ind["pendente_plano"] == 0 and ind["serie"][0]["capa_id"]
    assert _ok(client.get(f"/api/qualidade/capas/{ind['serie'][0]['capa_id']}"))["tipo"] == "PREVENTIVA"

    manual = _ok(client.post("/api/qualidade/indicadores", json={
        "codigo": "sat", "indicador": "Satisfação do cliente", "processo": "Comercial", "metrica": "MANUAL",
        "unidade": "%", "sentido": "MAIOR_MELHOR", "meta": 90}), 201)
    _erro(client.post(f"/api/qualidade/indicadores/{manual['id']}/apurar", json={"competencia": str(HOJE)}),
          "informe o valor")
    manual = _ok(client.post(f"/api/qualidade/indicadores/{manual['id']}/apurar",
                             json={"competencia": str(HOJE), "valor": 93}))
    assert manual["serie"][0]["resultado"] == "ATINGIDO"
    _erro(client.post(f"/api/qualidade/indicadores/{manual['id']}/serie/{manual['serie'][0]['id']}/plano",
                      json={"plano_melhoria": "Plano desnecessário aqui"}), "meta atingida")

    painel = _ok(client.get("/api/qualidade/painel"))
    assert painel["nc_abertas"]["BAIXA"] == 1 and painel["capas_em_andamento"] == 1
    assert float(painel["custo_nao_qualidade_mes"]) == 120
