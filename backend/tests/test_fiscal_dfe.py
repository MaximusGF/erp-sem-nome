"""Documentos recebidos (DF-e) e manifestação do destinatário, no modo SIMULADO da SEFAZ."""
import base64
import gzip
from datetime import datetime, timedelta, timezone

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import NameOID

from app.modules.fiscal.nfe import montar_chave

SENHA = "Cert@12345"
NS = "http://www.portalfiscal.inf.br/nfe"


def _certificado(client):
    cnpj = client.get("/api/filiais").json()[0]["cnpj"]
    chave = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    nome = x509.Name([x509.NameAttribute(NameOID.COUNTRY_NAME, "BR"),
                      x509.NameAttribute(NameOID.COMMON_NAME, f"EMPRESA DEMONSTRACAO LTDA:{cnpj}")])
    agora = datetime.now(timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(nome).issuer_name(nome).public_key(chave.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(agora - timedelta(days=1))
            .not_valid_after(agora + timedelta(days=365)).sign(chave, hashes.SHA256()))
    pfx = pkcs12.serialize_key_and_certificates(name=b"c", key=chave, cert=cert, cas=None,
                                                encryption_algorithm=serialization.BestAvailableEncryption(SENHA.encode()))
    r = client.post("/api/fiscal/certificados", data={"senha": SENHA},
                    files={"arquivo": ("empresa.pfx", pfx, "application/x-pkcs12")})
    assert r.status_code == 201, r.text
    return cnpj


def _chave(numero=101, cnpj_emitente="12345678000195"):
    return montar_chave("SP", datetime.now(), cnpj_emitente, "55", "1", numero)


def _zip(xml: str) -> str:
    return base64.b64encode(gzip.compress(xml.encode())).decode()


def test_chave_digitada_e_manifestacao_conclusiva(client):
    _certificado(client)
    chave = _chave()
    errada = chave[:-1] + str((int(chave[-1]) + 1) % 10)
    assert client.post("/api/fiscal/recebidos/chave", json={"chave": errada}).status_code == 422
    r = client.post("/api/fiscal/recebidos/chave", json={"chave": chave})
    assert r.status_code == 201, r.text
    doc = r.json()
    assert doc["cnpj_emitente"] == "12345678000195" and doc["manifestacao"] == "NENHUMA"

    r = client.post(f"/api/fiscal/recebidos/{doc['id']}/manifestar", json={"tipo": "CIENCIA"})
    assert r.status_code == 200, r.text
    assert r.json()["manifestacao"] == "CIENCIA" and r.json()["protocolo_manifestacao"]
    # operação não realizada sem justificativa suficiente
    r = client.post(f"/api/fiscal/recebidos/{doc['id']}/manifestar", json={"tipo": "NAO_REALIZADA", "justificativa": "curta"})
    assert r.status_code == 422
    r = client.post(f"/api/fiscal/recebidos/{doc['id']}/manifestar", json={"tipo": "CONFIRMADA"})
    assert r.status_code == 200 and r.json()["manifestacao"] == "CONFIRMADA"
    # conclusiva não se repete nem volta para ciência
    assert client.post(f"/api/fiscal/recebidos/{doc['id']}/manifestar", json={"tipo": "DESCONHECIDA"}).status_code == 422
    assert client.post(f"/api/fiscal/recebidos/{doc['id']}/manifestar", json={"tipo": "CIENCIA"}).status_code == 422
    pendentes = client.get("/api/fiscal/recebidos?pendentes=true").json()["documentos"]
    assert all(d["id"] != doc["id"] for d in pendentes)


def test_consulta_simulada_e_processamento_da_distribuicao(client):
    cnpj = _certificado(client)
    r = client.post("/api/fiscal/recebidos/consultar")
    assert r.status_code == 200 and r.json()["cstat"] == "137"

    from app.database import SessionLocal
    from app.modules.core.models import Filial
    from app.modules.fiscal import dfe
    resumo_chave, completa_chave = _chave(201), _chave(202, "98765432000198")
    res_nfe = (f'<resNFe versao="1.01" xmlns="{NS}"><chNFe>{resumo_chave}</chNFe><CNPJ>12345678000195</CNPJ>'
               f'<xNome>Fornecedor Resumo</xNome><IE>111</IE><dhEmi>{datetime.now():%Y-%m-%dT%H:%M:%S}-03:00</dhEmi>'
               f'<tpNF>1</tpNF><vNF>1500.00</vNF><digVal>x</digVal><dhRecbto>2026-10-20T10:00:00-03:00</dhRecbto>'
               f'<nProt>1</nProt><cSitNFe>1</cSitNFe></resNFe>')
    proc = (f'<nfeProc versao="4.00" xmlns="{NS}"><NFe><infNFe Id="NFe{completa_chave}" versao="4.00">'
            f'<ide><dhEmi>{datetime.now():%Y-%m-%dT%H:%M:%S}-03:00</dhEmi></ide>'
            f'<emit><CNPJ>98765432000198</CNPJ><xNome>Fornecedor Completo</xNome><IE>222</IE></emit>'
            f'<dest><CNPJ>{cnpj}</CNPJ></dest><total><ICMSTot><vNF>2300.50</vNF></ICMSTot></total>'
            f'</infNFe></NFe></nfeProc>')
    cancelamento = (f'<resEvento versao="1.01" xmlns="{NS}"><chNFe>{resumo_chave}</chNFe><tpEvento>110111</tpEvento>'
                    f'</resEvento>')
    resposta = (f'<retDistDFeInt versao="1.01" xmlns="{NS}"><tpAmb>2</tpAmb><cStat>138</cStat>'
                f'<xMotivo>Documento localizado</xMotivo><ultNSU>000000000000003</ultNSU><maxNSU>000000000000003</maxNSU>'
                f'<loteDistDFeInt><docZip NSU="000000000000001" schema="resNFe_v1.01.xsd">{_zip(res_nfe)}</docZip>'
                f'<docZip NSU="000000000000002" schema="procNFe_v4.00.xsd">{_zip(proc)}</docZip>'
                f'<docZip NSU="000000000000003" schema="resEvento_1.01.xsd">{_zip(cancelamento)}</docZip>'
                f'</loteDistDFeInt></retDistDFeInt>')
    with SessionLocal() as db:
        filial = db.query(Filial).first()
        r = dfe.processar_distribuicao(db, filial, resposta)
        db.commit()
    assert r["documentos"] == 3 and r["ultimo_nsu"] == "000000000000003"
    docs = {d["chave"]: d for d in client.get("/api/fiscal/recebidos").json()["documentos"]}
    assert docs[completa_chave]["tem_xml"] is True and docs[completa_chave]["valor"] == 2300.5
    assert docs[resumo_chave]["situacao_sefaz"] == "CANCELADA"
    # nota cancelada pelo emitente não pode ser confirmada
    r = client.post(f"/api/fiscal/recebidos/{docs[resumo_chave]['id']}/manifestar", json={"tipo": "CONFIRMADA"})
    assert r.status_code == 422 and "cancelada" in r.json()["detail"]
    assert client.get(f"/api/fiscal/recebidos/{docs[completa_chave]['id']}/xml").status_code == 200
    assert client.get(f"/api/fiscal/recebidos/{docs[resumo_chave]['id']}/xml").status_code == 422
