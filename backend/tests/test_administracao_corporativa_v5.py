"""Domínio 01 — Administração corporativa (v5 IJPN-01-01 a 01-05): mudança organizacional/societária com versões do
organograma, conflito de vigência de políticas e delegação sem autodelegação nem estouro de alçada."""
from datetime import date, timedelta

from tests.test_qualidade import _segundo

HOJE = date.today()


def _ok(r, status=200):
    assert r.status_code == status, r.text
    return r.json()


def _erro(r, trecho, status=422):
    assert r.status_code == status, r.text
    assert trecho.lower() in str(r.json()["detail"]).lower(), r.json()["detail"]


def _usuario(client, nome, email, admin=False):
    return _ok(client.post("/api/usuarios", json={"nome": nome, "email": email, "senha": "Teste@1234", "admin": admin,
                                                  "trocar_senha": False}), 201)


def _acao(client, p, acao, headers=None, **dados):
    return client.post(f"/api/corporativo/mudancas-org/{p['id']}/{acao}", json={"versao": p["versao"], **dados}, headers=headers)


def test_mudanca_organizacional_simula_revalida_acessos_e_versiona(client):
    eu = client.get("/api/auth/me").json()["usuario"]["id"]
    u2, h2 = _segundo(client, "corp2@erp.local")
    chefe = _usuario(client, "Chefe Novo", "chefe.novo@erp.local")
    topo = _ok(client.post("/api/corporativo/organograma", json={"codigo": "PRES", "nome": "Presidência", "tipo": "PRESIDENCIA"}), 201)
    dir_ = _ok(client.post("/api/corporativo/organograma", json={"codigo": "DIR", "nome": "Diretoria", "tipo": "DIRETORIA",
                                                                  "pai_id": topo["id"]}), 201)
    # ciclo: mover a presidência para baixo da diretoria
    p = _ok(client.post("/api/corporativo/mudancas-org", json={
        "titulo": "Reorganização errada", "justificativa": "Teste de ciclo na hierarquia proposta", "vigencia": str(HOJE),
        "mudancas": [{"acao": "MOVER", "no_id": topo["id"], "pai_id": dir_["id"]}]}), 201)
    _erro(_acao(client, p, "enviar"), "ciclo")

    p = _ok(client.post("/api/corporativo/mudancas-org", json={
        "titulo": "Nova gerência comercial", "justificativa": "Separar a gerência comercial da diretoria", "vigencia": str(HOJE),
        "mudancas": [{"acao": "CRIAR", "codigo": "GCOM", "nome": "Gerência Comercial", "tipo": "GERENCIA", "pai_codigo": "DIR"},
                     {"acao": "CHEFIA", "no_id": dir_["id"], "chefe_id": chefe["id"], "substituto_id": None}]}), 201)
    p = _ok(_acao(client, p, "enviar"))
    assert p["estado"] == "EM_ANALISE" and [a["usuario_id"] for a in p["simulacao"]["afetados"]] == [chefe["id"]]
    _erro(_acao(client, p, "aprovar"), "não aprova", 403)
    p = _ok(_acao(client, p, "aprovar", headers=h2))
    _erro(_acao(client, p, "efetivar", headers=h2), "revalide os acessos")
    _erro(_acao(client, p, "revalidar-acessos", usuarios=[chefe["id"]]), "não revalida", 403)
    _erro(_acao(client, p, "revalidar-acessos", headers=h2, usuarios=[eu]), "pessoas afetadas")
    p = _ok(_acao(client, p, "revalidar-acessos", headers=h2, usuarios=[chefe["id"]]))
    _erro(_acao(client, {**p, "versao": p["versao"] - 1}, "efetivar", headers=h2), "outra pessoa", 409)
    p = _ok(_acao(client, p, "efetivar", headers=h2))
    assert p["estado"] == "VIGENTE"
    arvore = client.get("/api/corporativo/organograma").json()
    assert "GCOM" in str(arvore)
    versoes = _ok(client.get("/api/corporativo/organograma-versoes"))
    assert [v["numero"] for v in versoes] == [2, 1]
    dif = _ok(client.get("/api/corporativo/organograma-versoes/comparar?a=1&b=2"))
    assert {"area": "GCOM", "mudanca": "criada", "detalhe": "Gerência Comercial"} in dif
    assert any(d["area"] == "DIR" and d["mudanca"] == "chefe" for d in dif)
    # hierarquia vigente à época: hoje vale a 2; antes da primeira versão não há estrutura publicada
    assert _ok(client.get(f"/api/corporativo/organograma-versoes/em?data={HOJE}"))["numero"] == 2
    assert _ok(client.get(f"/api/corporativo/organograma-versoes/em?data={HOJE - timedelta(days=30)}"))["estrutura"] == []
    tipos = {f["id"]: f for f in client.get("/api/integracoes/fluxos").json()}
    assert tipos  # o evento organization_structure_published vai para o outbox (não é fluxo F01–F18)


