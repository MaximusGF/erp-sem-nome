"""Afastamentos, benefícios, 13º (adiantamento nas férias e complemento), folha fechada → títulos e eSocial, SST,
treinamentos, avaliação de desempenho e portal do colaborador."""
from datetime import date, timedelta

from sqlalchemy import select

from app.database import SessionLocal
from test_folha_apoio import COMP, HOJE, cpf, funcionario, usuario


def _folha(client, ano, mes, tipo="MENSAL", **extra):
    r = client.post("/api/folha/folhas", json={"ano": ano, "mes": mes, "tipo": tipo, **extra})
    assert r.status_code == 200, r.text
    return r.json()


def _holerite(client, folha, funcionario_id):
    return next((h for h in client.get(f"/api/folha/folhas/{folha['id']}/holerites").json()
                 if h["funcionario_id"] == funcionario_id), None)


def test_afastamento_doenca_reduz_salario_e_exige_beneficio(client):
    ana = funcionario(client, "0002")
    base = {"funcionario_id": ana["id"], "tipo": "DOENCA", "data_inicio": str(COMP),
            "previsao_retorno": str(COMP + timedelta(days=20)), "motivo": "Atestado médico de 20 dias"}
    r = client.post("/api/folha/afastamentos", json=base)
    assert r.status_code == 422 and "documento" in r.text
    r = client.post("/api/folha/afastamentos", json={**base, "documento_suporte": "Atestado CRM 1234/SP", "cid": "J11"})
    assert r.status_code == 201, r.text
    a = r.json()
    assert a["codigo_esocial"] == "03"
    assert any(e["origem_id"] == a["id"] for e in client.get("/api/folha/esocial/eventos?tipo=S-2230").json())
    # contrato interrompido: nem férias nem dispensa sem justa causa no período
    r = client.post("/api/folha/rescisoes", json={"funcionario_id": ana["id"], "data_desligamento": str(COMP + timedelta(days=5)),
                                                "tipo": "SEM_JUSTA_CAUSA", "aviso": "INDENIZADO"})
    assert r.status_code == 422 and "afastamento" in r.text
    folha = _folha(client, COMP.year, COMP.month)
    itens = {i["codigo"]: i for i in _holerite(client, folha, ana["id"])["itens"]}
    assert itens["001"]["referencia"] == 25  # 15 primeiros dias pela empresa; do 16º ao 20º pelo INSS
    r = client.post(f"/api/folha/afastamentos/{a['id']}/encerrar", json={"data_retorno": str(COMP + timedelta(days=20))})
    assert r.status_code == 422 and "benefício do INSS" in r.text
    r = client.post(f"/api/folha/afastamentos/{a['id']}/encerrar", json={
        "data_retorno": str(COMP + timedelta(days=20)), "numero_beneficio": "6123456789"})
    assert r.status_code == 200 and r.json()["status"] == "ENCERRADO"


def test_licenca_legal_tem_limite_de_dias(client):
    carlos = funcionario(client, "0001")
    r = client.post("/api/folha/afastamentos", json={
        "funcionario_id": carlos["id"], "tipo": "CASAMENTO", "data_inicio": str(COMP),
        "previsao_retorno": str(COMP + timedelta(days=5)), "documento_suporte": "Certidão de casamento",
        "motivo": "Licença gala pelo casamento"})
    assert r.status_code == 422 and "máximo 3 dias" in r.text


def test_beneficios_descontam_na_folha_com_limites_legais(client):
    carlos = funcionario(client, "0001")
    base = {"funcionario_id": carlos["id"], "competencia_inicio": str(COMP)}
    r = client.post("/api/folha/beneficios", json={**base, "tipo": "VALE_REFEICAO", "plano": "VR 22 dias",
                                                   "valor_empresa": 400, "valor_empregado": 200})
    assert r.status_code == 422 and "20%" in r.text
    r = client.post("/api/folha/beneficios", json={**base, "tipo": "PLANO_SAUDE", "operadora": "Saúde Total",
                                                   "plano": "Enfermaria", "valor_empresa": 600, "valor_empregado": 100,
                                                   "beneficiarios": [{"nome": "Júlia Pereira", "cpf": cpf(111222333),
                                                                      "parentesco": "FILHO", "valor": 50}]})
    assert r.status_code == 201 and r.json()["desconto_mensal"] == 150
    assert client.post("/api/folha/beneficios", json={**base, "tipo": "PLANO_SAUDE", "plano": "Outro",
                                                      "valor_empresa": 10}).status_code == 422
    folha = _folha(client, COMP.year, COMP.month)
    itens = {i["codigo"]: i["valor"] for i in _holerite(client, folha, carlos["id"])["itens"]}
    assert itens["065"] == 150


