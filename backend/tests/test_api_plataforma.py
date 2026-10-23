"""Plataforma da API pública: solicitação de pagamento, catálogo e versões, contrato, cota, rotação,
mapeamento de campos e webhook genérico com HMAC."""
import hashlib
import hmac
import json
from datetime import date, timedelta

HOJE = date.today()


def _sistema(client, codigo="ORIGEM"):
    r = client.post("/api/integracoes/sistemas", json={"codigo": codigo, "nome": f"Sistema {codigo}",
                                                       "tipo": "OUTRO", "responsavel": "TI"})
    assert r.status_code == 201, r.text
    return r.json()


def _chave(client, sistema_id, escopos=("*",), **extra):
    r = client.post("/api/integracoes/chaves", json={"sistema_id": sistema_id, "nome": "integração",
                                                     "escopos": list(escopos), **extra})
    assert r.status_code == 201, r.text
    return r.json()["credencial"], r.json()["chave"]


def _contexto(client):
    filial = client.get("/api/filiais").json()[0]
    fornecedor = client.get("/api/cadastros/parceiros?eh_fornecedor=true").json()[0]
    natureza = next(n for n in client.get("/api/cadastros/naturezas").json() if n["tipo"] == "DESPESA")
    return filial, fornecedor, natureza


def _solicitacao(filial, fornecedor, natureza, external="SP-1", **extra):
    corpo = {"externalId": external, "filialId": filial["codigo"], "fornecedorId": fornecedor["cpf_cnpj"],
             "documento": "NF-778", "descricao": "Manutenção do ar-condicionado",
             "justificativa": "Contrato de manutenção mensal do showroom", "valor": 1800,
             "vencimento": str(HOJE + timedelta(days=15)), "naturezaId": natureza["codigo"],
             "comprovante": "https://docs.origem/nf-778.pdf"}
    corpo.update(extra)
    return corpo


def test_solicitacao_de_pagamento_pela_api_entra_no_portal(client):
    sistema = _sistema(client)
    credencial, _ = _chave(client, sistema["id"], escopos=("financeiro.solicitacoes",))
    filial, fornecedor, natureza = _contexto(client)
    h = {"X-API-Key": credencial}
    r = client.post("/api/v1/financeiro/solicitacoes-pagamento", json=_solicitacao(filial, fornecedor, natureza),
                    headers=h)
    assert r.status_code == 201, r.text
    op = r.json()
    assert op["estado"] == "CONCLUIDA" and op["documentoTipo"] == "SOLICITACAO"
    sol_id = op["documentoIds"][0]
    # repetir não duplica
    again = client.post("/api/v1/financeiro/solicitacoes-pagamento", json=_solicitacao(filial, fornecedor, natureza),
                        headers=h).json()
    assert again["reaproveitada"] is True and again["documentoIds"] == [sol_id]

    situacao = client.get(f"/api/v1/financeiro/solicitacoes-pagamento/{sol_id}", headers=h).json()
    assert situacao["externalId"] == "SP-1" and situacao["estado"] in ("APROVADA", "EM_APROVACAO")
    # quem pediu é a conta técnica do sistema, não o administrador
    portal = client.get(f"/api/portal/solicitacoes/{sol_id}").json()
    assert portal["tipo"] == "PAGAMENTO" and portal["solicitante_id"] != 1
    # credencial sem o escopo não entra
    sem_escopo, _ = _chave(client, sistema["id"], escopos=("financeiro.titulos.pagar",))
    r = client.post("/api/v1/financeiro/solicitacoes-pagamento",
                    json=_solicitacao(filial, fornecedor, natureza, external="SP-2"), headers={"X-API-Key": sem_escopo})
    assert r.status_code == 422 and "escopo" in r.json()["detail"]


def test_catalogo_versao_depreciada_e_desativada(client):
    catalogo = client.get("/api/integracoes/catalogo").json()
    rotas = {(c["metodo"], c["rota"]): c for c in catalogo}
    solicitacoes = rotas[("POST", "/api/v1/financeiro/solicitacoes-pagamento")]
    assert solicitacoes["estado"] == "ATIVA" and "valor" in solicitacoes["contrato"]["obrigatorios"]

    sistema = _sistema(client)
    credencial, _ = _chave(client, sistema["id"])
    h = {"X-API-Key": credencial}
    # depreciar exige data de desligamento
    assert client.put("/api/integracoes/catalogo/versao", json={
        "metodo": "GET", "rota": "/api/v1/financeiro/titulos", "estado": "DEPRECIADA"}).status_code == 422
    client.put("/api/integracoes/catalogo/versao", json={
        "metodo": "GET", "rota": "/api/v1/financeiro/titulos", "estado": "DEPRECIADA",
        "desligar_em": str(HOJE + timedelta(days=30)), "substituta": "/api/v2/financeiro/titulos"})
    r = client.get("/api/v1/financeiro/titulos?externalId=X", headers=h)
    assert r.headers.get("Deprecation") == "true" and r.headers.get("Sunset") == str(HOJE + timedelta(days=30))
    client.put("/api/integracoes/catalogo/versao", json={
        "metodo": "GET", "rota": "/api/v1/financeiro/titulos", "estado": "DESATIVADA"})
    assert client.get("/api/v1/financeiro/titulos?externalId=X", headers=h).status_code == 410


def test_teste_de_contrato_nao_executa(client):
    r = client.post("/api/integracoes/contratos/testar", json={
        "rota": "/api/v1/financeiro/titulos-pagar", "payload": {"externalId": "X", "filialId": "01"}})
    d = r.json()
    assert d["valido"] is False and any(e["campo"] == "documento" for e in d["erros"])
    filial, fornecedor, natureza = _contexto(client)
    ok = client.post("/api/integracoes/contratos/testar", json={
        "rota": "/api/v1/financeiro/solicitacoes-pagamento",
        "payload": _solicitacao(filial, fornecedor, natureza)}).json()
    assert ok["valido"] is True
    assert client.get("/api/portal/solicitacoes").json() == []  # nada foi gravado


