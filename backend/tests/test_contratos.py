"""Contratos e jurídico: minuta com biblioteca de cláusulas, revisão jurídica, aprovação por áreas, assinatura com
hash, faturamento recorrente no Financeiro, obrigações, aditivos, reajuste por índice da Tesouraria, medições,
renovações e alertas, garantias, rescisão com multa, processos judiciais (prazos em dias úteis e provisão contábil)
e procurações."""
from datetime import date, timedelta

from app.modules.contratos.service import digito_cnj, somar_meses
from tests.test_nfe import _id

API = "/api/contratos"
HOJE = date.today()
HASH = "ab" * 32


def _cliente(client):
    return _id(client, "/api/cadastros/parceiros", "nome", "Construtora Alfa Ltda")


def _fornecedor(client):
    return _id(client, "/api/cadastros/parceiros", "nome", "Distribuidora Beta Ltda")


def _usuario(client):
    return client.get("/api/usuarios").json()[0]["id"]


def _corpo(client, **extra):
    cliente, u = _cliente(client), _usuario(client)
    corpo = {"tipo_contrato": "PRESTACAO_SERVICO", "natureza": "RECEITA",
             "objeto": "Manutenção predial preventiva mensal", "contraparte_id": cliente,
             "contratante": "Construtora Alfa Ltda", "contratado": "Empresa demonstração",
             "gestor_id": u, "responsavel_juridico_id": u, "vigencia_inicio": str(HOJE.replace(day=1)),
             "vigencia_fim": str(somar_meses(HOJE.replace(day=1), 12) - timedelta(days=1)), "valor_contrato": 12000,
             "anexo_minuta": "minuta-v1.pdf", "multa_rescisoria_percentual": 10, "lei_aplicavel": "Lei brasileira",
             "partes": [{"parceiro_id": cliente, "papel": "CONTRATANTE", "representante": "João Diretor",
                         "documento": "52998224725"}],
             "clausulas": [{"titulo": "Objeto", "texto": "Prestação de serviços de manutenção predial."}]}
    corpo.update(extra)
    return corpo


def _criar(client, **extra):
    r = client.post(f"{API}/contratos", json=_corpo(client, **extra))
    assert r.status_code == 201, r.text
    return r.json()


def _vigente(client, **extra):
    c = _criar(client, **extra)
    for url, body in ((f"{API}/contratos/{c['id']}/enviar-revisao", None),
                      (f"{API}/contratos/{c['id']}/parecer-juridico", {"favoravel": True, "parecer": "Sem ressalvas"}),
                      (f"{API}/contratos/{c['id']}/aprovacoes", {"area": "FINANCEIRO", "aprovar": True}),
                      (f"{API}/contratos/{c['id']}/enviar-assinatura", {"hash_documento": HASH, "signatarios": [
                          {"nome": "João Diretor", "email": "joao@alfa.com.br", "ordem": 1}]})):
        r = client.post(url, json=body)
        assert r.status_code == 200, r.text
    sig = r.json()["signatarios"][0]["id"]
    r = client.post(f"{API}/contratos/{c['id']}/assinaturas",
                    json={"signatario_id": sig, "hash_conferido": HASH, "evidencia": "IP 10.0.0.1"})
    assert r.json()["estado"] == "VIGENTE", r.text
    return r.json()


def _titulos(client, origem):
    return [t for t in client.get("/api/financeiro/titulos").json() if t["origem"] == origem]


# ---- ERP-0302/0303/0305: minuta → revisão → aprovação → assinatura → vigência e faturamento recorrente ----------

