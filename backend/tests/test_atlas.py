"""Atlas: o catálogo das planilhas carrega íntegro, filtra, exporta e aceita a decisão da equipe."""


def test_resumo_traz_o_catalogo_completo(client):
    r = client.get("/api/atlas/resumo")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["telas"] == 415
    assert d["campos"] == 9330
    assert d["dominios"] == 30
    # toda ocorrência de campo tem uma obrigatoriedade classificada
    assert sum(d["obrigatoriedade"].values()) == 9330
    assert sum(d["cobertura"][s] for s in ("implementado", "parcial", "nao_iniciado", "descartado")) == 415
    assert d["referencias"]["regras"]["transicoes"] > 30


def test_dominios_somam_as_telas_e_os_campos(client):
    dominios = client.get("/api/atlas/dominios").json()
    assert len(dominios) == 30
    assert sum(d["telas"] for d in dominios) == 415
    assert sum(d["campos"] for d in dominios) == 9330
    financeiro = next(d for d in dominios if d["dominio"] == "Financeiro")
    assert financeiro["telas"] == 24


def test_tela_do_lancamento_financeiro_tem_as_abas_do_rm(client):
    d = client.get("/api/atlas/telas/erp-0093").json()
    assert d["tela"] == "Lançamento financeiro"
    assert d["campos"] == 116
    abas = [a["aba"] for a in d["abas"]]
    # as abas da captura do RM vêm depois das abas do modelo proposto
    assert any(a.startswith("01") for a in abas)
    assert [a for a in abas if a.startswith("RM referência")]
    assert abas == sorted(abas, key=lambda a: (1, a) if a.startswith("RM") else (0, a))
    # grades viram subformulário com colunas próprias
    parcelas = next(a for a in d["abas"] if a["subformulario"] == "Parcelas")
    assert {c["campo"] for c in parcelas["campos"]} >= {"Vencimento", "Valor", "Saldo"}
    # cada campo chega com as 18 colunas de especificação
    campo = d["abas"][0]["campos"][0]
    for coluna in ("controle", "sql_sugerido", "obrigatoriedade", "condicao", "validacao", "entidade",
                   "chave_relacao", "efeito", "nivel_evidencia", "fonte_contextual"):
        assert campo[coluna], coluna


def test_tela_inexistente_404(client):
    assert client.get("/api/atlas/telas/ERP-9999").status_code == 404


def test_busca_de_campos_respeita_os_filtros(client):
    r = client.get("/api/atlas/campos", params={"q": "vencimento", "obrigatoriedade": "Obrigatório", "limite": 50})
    d = r.json()
    assert d["total"] > 0
    assert all("vencimento" in c["campo"].lower() or "vencimento" in c["campo_api_sugerido"] for c in d["campos"])
    assert all(c["obrigatoriedade"] == "Obrigatório" for c in d["campos"])

    r = client.get("/api/atlas/campos", params={"dominio": "Financeiro", "limite": 2000})
    assert r.json()["total"] == 750


def test_entidades_listam_as_chaves_de_relacao(client):
    entidades = client.get("/api/atlas/entidades").json()
    nomes = {e["entidade"] for e in entidades}
    assert {"Empresa", "Filial", "Parceiro", "PedidoCompra"} <= nomes
    assert all(e["campos"] >= 1 and e["telas"] >= 1 for e in entidades)


def test_referencias_do_briefing(client):
    todas = client.get("/api/atlas/referencias").json()
    assert set(todas) == {"submodulos", "regras", "conexoes", "importacoes", "bancario", "integracoes", "telas_padrao"}

    regras = client.get("/api/atlas/referencias/regras").json()
    pagar = [t for t in regras["transicoes"] if t["entidade"] == "Título a pagar"]
    assert {t["acao"] for t in pagar} >= {"Validar", "Aprovar", "Programar", "Estornar"}
    assert len(regras["operacoes"]) == 23
    assert len(regras["invariantes"]) == 4

    bancario = client.get("/api/atlas/referencias/bancario").json()
    assert [e["estado"] for e in bancario["estados"]][:3] == ["Preparado", "Aguardando autorização", "Enviado"]
    assert "não é o mesmo que pagar" in bancario["regra_inegociavel"]

    assert client.get("/api/atlas/referencias/inexistente").status_code == 404


