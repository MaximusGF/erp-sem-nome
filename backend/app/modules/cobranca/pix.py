"""BR Code do Pix (EMV QR Code, "copia e cola") — Manual de Padrões para Iniciação do Pix (Bacen).

Gera o payload estático com valor e txid. A cobrança dinâmica (COB via API do PSP, com URL de location)
depende do PSP contratado; aqui fica a parte que o ERP controla: chave, valor, identificador e conferência.
"""
from decimal import Decimal
import re

from app.common import RegraNegocio

GUI = "br.gov.bcb.pix"


def _campo(identificador: str, valor: str) -> str:
    if len(valor) > 99:
        raise RegraNegocio(f"Campo {identificador} do BR Code com mais de 99 caracteres")
    return f"{identificador}{len(valor):02d}{valor}"


def crc16(payload: str) -> str:
    """CRC16-CCITT (polinômio 0x1021, inicial 0xFFFF), como o BR Code exige no campo 63."""
    crc = 0xFFFF
    for byte in payload.encode("utf-8"):
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else crc << 1
            crc &= 0xFFFF
    return f"{crc:04X}"


def _limpar(texto: str, tamanho: int) -> str:
    import unicodedata
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9 .-]", "", sem_acento).strip()[:tamanho] or "NA"


def validar_txid(txid: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9]{1,25}", txid):
        raise RegraNegocio("txid do BR Code estático: até 25 caracteres alfanuméricos")
    return txid


def br_code(chave: str, valor: Decimal, nome_recebedor: str, cidade: str, txid: str,
            descricao: str | None = None) -> str:
    if not chave:
        raise RegraNegocio("Convênio sem chave Pix cadastrada")
    conta = _campo("00", GUI) + _campo("01", chave)
    if descricao:
        conta += _campo("02", _limpar(descricao, 40))
    payload = (_campo("00", "01") + _campo("26", conta) + _campo("52", "0000") + _campo("53", "986")
               + (_campo("54", f"{valor:.2f}") if valor and valor > 0 else "")
               + _campo("58", "BR") + _campo("59", _limpar(nome_recebedor, 25)) + _campo("60", _limpar(cidade, 15))
               + _campo("62", _campo("05", validar_txid(txid))) + "6304")
    return payload + crc16(payload)


def conferir(payload: str) -> bool:
    return len(payload) > 4 and crc16(payload[:-4]) == payload[-4:]
