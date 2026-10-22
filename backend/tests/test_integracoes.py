"""API pública de integração: idempotência, isolamento por empresa, pendência cadastral, outbox e monitor."""
from datetime import date, timedelta

HOJE = date.today()


def _sistema(client, codigo="SISTEMA_SOLICITACOES"):
    r = client.post("/api/integracoes/sistemas", json={"codigo": codigo, "nome": "Sistema de solicitações",
                                                       "tipo": "OUTRO", "responsavel": "TI"})
    assert r.status_code == 201, r.text
    return r.json()


def _chave(client, sistema_id, escopos=("*",), **extra):
    r = client.post("/api/integracoes/chaves", json={"sistema_id": sistema_id, "nome": "integração",
                                                     "escopos": list(escopos), **extra})
    assert r.status_code == 201, r.text
    return r.json()["credencial"], r.json()["chave"]


def _filial_e_fornecedor(client):
    filial = client.get("/api/filiais").json()[0]
    fornecedores = client.get("/api/cadastros/parceiros?eh_fornecedor=true").json()
    assert fornecedores, "a carga de demonstração deve ter fornecedor"
    return filial, fornecedores[0]


def _titulo_payload(filial, fornecedor, external="EXT-98271", **extra):
    corpo = {
        "externalId": external, "sistemaOrigem": "sistema-solicitacoes", "filialId": filial["codigo"],
        "tipo": "PAGAR", "fornecedorId": fornecedor["cpf_cnpj"], "documento": "FAT-2026-0048",
        "dataEmissao": str(HOJE), "moeda": "BRL", "valorOriginal": 12500,
        "parcelas": [{"numero": 1, "vencimento": str(HOJE + timedelta(days=20)), "valor": 6250},
                     {"numero": 2, "vencimento": str(HOJE + timedelta(days=50)), "valor": 6250}],
        "aprovacaoOrigem": {"referencia": "APR-00048"},
    }
    corpo.update(extra)
    return corpo


def test_credencial_invalida_e_formato(client):
    r = client.post("/api/v1/financeiro/titulos-pagar", json={}, headers={"X-API-Key": "lixo"})
    assert r.status_code == 422 and "credencial" in r.json()["detail"].lower()
    r = client.post("/api/v1/financeiro/titulos-pagar", json={})
    assert r.status_code == 422 and "X-API-Key" in r.json()["detail"]


def test_cria_titulo_a_pagar_com_parcelas_e_eventos(client):
    sistema = _sistema(client)
    credencial, _ = _chave(client, sistema["id"])
    filial, fornecedor = _filial_e_fornecedor(client)
    h = {"X-API-Key": credencial, "Idempotency-Key": "op-0001"}

    r = client.post("/api/v1/financeiro/titulos-pagar", json=_titulo_payload(filial, fornecedor), headers=h)
    assert r.status_code == 201, r.text
    resposta = r.json()
    assert resposta["estado"] == "CONCLUIDA" and resposta["reaproveitada"] is False
    assert len(resposta["documentoIds"]) == 2
    assert resposta["correlationId"] and resposta["consulta"].endswith(str(resposta["operacaoId"]))

    # consulta pelo id interno e pelo identificador externo
    titulo = client.get(f"/api/v1/financeiro/titulos/{resposta['documentoIds'][0]}",
                        headers={"X-API-Key": credencial}).json()
    assert titulo["tipo"] == "PAGAR" and titulo["valorOriginal"] == 6250 and titulo["status"] == "ABERTO"
    por_external = client.get("/api/v1/financeiro/titulos?externalId=EXT-98271",
                              headers={"X-API-Key": credencial}).json()
    assert por_external["total"] == 2

    # o título existe no financeiro, com a origem registrada
    titulos = client.get("/api/financeiro/titulos?tipo=PAGAR").json()
    nossos = [t for t in titulos if t["numero"] == "FAT-2026-0048"]
    assert len(nossos) == 2 and all(t["origem"] == "IMPORTACAO" for t in nossos)

    # outbox: um evento por título, ainda não entregue
    eventos = client.get("/api/integracoes/eventos").json()
    criados = [e for e in eventos if e["tipo"] == "titulo.criado"]
    assert len(criados) == 2 and all(e["estado"] == "PENDENTE" for e in criados)


