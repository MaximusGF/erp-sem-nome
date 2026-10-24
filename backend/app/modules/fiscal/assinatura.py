"""Assinatura digital XMLDSig da NF-e e dos eventos (layout da SEFAZ).

Padrão exigido pela NF-e: assinatura *enveloped*, canonicalização C14N (REC-xml-c14n-20010315),
DigestMethod SHA-1 e SignatureMethod RSA-SHA1, com o X509Certificate no KeyInfo. O elemento
<Signature> entra como irmão do elemento assinado (infNFe / infEvento / infInut), dentro do pai.

A assinatura é feita de verdade, com a chave privada do certificado A1 da filial (cryptography).
"""
import base64

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from lxml import etree

NS_SIG = "http://www.w3.org/2000/09/xmldsig#"
C14N = "http://www.w3.org/TR/2001/REC-xml-c14n-20010315"
ENVELOPED = "http://www.w3.org/2000/09/xmldsig#enveloped-signature"
SHA1 = "http://www.w3.org/2000/09/xmldsig#sha1"
RSA_SHA1 = "http://www.w3.org/2000/09/xmldsig#rsa-sha1"
SHA256 = "http://www.w3.org/2001/04/xmlenc#sha256"
RSA_SHA256 = "http://www.w3.org/2001/04/xmldsig-more#rsa-sha256"


def _c14n(elemento) -> bytes:
    return etree.tostring(elemento, method="c14n", exclusive=False, with_comments=False)


def _sha1(dado: bytes) -> bytes:
    h = hashes.Hash(hashes.SHA1())
    h.update(dado)
    return h.finalize()


def _sha256(dado: bytes) -> bytes:
    h = hashes.Hash(hashes.SHA256())
    h.update(dado)
    return h.finalize()


def _novo(tag: str, texto: str | None = None, **attrs):
    el = etree.Element(f"{{{NS_SIG}}}{tag}", nsmap={None: NS_SIG})
    if texto is not None:
        el.text = texto
    for k, v in attrs.items():
        el.set(k, v)
    return el


def _filho(pai, tag: str, texto: str | None = None, **attrs):
    el = etree.SubElement(pai, f"{{{NS_SIG}}}{tag}")
    if texto is not None:
        el.text = texto
    for k, v in attrs.items():
        el.set(k, v)
    return el


def assinar(xml: str, ref_id: str, tag_assinada: str, private_key, cert, algoritmo: str = "sha1") -> str:
    """Assina o elemento cujo atributo Id == ref_id (ex.: a infNFe). Devolve o XML com a <Signature>.

    O <Signature> é inserido logo após o elemento assinado, dentro do mesmo pai — como a SEFAZ exige.
    """
    raiz = etree.fromstring(xml.encode() if isinstance(xml, str) else xml)
    alvo = None
    for el in raiz.iter():
        if etree.QName(el).localname == tag_assinada and ref_id in (el.get("Id"), el.get("id")):  # Reinf usa "id"
            alvo = el
            break
    if alvo is None:
        raise ValueError(f"Elemento {tag_assinada} com Id={ref_id} não encontrado para assinatura")

    # 1) digest do elemento canonicalizado (a transform enveloped remove a própria assinatura)
    sha256 = algoritmo == "sha256"  # NFS-e nacional e EFD-Reinf usam RSA-SHA256
    digest = base64.b64encode((_sha256 if sha256 else _sha1)(_c14n(alvo))).decode()

    # 2) SignedInfo
    signature = _novo("Signature")
    signed_info = _filho(signature, "SignedInfo")
    _filho(signed_info, "CanonicalizationMethod", Algorithm=C14N)
    _filho(signed_info, "SignatureMethod", Algorithm=RSA_SHA256 if sha256 else RSA_SHA1)
    ref = _filho(signed_info, "Reference", URI=f"#{ref_id}")
    transforms = _filho(ref, "Transforms")
    _filho(transforms, "Transform", Algorithm=ENVELOPED)
    _filho(transforms, "Transform", Algorithm=C14N)
    _filho(ref, "DigestMethod", Algorithm=SHA256 if sha256 else SHA1)
    _filho(ref, "DigestValue", digest)

    # 3) assina o SignedInfo canonicalizado
    assinatura = private_key.sign(_c14n(signed_info), padding.PKCS1v15(), hashes.SHA256() if sha256 else hashes.SHA1())
    _filho(signature, "SignatureValue", base64.b64encode(assinatura).decode())

    # 4) KeyInfo com o certificado (DER base64, sem cabeçalho PEM)
    key_info = _filho(signature, "KeyInfo")
    x509_data = _filho(key_info, "X509Data")
    der = cert.public_bytes(serialization.Encoding.DER)
    _filho(x509_data, "X509Certificate", base64.b64encode(der).decode())

    # 5) insere a Signature logo após o elemento assinado, no mesmo pai
    pai = alvo.getparent()
    pai.insert(list(pai).index(alvo) + 1, signature)
    return etree.tostring(raiz, encoding="unicode")


def assinar_nfe(xml: str, chave: str, private_key, cert) -> str:
    return assinar(xml, f"NFe{chave}", "infNFe", private_key, cert)
