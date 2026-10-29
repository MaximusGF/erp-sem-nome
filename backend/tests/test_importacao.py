"""Central de importações: mapeamento, pré-validação, simulação, execução por linha,
reversão e reconciliação."""
from datetime import date, timedelta

HOJE = date.today()


def _enviar(client, entidade, csv_texto, **campos):
    dados = {"entidade": entidade, "modo": campos.pop("modo", "OPERACIONAL")}
    dados.update({k: v for k, v in campos.items() if v is not None})
    return client.post("/api/importacao/jobs", data=dados,
                       files={"arquivo": ("carga.csv", csv_texto.encode("utf-8"), "text/csv")})


def _fornecedor(client):
    return client.get("/api/cadastros/parceiros?eh_fornecedor=true").json()[0]


def test_catalogo_de_entidades_e_planilha_modelo(client):
    entidades = client.get("/api/importacao/entidades").json()
    chaves = {e["entidade"] for e in entidades}
    assert chaves == {"USUARIOS", "PARCEIROS", "PRODUTOS", "TITULOS", "BAIXAS", "LANCAMENTOS",
                      "SALDOS_ESTOQUE", "FUNCIONARIOS", "FILIAIS", "PLANO_CONTAS", "CENTROS_CUSTO",
                      "SALDOS_CONTABEIS", "REGRAS_FISCAIS", "OBRIGACOES", "PROCESSOS", "CONFIGURACOES",
                      "HISTORICO_LEGADO", "MARCACOES_PONTO", "NFE_ENTRADA", "PERFIS", "FOLHA_HISTORICA",
                      "FERIAS_RESCISOES", "PRECOS", "FORNECEDORES", "COMPRAS_HISTORICO", "VENDAS_HISTORICO",
                      "ORCAMENTOS_HISTORICO", "CONTRATOS"}
    titulos = next(e for e in entidades if e["entidade"] == "TITULOS")
    assert titulos["modos"] == ["OPERACIONAL", "ABERTURA", "HISTORICA"]
    assert titulos["reversivel"] is True
    obrigatorias = {c["nome"] for c in titulos["colunas"] if c["obrigatoria"]}
    assert obrigatorias == {"tipo", "cpf_cnpj", "numero_documento", "vencimento", "valor_original"}

    r = client.get("/api/importacao/entidades/TITULOS/modelo")
    assert r.status_code == 200 and r.content[:2] == b"PK"
    assert "modelo_titulos.xlsx" in r.headers["content-disposition"]


def test_parceiros_deduplica_por_documento_e_atualiza_so_quando_pedido(client):
    csv_texto = ("cpf_cnpj;nome;uf;cidade;fornecedor\n"
                 "19131243000197;Fornecedor Importado Ltda;AM;Manaus;sim\n"
                 "11144477735;Prestador Importado;SP;São Paulo;sim\n")
    r = _enviar(client, "PARCEIROS", csv_texto, idempotency_key="carga-parc-1")
    assert r.status_code == 201, r.text
    job = r.json()
    assert job["estado"] == "VALIDADO" and job["validas"] == 2 and job["invalidas"] == 0

    executado = client.post(f"/api/importacao/jobs/{job['id']}/executar").json()
    assert executado["estado"] == "CONCLUIDO" and executado["criadas"] == 2
    nomes = {p["nome"] for p in client.get("/api/cadastros/parceiros").json()}
    assert "Fornecedor Importado Ltda" in nomes

    # segunda carga do mesmo conteúdo: nada é duplicado
    r2 = _enviar(client, "PARCEIROS", csv_texto, idempotency_key="carga-parc-2")
    job2 = r2.json()
    assert job2["erro"] and "já importado" in job2["erro"]
    executado2 = client.post(f"/api/importacao/jobs/{job2['id']}/executar").json()
    assert executado2["criadas"] == 0 and executado2["ignoradas"] == 2

    # com atualizar=true, o cadastro existente é atualizado
    csv_alterado = csv_texto.replace("Fornecedor Importado Ltda", "Fornecedor Importado SA")
    job3 = _enviar(client, "PARCEIROS", csv_alterado, idempotency_key="carga-parc-3").json()
    executado3 = client.post(f"/api/importacao/jobs/{job3['id']}/executar?atualizar=true").json()
    assert executado3["atualizadas"] == 2
    assert "Fornecedor Importado SA" in {p["nome"] for p in client.get("/api/cadastros/parceiros").json()}