def test_ciclo_minuta_assinatura_e_faturamento_recorrente(client):
    r = client.post(f"{API}/clausulas-modelo", json={"codigo": "LGPD-01", "titulo": "Proteção de dados",
                                                     "categoria": "LGPD", "obrigatoria": True,
                                                     "texto": "As partes tratarão dados pessoais conforme a LGPD."})
    assert r.status_code == 201, r.text
    c = _criar(client, anexo_minuta=None, indice_reajuste="IPCA")
    assert c["estado"] == "MINUTA" and c["numero_interno"].startswith("CT-")
    assert [x["titulo"] for x in c["clausulas"]] == ["Objeto", "Proteção de dados"]  # obrigatória da biblioteca

    r = client.post(f"{API}/contratos/{c['id']}/enviar-revisao")
    assert r.status_code == 422 and "Anexe o arquivo da minuta" in r.json()["detail"]
    r = client.put(f"{API}/contratos/{c['id']}", json=_corpo(client, numero_interno=c["numero_interno"]))
    assert r.status_code == 200, r.text
    assert client.post(f"{API}/contratos/{c['id']}/enviar-revisao").json()["estado"] == "EM_REVISAO"

    c = client.post(f"{API}/contratos/{c['id']}/parecer-juridico",
                    json={"favoravel": True, "parecer": "Minuta conforme"}).json()
    assert c["estado"] == "EM_APROVACAO"
    assert {a["area"]: a["decisao"] for a in c["aprovacoes"]} == {"JURIDICO": "APROVADO", "FINANCEIRO": "PENDENTE"}
    c = client.post(f"{API}/contratos/{c['id']}/aprovacoes", json={"area": "FINANCEIRO", "aprovar": True}).json()
    assert c["estado"] == "APROVADO" and c["versoes"][0]["origem"] == "APROVACAO"

    c = client.post(f"{API}/contratos/{c['id']}/enviar-assinatura", json={"hash_documento": HASH, "signatarios": [
        {"nome": "João Diretor", "email": "joao@alfa.com.br", "ordem": 1},
        {"nome": "Ana Gerente", "email": "ana@empresa.com.br", "ordem": 2}]}).json()
    assert c["estado"] == "EM_ASSINATURA"
    s1, s2 = (s["id"] for s in c["signatarios"])
    r = client.post(f"{API}/contratos/{c['id']}/assinaturas",
                    json={"signatario_id": s2, "hash_conferido": HASH, "evidencia": "IP 10.0.0.2"})
    assert r.status_code == 422 and "sequencial" in r.json()["detail"]
    r = client.post(f"{API}/contratos/{c['id']}/assinaturas",
                    json={"signatario_id": s1, "hash_conferido": "cd" * 32, "evidencia": "IP 10.0.0.1"})
    assert r.status_code == 422 and "integridade" in r.json()["detail"]
    for s in (s1, s2):
        c = client.post(f"{API}/contratos/{c['id']}/assinaturas",
                        json={"signatario_id": s, "hash_conferido": HASH, "evidencia": "IP 10.0.0.1"}).json()
    assert c["estado"] == "VIGENTE" and c["data_assinatura"] == str(HOJE)
    assert [v["origem"] for v in c["versoes"]] == ["APROVACAO", "ASSINATURA"]

    r = client.put(f"{API}/contratos/{c['id']}", json=_corpo(client, numero_interno=c["numero_interno"]))
    assert r.status_code == 422 and "aditivo" in r.json()["detail"]

    c = client.post(f"{API}/contratos/{c['id']}/cronograma").json()
    assert len(c["parcelas"]) == 12 and sum(p["valor"] for p in c["parcelas"]) == 12000
    p1, p2 = c["parcelas"][0]["id"], c["parcelas"][1]["id"]
    r = client.post(f"{API}/contratos/{c['id']}/parcelas/{p2}/faturar")
    assert r.status_code == 422 and "parcela 1" in r.json()["detail"]
    c = client.post(f"{API}/contratos/{c['id']}/parcelas/{p1}/faturar").json()
    assert c["parcelas"][0]["estado"] == "FATURADA" and c["faturado"] == 1000 and c["saldo"] == 11000
    t = _titulos(client, "CONTRATO")
    assert len(t) == 1 and t[0]["tipo"] == "RECEBER" and t[0]["valor"] == 1000

    painel = client.get(f"{API}/painel", params={"dias": 400}).json()
    assert painel["ativos"] == 1 and painel["proximos_vencimentos"] == 1 and painel["valor_a_receber"] == 11000

    r = client.post(f"{API}/contratos/{c['id']}/cancelar", json={"motivo": "Desistência"})
    assert r.status_code == 422 and "rescisão" in r.json()["detail"]