def test_idempotencia_nao_duplica_e_conteudo_diferente_da_conflito(client):
    sistema = _sistema(client)
    credencial, _ = _chave(client, sistema["id"])
    filial, fornecedor = _filial_e_fornecedor(client)
    h = {"X-API-Key": credencial, "Idempotency-Key": "op-0002"}
    corpo = _titulo_payload(filial, fornecedor)

    primeira = client.post("/api/v1/financeiro/titulos-pagar", json=corpo, headers=h).json()
    segunda = client.post("/api/v1/financeiro/titulos-pagar", json=corpo, headers=h).json()
    assert segunda["reaproveitada"] is True
    assert segunda["documentoIds"] == primeira["documentoIds"]
    assert len([t for t in client.get("/api/financeiro/titulos?tipo=PAGAR").json()
                if t["numero"] == "FAT-2026-0048"]) == 2  # não duplicou

    divergente = dict(corpo, valorOriginal=9000,
                      parcelas=[{"numero": 1, "vencimento": str(HOJE + timedelta(days=20)), "valor": 9000}])
    r = client.post("/api/v1/financeiro/titulos-pagar", json=divergente, headers=h)
    assert r.status_code == 409 and "não sobrescrever" in r.json()["detail"]
    # o conflito não altera o resultado da operação original, só registra a tentativa
    op = client.get("/api/integracoes/operacoes").json()[0]
    assert op["estado"] == "CONCLUIDA" and op["tentativas"] == 2 and "mesma chave" in op["erro"]


def test_mesmo_external_id_com_outra_chave_tambem_nao_duplica(client):
    sistema = _sistema(client)
    credencial, _ = _chave(client, sistema["id"])
    filial, fornecedor = _filial_e_fornecedor(client)
    corpo = _titulo_payload(filial, fornecedor, external="EXT-REPETIDO")

    client.post("/api/v1/financeiro/titulos-pagar", json=corpo,
                headers={"X-API-Key": credencial, "Idempotency-Key": "k1"})
    segunda = client.post("/api/v1/financeiro/titulos-pagar", json=corpo,
                          headers={"X-API-Key": credencial, "Idempotency-Key": "k2"}).json()
    assert segunda["reaproveitada"] is True
    assert len([t for t in client.get("/api/financeiro/titulos?tipo=PAGAR").json()
                if t["numero"] == "FAT-2026-0048"]) == 2


def test_fornecedor_desconhecido_fica_pendente_e_reprocessa_depois_do_cadastro(client):
    sistema = _sistema(client)
    credencial, _ = _chave(client, sistema["id"])
    filial, fornecedor = _filial_e_fornecedor(client)
    corpo = _titulo_payload(filial, fornecedor, external="EXT-SEM-FORN")
    corpo["fornecedorId"] = "FORN-INEXISTENTE"

    r = client.post("/api/v1/financeiro/titulos-pagar", json=corpo,
                    headers={"X-API-Key": credencial, "Idempotency-Key": "op-pend"})
    assert r.status_code == 201
    resposta = r.json()
    assert resposta["estado"] == "PENDENTE" and "resolução cadastral" in resposta["erro"]
    assert resposta["documentoIds"] == []
    # nenhum título foi criado
    assert not [t for t in client.get("/api/financeiro/titulos?tipo=PAGAR").json()
                if t["numero"] == "FAT-2026-0048"]

    # resolução cadastral: aponta o ID externo para o fornecedor correto e reprocessa
    client.post("/api/integracoes/referencias", json={
        "sistema_id": sistema["id"], "entidade": "PARCEIRO", "id_externo": "FORN-INEXISTENTE",
        "registro_id": fornecedor["id"]})
    r = client.post(f"/api/integracoes/operacoes/{resposta['operacaoId']}/reprocessar")
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "CONCLUIDA"
    assert len(r.json()["documentoIds"]) == 2


def test_credencial_de_outra_coligada_nao_lanca_na_filial(client):
    sistema = _sistema(client)
    outra = client.post("/api/coligadas", json={"codigo": 99, "razao_social": "Outra Empresa SA",
                                                "cnpj": "19131243000197", "ativa": True})
    assert outra.status_code in (200, 201), outra.text
    # chave emitida na coligada atual, mas tentando lançar numa filial de outra coligada
    credencial, _ = _chave(client, sistema["id"])
    filial, fornecedor = _filial_e_fornecedor(client)

    from app.database import SessionLocal
    from app.modules.integracoes.models import ChaveApi
    with SessionLocal() as db:  # força a chave para a outra coligada
        chave = db.query(ChaveApi).order_by(ChaveApi.id.desc()).first()
        chave.coligada_id = outra.json()["id"]
        db.commit()

    r = client.post("/api/v1/financeiro/titulos-pagar", json=_titulo_payload(filial, fornecedor, "EXT-ISOL"),
                    headers={"X-API-Key": credencial, "Idempotency-Key": "op-isol"})
    assert r.status_code == 201
    assert r.json()["estado"] == "PENDENTE"  # a filial não é visível para essa credencial


