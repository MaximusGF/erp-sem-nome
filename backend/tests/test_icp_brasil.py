"""claude-2 — a conexão com a SEFAZ-AM/SVRS confia na cadeia ICP-Brasil (Raiz v10 -> AC SERPRO SSLv1), somada às raízes
padrão do sistema (Ambiente Nacional e Reinf usam certificadoras comuns)."""
import datetime as dt
import hashlib
import ssl
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import NameOID

from app.modules.fiscal import sefaz

RAIZES = Path(sefaz.__file__).with_name("icp_brasil_raizes.pem")
V10_SHA256 = "6E0BFF069A26994C15DE2C4888CC54AF84882E5495B7FBF66BE9CCFFEC7489F6"


def _pfx() -> bytes:
    chave = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    nome = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "TESTE:00000000000000")])
    agora = dt.datetime.now(dt.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(nome).issuer_name(nome).public_key(chave.public_key())
            .serial_number(1).not_valid_before(agora).not_valid_after(agora + dt.timedelta(days=1))
            .sign(chave, hashes.SHA256()))
    return pkcs12.serialize_key_and_certificates(b"t", chave, cert, None, serialization.BestAvailableEncryption(b"s"))


def test_raizes_icp_brasil_estao_no_contexto_da_sefaz():
    certs = x509.load_pem_x509_certificates(RAIZES.read_bytes())
    nomes = {c.subject.get_attributes_for_oid(NameOID.COMMON_NAME)[0].value for c in certs}
    assert {"Autoridade Certificadora Raiz Brasileira v5", "Autoridade Certificadora Raiz Brasileira v10",
            "Autoridade Certificadora Raiz Brasileira v11"} <= nomes
    v10 = next(c for c in certs if c.subject.rfc4514_string().find("Raiz Brasileira v10") >= 0)
    assert hashlib.sha256(v10.public_bytes(serialization.Encoding.DER)).hexdigest().upper() == V10_SHA256

    ctx = sefaz._contexto_tls(_pfx(), "s")
    confiadas = {c["subject"] for c in ctx.get_ca_certs()}
    assert any(("commonName", "Autoridade Certificadora Raiz Brasileira v10") in r for s in confiadas for r in s)
    # as raízes padrão continuam (o Ambiente Nacional e a Reinf usam certificadoras comuns)
    padrao = ssl.create_default_context().cert_store_stats()["x509_ca"]
    assert ctx.cert_store_stats()["x509_ca"] >= padrao  # somadas, nunca no lugar (algum sistema já traz parte delas)
    assert ctx.verify_mode == ssl.CERT_REQUIRED and ctx.check_hostname