def test_contrato_valida_vigencia_e_reprovacao_volta_a_minuta(client):
    r = client.post(f"{API}/contratos", json=_corpo(client, vigencia_fim=str(HOJE.replace(day=1))))
    assert r.status_code == 422 and "posterior ao início" in r.json()["detail"]
    r = client.post(f"{API}/contratos", json=_corpo(client, indice_reajuste="IPCA", periodicidade_reajuste_meses=6))
    assert r.status_code == 422 and "10.192" in r.json()["detail"]
    c = _criar(client)
    client.post(f"{API}/contratos/{c['id']}/enviar-revisao")
    client.post(f"{API}/contratos/{c['id']}/parecer-juridico", json={"favoravel": True, "parecer": "Sem ressalvas"})
    r = client.post(f"{API}/contratos/{c['id']}/aprovacoes", json={"area": "FINANCEIRO", "aprovar": False})
    assert r.status_code == 422 and "parecer" in r.json()["detail"]
    c = client.post(f"{API}/contratos/{c['id']}/aprovacoes",
                    json={"area": "FINANCEIRO", "aprovar": False, "parecer": "Prazo de pagamento longo"}).json()
    assert c["estado"] == "MINUTA"
    assert client.post(f"{API}/contratos/{c['id']}/cancelar", json={"motivo": "Desistência"}).json()["estado"] == "CANCELADO"


# ---- ERP-0304: cláusulas e obrigações -------------------------------------------------------------------------

def test_obrigacoes_com_evidencia_entregas_recorrencia_e_multa(client):
    c = _vigente(client)
    u = _usuario(client)
    r = client.post(f"{API}/obrigacoes", json={
        "contrato_id": c["id"], "clausula": "5.1", "obrigacao": "Entregar relatório mensal de manutenção",
        "responsavel_id": u, "prazo": str(HOJE + timedelta(days=5)), "recorrencia": "MENSAL",
        "evidencia_prevista": "Relatório assinado", "entregas": [
            {"entregavel": "Relatório", "prazo": str(HOJE + timedelta(days=4)), "condicao_aceite": "Assinado pelo síndico"}]})
    assert r.status_code == 201, r.text
    o = r.json()
    r = client.post(f"{API}/obrigacoes/{o['id']}/cumprir", json={})
    assert r.status_code == 422 and "evidência prevista" in r.json()["detail"]
    r = client.post(f"{API}/obrigacoes/{o['id']}/cumprir", json={"evidencia": "relatorio.pdf"})
    assert r.status_code == 422 and "sem aceite" in r.json()["detail"]
    client.post(f"{API}/obrigacoes/{o['id']}/entregas/{o['entregas'][0]['id']}/aceitar")
    assert client.post(f"{API}/obrigacoes/{o['id']}/cumprir", json={"evidencia": "relatorio.pdf"}).json()["estado"] == "CUMPRIDA"
    pendentes = client.get(f"{API}/obrigacoes", params={"contrato_id": c["id"], "estado": "PENDENTE"}).json()
    assert len(pendentes) == 1 and pendentes[0]["prazo"] == str(somar_meses(HOJE + timedelta(days=5), 1))

    r = client.post(f"{API}/obrigacoes", json={"contrato_id": c["id"], "clausula": "7.2", "parte": "CONTRATANTE",
                                               "obrigacao": "Liberar acesso às áreas técnicas", "responsavel_id": u,
                                               "prazo": str(HOJE + timedelta(days=2)), "multa_por_descumprimento": 800})
    o2 = r.json()
    r = client.post(f"{API}/obrigacoes", json={"contrato_id": c["id"], "clausula": "9", "obrigacao": "Fora da vigência",
                                               "responsavel_id": u, "prazo": str(HOJE + timedelta(days=800))})
    assert r.status_code == 422 and "dentro da vigência" in r.json()["detail"]
    o2 = client.post(f"{API}/obrigacoes/{o2['id']}/descumprir",
                     json={"motivo": "Acesso negado duas vezes", "aplicar_multa": True}).json()
    assert o2["estado"] == "DESCUMPRIDA" and o2["multa_aplicada"] == 800
    t = _titulos(client, "CONTRATO_MULTA")
    assert t[0]["tipo"] == "RECEBER" and t[0]["valor"] == 800  # obrigação da contraparte: a empresa recebe a multa


