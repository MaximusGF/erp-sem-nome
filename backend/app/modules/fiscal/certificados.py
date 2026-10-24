"""Certificado digital A1 (.pfx) por filial: leitura, validação e guarda criptografada.

O arquivo e a senha são cifrados com a ENCRYPTION_KEY antes de ir para o banco. A senha
nunca volta pela API e os campos cifrados estão na lista de sensíveis da auditoria e na de
tabelas protegidas das Consultas SQL.
"""
import base64
import hashlib
import re
from datetime import date, datetime

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import ExtensionOID, NameOID
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio, so_digitos
from app.config import settings
from app.modules.core.models import Filial
from app.modules.fiscal.models import CertificadoDigital

TAMANHO_MAXIMO = 512 * 1024  # um .pfx A1 tem alguns KB; acima disso é arquivo errado
OID_CNPJ_ICPBRASIL = "2.16.76.1.3.3"  # ICP-Brasil guarda o CNPJ no subjectAltName


def _fernet() -> Fernet:
    if not settings.chave_cripto:
        raise RegraNegocio(
            "Configure a variável ENCRYPTION_KEY antes de guardar certificados "
            "(sem ela o arquivo não pode ser cifrado)")
    chave = base64.urlsafe_b64encode(hashlib.sha256(settings.chave_cripto.encode()).digest())
    return Fernet(chave)


def cifrar(dado: bytes) -> bytes:
    return _fernet().encrypt(dado)


def decifrar(dado: bytes) -> bytes:
    try:
        return _fernet().decrypt(dado)
    except InvalidToken:
        raise RegraNegocio("Não foi possível decifrar o certificado: a ENCRYPTION_KEY mudou desde o envio. "
                           "Reenvie o arquivo .pfx.")


def _texto(nome, oid) -> str:
    valores = nome.get_attributes_for_oid(oid)
    return str(valores[0].value) if valores else ""


def _cnpj_do_certificado(cert) -> str | None:
    """CNPJ do titular: do subjectAltName do ICP-Brasil ou do CN no formato 'NOME:CNPJ'."""
    try:
        san = cert.extensions.get_extension_for_oid(ExtensionOID.SUBJECT_ALTERNATIVE_NAME).value
        for entrada in san:
            bruto = getattr(entrada, "value", None)
            if isinstance(bruto, bytes):
                achados = re.findall(rb"\d{14}", bruto)
                if achados:
                    return achados[0].decode()
    except Exception:  # noqa: BLE001 - certificado sem SAN é caso normal, segue pelo CN
        pass
    cn = _texto(cert.subject, NameOID.COMMON_NAME)
    achado = re.search(r"\d{14}", cn)
    return achado.group(0) if achado else None


def _data(valor) -> date:
    # a validade vem em UTC; compara-se com date.today() no fuso do servidor
    if isinstance(valor, datetime):
        return (valor.astimezone() if valor.tzinfo else valor).date()
    return valor


def ler_pfx(conteudo: bytes, senha: str) -> dict:
    """Abre o .pfx e devolve os dados do certificado. Erra se a senha não confere."""
    if not conteudo:
        raise RegraNegocio("Arquivo vazio")
    if len(conteudo) > TAMANHO_MAXIMO:
        raise RegraNegocio("Arquivo maior que 512 KB; envie o certificado A1 (.pfx/.p12)")
    try:
        chave, cert, cadeia = pkcs12.load_key_and_certificates(conteudo, senha.encode())
    except Exception:  # noqa: BLE001 - a biblioteca não distingue senha errada de arquivo inválido
        raise RegraNegocio("Não foi possível abrir o certificado: senha incorreta ou arquivo inválido")
    if cert is None or chave is None:
        raise RegraNegocio("O arquivo não contém certificado e chave privada (não é um A1 válido)")
    de = _data(getattr(cert, "not_valid_before_utc", None) or cert.not_valid_before)
    ate = _data(getattr(cert, "not_valid_after_utc", None) or cert.not_valid_after)
    return {
        "titular": _texto(cert.subject, NameOID.COMMON_NAME)[:150] or "(sem nome)",
        "emissor": _texto(cert.issuer, NameOID.COMMON_NAME)[:150] or "(sem emissor)",
        "numero_serie": format(cert.serial_number, "x").upper()[:60],
        "cnpj": _cnpj_do_certificado(cert),
        "valido_de": de,
        "valido_ate": ate,
        "_chave": chave,
        "_cert": cert,
        "_cadeia": cadeia or [],
    }