def test_adiantamento_13_nas_ferias_e_complemento_de_janeiro(client):
    carlos = funcionario(client, "0001")
    ano = HOJE.year
    inicio = date(ano, 11, 9)
    r = client.post("/api/folha/ferias", json={"funcionario_id": carlos["id"], "inicio_gozo": str(inicio), "dias": 20,
                                              "adiantar_13": True})
    assert r.status_code == 201, r.text
    recibo = {i["codigo"]: i["valor"] for i in client.get(f"/api/folha/ferias/{r.json()['id']}/recibo").json()["itens"]}
    assert recibo["080"] == 1500.0  # metade do salário, 12 avos
    d1 = _folha(client, ano, 11, "DECIMO_1")
    assert _holerite(client, d1, carlos["id"]) is None  # já adiantado nas férias
    client.post(f"/api/folha/folhas/{d1['id']}/fechar")
    eventos = {e["codigo"]: e["id"] for e in client.get("/api/folha/eventos").json()}
    client.post("/api/folha/lancamentos", json={"funcionario_id": carlos["id"], "ano": ano, "mes": 12,
                                               "evento_id": eventos["008"], "valor": 2400})
    d2 = _folha(client, ano, 12, "DECIMO_2")
    h2 = {i["codigo"]: i["valor"] for i in _holerite(client, d2, carlos["id"])["itens"]}
    assert h2["082"] == 1500.0
    r = client.post("/api/folha/folhas", json={"ano": ano + 1, "mes": 1, "tipo": "DECIMO_COMPL"})
    assert r.status_code == 422 and "2ª parcela" in r.text
    client.post(f"/api/folha/folhas/{d2['id']}/fechar")
    r = client.post("/api/folha/folhas", json={"ano": ano + 1, "mes": 1, "tipo": "DECIMO_COMPL"})
    assert r.status_code == 422 and "mensal de 12" in r.text
    m12 = _folha(client, ano, 12)
    client.post(f"/api/folha/folhas/{m12['id']}/fechar")
    r = client.post("/api/folha/folhas", json={"ano": ano + 1, "mes": 1, "tipo": "DECIMO_COMPL",
                                               "data_pagamento": f"{ano + 1}-01-15"})
    assert r.status_code == 422 and "10 de janeiro" in r.text
    compl = _folha(client, ano + 1, 1, "DECIMO_COMPL")
    hc = {i["codigo"]: i["valor"] for i in _holerite(client, compl, carlos["id"])["itens"]}
    assert hc["085"] == 200.0  # média de 12 meses da comissão de dezembro: 2400/12 × 12/12
    linhas = client.get(f"/api/folha/decimo-terceiro?ano={ano}").json()
    carlos13 = next(x for x in linhas if x["funcionario_id"] == carlos["id"])
    assert {p["tipo"] for p in carlos13["parcelas"]} == {"ADIANTAMENTO_FERIAS", "SEGUNDA", "COMPLEMENTAR"}