# ---- ERP-0306: aditivos -------------------------------------------------------------------------------------

def test_aditivo_limite_de_acrescimo_e_nova_versao(client):
    c = _vigente(client)
    client.post(f"{API}/contratos/{c['id']}/cronograma")
    novo_fim = str(somar_meses(date.fromisoformat(c["vigencia_fim"]), 6))
    r = client.post(f"{API}/aditivos", json={"contrato_id": c["id"], "tipo_aditivo": "VALOR", "novo_valor": 16000,
                                             "justificativa": "Inclusão de novas torres no escopo"})
    assert r.status_code == 422 and "excede 25" in r.json()["detail"]
    r = client.post(f"{API}/aditivos", json={"contrato_id": c["id"], "tipo_aditivo": "MISTO", "novo_valor": 14000,
                                             "novo_prazo": novo_fim, "justificativa": "Prorrogação com ampliação"})
    assert r.status_code == 201, r.text
    a = client.post(f"{API}/aditivos/{r.json()['id']}/aprovar", json={"parecer": "De acordo"}).json()
    assert a["estado"] == "APROVADO" and a["versao_resultante"] == 2
    assert {x["campo"] for x in a["alteracoes"]} == {"vigencia_fim", "valor_atual"}
    c = client.get(f"{API}/contratos/{c['id']}").json()
    assert c["vigencia_fim"] == novo_fim and c["valor_atual"] == 14000 and c["versao"] == 2
    assert round(sum(p["valor"] for p in c["parcelas"] if p["estado"] == "PREVISTA"), 2) == 14000
    assert c["versoes"][-1]["origem"] == "ADITIVO"


# ---- ERP-0307: reajuste por índice ------------------------------------------------------------------------------

def test_reajuste_pelo_indice_acumulado_da_tesouraria(client):
    inicio = somar_meses(HOJE.replace(day=1), -13)
    c = _vigente(client, vigencia_inicio=str(inicio), vigencia_fim=str(somar_meses(inicio, 24) - timedelta(days=1)),
                 valor_contrato=24000, indice_reajuste="IPCA")
    c = client.post(f"{API}/contratos/{c['id']}/cronograma").json()
    assert len(c["parcelas"]) == 24
    r = client.post(f"{API}/reajustes", json={"contrato_id": c["id"]})
    assert r.status_code == 422 and "Faltam as competências" in r.json()["detail"]
    for n in range(12):
        d = somar_meses(inicio, n)
        assert client.post("/api/tesouraria/indices", json={"codigo": "IPCA", "competencia": f"{d.year}-{d.month:02d}",
                                                             "percentual": 0.5}).status_code == 201
    r = client.post(f"{API}/reajustes", json={"contrato_id": c["id"]})
    assert r.status_code == 201, r.text
    rj = r.json()
    assert round(rj["indice_realizado"], 4) == 6.1678 and rj["estado"] == "CALCULADO"
    aniversario = somar_meses(inicio, 12)
    reajustadas = [p for p in c["parcelas"] if date.fromisoformat(p["vencimento"]) >= aniversario]
    assert len(rj["itens"]) == len(reajustadas) and rj["itens"][0]["novo_valor"] == 1061.68
    rj = client.post(f"{API}/reajustes/{rj['id']}/aplicar", json={"autorizacao": "Diretoria financeira"}).json()
    assert rj["estado"] == "APLICADO"
    c = client.get(f"{API}/contratos/{c['id']}").json()
    assert c["valor_atual"] == rj["valor_novo"] > 24000 and c["data_base_reajuste"] == str(aniversario)
    r = client.post(f"{API}/reajustes", json={"contrato_id": c["id"]})
    assert r.status_code == 422 and "periodicidade mínima" in r.json()["detail"]  # próxima data-base só daqui a 12 meses


# ---- ERP-0308: medições contratuais ------------------------------------------------------------------------------