def salvar(db: Session, filial: Filial, nome_arquivo: str, conteudo: bytes, senha: str,
           usuario_id: int | None) -> CertificadoDigital:
    dados = ler_pfx(conteudo, senha)
    hoje = date.today()
    if dados["valido_ate"] < hoje:
        raise RegraNegocio(f"Certificado vencido em {dados['valido_ate']:%d/%m/%Y}")
    if dados["valido_de"] > hoje:
        raise RegraNegocio(f"Certificado só passa a valer em {dados['valido_de']:%d/%m/%Y}")
    cnpj_cert = so_digitos(dados["cnpj"] or "")
    if cnpj_cert and cnpj_cert != so_digitos(filial.cnpj):
        raise RegraNegocio(f"O certificado é do CNPJ {cnpj_cert}, diferente do CNPJ da filial "
                           f"{so_digitos(filial.cnpj)}")
    # só um certificado ativo por filial
    for antigo in db.scalars(select(CertificadoDigital).where(CertificadoDigital.filial_id == filial.id,
                                                              CertificadoDigital.ativo)):
        antigo.ativo = False
    cert = CertificadoDigital(
        filial_id=filial.id, nome_arquivo=(nome_arquivo or "certificado.pfx")[:120], titular=dados["titular"],
        cnpj=cnpj_cert or None, emissor=dados["emissor"], numero_serie=dados["numero_serie"],
        valido_de=dados["valido_de"], valido_ate=dados["valido_ate"], pfx_criptografado=cifrar(conteudo),
        senha_criptografada=cifrar(senha.encode()), ativo=True, enviado_por=usuario_id)
    db.add(cert)
    db.flush()
    return cert


def ativo_da_filial(db: Session, filial_id: int) -> CertificadoDigital | None:
    return db.scalar(select(CertificadoDigital).where(CertificadoDigital.filial_id == filial_id,
                                                      CertificadoDigital.ativo))


def carregar_para_assinatura(db: Session, filial_id: int):
    """Devolve (chave privada, certificado, cadeia) para assinar a NF-e. Usado na transmissão."""
    registro = ativo_da_filial(db, filial_id)
    if registro is None:
        raise RegraNegocio("Filial sem certificado digital ativo; envie o arquivo A1 em Fiscal > Certificados")
    if registro.valido_ate < date.today():
        raise RegraNegocio(f"Certificado vencido em {registro.valido_ate:%d/%m/%Y}; envie um novo")
    dados = ler_pfx(decifrar(registro.pfx_criptografado), decifrar(registro.senha_criptografada).decode())
    return dados["_chave"], dados["_cert"], dados["_cadeia"]


def credencial_tls(db: Session, filial_id: int) -> tuple[bytes, str]:
    """Devolve (bytes do .pfx, senha) para o TLS mútuo com a SEFAZ (modo REAL)."""
    registro = ativo_da_filial(db, filial_id)
    if registro is None:
        raise RegraNegocio("Filial sem certificado digital ativo")
    return decifrar(registro.pfx_criptografado), decifrar(registro.senha_criptografada).decode()


def resumo(cert: CertificadoDigital) -> dict:
    """Saída pública: nunca inclui o arquivo nem a senha."""
    dias = (cert.valido_ate - date.today()).days
    return {"id": cert.id, "filial_id": cert.filial_id, "nome_arquivo": cert.nome_arquivo,
            "titular": cert.titular, "cnpj": cert.cnpj, "emissor": cert.emissor,
            "numero_serie": cert.numero_serie, "valido_de": cert.valido_de, "valido_ate": cert.valido_ate,
            "ativo": cert.ativo, "dias_para_vencer": dias, "vencido": dias < 0,
            "vence_em_breve": 0 <= dias <= 30}