def test_linha_invalida_e_rejeitada_sozinha(client):
    csv_texto = ("cpf_cnpj;nome;uf\n"
                 "19131243000197;Valido Ltda;AM\n"
                 "123;Documento Invalido;AM\n"
                 "11144477735;Outro Valido;ZZ\n")
    job = _enviar(client, "PARCEIROS", csv_texto, idempotency_key="carga-mix").json()
    assert job["validas"] == 1 and job["invalidas"] == 2
    executado = client.post(f"/api/importacao/jobs/{job['id']}/executar").json()
    assert executado["estado"] == "PARCIAL" and executado["criadas"] == 1

    rejeitados = client.get(f"/api/importacao/jobs/{job['id']}/rejeitados").json()
    assert len(rejeitados) == 2
    assert any("CNPJ inválido" in r["erros"] or "CPF inválido" in r["erros"] for r in rejeitados)
    assert any("UF inválida" in r["erros"] for r in rejeitados)


def test_usuarios_nunca_importam_senha_nem_admin(client):
    job = _enviar(client, "USUARIOS", "nome;email;senha\nFulano Importado;fulano.imp@erp.local;Senha@123\n",
                  idempotency_key="u1").json()
    assert job["invalidas"] == 1
    assert "não é permitido importar senha" in client.get(
        f"/api/importacao/jobs/{job['id']}/rejeitados").json()[0]["erros"]

    job = _enviar(client, "USUARIOS", "nome;email;admin\nFulano Importado;fulano.imp@erp.local;sim\n",
                  idempotency_key="u2").json()
    assert "não concede acesso de administrador" in client.get(
        f"/api/importacao/jobs/{job['id']}/rejeitados").json()[0]["erros"]

    job = _enviar(client, "USUARIOS", "nome;email\nFulano Importado;fulano.imp@erp.local\n",
                  idempotency_key="u3").json()
    executado = client.post(f"/api/importacao/jobs/{job['id']}/executar").json()
    assert executado["criadas"] == 1
    criado = next(u for u in client.get("/api/usuarios").json() if u["email"] == "fulano.imp@erp.local")
    assert criado["admin"] is False and criado["trocar_senha"] is True

    # conta desativada não é reativada pela carga
    client.put(f"/api/usuarios/{criado['id']}", json={"nome": criado["nome"], "email": criado["email"],
                                                      "ativo": False, "admin": False})
    job = _enviar(client, "USUARIOS", "nome;email\nFulano Importado;fulano.imp@erp.local\n",
                  idempotency_key="u4").json()
    executado = client.post(f"/api/importacao/jobs/{job['id']}/executar").json()
    assert executado["criadas"] == 0 and executado["invalidas"] == 1
    assert "desativado" in client.get(f"/api/importacao/jobs/{job['id']}/rejeitados").json()[0]["erros"]


def test_titulos_operacional_e_abertura_com_saldo(client):
    fornecedor = _fornecedor(client)
    filial = client.get("/api/filiais").json()[0]
    venc = (HOJE + timedelta(days=30)).strftime("%d/%m/%Y")
    csv_texto = (f"tipo;cpf_cnpj;numero_documento;parcela;vencimento;valor_original;filial;historico\n"
                 f"PAGAR;{fornecedor['cpf_cnpj']};IMP-001;1;{venc};1000,00;{filial['codigo']};Aluguel\n"
                 f"PAGAR;{fornecedor['cpf_cnpj']};IMP-001;2;{venc};1500,50;{filial['codigo']};Aluguel\n")
    job = _enviar(client, "TITULOS", csv_texto, idempotency_key="tit-1").json()
    assert job["validas"] == 2 and job["valor_total"] == 2500.5
    executado = client.post(f"/api/importacao/jobs/{job['id']}/executar").json()
    assert executado["criadas"] == 2

    titulos = [t for t in client.get("/api/financeiro/titulos?tipo=PAGAR").json() if t["numero"] == "IMP-001"]
    assert len(titulos) == 2 and all(t["origem"] == "IMPORTACAO" for t in titulos)
    assert all(t["saldo"] == t["valor"] for t in titulos)

    # abertura: o saldo em aberto na data de corte, sem recriar as baixas antigas
    csv_abertura = (f"tipo;cpf_cnpj;numero_documento;parcela;vencimento;valor_original;saldo_aberto;filial\n"
                    f"PAGAR;{fornecedor['cpf_cnpj']};IMP-ABERT;1;{venc};1000,00;400,00;{filial['codigo']}\n")
    job = _enviar(client, "TITULOS", csv_abertura, modo="ABERTURA", idempotency_key="tit-abert").json()
    assert job["validas"] == 1
    client.post(f"/api/importacao/jobs/{job['id']}/executar")
    aberto = next(t for t in client.get("/api/financeiro/titulos?tipo=PAGAR").json()
                  if t["numero"] == "IMP-ABERT")
    assert aberto["saldo"] == 400 and aberto["valor_baixado"] == 600 and aberto["status"] == "PARCIAL"
    assert not client.get(f"/api/financeiro/titulos/{aberto['id']}").json()["baixas"]

    # abertura exige o saldo
    job = _enviar(client, "TITULOS",
                  csv_abertura.replace(";400,00;", ";;"), modo="ABERTURA", idempotency_key="tit-abert2").json()
    assert "saldo_aberto" in client.get(f"/api/importacao/jobs/{job['id']}/rejeitados").json()[0]["erros"]