def test_medicao_aprovada_e_faturada_respeitando_saldo(client):
    c = _vigente(client, periodicidade_faturamento="MEDICAO", valor_contrato=10000)
    r = client.post(f"{API}/contratos/{c['id']}/cronograma")
    assert r.status_code == 422 and "medição" in r.json()["detail"]
    comp = f"{HOJE.year}-{HOJE.month:02d}"
    r = client.post(f"{API}/medicoes", json={"contrato_id": c["id"], "competencia": comp, "entregavel": "Etapa 1",
                                             "retencao": 300, "nota_fiscal": "NFS-e 123",
                                             "itens": [{"servico": "Visita técnica", "quantidade": 2, "preco": 3000}]})
    assert r.status_code == 201, r.text
    m = r.json()
    assert m["valor_medido"] == 6000 and m["valor_liquido"] == 5700
    r = client.post(f"{API}/medicoes/{m['id']}/faturar")
    assert r.status_code == 422 and "aprovada pelo gestor" in r.json()["detail"]
    assert client.post(f"{API}/medicoes/{m['id']}/aprovar").json()["estado"] == "APROVADA"
    assert client.post(f"{API}/medicoes/{m['id']}/faturar").json()["estado"] == "FATURADA"
    t = _titulos(client, "CONTRATO_MEDICAO")
    assert t[0]["valor"] == 5700 and t[0]["tipo"] == "RECEBER"
    r = client.post(f"{API}/medicoes", json={"contrato_id": c["id"], "competencia": comp, "entregavel": "Etapa 2",
                                             "itens": [{"servico": "Visita técnica", "quantidade": 1, "preco": 5000}]})
    assert r.status_code == 422 and "excede o saldo" in r.json()["detail"]


# ---- ERP-0309: renovações, vencimentos e alertas ------------------------------------------------------------------

def test_renovacao_automatica_manual_e_alertas(client):
    inicio = HOJE - timedelta(days=345)
    fim = HOJE + timedelta(days=20)
    auto = _vigente(client, vigencia_inicio=str(inicio), vigencia_fim=str(fim), renovacao_automatica=True,
                    prazo_aviso_dias=30)
    manual = _vigente(client, vigencia_inicio=str(inicio), vigencia_fim=str(fim), prazo_aviso_dias=10,
                      numero_interno="CT-MANUAL")
    r = client.post(f"{API}/verificar-vencimentos").json()
    assert r["renovacoes_abertas"] == 2 and r["renovados_automaticamente"] == 1 and r["alertas_gerados"] >= 2
    assert client.get(f"{API}/contratos/{auto['id']}").json()["vigencia_fim"] == str(somar_meses(fim, 12))
    ren = client.get(f"{API}/renovacoes", params={"contrato_id": manual["id"]}).json()[0]
    assert ren["estado"] == "ABERTA" and ren["prazo_aviso"] == str(fim - timedelta(days=10))
    r = client.post(f"{API}/renovacoes/{ren['id']}/decidir", json={"decisao": "RENOVAR", "nova_vigencia": str(fim)})
    assert r.status_code == 422 and "posterior ao fim atual" in r.json()["detail"]
    nova = str(somar_meses(fim, 12))
    ren = client.post(f"{API}/renovacoes/{ren['id']}/decidir", json={"decisao": "RENOVAR", "nova_vigencia": nova}).json()
    assert ren["estado"] == "APLICADA"
    c = client.get(f"{API}/contratos/{manual['id']}").json()
    assert c["vigencia_fim"] == nova and c["versoes"][-1]["origem"] == "RENOVACAO"
    alertas = client.get(f"{API}/alertas").json()
    assert any(a["tipo"] == "AVISO" for a in alertas)
    assert client.post(f"{API}/alertas/{alertas[0]['id']}/resolver").json()["estado"] == "RESOLVIDO"
    assert client.post(f"{API}/verificar-vencimentos").json()["renovacoes_abertas"] == 0  # idempotente


# ---- ERP-0310: garantias e seguros ---------------------------------------------------------------------------------

