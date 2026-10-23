"""Central bancária: fábrica de pagamentos, CNAB 240, transmissão, retorno, liquidação e conciliação.

A regra sob teste em quase todos os casos: enviar remessa não é pagar. A baixa do título só aparece
quando o banco confirma a liquidação (ou alguém confirma com evidência).
"""
from datetime import date, datetime, timedelta
from decimal import Decimal

HOJE = date.today()
ALVO = HOJE + timedelta(days=1)


def _filial(client):
    return client.get("/api/filiais").json()[0]


def _conta(client):
    return client.get("/api/financeiro/contas").json()[0]


def _convenio(client, **extra):
    corpo = {"filial_id": _filial(client)["id"], "conta_bancaria_id": _conta(client)["id"],
             "codigo": "CONV01", "descricao": "Pagamento a fornecedores", "codigo_banco": "001",
             "nome_banco": "BANCO DO BRASIL", "agencia": "1234", "agencia_dv": "5", "conta": "123456789",
             "conta_dv": "0", "convenio_banco": "7654321", "tipo_servico": "20"}
    corpo.update(extra)
    r = client.post("/api/bancario/convenios", json=corpo)
    assert r.status_code == 201, r.text
    return r.json()


def _fornecedor(client):
    return client.get("/api/cadastros/parceiros?eh_fornecedor=true").json()[0]


def _favorecido(client, aprovar=True, **extra):
    fornecedor = _fornecedor(client)
    corpo = {"parceiro_id": fornecedor["id"], "tipo": "FORNECEDOR", "nome": fornecedor["nome"],
             "cpf_cnpj": fornecedor["cpf_cnpj"], "codigo_banco": "033", "agencia": "0001",
             "conta": "98765", "conta_dv": "4", "tipo_conta": "CORRENTE"}
    corpo.update(extra)
    r = client.post("/api/bancario/favorecidos", json=corpo)
    assert r.status_code == 201, r.text
    favorecido = r.json()
    assert favorecido["status_aprovacao"] == "PENDENTE"
    if aprovar:
        favorecido = client.post(f"/api/bancario/favorecidos/{favorecido['id']}/aprovar").json()
    return favorecido


def _titulo(client, valor=1000, documento="BAN-001", vencimento=None):
    fornecedor = _fornecedor(client)
    r = client.post("/api/financeiro/titulos", json={
        "tipo": "PAGAR", "numero": documento, "parceiro_id": fornecedor["id"],
        "vencimento": str(vencimento or HOJE), "valor": valor, "historico": "Título para pagamento"})
    assert r.status_code == 201, r.text
    return r.json()


def _lote(client, convenio, favorecido, titulo, meio="TED"):
    r = client.post("/api/bancario/lotes", json={
        "convenio_id": convenio["id"], "data_alvo": str(ALVO),
        "itens": [{"titulo_id": titulo["id"], "favorecido_id": favorecido["id"], "meio": meio}]})
    assert r.status_code == 201, r.text
    return r.json()


def _retorno_cnab(client, remessa_id, ocorrencia="00", valor=None):
    """Gera um retorno a partir da própria remessa, trocando a ocorrência do segmento A."""
    conteudo = client.get(f"/api/bancario/remessas/{remessa_id}/arquivo").content.decode("latin-1")
    linhas = []
    for linha in conteudo.replace("\r", "").split("\n"):
        if len(linha) == 240 and linha[7] == "3" and linha[13] == "A":
            efetivo = linha[119:134] if valor is None else str(int(Decimal(str(valor)) * 100)).rjust(15, "0")
            linha = (linha[:154] + linha[93:101] + efetivo + linha[177:230]
                     + ocorrencia.ljust(10))
        if linha:
            linhas.append(linha)
    return "\r\n".join(linhas) + "\r\n"


def test_favorecido_nasce_pendente_e_troca_de_conta_derruba_aprovacao(client):
    favorecido = _favorecido(client)
    assert favorecido["status_aprovacao"] == "APROVADO" and favorecido["titularidade_conferida"] is True

    atualizado = client.put(f"/api/bancario/favorecidos/{favorecido['id']}", json={
        **{k: favorecido[k] for k in ("parceiro_id", "tipo", "nome", "cpf_cnpj", "tipo_conta")},
        "codigo_banco": "341", "agencia": "0002", "conta": "55555", "conta_dv": "1"}).json()
    assert atualizado["status_aprovacao"] == "PENDENTE"
    assert atualizado["titularidade_conferida"] is False