def test_cobertura_aponta_a_rota_no_sistema(client):
    telas = {t["id"]: t for t in client.get("/api/atlas/telas").json()}
    assert telas["ERP-0094"]["situacao"] == "implementado"
    assert telas["ERP-0094"]["rota"] == "/financeiro/pagar"
    assert telas["ERP-0093"]["situacao"] == "implementado"
    assert telas["ERP-0183"]["situacao"] == "implementado"  # claude-1 — comercial
    assert telas["ERP-0296"]["situacao"] == "implementado"  # checkout do portal com Pix, boleto e gateway de cartão
    assert telas["ERP-0384"]["situacao"] == "implementado"  # claude-1 — BI (ERP-0063 virou implementado no estoque)
    assert telas["ERP-0384"]["rota"] == "/bi/executivo"
    assert telas["ERP-0415"]["situacao"] == "implementado"  # lane B: anticorrupção e terceiros
    # claude-2 — com a manutenção não sobra tela não iniciada; se voltar a haver, ela não aponta rota
    assert all(t["rota"] == "" for t in telas.values() if t["situacao"] == "nao_iniciado")

    # claude-1 — fechamento: com o checkout (ERP-0296) não sobra tela parcial; o filtro continua valendo
    somente_parciais = client.get("/api/atlas/telas", params={"situacao": "parcial"}).json()
    assert all(t["situacao"] == "parcial" for t in somente_parciais)
    implementadas = client.get("/api/atlas/telas", params={"situacao": "implementado"}).json()
    assert implementadas and all(t["situacao"] == "implementado" for t in implementadas)


def test_anotacao_substitui_a_situacao_estimada_e_ordena_por_prioridade(client):
    r = client.put("/api/atlas/telas/ERP-0119/anotacao",
                   json={"situacao": "parcial", "responsavel": "Financeiro", "prioridade": 1,
                         "observacao": "Começar pela geração do CNAB 240"})
    assert r.status_code == 200, r.text
    assert r.json()["situacao"] == "parcial"

    telas = client.get("/api/atlas/telas").json()
    assert telas[0]["id"] == "ERP-0119"  # prioridade 1 vem primeiro
    assert telas[0]["anotado"] is True and telas[0]["responsavel"] == "Financeiro"
    assert client.get("/api/atlas/resumo").json()["anotacoes"] == 1

    assert client.delete("/api/atlas/telas/ERP-0119/anotacao").status_code == 204
    assert client.get("/api/atlas/telas/ERP-0119").json()["anotado"] is False
    assert client.put("/api/atlas/telas/ERP-9999/anotacao", json={"situacao": "parcial"}).status_code == 404


def test_exportacao_do_contrato_de_campos(client):
    r = client.get("/api/atlas/exportar", params={"formato": "csv", "tela_id": "ERP-0093"})
    assert r.status_code == 200
    linhas = r.content.decode("utf-8-sig").splitlines()
    assert "Obrigatoriedade" in linhas[0] and "Nível de evidência" in linhas[0]
    assert len(linhas) >= 117  # cabeçalho + 116 campos

    r = client.get("/api/atlas/exportar", params={"formato": "xlsx", "dominio": "Bancário e pagamentos"})
    assert r.status_code == 200 and r.content[:2] == b"PK"

    # sem filtro, a exportação leva as 9.330 ocorrências, não a página de consulta
    linhas = client.get("/api/atlas/exportar", params={"formato": "csv"}).content.decode("utf-8-sig").splitlines()
    assert len(linhas) == 9331


def test_sem_permissao_nao_ve_o_catalogo(client):
    criar = client.post("/api/usuarios", json={"nome": "Sem Atlas", "email": "sematlas@erp.local",
                                               "senha": "Teste@1234", "trocar_senha": False})
    assert criar.status_code == 201, criar.text
    login = client.post("/api/auth/login", data={"username": "sematlas@erp.local", "password": "Teste@1234"})
    token = login.json()["access_token"]
    r = client.get("/api/atlas/resumo", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 403


def test_cobertura_dos_cadernos_alinha_com_os_itens_e_as_lanes(client):
    from app.modules.atlas import catalogo
    from app.modules.atlas.cobertura import LANE_POR_DOMINIO
    from app.modules.atlas.cobertura_cadernos import COBERTURA_CADERNOS

    referencias = catalogo.referencias()
    for caderno, listas in COBERTURA_CADERNOS.items():
        for lista, linhas in listas.items():
            # uma linha por item, na mesma ordem do caderno: lista nova ou item novo exige linha nova
            assert len(linhas) == len(referencias[caderno][lista]), f"{caderno}.{lista}"
            for situacao, lane, rota, obs in linhas:
                assert situacao in ("implementado", "parcial", "nao_iniciado")
                assert lane in "ABCD" and len(lane) == 1
                assert situacao == "nao_iniciado" or rota.startswith("/"), f"{caderno}.{lista}: {obs}"
                assert situacao == "implementado" or obs, f"{caderno}.{lista} sem lacuna escrita"
    # todo domínio de tela tem dono
    assert {d["dominio"] for d in catalogo.dominios()} <= set(LANE_POR_DOMINIO)

    d = client.get("/api/atlas/referencias/cobertura").json()
    assert d["totais"]["total"] == sum(t["total"] for t in d["por_lane"].values())
    assert d["listas"]["integracoes"]["rotas_financeiras"][0]["chave"] == "integracoes.rotas_financeiras.1"
    resumo = client.get("/api/atlas/resumo").json()
    assert resumo["cadernos"]["totais"] == d["totais"]
    assert sum(t["total"] for t in resumo["telas_por_lane"].values()) == 415