def test_garantia_cobre_vigencia_e_execucao_gera_titulo(client):
    c = _vigente(client)
    corpo = {"contrato_id": c["id"], "tipo_garantia": "SEGURO_GARANTIA", "emissor": "Seguradora Gama S.A.",
             "numero_apolice": "AP-778", "data_inicio": str(HOJE), "vencimento": str(HOJE + timedelta(days=90)),
             "valor_garantia": 600, "coberturas": [{"risco": "Inadimplemento contratual", "limite": 600,
                                                    "vigencia": str(HOJE + timedelta(days=90))}]}
    r = client.post(f"{API}/garantias", json=corpo)
    assert r.status_code == 422 and "cobrir a vigência" in r.json()["detail"]
    corpo["vencimento"] = str(date.fromisoformat(c["vigencia_fim"]) + timedelta(days=90))
    r = client.post(f"{API}/garantias", json=corpo)
    assert r.status_code == 201, r.text
    g = r.json()
    assert g["situacao_validade"] == "VIGENTE" and g["percentual_contrato"] == 5
    r = client.post(f"{API}/garantias/{g['id']}/liberar", json={"motivo": "Fim do contrato"})
    assert r.status_code == 422 and "substituição" in r.json()["detail"]
    g = client.post(f"{API}/garantias/{g['id']}/executar", json={"valor": 500, "motivo": "Multa não paga"}).json()
    assert g["estado"] == "EXECUTADA"
    assert _titulos(client, "CONTRATO_GARANTIA")[0]["valor"] == 500


# ---- ERP-0311: rescisão contratual ------------------------------------------------------------------------------------

def test_rescisao_apura_multa_cancela_parcelas_e_gera_titulo(client):
    c = _vigente(client)
    c = client.post(f"{API}/contratos/{c['id']}/cronograma").json()
    client.post(f"{API}/contratos/{c['id']}/parcelas/{c['parcelas'][0]['id']}/faturar")
    r = client.post(f"{API}/rescisoes", json={"contrato_id": c["id"], "data_efetiva": str(HOJE),
                                              "motivo_rescisao": "INADIMPLEMENTO_CONTRAPARTE"})
    assert r.status_code == 201, r.text
    res = r.json()
    assert res["base_multa"] == 11000 and res["multas"] == 1100 and res["devedor_multa"] == "CONTRAPARTE"
    assert res["pendencias_financeiras"] == 1000 and len(res["pendencias"]) == 11
    r = client.post(f"{API}/rescisoes/{res['id']}/aprovar", json={"parecer": "De acordo"})
    assert r.status_code == 422 and "termo de rescisão" in r.json()["detail"]
    client.put(f"{API}/rescisoes/{res['id']}", json={"contrato_id": c["id"], "data_efetiva": str(HOJE),
                                                    "motivo_rescisao": "INADIMPLEMENTO_CONTRAPARTE",
                                                    "documento_rescisao": "notificacao-rescisao.pdf"})
    assert client.post(f"{API}/rescisoes/{res['id']}/aprovar", json={"parecer": "De acordo"}).json()["estado"] == "APROVADA"
    assert client.post(f"{API}/rescisoes/{res['id']}/efetivar").json()["estado"] == "EFETIVADA"
    c = client.get(f"{API}/contratos/{c['id']}").json()
    assert c["estado"] == "RESCINDIDO" and sum(p["estado"] == "CANCELADA" for p in c["parcelas"]) == 11
    t = _titulos(client, "CONTRATO_RESCISAO")
    assert t[0]["tipo"] == "RECEBER" and t[0]["valor"] == 1100


# ---- processos judiciais e procurações ---------------------------------------------------------------------------------

def _cnj():
    n, a, j, tr, o = "0004321", str(HOJE.year), "8", "26", "0100"
    return f"{n}-{digito_cnj(n, a, j, tr, o)}.{a}.{j}.{tr}.{o}"