def test_lote_exige_favorecido_aprovado_e_dados_do_meio(client):
    convenio = _convenio(client)
    titulo = _titulo(client)
    pendente = _favorecido(client, aprovar=False)
    r = client.post("/api/bancario/lotes", json={
        "convenio_id": convenio["id"], "data_alvo": str(ALVO),
        "itens": [{"titulo_id": titulo["id"], "favorecido_id": pendente["id"], "meio": "TED"}]})
    assert r.status_code == 422 and "aprove o cadastro" in r.json()["detail"]

    aprovado = client.post(f"/api/bancario/favorecidos/{pendente['id']}/aprovar").json()
    r = client.post("/api/bancario/lotes", json={
        "convenio_id": convenio["id"], "data_alvo": str(ALVO),
        "itens": [{"titulo_id": titulo["id"], "favorecido_id": aprovado["id"], "meio": "PIX"}]})
    assert r.status_code == 422 and "sem chave Pix" in r.json()["detail"]


def test_elegiveis_aponta_impedimentos(client):
    _convenio(client)
    titulo = _titulo(client, 500, "ELEG-1")
    elegiveis = client.get(f"/api/bancario/elegiveis?data_alvo={ALVO}").json()
    nosso = next(e for e in elegiveis if e["titulo_id"] == titulo["id"])
    assert nosso["elegivel"] is False
    assert "sem favorecido cadastrado" in nosso["impedimentos"][0]

    _favorecido(client)
    elegiveis = client.get(f"/api/bancario/elegiveis?data_alvo={ALVO}").json()
    nosso = next(e for e in elegiveis if e["titulo_id"] == titulo["id"])
    assert nosso["elegivel"] is True and nosso["favorecido_id"] and nosso["meio_sugerido"] == "TED"


def test_fluxo_completo_ted_do_lote_a_liquidacao(client):
    convenio = _convenio(client)
    favorecido = _favorecido(client)
    titulo = _titulo(client, 1500.75, "BAN-FLUXO")
    lote = _lote(client, convenio, favorecido, titulo)
    assert lote["estado"] == "PREPARADO" and lote["valor_total"] == 1500.75
    assert lote["ordens"][0]["estado"] == "PREPARADA"
    assert lote["ordens"][0]["seu_numero"].startswith("ORD")

    # remessa só depois da autorização
    r = client.post(f"/api/bancario/lotes/{lote['id']}/remessa")
    assert r.status_code == 422 and "só lote autorizado" in r.json()["detail"]

    autorizado = client.post(f"/api/bancario/lotes/{lote['id']}/autorizar").json()
    assert autorizado["estado"] == "AUTORIZADO" and autorizado["ordens"][0]["estado"] == "AUTORIZADA"

    remessa = client.post(f"/api/bancario/lotes/{lote['id']}/remessa").json()
    assert remessa["estado"] == "GERADA" and remessa["valor_total"] == 1500.75
    assert remessa["quantidade_registros"] == 5  # header arquivo, header lote, segmento A, trailers
    arquivo = client.get(f"/api/bancario/remessas/{remessa['id']}/arquivo").content.decode("latin-1")
    linhas = [linha for linha in arquivo.replace("\r", "").split("\n") if linha]
    assert all(len(linha) == 240 for linha in linhas)
    assert [linha[7] for linha in linhas] == ["0", "1", "3", "5", "9"]

    # transmitir não paga nada
    transmitida = client.post(f"/api/bancario/remessas/{remessa['id']}/transmitir").json()
    assert transmitida["estado"] == "ENVIADA" and transmitida["protocolo"]
    ordem = client.get(f"/api/bancario/ordens?lote_id={lote['id']}").json()[0]
    assert ordem["estado"] == "ENVIADA" and ordem["baixa_id"] is None
    assert client.get(f"/api/financeiro/titulos/{titulo['id']}").json()["status"] == "ABERTO"

    # retorno com agendamento: aceita, ainda sem baixa
    retorno = client.post("/api/bancario/retornos", data={"convenio_id": convenio["id"]},
                          files={"arquivo": ("ret.ret", _retorno_cnab(client, remessa["id"], "BD").encode("latin-1"))})
    assert retorno.status_code == 201, retorno.text
    assert retorno.json()["aceitas"] == 1 and retorno.json()["liquidadas"] == 0
    ordem = client.get(f"/api/bancario/ordens/{ordem['id']}").json()
    assert ordem["estado"] == "ACEITA" and ordem["baixa_id"] is None
    assert client.get(f"/api/financeiro/titulos/{titulo['id']}").json()["status"] == "ABERTO"

    # retorno com liquidação: agora sim o título é baixado
    retorno = client.post("/api/bancario/retornos", data={"convenio_id": convenio["id"]},
                          files={"arquivo": ("ret2.ret", _retorno_cnab(client, remessa["id"], "00").encode("latin-1"))})
    assert retorno.status_code == 201, retorno.text
    corpo = retorno.json()
    assert corpo["liquidadas"] == 1 and corpo["valor_liquidado"] == 1500.75
    ordem = client.get(f"/api/bancario/ordens/{ordem['id']}").json()
    assert ordem["estado"] == "LIQUIDADA" and ordem["baixa_id"]
    assert ordem["valor_efetivado"] == 1500.75
    detalhe = client.get(f"/api/financeiro/titulos/{titulo['id']}").json()
    assert detalhe["status"] == "BAIXADO" and detalhe["saldo"] == 0
    assert detalhe["baixas"][0]["forma_pagamento"] == "TED"
    estados = [e["estado"] for e in ordem["eventos"]]
    assert estados == ["PREPARADA", "AUTORIZADA", "AUTORIZADA", "ENVIADA", "ACEITA", "LIQUIDADA"]