def test_folha_fechada_gera_titulos_esocial_e_reabertura_cancela(client):
    from app.modules.financeiro.models import Titulo
    beta = next(p for p in client.get("/api/cadastros/parceiros").json() if p["cpf_cnpj"] == "12345678000195")
    maria = next(p for p in client.get("/api/cadastros/parceiros").json() if p["cpf_cnpj"] == "52998224725")
    r = client.put("/api/folha/integracao", json={"parceiro_salarios_id": maria["id"], "parceiro_inss_id": beta["id"],
                                                 "parceiro_fgts_id": beta["id"], "parceiro_irrf_id": beta["id"]})
    assert r.status_code == 422 and "fornecedor" in r.text
    r = client.put("/api/folha/integracao", json={"parceiro_salarios_id": beta["id"], "parceiro_inss_id": beta["id"],
                                                 "parceiro_fgts_id": beta["id"], "parceiro_irrf_id": beta["id"]})
    assert r.status_code == 200, r.text
    folha = _folha(client, COMP.year, COMP.month)
    resumo = client.get(f"/api/folha/folhas/{folha['id']}/resumo").json()
    assert client.post(f"/api/folha/folhas/{folha['id']}/fechar").status_code == 200
    with SessionLocal() as db:
        titulos = list(db.scalars(select(Titulo).where(Titulo.origem == "FOLHA", Titulo.origem_id == folha["id"])))
        por_prefixo = {t.prefixo: t for t in titulos}
        assert float(por_prefixo["FOL"].valor) == resumo["liquido"]
        assert float(por_prefixo["GPS"].valor) == round(resumo["inss"] + resumo["inss_patronal"], 2)
        assert float(por_prefixo["FGTS"].valor) == resumo["fgts"]
        assert por_prefixo["GPS"].vencimento.day <= 20 and por_prefixo["GPS"].vencimento.weekday() < 5
    eventos = client.get("/api/folha/esocial/eventos").json()
    s1200 = [e for e in eventos if e["tipo"] == "S-1200" and e["origem_id"] == folha["id"]]
    s1299 = next(e for e in eventos if e["tipo"] == "S-1299" and e["origem_id"] == folha["id"])
    assert len(s1200) == 2
    r = client.post("/api/folha/esocial/transmitir", json={"eventos": [s1299["id"]]})
    assert r.status_code == 422 and "S-1200" in r.text
    r = client.post("/api/folha/esocial/transmitir", json={"eventos": [e["id"] for e in s1200] + [s1299["id"]]})
    assert r.status_code == 200 and r.json()["lote"].startswith("L")
    r = client.post(f"/api/folha/esocial/eventos/{s1299['id']}/retorno", json={"codigo": "201", "mensagem": "Sucesso"})
    assert r.status_code == 422 and "recibo" in r.text
    r = client.post(f"/api/folha/esocial/eventos/{s1299['id']}/retorno", json={
        "codigo": "201", "mensagem": "Sucesso", "recibo": "1.2.0000000000000000001"})
    assert r.json()["status"] == "PROCESSADO"
    r = client.post(f"/api/folha/folhas/{folha['id']}/reabrir", json={"motivo": "Correção de lançamento de comissão"})
    assert r.status_code == 200, r.text
    with SessionLocal() as db:
        assert all(t.status == "CANCELADO" for t in db.scalars(select(Titulo).where(
            Titulo.origem == "FOLHA", Titulo.origem_id == folha["id"])))
    assert any(e["tipo"] == "S-1298" for e in client.get("/api/folha/esocial/eventos").json())


def test_esocial_ordem_de_envio_e_retificacao(client):
    carlos = funcionario(client, "0001")
    r = client.post("/api/folha/rescisoes", json={"funcionario_id": carlos["id"], "data_desligamento": str(HOJE),
                                                "tipo": "PEDIDO_DEMISSAO", "aviso": "TRABALHADO"})
    assert r.status_code == 201, r.text
    s2299 = next(e for e in client.get("/api/folha/esocial/eventos?tipo=S-2299").json())
    r = client.post("/api/folha/esocial/transmitir", json={"eventos": [s2299["id"]]})
    assert r.status_code == 422 and "S-2200" in r.text
    ex = client.post("/api/folha/sst/exames", json={
        "funcionario_id": carlos["id"], "tipo_exame": "DEMISSIONAL", "numero_aso": "ASO-1", "data_exame": str(HOJE),
        "medico_nome": "Dra. Helena Costa", "medico_crm": "123456/SP", "resultado": "APTO"})
    assert ex.status_code == 201, ex.text
    s2220 = next(e for e in client.get("/api/folha/esocial/eventos?tipo=S-2220").json())
    detalhe = client.get(f"/api/folha/esocial/eventos/{s2220['id']}").json()
    assert "<tpExameOcup>9</tpExameOcup>" in detalhe["xml"] and detalhe["identificador"].startswith("ID1")
    assert client.post(f"/api/folha/esocial/eventos/{s2220['id']}/retificar").status_code == 422