def test_processo_prazo_em_dias_uteis_e_provisao_contabil(client):
    corpo = {"numero_cnj": "0004321-00.2026.8.26.0100", "tipo": "CIVEL", "polo": "PASSIVO",
             "objeto": "Cobrança de multa contratual", "data_distribuicao": str(HOJE - timedelta(days=30)),
             "valor_causa": 80000, "partes": [{"polo": "AUTOR", "nome": "Construtora Alfa Ltda"},
                                              {"polo": "REU", "nome": "Empresa demonstração"}]}
    r = client.post(f"{API}/processos", json=corpo)
    assert r.status_code == 422 and "CNJ inválido" in r.json()["detail"]
    corpo["numero_cnj"] = _cnj()
    r = client.post(f"{API}/processos", json=corpo)
    assert r.status_code == 201, r.text
    p = r.json()

    intimacao = HOJE + timedelta(days=(4 - HOJE.weekday()) % 7)  # próxima sexta-feira
    p = client.post(f"{API}/processos/{p['id']}/prazos", json={"descricao": "Contestação", "dias": 15,
                                                               "data_intimacao": str(intimacao)}).json()
    prazo = p["prazos"][0]
    inicio = date.fromisoformat(prazo["inicio_contagem"])
    assert inicio >= intimacao + timedelta(days=3) and inicio.weekday() < 5  # sexta: a contagem começa no 1º dia útil
    venc = date.fromisoformat(prazo["vencimento"])
    assert venc.weekday() < 5 and (venc - intimacao).days >= 21  # 15 dias úteis = 3 semanas

    r = client.post(f"{API}/processos/{p['id']}/reavaliar", json={"probabilidade": "PROVAVEL", "valor_estimado": 50000,
                                                                  "justificativa": "Jurisprudência desfavorável"})
    assert r.status_code == 422 and "contas de despesa e de provisão" in r.json()["detail"]
    contas = {x["codigo"]: x["id"] for x in client.get("/api/contabil/contas").json()}
    client.put(f"{API}/processos/{p['id']}", json={**corpo, "conta_despesa_id": contas["6.1.05"],
                                                    "conta_provisao_id": contas["2.1.04.001"]})
    p = client.post(f"{API}/processos/{p['id']}/reavaliar", json={"probabilidade": "PROVAVEL", "valor_estimado": 50000,
                                                                  "justificativa": "Jurisprudência desfavorável"}).json()
    assert p["valor_provisionado"] == 50000 and p["provisoes"][0]["lancamento_id"]
    p = client.post(f"{API}/processos/{p['id']}/reavaliar", json={"probabilidade": "POSSIVEL", "valor_estimado": 50000,
                                                                  "justificativa": "Sentença favorável em 1º grau"}).json()
    assert p["valor_provisionado"] == 0  # possível: só divulgação, provisão revertida
    lanc = [x for x in client.get("/api/contabil/lancamentos", params={"origem": "PROCESSO_JUDICIAL"}).json()]
    assert len(lanc) == 2

    p = client.post(f"{API}/processos/{p['id']}/instancia", json={"instancia": "SEGUNDA", "descricao": "Apelação do autor"}).json()
    assert p["instancia"] == "SEGUNDA" and p["fase"] == "RECURSAL"
    r = client.post(f"{API}/processos/{p['id']}/encerrar", json={"resultado": "IMPROCEDENTE", "descricao": "Trânsito em julgado"})
    assert r.status_code == 422 and "prazo(s) processual(is) em aberto" in r.json()["detail"]
    client.post(f"{API}/processos/{p['id']}/prazos/{prazo['id']}/cumprir", json={"protocolo": "PROT-123", "data": str(intimacao)})
    p = client.post(f"{API}/processos/{p['id']}/encerrar", json={"resultado": "IMPROCEDENTE", "descricao": "Trânsito em julgado"}).json()
    assert p["estado"] == "ENCERRADO"


def test_procuracoes(client):
    corpo = {"tipo": "AD_JUDICIA", "outorgante": "Empresa demonstração", "outorgado_nome": "Dra. Carla Advogada",
             "outorgado_documento": "11111111111", "poderes": "Foro em geral, OAB/SP 123.456",
             "data_emissao": str(HOJE), "validade": str(HOJE + timedelta(days=365))}
    r = client.post(f"{API}/procuracoes", json=corpo)
    assert r.status_code == 422 and "CPF do outorgado" in r.json()["detail"]
    corpo["outorgado_documento"] = "52998224725"
    r = client.post(f"{API}/procuracoes", json={**corpo, "poderes": "Poderes gerais de administração"})
    assert r.status_code == 422 and "OAB" in r.json()["detail"]
    r = client.post(f"{API}/procuracoes", json=corpo)
    assert r.status_code == 201 and r.json()["situacao"] == "VIGENTE"
    p = client.post(f"{API}/procuracoes/{r.json()['id']}/revogar", json={"motivo": "Troca de escritório"}).json()
    assert p["situacao"] == "REVOGADA"