def test_retorno_repetido_nao_baixa_duas_vezes(client):
    convenio = _convenio(client)
    favorecido = _favorecido(client)
    titulo = _titulo(client, 400, "BAN-DUPL")
    lote = _lote(client, convenio, favorecido, titulo)
    client.post(f"/api/bancario/lotes/{lote['id']}/autorizar")
    remessa = client.post(f"/api/bancario/lotes/{lote['id']}/remessa").json()
    client.post(f"/api/bancario/remessas/{remessa['id']}/transmitir")

    arquivo = _retorno_cnab(client, remessa["id"], "00").encode("latin-1")
    client.post("/api/bancario/retornos", data={"convenio_id": convenio["id"]},
                files={"arquivo": ("r.ret", arquivo)})
    # o mesmo arquivo é recusado pelo hash
    r = client.post("/api/bancario/retornos", data={"convenio_id": convenio["id"]},
                    files={"arquivo": ("r.ret", arquivo)})
    assert r.status_code == 422 and "já processado" in r.json()["detail"]

    # e mesmo um arquivo diferente com a mesma liquidação não gera segunda baixa
    outro = (_retorno_cnab(client, remessa["id"], "00") + " " * 0).replace("ORD", "ORD")
    r = client.post("/api/bancario/retornos", data={"convenio_id": convenio["id"]},
                    files={"arquivo": ("r2.ret", (outro + "\r\n").encode("latin-1"))})
    assert r.status_code == 201
    detalhe = client.get(f"/api/financeiro/titulos/{titulo['id']}").json()
    assert len([b for b in detalhe["baixas"] if not b["estornada"]]) == 1
    assert detalhe["saldo"] == 0


def test_rejeicao_registra_motivo_e_permite_reprocessar(client):
    convenio = _convenio(client)
    favorecido = _favorecido(client)
    titulo = _titulo(client, 700, "BAN-REJ")
    lote = _lote(client, convenio, favorecido, titulo)
    client.post(f"/api/bancario/lotes/{lote['id']}/autorizar")
    remessa = client.post(f"/api/bancario/lotes/{lote['id']}/remessa").json()
    client.post(f"/api/bancario/remessas/{remessa['id']}/transmitir")

    retorno = client.post("/api/bancario/retornos", data={"convenio_id": convenio["id"]},
                          files={"arquivo": ("r.ret", _retorno_cnab(client, remessa["id"], "AI").encode("latin-1"))})
    assert retorno.json()["rejeitadas"] == 1
    ordem = client.get(f"/api/bancario/ordens?lote_id={lote['id']}").json()[0]
    assert ordem["estado"] == "REJEITADA" and ordem["ocorrencia_codigo"] == "AI"
    assert "Conta do favorecido inválida" in ordem["ocorrencia_mensagem"]
    assert client.get(f"/api/financeiro/titulos/{titulo['id']}").json()["status"] == "ABERTO"

    monitor = client.get("/api/bancario/monitor").json()
    assert monitor["rejeitadas"][0]["codigo"] == "AI"

    novo = _favorecido(client, chave_pix="fornecedor@exemplo.com.br", tipo_chave_pix="EMAIL",
                       codigo_banco="341", agencia="0002", conta="77777", conta_dv="2")
    reprocessada = client.post(f"/api/bancario/ordens/{ordem['id']}/reprocessar",
                               json={"novo_favorecido_id": novo["id"]}).json()
    assert reprocessada["estado"] == "PREPARADA" and reprocessada["favorecido_id"] == novo["id"]
    assert reprocessada["lote_id"] is None