def test_cota_por_minuto_e_rotacao(client):
    sistema = _sistema(client)
    credencial, chave = _chave(client, sistema["id"], limite_por_minuto=2)
    h = {"X-API-Key": credencial}
    assert client.get("/api/v1/financeiro/titulos?externalId=A", headers=h).headers["X-RateLimit-Remaining"] == "1"
    client.get("/api/v1/financeiro/titulos?externalId=B", headers=h)
    r = client.get("/api/v1/financeiro/titulos?externalId=C", headers=h)
    assert r.status_code == 429 and r.headers.get("Retry-After") == "60"

    r = client.post(f"/api/integracoes/chaves/{chave['id']}/rotacionar", json={"dias_transicao": 0})
    assert r.status_code == 201, r.text
    nova = r.json()
    assert nova["credencial"] != credencial and nova["chave"]["escopos"] == chave["escopos"]
    antiga = next(c for c in client.get("/api/integracoes/chaves").json() if c["id"] == chave["id"])
    assert antiga["vigencia_fim"] == str(HOJE)


def test_entrada_mapeada_com_leiaute_do_legado(client):
    sistema = _sistema(client, "LEGADO")
    credencial, _ = _chave(client, sistema["id"])
    filial, fornecedor, natureza = _contexto(client)
    regras = [
        ("id_pedido", "externalId", "NENHUMA", None, True),
        (None, "filialId", "FIXO", filial["codigo"], False),
        ("forn.cnpj", "fornecedorId", "DIGITOS", None, True),
        ("nf", "documento", "NENHUMA", None, True),
        ("hist", "descricao", "MAIUSCULA", None, False),
        (None, "justificativa", "FIXO", "Pagamento vindo do sistema legado de manutenção", False),
        ("total", "valor", "DECIMAL_BR", None, True),
        ("vence", "vencimento", "DATA_BR", None, True),
        ("categoria", "naturezaId", "DEPARA", f"MANUT={natureza['codigo']};OUTROS={natureza['codigo']}", True),
        ("anexo", "comprovante", "NENHUMA", None, True),
    ]
    for ordem, (origem, destino, transf, param, obrig) in enumerate(regras):
        r = client.post("/api/integracoes/mapeamentos", json={
            "sistema_id": sistema["id"], "entidade": "SOLICITACAO_PAGAMENTO", "campo_origem": origem,
            "campo_destino": destino, "transformacao": transf, "parametro": param, "obrigatorio": obrig,
            "ordem": ordem})
        assert r.status_code == 201, r.text
    cnpj = fornecedor["cpf_cnpj"]
    legado = {"id_pedido": "MNT-55", "forn": {"cnpj": f"{cnpj[:2]}.{cnpj[2:5]}.{cnpj[5:8]}/{cnpj[8:12]}-{cnpj[12:]}"},
              "nf": "9981", "hist": "troca de compressor", "total": "2.350,90",
              "vence": (HOJE + timedelta(days=10)).strftime("%d/%m/%Y"), "categoria": "MANUT",
              "anexo": "legado://nf/9981"}
    teste = client.post("/api/integracoes/mapeamentos/testar", json={
        "sistema_id": sistema["id"], "entidade": "SOLICITACAO_PAGAMENTO", "payload": legado}).json()
    assert teste["valido"] is True and teste["corpo"]["valor"] == "2350.90"
    assert teste["corpo"]["descricao"] == "TROCA DE COMPRESSOR"
    r = client.post("/api/v1/entrada/SOLICITACAO_PAGAMENTO", json=legado, headers={"X-API-Key": credencial})
    assert r.status_code == 201, r.text
    assert r.json()["estado"] == "CONCLUIDA"
    # valor fora da tabela de-para é recusado com o motivo
    r = client.post("/api/v1/entrada/SOLICITACAO_PAGAMENTO", json={**legado, "id_pedido": "MNT-56",
                                                                   "categoria": "XYZ"},
                    headers={"X-API-Key": credencial})
    assert r.status_code == 422 and "de-para" in r.json()["detail"]


def test_webhook_generico_exige_hmac_e_nao_repete(client):
    sistema = _sistema(client, "CRM")
    client.put(f"/api/integracoes/sistemas/{sistema['id']}/segredo-webhook", json={"segredo": "segredo-muito-forte-123"})
    corpo = json.dumps({"id": "evt-1", "tipo": "oportunidade.ganha", "valor": 1000}).encode()
    assinatura = hmac.new(b"segredo-muito-forte-123", corpo, hashlib.sha256).hexdigest()
    r = client.post("/api/v1/webhooks/CRM", content=corpo, headers={"X-Assinatura": f"sha256={assinatura}",
                                                                    "Content-Type": "application/json"})
    assert r.status_code == 202 and r.json()["repetido"] is False
    r = client.post("/api/v1/webhooks/CRM", content=corpo, headers={"X-Assinatura": assinatura,
                                                                    "Content-Type": "application/json"})
    assert r.json()["repetido"] is True
    r = client.post("/api/v1/webhooks/CRM", content=corpo, headers={"X-Assinatura": "errada"})
    assert r.status_code == 401
    recebidos = client.get(f"/api/integracoes/webhooks-recebidos?sistema_id={sistema['id']}").json()
    assert len(recebidos) == 1 and recebidos[0]["tipo"] == "oportunidade.ganha"