def test_simulacao_nao_grava_e_mostra_a_previa(client):
    csv_texto = ("cpf_cnpj;nome;uf\n19131243000197;Simulado Ltda;AM\n123;Invalido;AM\n")
    job = _enviar(client, "PARCEIROS", csv_texto, idempotency_key="sim-1").json()
    previa = client.post(f"/api/importacao/jobs/{job['id']}/simular").json()
    assert previa["criadas"] == 1 and previa["invalidas"] == 1
    assert "Simulado Ltda" not in {p["nome"] for p in client.get("/api/cadastros/parceiros").json()}
    assert client.get(f"/api/importacao/jobs/{job['id']}").json()["estado"] == "SIMULADO"

    client.post(f"/api/importacao/jobs/{job['id']}/executar")
    assert "Simulado Ltda" in {p["nome"] for p in client.get("/api/cadastros/parceiros").json()}


def test_reversao_de_titulos_cancela_o_que_a_carga_criou(client):
    fornecedor = _fornecedor(client)
    filial = client.get("/api/filiais").json()[0]
    venc = (HOJE + timedelta(days=30)).strftime("%d/%m/%Y")
    csv_texto = (f"tipo;cpf_cnpj;numero_documento;vencimento;valor_original;filial\n"
                 f"PAGAR;{fornecedor['cpf_cnpj']};REV-001;{venc};800,00;{filial['codigo']}\n")
    job = _enviar(client, "TITULOS", csv_texto, idempotency_key="rev-1").json()
    client.post(f"/api/importacao/jobs/{job['id']}/executar")

    r = client.post(f"/api/importacao/jobs/{job['id']}/reverter",
                    json={"motivo": "Carga enviada com valores errados pelo fornecedor"})
    assert r.status_code == 200, r.text
    assert r.json()["revertidas"] == 1 and r.json()["bloqueadas"] == 0
    titulo = next(t for t in client.get("/api/financeiro/titulos?tipo=PAGAR").json()
                  if t["numero"] == "REV-001")
    assert titulo["status"] == "CANCELADO"
    detalhe = client.get(f"/api/importacao/jobs/{job['id']}").json()
    assert detalhe["estado"] == "REVERTIDO" and detalhe["linhas"][0]["estado"] == "REVERTIDA"
    assert detalhe["motivo_reversao"].startswith("Carga enviada")


def test_reversao_bloqueada_quando_o_titulo_ja_tem_baixa(client):
    fornecedor = _fornecedor(client)
    filial = client.get("/api/filiais").json()[0]
    conta = client.get("/api/financeiro/contas").json()[0]
    venc = (HOJE + timedelta(days=10)).strftime("%d/%m/%Y")
    csv_texto = (f"tipo;cpf_cnpj;numero_documento;vencimento;valor_original;filial\n"
                 f"PAGAR;{fornecedor['cpf_cnpj']};REV-002;{venc};500,00;{filial['codigo']}\n")
    job = _enviar(client, "TITULOS", csv_texto, idempotency_key="rev-2").json()
    executado = client.post(f"/api/importacao/jobs/{job['id']}/executar").json()
    titulo_id = executado["linhas"][0]["registro_id"]

    r = client.post(f"/api/financeiro/titulos/{titulo_id}/baixas", json={
        "conta_bancaria_id": conta["id"], "data": str(HOJE), "valor": 500, "forma_pagamento": "PIX"})
    assert r.status_code in (200, 201), r.text

    resultado = client.post(f"/api/importacao/jobs/{job['id']}/reverter",
                            json={"motivo": "Tentativa de reverter carga já paga"}).json()
    assert resultado["revertidas"] == 0 and resultado["bloqueadas"] == 1
    assert "baixa ativa" in resultado["pendencias"][0]["motivo"]