def test_escopo_restringe_a_operacao(client):
    sistema = _sistema(client)
    credencial, _ = _chave(client, sistema["id"], escopos=["compras.requisicoes"])
    filial, fornecedor = _filial_e_fornecedor(client)
    r = client.post("/api/v1/financeiro/titulos-pagar", json=_titulo_payload(filial, fornecedor),
                    headers={"X-API-Key": credencial, "Idempotency-Key": "op-escopo"})
    assert r.status_code == 422 and "escopo" in r.json()["detail"]


def test_credencial_revogada_e_fora_de_vigencia(client):
    sistema = _sistema(client)
    credencial, chave = _chave(client, sistema["id"])
    client.post(f"/api/integracoes/chaves/{chave['id']}/revogar")
    r = client.post("/api/v1/financeiro/titulos-pagar", json={}, headers={"X-API-Key": credencial})
    assert r.status_code == 422 and "revogada" in r.json()["detail"].lower()

    credencial, _ = _chave(client, sistema["id"], vigencia_inicio=str(HOJE + timedelta(days=5)),
                           vigencia_fim=str(HOJE + timedelta(days=10)))
    r = client.post("/api/v1/financeiro/titulos-pagar", json={}, headers={"X-API-Key": credencial})
    assert r.status_code == 422 and "vigência" in r.json()["detail"]


def test_contrato_recusa_payload_inconsistente(client):
    sistema = _sistema(client)
    credencial, _ = _chave(client, sistema["id"])
    filial, fornecedor = _filial_e_fornecedor(client)
    h = {"X-API-Key": credencial, "Idempotency-Key": "op-val"}

    corpo = _titulo_payload(filial, fornecedor)
    corpo["parcelas"][0]["valor"] = 1
    r = client.post("/api/v1/financeiro/titulos-pagar", json=corpo, headers=h)
    assert r.status_code == 422 and "Soma das parcelas" in r.text

    corpo = _titulo_payload(filial, fornecedor)
    corpo["moeda"] = "USD"
    assert client.post("/api/v1/financeiro/titulos-pagar", json=corpo, headers=h).status_code == 422

    corpo = _titulo_payload(filial, fornecedor)
    del corpo["fornecedorId"]
    assert client.post("/api/v1/financeiro/titulos-pagar", json=corpo, headers=h).status_code == 422

    corpo = _titulo_payload(filial, fornecedor)
    corpo["tipo"] = "RECEBER"
    corpo["clienteId"] = fornecedor["cpf_cnpj"]
    r = client.post("/api/v1/financeiro/titulos-pagar", json=corpo, headers=h)
    assert r.status_code == 422 and "só aceita títulos a pagar" in r.json()["detail"]


def test_requisicao_de_compra_inbound_entra_em_aprovacao(client):
    sistema = _sistema(client)
    credencial, _ = _chave(client, sistema["id"])
    filial, _ = _filial_e_fornecedor(client)

    r = client.post("/api/v1/compras/requisicoes", headers={"X-API-Key": credencial,
                                                            "Idempotency-Key": "req-001"},
                    json={"requestExternalId": "REQ-EXT-01", "filialId": filial["codigo"],
                          "titulo": "Compra de cadeiras", "categoria": "Mobiliário",
                          "dataNecessidade": str(HOJE + timedelta(days=15)), "justificativa": "Reposição",
                          "itens": [{"descricao": "Cadeira giratória", "quantidade": 10, "unidade": "UN",
                                     "precoEstimado": 450}]})
    assert r.status_code == 201, r.text
    assert r.json()["estado"] == "CONCLUIDA"
    requisicao_id = r.json()["documentoIds"][0]
    req = client.get(f"/api/compras/requisicoes/{requisicao_id}").json()
    assert req["status"] in ("EM_APROVACAO", "APROVADA")
    assert req["valor_estimado"] == 4500

    eventos = [e for e in client.get("/api/integracoes/eventos").json() if e["tipo"] == "requisicao.criada"]
    assert len(eventos) == 1


