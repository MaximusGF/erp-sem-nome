"""Quadro de lotação, requisição de vaga, recrutamento, admissão com provisionamento de acesso, cargos e faixas
salariais, sindicato, organograma, histórico funcional e painel de RH."""
from datetime import date, timedelta

from test_folha_apoio import HOJE, cpf, funcionario, pis, usuario


def _cargo_dep(client):
    return client.get("/api/folha/cargos").json()[0]["id"], client.get("/api/folha/departamentos").json()[0]["id"]


def _vaga(client, **extra):
    cargo, dep = _cargo_dep(client)
    dados = {"departamento_id": dep, "cargo_id": cargo, "gestor_solicitante": "Gerente comercial",
             "motivo": "AUMENTO_QUADRO", "justificativa": "Expansão da equipe de vendas da loja",
             "quantidade_vagas": 1, "salario_minimo": 2000, "salario_maximo": 3000,
             "tipo_contratacao": "INDETERMINADO", "aprovacao_orcamento": "Orçamento 2026 aprovado", **extra}
    return client.post("/api/folha/vagas", json=dados)


def test_vaga_respeita_quadro_e_aprovacao_segregada(client):
    cargo, dep = _cargo_dep(client)
    r = client.post("/api/folha/quadro", json={"departamento_id": dep, "cargo_id": cargo, "quantidade_prevista": 1})
    assert r.status_code == 422 and "ocupantes" in r.text
    r = client.post("/api/folha/quadro", json={"departamento_id": dep, "cargo_id": cargo, "quantidade_prevista": 3})
    assert r.status_code == 201 and r.json()["ocupados"] == 2 and r.json()["disponivel"] == 1
    r = _vaga(client, quantidade_vagas=2)
    assert r.status_code == 422 and "quadro de lotação" in r.text
    r = _vaga(client, salario_minimo=1000)
    assert r.status_code == 422 and "piso" in r.text
    v = _vaga(client).json()
    r = client.post(f"/api/folha/vagas/{v['id']}/enviar")
    assert r.status_code == 200 and len(r.json()["etapas"]) == 3 and r.json()["status"] == "EM_APROVACAO"
    r = client.post(f"/api/folha/vagas/{v['id']}/decidir", json={"aprovar": True})
    assert r.status_code == 422 and "solicitou" in r.text
    aprovadores = [usuario(client, f"APRVAGA{i}", {"RH_VAGAS": ["consultar", "aprovar"]})[1] for i in range(3)]
    for i, cab in enumerate(aprovadores):
        r = client.post(f"/api/folha/vagas/{v['id']}/decidir", json={"aprovar": True}, headers=cab)
        assert r.status_code == 200, r.text
        if i == 0:
            again = client.post(f"/api/folha/vagas/{v['id']}/decidir", json={"aprovar": True}, headers=cab)
            assert again.status_code == 422 and "mesmo responsável" in again.text
    assert r.json()["status"] == "APROVADA"


def _vaga_aprovada(client):
    v = _vaga(client, motivo="SUBSTITUICAO").json()
    client.post(f"/api/folha/vagas/{v['id']}/enviar")
    for i in range(2):
        _, cab = usuario(client, f"VG{i}", {"RH_VAGAS": ["consultar", "aprovar"]})
        assert client.post(f"/api/folha/vagas/{v['id']}/decidir", json={"aprovar": True}, headers=cab).status_code == 200
    return v