def test_segregacao_de_funcoes_na_autorizacao_do_lote(client):
    """Quem monta não autoriza: o teste usa um operador comum, porque o admin passa por cima."""
    perfil = client.post("/api/perfis", json={
        "sistema": "FINANCEIRO", "codigo": "TESOU", "nome": "Tesouraria",
        "permissoes": [{"recurso": "BAN_PAGAMENTOS", "acoes": ["consultar", "incluir", "aprovar"]},
                       {"recurso": "BAN_CONVENIOS", "acoes": ["consultar"]},
                       {"recurso": "FIN_TITULOS", "acoes": ["consultar"]}]}).json()
    usuario = client.post("/api/usuarios", json={"nome": "Operador Tesouraria",
                                                 "email": "tesouraria@erp.local", "senha": "Teste@1234",
                                                 "admin": False, "trocar_senha": False}).json()
    client.put(f"/api/usuarios/{usuario['id']}/acessos", json={
        "acessos": [{"coligada_id": 1, "sistema": "FINANCEIRO", "perfil_id": perfil["id"],
                     "supervisor": False}], "filiais": []})
    token = client.post("/api/auth/login", data={"username": "tesouraria@erp.local",
                                                 "password": "Teste@1234"}).json()["access_token"]
    h = {"Authorization": f"Bearer {token}"}

    convenio = _convenio(client)
    favorecido = _favorecido(client)
    titulo = _titulo(client, 900, "BAN-SEGREG")
    lote = client.post("/api/bancario/lotes", headers=h, json={
        "convenio_id": convenio["id"], "data_alvo": str(ALVO),
        "itens": [{"titulo_id": titulo["id"], "favorecido_id": favorecido["id"], "meio": "TED"}]}).json()
    r = client.post(f"/api/bancario/lotes/{lote['id']}/autorizar", headers=h)
    assert r.status_code == 422 and "quem montou o lote" in r.json()["detail"]
    # outro usuário (admin) autoriza
    assert client.post(f"/api/bancario/lotes/{lote['id']}/autorizar").status_code == 200


def test_titulo_nao_entra_em_duas_ordens_abertas(client):
    convenio = _convenio(client)
    favorecido = _favorecido(client)
    titulo = _titulo(client, 300, "BAN-UNICO")
    _lote(client, convenio, favorecido, titulo)
    r = client.post("/api/bancario/lotes", json={
        "convenio_id": convenio["id"], "data_alvo": str(ALVO),
        "itens": [{"titulo_id": titulo["id"], "favorecido_id": favorecido["id"], "meio": "TED"}]})
    assert r.status_code == 422 and "já está na ordem" in r.json()["detail"]


def test_lote_pix_gera_segmento_b_com_a_chave(client):
    convenio = _convenio(client, modalidade="PIX")
    favorecido = _favorecido(client, chave_pix="pagamentos@fornecedor.com.br", tipo_chave_pix="EMAIL")
    titulo = _titulo(client, 250, "BAN-PIX")
    lote = _lote(client, convenio, favorecido, titulo, meio="PIX")
    client.post(f"/api/bancario/lotes/{lote['id']}/autorizar")
    remessa = client.post(f"/api/bancario/lotes/{lote['id']}/remessa").json()
    arquivo = client.get(f"/api/bancario/remessas/{remessa['id']}/arquivo").content.decode("latin-1")
    linhas = [linha for linha in arquivo.replace("\r", "").split("\n") if linha]
    assert [linha[7] for linha in linhas] == ["0", "1", "3", "3", "5", "9"]
    segmento_b = next(linha for linha in linhas if linha[7] == "3" and linha[13] == "B")
    assert "PAGAMENTOS@FORNECEDOR.COM.BR" in segmento_b
    header_lote = next(linha for linha in linhas if linha[7] == "1")
    assert header_lote[11:13] == "45"  # forma de lançamento Pix