def test_outbox_entrega_para_assinante_e_vai_para_dead_letter_sem_assinante(client):
    sistema = _sistema(client)
    credencial, _ = _chave(client, sistema["id"])
    filial, fornecedor = _filial_e_fornecedor(client)

    # sem assinante: o evento é descartado com o motivo registrado
    client.post("/api/v1/financeiro/titulos-pagar", json=_titulo_payload(filial, fornecedor, "EXT-OUT-1"),
                headers={"X-API-Key": credencial, "Idempotency-Key": "out-1"})
    resultado = client.post("/api/integracoes/eventos/entregar").json()
    assert resultado["sem_assinante"] == 2 and resultado["entregues"] == 0
    assert all(e["estado"] == "DESCARTADO" for e in client.get("/api/integracoes/eventos").json())

    # com assinante, a entrega é registrada (simulada neste ambiente)
    client.post("/api/integracoes/webhooks", json={
        "sistema_id": sistema["id"], "url": "https://exemplo.invalid/webhook", "eventos": ["titulo.criado"],
        "segredo": "segredo-de-teste-123"})
    client.post("/api/v1/financeiro/titulos-pagar",
                json=_titulo_payload(filial, fornecedor, "EXT-OUT-2", documento="FAT-2026-0049"),
                headers={"X-API-Key": credencial, "Idempotency-Key": "out-2"})
    resultado = client.post("/api/integracoes/eventos/entregar").json()
    assert resultado["entregues"] == 2
    entregues = [e for e in client.get("/api/integracoes/eventos?estado=ENTREGUE").json()]
    assert len(entregues) == 2 and all(e["entregue_em"] for e in entregues)

    # reenfileirar um evento já entregue é recusado
    r = client.post(f"/api/integracoes/eventos/{entregues[0]['id']}/reenfileirar")
    assert r.status_code == 422 and "já entregue" in r.json()["detail"]


def test_monitor_e_conciliacao_entre_sistemas(client):
    sistema = _sistema(client)
    credencial, _ = _chave(client, sistema["id"])
    filial, fornecedor = _filial_e_fornecedor(client)
    client.post("/api/v1/financeiro/titulos-pagar", json=_titulo_payload(filial, fornecedor, "EXT-MON-1"),
                headers={"X-API-Key": credencial, "Idempotency-Key": "mon-1"})
    corpo = _titulo_payload(filial, fornecedor, "EXT-MON-2", documento="FAT-2026-0050")
    corpo["fornecedorId"] = "NAO-EXISTE"
    client.post("/api/v1/financeiro/titulos-pagar", json=corpo,
                headers={"X-API-Key": credencial, "Idempotency-Key": "mon-2"})

    monitor = client.get("/api/integracoes/monitor").json()
    assert monitor["volume_requisicoes"] == 2
    assert monitor["sucessos"] == 1 and monitor["pendentes_sem_confirmacao"] == 1
    assert monitor["latencia_p95_ms"] is not None and monitor["ultima_sincronizacao"]
    assert monitor["fila_eventos"] == 2

    conciliacao = client.post("/api/integracoes/conciliar", json={
        "sistema_id": sistema["id"], "entidade": "TITULO",
        "ids_externos": ["EXT-MON-1-1", "EXT-MON-1-2", "EXT-SO-NA-ORIGEM"]}).json()
    assert conciliacao["faltando_no_erp"] == ["EXT-SO-NA-ORIGEM"]
    assert conciliacao["destino"] == 2


def test_operacao_de_outro_sistema_nao_e_visivel(client):
    s1 = _sistema(client, "SIS_A")
    s2 = _sistema(client, "SIS_B")
    cred1, _ = _chave(client, s1["id"])
    cred2, _ = _chave(client, s2["id"])
    filial, fornecedor = _filial_e_fornecedor(client)
    op = client.post("/api/v1/financeiro/titulos-pagar", json=_titulo_payload(filial, fornecedor, "EXT-A"),
                     headers={"X-API-Key": cred1, "Idempotency-Key": "a-1"}).json()

    assert client.get(f"/api/v1/integracoes/operacoes/{op['operacaoId']}",
                      headers={"X-API-Key": cred1}).status_code == 200
    assert client.get(f"/api/v1/integracoes/operacoes/{op['operacaoId']}",
                      headers={"X-API-Key": cred2}).status_code == 404
