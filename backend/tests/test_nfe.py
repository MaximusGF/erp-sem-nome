"""NF-e ponta a ponta: geração, assinatura XMLDSig, autorização na SEFAZ, eventos e DANFE.

Roda no modo SIMULADO (FISCAL_SEFAZ_MODO): a assinatura digital é real (certificado A1 de teste),
só o transporte ao webservice é local. Isso exercita todo o fluxo sem depender da SEFAZ.
"""
import base64
from datetime import datetime, timedelta, timezone

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import NameOID
from lxml import etree

CNPJ_FILIAL = "11222333000181"
SENHA = "Cert@12345"
NS = {"n": "http://www.portalfiscal.inf.br/nfe", "ds": "http://www.w3.org/2000/09/xmldsig#"}


def _pfx(cnpj: str = CNPJ_FILIAL, senha: str = SENHA) -> bytes:
    chave = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    nome = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "BR"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "ICP-Brasil"),
        x509.NameAttribute(NameOID.COMMON_NAME, f"EMPRESA DEMONSTRACAO LTDA:{cnpj}"),
    ])
    agora = datetime.now(timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(nome).issuer_name(nome)
            .public_key(chave.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(agora - timedelta(days=1)).not_valid_after(agora + timedelta(days=365))
            .sign(chave, hashes.SHA256()))
    return pkcs12.serialize_key_and_certificates(
        name=b"cert", key=chave, cert=cert, cas=None,
        encryption_algorithm=serialization.BestAvailableEncryption(senha.encode()))


def _subir_certificado(client):
    r = client.post("/api/fiscal/certificados", data={"senha": SENHA},
                    files={"arquivo": ("empresa.pfx", _pfx(), "application/x-pkcs12")})
    assert r.status_code == 201, r.text


def _id(client, path, campo, valor):
    return next(x["id"] for x in client.get(path).json() if x[campo] == valor)


def _entrada_estoque(client, quantidade=100):
    """Ajuste de entrada: a base de demonstração nasce sem saldo."""
    tipo = _id(client, "/api/movimentos/tipos", "codigo", "3.1.01")
    produto = _id(client, "/api/cadastros/produtos", "codigo", "1001")
    mov = client.post("/api/movimentos", json={
        "tipo_id": tipo, "itens": [{"produto_id": produto, "quantidade": quantidade, "preco_unitario": 30}]}).json()
    assert "id" in mov, mov
    assert client.post(f"/api/movimentos/{mov['id']}/concluir").status_code == 200


def _emitir_nf(client):
    """Entrada de estoque -> pedido de venda -> aprovação -> faturamento, que gera a NF-e (chave + XML)."""
    _entrada_estoque(client)
    tipo = _id(client, "/api/movimentos/tipos", "codigo", "2.1.01")
    cliente = _id(client, "/api/cadastros/parceiros", "nome", "Construtora Alfa Ltda")
    produto = _id(client, "/api/cadastros/produtos", "codigo", "1001")
    cond = _id(client, "/api/cadastros/condicoes-pagamento", "codigo", "003")
    pedido = client.post("/api/movimentos", json={
        "tipo_id": tipo, "parceiro_id": cliente, "condicao_pagamento_id": cond,
        "itens": [{"produto_id": produto, "quantidade": 10, "preco_unitario": 42.90}]}).json()
    assert "id" in pedido, pedido
    client.post(f"/api/movimentos/{pedido['id']}/aprovar")
    nf = client.post(f"/api/movimentos/{pedido['id']}/faturar").json()
    assert nf["status"] == "CONCLUIDO" and len(nf["chave_acesso"]) == 44
    return nf


# ---- Geração e assinatura ---------------------------------------------------

def test_nfe_nasce_gerada_e_exige_certificado_para_transmitir(client):
    nf = _emitir_nf(client)
    monitor = client.get("/api/fiscal/nfe").json()
    atual = next(m for m in monitor if m["id"] == nf["id"])
    assert atual["status_nfe"] == "GERADA" and atual["protocolo"] is None

    # sem certificado ativo a transmissão avisa, em vez de quebrar
    r = client.post(f"/api/fiscal/nfe/{nf['id']}/transmitir")
    assert r.status_code == 422 and "certificado digital ativo" in r.json()["detail"]


def test_assinatura_xmldsig_valida_de_verdade(client):
    """A assinatura precisa conferir: digest da infNFe e RSA sobre o SignedInfo canonicalizado."""
    _subir_certificado(client)
    nf = _emitir_nf(client)
    assert client.post(f"/api/fiscal/nfe/{nf['id']}/transmitir").json()["status_nfe"] == "AUTORIZADA"

    xml = client.get(f"/api/fiscal/nfe/{nf['id']}/xml").text
    raiz = etree.fromstring(xml.encode())
    inf = raiz.find(".//n:infNFe", NS)
    sig = raiz.find(".//ds:Signature", NS)
    assert inf is not None and sig is not None
    # a Signature é irmã da infNFe, dentro da NFe
    assert sig.getparent() is inf.getparent()
    assert sig.getparent().tag == "{http://www.portalfiscal.inf.br/nfe}NFe"
    # referência aponta para o Id da infNFe
    ref = sig.find(".//ds:Reference", NS)
    assert ref.get("URI") == f"#NFe{nf['chave_acesso']}"

    # 1) o DigestValue corresponde ao SHA-1 da infNFe canonicalizada
    c14n_inf = etree.tostring(inf, method="c14n", exclusive=False, with_comments=False)
    h = hashes.Hash(hashes.SHA1())
    h.update(c14n_inf)
    assert base64.b64encode(h.finalize()).decode() == sig.find(".//ds:DigestValue", NS).text

    # 2) o SignatureValue confere com a chave pública do certificado embutido
    cert_b64 = sig.find(".//ds:X509Certificate", NS).text
    cert = x509.load_der_x509_certificate(base64.b64decode(cert_b64))
    signed_info = sig.find("ds:SignedInfo", NS)
    c14n_si = etree.tostring(signed_info, method="c14n", exclusive=False, with_comments=False)
    cert.public_key().verify(base64.b64decode(sig.find(".//ds:SignatureValue", NS).text),
                             c14n_si, padding.PKCS1v15(), hashes.SHA1())  # levanta se inválida
    assert CNPJ_FILIAL in cert.subject.rfc4514_string()


def test_autorizacao_monta_nfeproc_com_protocolo(client):
    _subir_certificado(client)
    nf = _emitir_nf(client)
    r = client.post(f"/api/fiscal/nfe/{nf['id']}/transmitir").json()
    assert r["cstat"] == "100" and r["protocolo"] and r["autorizada_em"]

    xml = client.get(f"/api/fiscal/nfe/{nf['id']}/xml").text
    raiz = etree.fromstring(xml.encode())
    assert etree.QName(raiz).localname == "nfeProc"           # NF-e + protocolo juntos
    assert raiz.find(".//n:protNFe/n:infProt/n:cStat", NS).text == "100"
    assert raiz.find(".//n:protNFe/n:infProt/n:chNFe", NS).text == nf["chave_acesso"]
    assert raiz.find(".//n:protNFe/n:infProt/n:nProt", NS).text == r["protocolo"]
    # não transmite duas vezes
    assert client.post(f"/api/fiscal/nfe/{nf['id']}/transmitir").status_code == 422


def test_danfe_sai_em_pdf(client):
    _subir_certificado(client)
    nf = _emitir_nf(client)
    client.post(f"/api/fiscal/nfe/{nf['id']}/transmitir")
    r = client.get(f"/api/fiscal/nfe/{nf['id']}/danfe")
    assert r.status_code == 200 and r.content[:4] == b"%PDF" and len(r.content) > 2000


# ---- Eventos ----------------------------------------------------------------

def test_carta_de_correcao_sequencia_e_sai_no_danfe(client):
    _subir_certificado(client)
    nf = _emitir_nf(client)
    client.post(f"/api/fiscal/nfe/{nf['id']}/transmitir")

    curta = client.post(f"/api/fiscal/nfe/{nf['id']}/carta-correcao", json={"texto": "curto"})
    assert curta.status_code == 422  # a SEFAZ exige no mínimo 15 caracteres

    ev = client.post(f"/api/fiscal/nfe/{nf['id']}/carta-correcao",
                     json={"texto": "Correcao do endereco de entrega informado em dados adicionais"}).json()
    assert ev["tipo_evento"] == "110110" and ev["sequencia"] == 1 and ev["cstat"] == "135"
    ev2 = client.post(f"/api/fiscal/nfe/{nf['id']}/carta-correcao",
                      json={"texto": "Correcao complementar do prazo de entrega combinado"}).json()
    assert ev2["sequencia"] == 2  # sequência incrementa por chave

    eventos = client.get(f"/api/fiscal/nfe/{nf['id']}/eventos").json()
    assert [e["sequencia"] for e in eventos] == [1, 2]
    # o DANFE continua sendo gerado, agora com as CC-e nos dados adicionais
    assert client.get(f"/api/fiscal/nfe/{nf['id']}/danfe").content[:4] == b"%PDF"


def test_cancelamento_transmite_evento_e_reverte_o_documento(client):
    _subir_certificado(client)
    nf = _emitir_nf(client)
    client.post(f"/api/fiscal/nfe/{nf['id']}/transmitir")
    saldo_antes = client.get("/api/estoque/saldos").json()[0]["quantidade"]

    curta = client.post(f"/api/fiscal/nfe/{nf['id']}/cancelar", json={"justificativa": "erro"})
    assert curta.status_code == 422

    ev = client.post(f"/api/fiscal/nfe/{nf['id']}/cancelar",
                     json={"justificativa": "Pedido cancelado pelo cliente antes da entrega"}).json()
    assert ev["tipo_evento"] == "110111" and ev["protocolo"]

    mov = client.get(f"/api/movimentos/{nf['id']}").json()
    assert mov["status"] == "CANCELADO" and mov["status_nfe"] == "CANCELADA"
    # o estoque voltou e os títulos foram cancelados
    assert client.get("/api/estoque/saldos").json()[0]["quantidade"] == saldo_antes + 10
    titulos = client.get(f"/api/movimentos/{nf['id']}/titulos").json()
    assert titulos and all(t["status"] == "CANCELADO" for t in titulos)


def test_nfe_autorizada_nao_cancela_direto_pelo_movimento(client):
    """Cancelar sem passar pela SEFAZ deixaria a nota viva no fisco: tem de ser barrado."""
    _subir_certificado(client)
    nf = _emitir_nf(client)
    client.post(f"/api/fiscal/nfe/{nf['id']}/transmitir")
    r = client.post(f"/api/movimentos/{nf['id']}/cancelar",
                    json={"motivo": "tentativa de cancelamento sem evento fiscal"})
    assert r.status_code == 422 and "módulo Fiscal" in r.json()["detail"]


def test_eventos_exigem_nfe_autorizada(client):
    _subir_certificado(client)
    nf = _emitir_nf(client)  # ainda GERADA
    for rota, corpo in (("cancelar", {"justificativa": "Documento emitido por engano no sistema"}),
                        ("carta-correcao", {"texto": "Correcao do texto de dados adicionais"})):
        r = client.post(f"/api/fiscal/nfe/{nf['id']}/{rota}", json=corpo)
        assert r.status_code == 422 and "autorizada" in r.json()["detail"].lower()


# ---- Inutilização e status do serviço ---------------------------------------

def test_inutilizacao_de_faixa(client):
    _subir_certificado(client)
    r = client.post("/api/fiscal/nfe/inutilizar", json={
        "serie": 1, "numero_inicial": 50, "numero_final": 55,
        "justificativa": "Quebra de sequencia por falha no sistema de emissao"})
    assert r.status_code == 201, r.text
    inut = r.json()
    assert inut["cstat"] == "102" and inut["protocolo"] and inut["numero_final"] == 55
    assert client.get("/api/fiscal/nfe/inutilizacoes").json()[0]["id"] == inut["id"]
    # faixa invertida é recusada
    ruim = client.post("/api/fiscal/nfe/inutilizar", json={
        "serie": 1, "numero_inicial": 90, "numero_final": 80,
        "justificativa": "Faixa invertida para validar a critica do sistema"})
    assert ruim.status_code == 422


def test_status_do_servico(client):
    _subir_certificado(client)
    r = client.get("/api/fiscal/nfe/status-servico").json()
    assert r["cstat"] == "107" and r["em_operacao"] is True and r["modo"] == "SIMULADO"


def test_monitor_filtra_por_situacao(client):
    _subir_certificado(client)
    nf = _emitir_nf(client)
    client.post(f"/api/fiscal/nfe/{nf['id']}/transmitir")
    autorizadas = client.get("/api/fiscal/nfe?status=AUTORIZADA").json()
    assert [m["id"] for m in autorizadas] == [nf["id"]]
    assert client.get("/api/fiscal/nfe?status=REJEITADA").json() == []