def test_sst_validade_e_retorno_ao_trabalho(client):
    ana = funcionario(client, "0002")
    base = {"funcionario_id": ana["id"], "numero_aso": "ASO-10", "data_exame": str(HOJE),
            "medico_nome": "Dr. Paulo Lima", "resultado": "APTO"}
    r = client.post("/api/folha/sst/exames", json={**base, "tipo_exame": "PERIODICO", "medico_crm": "CRM123"})
    assert r.status_code == 422 and "CRM" in r.text
    r = client.post("/api/folha/sst/exames", json={**base, "tipo_exame": "PERIODICO", "medico_crm": "12345/SP"})
    assert r.status_code == 201 and r.json()["validade"] == str(HOJE.replace(year=HOJE.year + 2))
    r = client.post("/api/folha/sst/exames", json={**base, "tipo_exame": "MUDANCA_RISCO", "medico_crm": "12345/SP",
                                                  "riscos": [{"agente": "Ruído", "exposicao": "85 dB(A)", "epi": "Protetor auricular",
                                                              "medida_controle": "Enclausuramento"}]})
    assert r.status_code == 422 and "EPI" in r.text
    r = client.post("/api/folha/sst/exames", json={**base, "tipo_exame": "MUDANCA_RISCO", "medico_crm": "12345/SP",
                                                  "epi_entregue": "Protetor auricular CA 12345",
                                                  "riscos": [{"agente": "Ruído", "exposicao": "85 dB(A)", "epi": "Protetor auricular",
                                                              "medida_controle": "Enclausuramento"}]})
    assert r.status_code == 201 and r.json()["validade"] == str(HOJE.replace(year=HOJE.year + 1))
    # afastamento de 30+ dias por doença só encerra com ASO de retorno
    inicio = HOJE - timedelta(days=40)
    a = client.post("/api/folha/afastamentos", json={
        "funcionario_id": ana["id"], "tipo": "DOENCA", "data_inicio": str(inicio), "documento_suporte": "Atestado",
        "numero_beneficio": "6000000001", "motivo": "Cirurgia com afastamento pelo INSS"}).json()
    r = client.post(f"/api/folha/afastamentos/{a['id']}/encerrar", json={"data_retorno": str(HOJE)})
    assert r.status_code == 422 and "retorno ao trabalho" in r.text
    client.post("/api/folha/sst/exames", json={**base, "tipo_exame": "RETORNO_TRABALHO", "medico_crm": "12345/SP"})
    r = client.post(f"/api/folha/afastamentos/{a['id']}/encerrar", json={"data_retorno": str(HOJE)})
    assert r.status_code == 200, r.text


def test_treinamento_presenca_e_certificado(client):
    carlos, ana = funcionario(client, "0001"), funcionario(client, "0002")
    t = client.post("/api/folha/treinamentos", json={
        "curso": "Trabalho em altura", "norma": "NR-35", "data_inicio": str(HOJE - timedelta(days=2)),
        "data_fim": str(HOJE), "carga_horaria": 8, "validade_meses": 24}).json()
    assert client.post(f"/api/folha/treinamentos/{t['id']}/concluir", json={}).status_code == 422
    r = client.put(f"/api/folha/treinamentos/{t['id']}/presencas", json={"presencas": [
        {"funcionario_id": carlos["id"], "data": str(HOJE - timedelta(days=5)), "status": "PRESENTE"}]})
    assert r.status_code == 422 and "fora do período" in r.text
    pres = [{"funcionario_id": f["id"], "data": str(HOJE - timedelta(days=d)), "status": s, "nota": n}
            for f, d, s, n in ((carlos, 2, "PRESENTE", None), (carlos, 1, "PRESENTE", 9), (ana, 2, "AUSENTE", None),
                               (ana, 1, "AUSENTE", 8))]
    assert client.put(f"/api/folha/treinamentos/{t['id']}/presencas", json={"presencas": pres}).json()["status"] == "EM_ANDAMENTO"
    r = client.post(f"/api/folha/treinamentos/{t['id']}/concluir", json={"resultado_avaliacao": "Turma avaliada"})
    res = {x["funcionario_id"]: x for x in r.json()["resultados"]}
    assert res[carlos["id"]]["resultado"] == "APROVADO" and res[carlos["id"]]["certificado_validade"]
    assert res[ana["id"]]["resultado"] == "REPROVADO"