def test_recrutamento_admissao_e_provisionamento_de_acesso(client):
    v = _vaga_aprovada(client)
    cand = {"requisicao_id": v["id"], "nome": "Marina Lopes", "cpf": cpf(123456781), "email": "marina@teste.local",
            "fonte": "LINKEDIN"}
    r = client.post("/api/folha/candidaturas", json=cand)
    assert r.status_code == 422 and "Currículo" in r.text
    c = client.post("/api/folha/candidaturas", json={**cand, "curriculo": "Vendedora há 5 anos"}).json()
    assert client.post("/api/folha/candidaturas", json={**cand, "curriculo": "x"}).status_code == 422
    r = client.post(f"/api/folha/candidaturas/{c['id']}/avancar", json={"etapa": "PROPOSTA", "salario_proposto": 2500})
    assert r.status_code == 422 and "entrevista" in r.text
    client.post(f"/api/folha/candidaturas/{c['id']}/entrevistas", json={
        "data": str(HOJE), "entrevistador": "Gerente comercial", "nota": 8, "parecer": "Boa comunicação e experiência"})
    assert client.post(f"/api/folha/candidaturas/{c['id']}/avancar", json={
        "etapa": "ENTREVISTA_GESTOR", "entrevistador": "Diretor"}).status_code == 200
    r = client.post(f"/api/folha/candidaturas/{c['id']}/avancar", json={"etapa": "PROPOSTA", "salario_proposto": 3500})
    assert r.status_code == 422 and "faixa da vaga" in r.text
    assert client.post(f"/api/folha/candidaturas/{c['id']}/avancar", json={
        "etapa": "PROPOSTA", "salario_proposto": 2500}).status_code == 200
    admissao_dt = HOJE  # o acesso provisionado vale a partir da admissão
    r = client.post(f"/api/folha/candidaturas/{c['id']}/contratar", json={
        "matricula": "0100", "data_nascimento": "1998-04-02", "sexo": "F", "pis": pis(1203456789),
        "data_admissao": str(admissao_dt)})
    assert r.status_code == 201, r.text
    a = r.json()
    assert a["salario"] == 2500 and a["status"] == "RASCUNHO"

    r = client.post(f"/api/folha/admissoes/{a['id']}/efetivar")
    assert r.status_code == 422 and "Documentação admissional incompleta" in r.text
    perfil = client.post("/api/perfis", json={"sistema": "RH", "codigo": "COLAB", "nome": "Colaborador",
                                              "permissoes": [{"recurso": "RH_PORTAL", "acoes": ["consultar", "incluir"]}]})
    docs = [{"tipo": t, "arquivo": f"{t.lower()}.pdf", "validado": True}
            for t in ("DOCUMENTO_IDENTIDADE", "CTPS", "ASO", "COMPROVANTE_RESIDENCIA")]
    corpo = {k: a[k] for k in ("cpf", "nome", "data_nascimento", "sexo", "pis", "matricula", "cargo_id",
                               "departamento_id", "salario", "data_admissao")}
    r = client.put(f"/api/folha/admissoes/{a['id']}", json={**corpo, "documentos": docs,
                                                            "email_acesso": "marina@empresa.local",
                                                            "perfil_acesso_id": perfil.json()["id"]})
    assert r.status_code == 200 and r.json()["pendencias"] == []
    r = client.post(f"/api/folha/admissoes/{a['id']}/efetivar")
    assert r.status_code == 200, r.text
    ef = r.json()
    assert ef["status"] == "CONCLUIDA" and ef["funcionario_id"] and ef["senha_provisoria"]
    assert client.get(f"/api/folha/vagas/{v['id']}").json()["status"] == "PREENCHIDA"
    assert client.get(f"/api/folha/candidaturas/{c['id']}").json()["resultado"] == "CONTRATADO"
    eventos = client.get("/api/folha/esocial/eventos?tipo=S-2200").json()
    assert any(e["funcionario_id"] == ef["funcionario_id"] for e in eventos)
    login = client.post("/api/auth/login", data={"username": "marina@empresa.local", "password": ef["senha_provisoria"]})
    assert login.status_code == 200
    identidade = next(i for i in client.get("/api/folha/identidades").json() if i["funcionario_id"] == ef["funcionario_id"])
    assert identidade["status"] == "VINCULADA"


def test_admissao_rejeita_cpf_de_funcionario_ativo_e_reservista(client):
    cargo, dep = _cargo_dep(client)
    ana = funcionario(client, "0002")
    base = {"cpf": ana["cpf"], "nome": "Outra Pessoa", "data_nascimento": "1990-01-01", "sexo": "M",
            "pis": pis(1203456780), "matricula": "0200", "cargo_id": cargo, "departamento_id": dep, "salario": 2500,
            "data_admissao": str(HOJE)}
    r = client.post("/api/folha/admissoes", json=base)
    assert r.status_code == 422 and "funcionário ativo" in r.text
    docs = [{"tipo": t, "arquivo": "doc.pdf", "validado": True}
            for t in ("DOCUMENTO_IDENTIDADE", "CTPS", "ASO", "COMPROVANTE_RESIDENCIA")]
    a = client.post("/api/folha/admissoes", json={**base, "cpf": cpf(987654320), "documentos": docs}).json()
    r = client.post(f"/api/folha/admissoes/{a['id']}/efetivar")
    assert r.status_code == 422 and "RESERVISTA" in r.text