def test_liquidacao_manual_exige_evidencia_e_baixa_uma_vez(client):
    convenio = _convenio(client)
    favorecido = _favorecido(client)
    titulo = _titulo(client, 600, "BAN-MANUAL")
    lote = _lote(client, convenio, favorecido, titulo)
    client.post(f"/api/bancario/lotes/{lote['id']}/autorizar")
    remessa = client.post(f"/api/bancario/lotes/{lote['id']}/remessa").json()
    client.post(f"/api/bancario/remessas/{remessa['id']}/transmitir")
    ordem = client.get(f"/api/bancario/ordens?lote_id={lote['id']}").json()[0]
    # ordem só enviada ainda não tem comprovante
    assert client.get(f"/api/bancario/ordens/{ordem['id']}/comprovante").status_code == 422

    r = client.post(f"/api/bancario/ordens/{ordem['id']}/liquidar",
                    json={"data_liquidacao": str(HOJE), "valor": 600, "evidencia": ""})
    assert r.status_code == 422

    liquidada = client.post(f"/api/bancario/ordens/{ordem['id']}/liquidar", json={
        "data_liquidacao": str(HOJE), "valor": 600, "evidencia": "Comprovante 998877 do internet banking"}).json()
    assert liquidada["estado"] == "LIQUIDADA" and liquidada["baixa_id"]
    pdf = client.get(f"/api/bancario/ordens/{ordem['id']}/comprovante")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    r = client.post(f"/api/bancario/ordens/{ordem['id']}/liquidar", json={
        "data_liquidacao": str(HOJE), "valor": 600, "evidencia": "tentando de novo"})
    assert r.status_code == 422 and "já liquidada" in r.json()["detail"]


def test_cancelamento_antes_e_depois_da_transmissao(client):
    convenio = _convenio(client)
    favorecido = _favorecido(client)
    titulo = _titulo(client, 100, "BAN-CANC")
    lote = _lote(client, convenio, favorecido, titulo)
    ordem = lote["ordens"][0]
    cancelada = client.post(f"/api/bancario/ordens/{ordem['id']}/cancelar",
                            json={"motivo": "Fornecedor pediu outro dado bancário"}).json()
    assert cancelada["estado"] == "CANCELADA"

    titulo2 = _titulo(client, 100, "BAN-CANC2")
    lote2 = _lote(client, convenio, favorecido, titulo2)
    client.post(f"/api/bancario/lotes/{lote2['id']}/autorizar")
    remessa = client.post(f"/api/bancario/lotes/{lote2['id']}/remessa").json()
    client.post(f"/api/bancario/remessas/{remessa['id']}/transmitir")
    ordem2 = client.get(f"/api/bancario/ordens?lote_id={lote2['id']}").json()[0]
    solicitada = client.post(f"/api/bancario/ordens/{ordem2['id']}/cancelar",
                             json={"motivo": "Pagamento duplicado identificado"}).json()
    assert solicitada["estado"] == "CANCELAMENTO_SOLICITADO"


def test_conciliacao_casa_ordem_liquidada_com_o_extrato(client):
    convenio = _convenio(client)
    favorecido = _favorecido(client)
    titulo = _titulo(client, 1200, "BAN-CONC")
    lote = _lote(client, convenio, favorecido, titulo)
    client.post(f"/api/bancario/lotes/{lote['id']}/autorizar")
    remessa = client.post(f"/api/bancario/lotes/{lote['id']}/remessa").json()
    client.post(f"/api/bancario/remessas/{remessa['id']}/transmitir")
    ordem = client.get(f"/api/bancario/ordens?lote_id={lote['id']}").json()[0]
    client.post(f"/api/bancario/ordens/{ordem['id']}/liquidar", json={
        "data_liquidacao": str(HOJE), "valor": 1200, "evidencia": "Comprovante bancário 112233"})

    conta = _conta(client)
    resultado = client.post(f"/api/bancario/conciliar?conta_id={conta['id']}&de={HOJE}&ate={HOJE}").json()
    assert resultado["ordens_liquidadas"] == 1 and resultado["conciliadas"] == 1
    assert resultado["correspondencias"][0]["status"] == "CONCILIADA"
    assert client.get(f"/api/bancario/ordens/{ordem['id']}").json()["estado"] == "CONCILIADA"


def test_monitor_e_limite_do_convenio(client):
    convenio = _convenio(client, limite_lote=500)
    favorecido = _favorecido(client)
    titulo = _titulo(client, 900, "BAN-LIMITE")
    r = client.post("/api/bancario/lotes", json={
        "convenio_id": convenio["id"], "data_alvo": str(ALVO),
        "itens": [{"titulo_id": titulo["id"], "favorecido_id": favorecido["id"], "meio": "TED"}]})
    assert r.status_code == 422 and "excede o limite do convênio" in r.json()["detail"]

    monitor = client.get("/api/bancario/monitor").json()
    assert monitor["ordens"] == 0 and monitor["lotes_abertos"] == 0