def test_avaliacao_desempenho_e_portal_do_colaborador(client):
    ana = funcionario(client, "0002")
    base = {"ciclo": "2026", "funcionario_id": ana["id"], "gestor_avaliador": "Gerente comercial",
            "metas": "Atingir 100% da meta de vendas", "prazo_metas": f"{HOJE.year}-12-31",
            "feedback": "Bom relacionamento com clientes", "competencias": [
                {"item": "Atendimento", "peso": 60, "nota": 6}, {"item": "Resultados", "peso": 30, "nota": 5}]}
    r = client.post("/api/folha/avaliacoes", json=base)
    assert r.status_code == 422 and "soma dos pesos" in r.text
    base["competencias"][1]["peso"] = 40
    a = client.post("/api/folha/avaliacoes", json=base).json()
    assert a["nota_final"] == 5.6 and a["classificacao"] == "Atende parcialmente"
    r = client.post(f"/api/folha/avaliacoes/{a['id']}/concluir")
    assert r.status_code == 422 and "plano de desenvolvimento" in r.text
    client.put(f"/api/folha/avaliacoes/{a['id']}", json={**base, "plano_desenvolvimento": "Curso de técnicas de venda"})
    assert client.post(f"/api/folha/avaliacoes/{a['id']}/concluir").json()["status"] == "CONCLUIDA"

    # portal: o usuário vinculado vê só o que é dele
    assert client.get("/api/folha/portal/me").status_code == 422
    u, cab = usuario(client, "ANAPORTAL", {"RH_PORTAL": ["consultar", "incluir"]})
    assert client.post("/api/folha/identidades", json={"funcionario_id": ana["id"], "usuario_id": u["id"],
                                                       "motivo": "Conta corporativa da colaboradora"}).status_code == 201
    client.post("/api/folha/comunicados", json={"titulo": "Campanha de vacinação", "texto": "Dia 10 no refeitório",
                                                "publicado_em": str(HOJE)})
    folha = _folha(client, COMP.year, COMP.month)
    me = client.get("/api/folha/portal/me", headers=cab).json()
    assert me["funcionario"]["matricula"] == "0002" and me["holerites"] == [] and me["comunicados"]
    client.post(f"/api/folha/folhas/{folha['id']}/fechar")
    me = client.get("/api/folha/portal/me", headers=cab).json()
    assert len(me["holerites"]) == 1
    assert client.get(f"/api/folha/portal/holerites/{me['holerites'][0]['id']}", headers=cab).status_code == 200
    assert client.post(f"/api/folha/portal/avaliacoes/{a['id']}/ciencia", headers=cab).json()["status"] == "CIENTE"
    r = client.post("/api/folha/portal/solicitacoes", headers=cab, json={
        "tipo": "ALTERACAO_CADASTRAL", "descricao": "Troca de conta salário", "dados": {"salario": 99999}})
    assert r.status_code == 422
    s = client.post("/api/folha/portal/solicitacoes", headers=cab, json={
        "tipo": "ALTERACAO_CADASTRAL", "descricao": "Troca de conta salário",
        "dados": {"banco": "341", "agencia": "1234", "conta": "55555-1"}}).json()
    assert client.get("/api/folha/solicitacoes", headers=cab).status_code == 403
    r = client.post(f"/api/folha/solicitacoes/{s['id']}/atender", json={"aprovar": True, "resposta": "Dados conferidos"})
    assert r.status_code == 200 and r.json()["estado"] == "ATENDIDA"
    assert funcionario(client, "0002")["banco"] == "341"