def test_faixa_salarial_e_sindicato_restringem_salario(client):
    carlos = funcionario(client, "0001")
    cargo = client.get(f"/api/folha/remuneracao/cargos/{carlos['cargo_id']}").json()
    base = {k: cargo[k] for k in ("codigo", "descricao", "cbo", "piso_salarial")}
    r = client.put(f"/api/folha/remuneracao/cargos/{cargo['id']}", json={**base, "faixas": [
        {"nivel": "I", "salario_minimo": 1800, "salario_maximo": 2500, "vigencia": "2026-01-01"}]})
    assert r.status_code == 422 and "fora da tabela" in r.text
    r = client.put(f"/api/folha/remuneracao/cargos/{cargo['id']}", json={**base, "nivel_hierarquico": "OPERACIONAL",
        "faixas": [{"nivel": "I", "salario_minimo": 1800, "salario_maximo": 3200, "vigencia": "2026-01-01"},
                   {"nivel": "II", "salario_minimo": 3000, "salario_maximo": 7000, "vigencia": "2026-01-01"}]})
    assert r.status_code == 200 and len(r.json()["faixas"]) == 2
    r = client.get(f"/api/folha/remuneracao/enquadramento?cargo_id={cargo['id']}&salario=8000")
    assert r.json()["enquadrado"] is False
    r = client.post("/api/folha/movimentacoes", json={
        "funcionario_id": carlos["id"], "tipo": "SALARIO", "vigencia": str(HOJE.replace(day=1)),
        "filial_destino_id": carlos["filial_id"], "cargo_id": carlos["cargo_id"],
        "departamento_id": carlos["departamento_id"], "salario": 9000, "motivo": "Aumento acima da tabela salarial"})
    assert r.status_code == 422 and "fora da faixa" in r.text
    s = client.post("/api/folha/sindicatos", json={"codigo": "SEC", "nome": "Sindicato dos Comerciários",
                                                   "cnpj": "11444777000161", "data_base_mes": 1, "piso_salarial": 2000})
    assert s.status_code == 201, s.text
    r = client.put(f"/api/folha/sindicatos/{s.json()['id']}", json={**s.json(), "piso_salarial": 2000})
    assert r.status_code == 200
    ana = funcionario(client, "0002")
    r = client.put(f"/api/folha/funcionarios/{ana['id']}", json={**ana, "sindicato_id": s.json()["id"]})
    assert r.status_code == 200, r.text
    r = client.put(f"/api/folha/sindicatos/{s.json()['id']}", json={**s.json(), "piso_salarial": 7000})
    assert r.status_code == 422 and "abaixo do piso" in r.text


def test_organograma_historico_e_painel(client):
    deps = client.get("/api/folha/departamentos").json()
    pai = client.post("/api/folha/departamentos", json={"codigo": "00", "descricao": "Diretoria"}).json()
    r = client.put(f"/api/folha/organograma/{deps[0]['id']}", json={"pai_id": pai["id"]})
    assert r.status_code == 200
    raiz = next(n for n in r.json() if n["id"] == pai["id"])
    assert raiz["filhos"][0]["headcount"] == 2
    r = client.put(f"/api/folha/organograma/{pai['id']}", json={"pai_id": deps[0]["id"]})
    assert r.status_code == 422 and "ciclo" in r.text
    carlos = funcionario(client, "0001")
    hist = client.get(f"/api/folha/funcionarios/{carlos['id']}/historico-funcional").json()
    assert hist[0]["tipo"] == "ADMISSAO" and hist[0]["novo_valor"] == 3000
    p = client.get(f"/api/folha/painel?ano={HOJE.year}&mes={HOJE.month}").json()
    assert p["headcount"] == 2 and p["folha_prevista"] > 9500 and len(p["indicadores"]) == 24
    pend = client.get("/api/folha/auditoria-trabalhista").json()
    assert any(x["tipo"] == "SEM_ASO" for x in pend)