def test_mudanca_societaria_exige_parecer_juridico_e_fiscal(client):
    u2, h2 = _segundo(client, "corp3@erp.local")
    u3, h3 = _segundo(client, "corp4@erp.local")
    filial = client.get("/api/filiais").json()[0]
    p = _ok(client.post("/api/corporativo/mudancas-org", json={
        "tipo": "SOCIETARIA", "titulo": "Alteração da razão social", "justificativa": "Alteração contratual registrada na junta",
        "vigencia": str(HOJE + timedelta(days=10)), "mudancas": [{"acao": "RAZAO_SOCIAL", "filial_id": filial["id"], "valor": "IJP Nova Razão Ltda"}]}), 201)
    p = _ok(_acao(client, p, "enviar"))
    _erro(_acao(client, p, "aprovar", headers=h2), "jurídico".upper().replace("Í", "I"))
    p = _ok(_acao(client, p, "solicitar-parecer", area="JURIDICO", parecerista_id=u2))
    p = _ok(_acao(client, p, "solicitar-parecer", area="FISCAL", parecerista_id=u3))
    _erro(_acao(client, p, "aprovar", headers=h2), "parecer pendente")
    p = _ok(_acao(client, p, "parecer", headers=h2, area="JURIDICO", favoravel=True, texto="Alteração contratual registrada e válida"))
    p = _ok(_acao(client, p, "parecer", headers=h3, area="FISCAL", favoravel=True, texto="Sem impacto em inscrições e regime"))
    p = _ok(_acao(client, p, "aprovar", headers=h2))
    _erro(_acao(client, p, "efetivar", headers=h2), "vigência ainda não chegou")
    p = _ok(_acao(client, p, "agendar", headers=h2))
    assert p["estado"] == "AGENDADA"
    assert client.get("/api/filiais").json()[0]["razao_social"] == filial["razao_social"]  # nada muda antes da vigência


def test_politica_nao_publica_com_conflito_de_vigencia(client):
    _, h2 = _segundo(client, "corp5@erp.local")

    def publicar(codigo, inicio, fim=None):
        p = _ok(client.post("/api/corporativo/politicas", json={"codigo": codigo, "tipo": "VIAGENS", "titulo": f"Política {codigo}",
                                                               "vigencia_inicial": str(inicio), "vigencia_final": str(fim) if fim else None}), 201)
        client.post(f"/api/corporativo/politicas/{p['id']}/versoes", json={"alteracao": "Inicial", "texto": "Diárias até R$ 300."})
        client.post(f"/api/corporativo/politicas/{p['id']}/versoes/1/enviar")
        return p, client.post(f"/api/corporativo/politicas/{p['id']}/versoes/1/decidir", json={"aprovar": True}, headers=h2)

    _, r = publicar("VIA-2026", HOJE, HOJE + timedelta(days=100))
    assert r.status_code == 200, r.text
    p2, r = publicar("VIA-NOVA", HOJE + timedelta(days=50))
    _erro(r, "conflito de vigência")
    assert _ok(client.get(f"/api/corporativo/politicas/{p2['id']}/simular"))["conflitos"][0]["codigo"] == "VIA-2026"
    _, r = publicar("VIA-2027", HOJE + timedelta(days=101))
    assert r.status_code == 200, r.text


def test_delegacao_sem_autodelegacao_e_dentro_da_alcada(client):
    eu = client.get("/api/auth/me").json()["usuario"]["id"]
    gerente = _usuario(client, "Gerente Alcada", "gerente.alcada@erp.local")
    sub = _usuario(client, "Substituto Alcada", "sub.alcada@erp.local")
    _ok(client.post("/api/compras/alcadas", json={"ordem": 18, "descricao": "Gerente", "valor_minimo": 900000, "aprovador_id": gerente["id"]}), 201)
    _ok(client.post("/api/compras/alcadas", json={"ordem": 19, "descricao": "Diretor", "valor_minimo": 950000, "aprovador_id": eu}), 201)
    base = {"usuario_origem_id": gerente["id"], "substituto_id": sub["id"], "inicio": str(HOJE), "fim": str(HOJE + timedelta(days=5)),
            "justificativa": "Férias do gerente"}
    _erro(client.post("/api/workflow/delegacoes", json={**base, "limite_valor": 960000}), "alçada do titular")
    _erro(client.post("/api/workflow/delegacoes", json=base), "alçada do titular")
    d = _ok(client.post("/api/workflow/delegacoes", json={**base, "limite_valor": 4000}), 201)
    assert d["estado"] == "ATIVA" and d["aprovada_por_id"] == eu
    # autodelegação: o substituto criando a própria delegação
    _erro(client.post("/api/workflow/delegacoes", json={**base, "usuario_origem_id": gerente["id"], "substituto_id": eu, "limite_valor": 100}),
          "autodelegação", 403)
    _erro(client.delete(f"/api/workflow/delegacoes/{d['id']}"), "revogue")
    d = _ok(client.post(f"/api/workflow/delegacoes/{d['id']}/revogar", json={"motivo": "Gerente voltou antes"}))
    assert d["estado"] == "REVOGADA" and d["ativa"] is False
    assert any(x["id"] == d["id"] for x in client.get("/api/workflow/delegacoes").json())  # histórico preservado
