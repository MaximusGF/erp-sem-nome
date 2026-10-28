"""TOTP (RFC 6238 sobre HOTP RFC 4226, HMAC-SHA1, 30 s, 6 dígitos) e cifragem de segredos com a ENCRYPTION_KEY."""
import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote

from cryptography.fernet import Fernet, InvalidToken

from app.common import RegraNegocio
from app.config import settings

PASSO = 30
DIGITOS = 6


def novo_segredo() -> str:
    """Segredo base32 de 160 bits (tamanho recomendado pela RFC 4226)."""
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def _chave(segredo_b32: str) -> bytes:
    s = segredo_b32.strip().replace(" ", "").upper()
    return base64.b32decode(s + "=" * (-len(s) % 8))


def hotp(segredo_b32: str, contador: int, digitos: int = DIGITOS) -> str:
    mac = hmac.new(_chave(segredo_b32), struct.pack(">Q", contador), hashlib.sha1).digest()
    deslocamento = mac[-1] & 0x0F
    binario = struct.unpack(">I", mac[deslocamento:deslocamento + 4])[0] & 0x7FFFFFFF
    return str(binario % (10 ** digitos)).zfill(digitos)


def passo_atual(instante: float | None = None) -> int:
    return int((time.time() if instante is None else instante) // PASSO)


def codigo(segredo_b32: str, instante: float | None = None) -> str:
    return hotp(segredo_b32, passo_atual(instante))


def verificar(segredo_b32: str, informado: str, ultimo_passo: int = 0, janela: int = 1,
              instante: float | None = None) -> int | None:
    """Devolve o passo aceito (para gravar como último usado) ou None. Recusa passo já usado (repetição)."""
    informado = (informado or "").strip().replace(" ", "")
    if not informado.isdigit() or len(informado) != DIGITOS:
        return None
    atual = passo_atual(instante)
    for passo in range(atual - janela, atual + janela + 1):
        if passo > ultimo_passo and hmac.compare_digest(hotp(segredo_b32, passo), informado):
            return passo
    return None


def uri_otpauth(segredo_b32: str, conta: str, emissor: str = "ERP") -> str:
    return (f"otpauth://totp/{quote(emissor)}:{quote(conta)}?secret={segredo_b32}&issuer={quote(emissor)}"
            f"&algorithm=SHA1&digits={DIGITOS}&period={PASSO}")


# ---- cifragem de segredos (mesma derivação de chave dos certificados digitais) -------------------------

def _fernet() -> Fernet:
    if not settings.chave_cripto:
        raise RegraNegocio("Configure a variável ENCRYPTION_KEY antes de guardar segredos (MFA, client secret)")
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(settings.chave_cripto.encode()).digest()))


def cifrar(texto: str) -> bytes:
    return _fernet().encrypt(texto.encode())


def decifrar(dado: bytes | None) -> str:
    if not dado:
        return ""
    try:
        return _fernet().decrypt(dado).decode()
    except InvalidToken:
        raise RegraNegocio("Não foi possível decifrar o segredo: a ENCRYPTION_KEY mudou. Cadastre-o novamente.")


def sha256(texto: str) -> str:
    return hashlib.sha256(texto.encode()).hexdigest()