def test_mapeamento_de_colunas_e_valores_padrao(client):
    """O arquivo da origem tem outros nomes de coluna: o mapeamento resolve sem mexer no arquivo."""
    csv_texto = ("documento;razao_social;estado\n19131243000197;Mapeado Ltda;AM\n")
    job = _enviar(client, "PARCEIROS", csv_texto, idempotency_key="map-1",
                  mapeamento='{"documento": "cpf_cnpj", "razao_social": "nome", "estado": "uf"}',
                  padroes='{"fornecedor": "sim"}').json()
    assert job["validas"] == 1, job
    executado = client.post(f"/api/importacao/jobs/{job['id']}/executar").json()
    assert executado["criadas"] == 1
    criado = next(p for p in client.get("/api/cadastros/parceiros").json() if p["nome"] == "Mapeado Ltda")
    assert criado["eh_fornecedor"] is True

    r = client.post("/api/importacao/modelos", json={
        "entidade": "PARCEIROS", "nome": "Sistema legado",
        "mapeamento": {"documento": "cpf_cnpj", "razao_social": "nome", "estado": "uf"},
        "padroes": {"fornecedor": "sim"}})
    assert r.status_code == 201 and r.json()["versao"] == 1
    modelos = client.get("/api/importacao/modelos?entidade=PARCEIROS").json()
    assert modelos[0]["mapeamento"]["documento"] == "cpf_cnpj"


def test_idempotencia_da_carga_e_reconciliacao(client):
    csv_texto = ("cpf_cnpj;nome;uf\n19131243000197;Reconciliado Ltda;AM\n123;Ruim;AM\n")
    job = _enviar(client, "PARCEIROS", csv_texto, idempotency_key="rec-1").json()
    r = _enviar(client, "PARCEIROS", csv_texto, idempotency_key="rec-1")
    assert r.status_code == 422 and "já registrada" in r.json()["detail"]

    client.post(f"/api/importacao/jobs/{job['id']}/executar")
    rec = client.get(f"/api/importacao/jobs/{job['id']}/reconciliacao").json()
    assert rec["contagem_origem"] == 2 and rec["contagem_destino"] == 1
    assert len(rec["divergencias"]) == 1 and rec["divergencias"][0]["linha"] == 2
    assert rec["checksum"] and rec["executado_em"]

    painel = client.get("/api/importacao/painel").json()
    assert painel["jobs"] >= 1 and painel["entidades_suportadas"] == 28
    assert painel["linhas_rejeitadas"] >= 1


def test_reexecucao_nao_duplica_as_linhas_que_entraram(client):
    csv_texto = ("cpf_cnpj;nome;uf\n19131243000197;Reexecutado Ltda;AM\n")
    job = _enviar(client, "PARCEIROS", csv_texto, idempotency_key="reex-1").json()
    primeira = client.post(f"/api/importacao/jobs/{job['id']}/executar").json()
    assert primeira["criadas"] == 1
    r = client.post(f"/api/importacao/jobs/{job['id']}/executar")
    assert r.status_code == 422 and "já está CONCLUIDO" in r.json()["detail"]
    assert len([p for p in client.get("/api/cadastros/parceiros").json()
                if p["nome"] == "Reexecutado Ltda"]) == 1


def test_entidade_e_modo_invalidos(client):
    r = _enviar(client, "PLANETAS", "a;b\n1;2\n", idempotency_key="x1")
    assert r.status_code == 422 and "não suportada" in r.json()["detail"]
    r = _enviar(client, "USUARIOS", "nome;email\nA B;a@b.local\n", modo="ABERTURA", idempotency_key="x2")
    assert r.status_code == 422 and "aceita os modos" in r.json()["detail"]
    r = _enviar(client, "PARCEIROS", "cpf_cnpj;nome;uf\n", idempotency_key="x3")
    assert r.status_code == 422 and "sem linhas" in r.json()["detail"]


def test_lancamentos_contabeis_importados_respeitam_partida_dobrada(client):
    contas = [c for c in client.get("/api/contabil/contas").json() if c["tipo"] == "ANALITICA"]
    assert len(contas) >= 2
    debito, credito = contas[0]["codigo"], contas[1]["codigo"]
    csv_texto = (f"data;historico;conta_debito;conta_credito;valor\n"
                 f"{HOJE.strftime('%d/%m/%Y')};Ajuste de migração;{debito};{credito};250,00\n"
                 f"{HOJE.strftime('%d/%m/%Y')};Conta inexistente;9.9.9.999;{credito};100,00\n")
    job = _enviar(client, "LANCAMENTOS", csv_texto, idempotency_key="ctb-1").json()
    assert job["validas"] == 1 and job["invalidas"] == 1
    executado = client.post(f"/api/importacao/jobs/{job['id']}/executar").json()
    assert executado["criadas"] == 1

    resultado = client.post(f"/api/importacao/jobs/{job['id']}/reverter",
                            json={"motivo": "Lançamento de migração indevido"}).json()
    assert resultado["revertidas"] == 1
    importados = client.get(f"/api/contabil/lancamentos?de={HOJE}&ate={HOJE}&origem=IMPORTACAO").json()
    assert importados and all(l["estornado"] for l in importados if l["historico"] == "Ajuste de migração")
