"""Tipos, validadores e utilitários compartilhados entre os módulos."""
import re
from datetime import date, timedelta
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, PlainSerializer

CENT = Decimal("0.01")
ZERO = Decimal(0)

# Valores monetários são Decimal internamente e saem como número no JSON.
Money = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]


class RegraNegocio(Exception):
    """Violação de regra de negócio; vira HTTP 422 com a mensagem."""


class OrmModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


def q(valor, casas: int = 2) -> Decimal:
    return Decimal(valor).quantize(Decimal(1).scaleb(-casas), rounding=ROUND_HALF_UP)


def dividir(total: Decimal, partes: int) -> list[Decimal]:
    """Divide um valor em parcelas; a diferença de centavos vai para a última."""
    base = (total / partes).quantize(CENT, rounding=ROUND_DOWN)
    valores = [base] * partes
    valores[-1] = q(total - base * (partes - 1))
    return valores


def ratear(total: Decimal, pesos: list[Decimal]) -> list[Decimal]:
    """Rateia `total` proporcionalmente aos pesos; a sobra de centavos vai para o maior peso."""
    if not pesos:
        return []
    soma = sum(pesos, ZERO)
    if soma == 0 or total == 0:
        return [ZERO] * len(pesos)
    partes = [q(total * p / soma) for p in pesos]
    maior = max(range(len(pesos)), key=lambda i: pesos[i])
    partes[maior] += total - sum(partes, ZERO)
    return partes


def so_digitos(valor: str | None) -> str:
    return re.sub(r"\D", "", valor or "")


def so_alfanumerico(valor: str) -> str:
    return "".join(c for c in valor.upper() if c.isalnum())


# ---- Documentos ------------------------------------------------------------

def cpf_valido(cpf: str) -> bool:
    d = so_alfanumerico(cpf)
    if len(d) != 11 or not d.isdigit() or d == d[0] * 11:
        return False
    for n in (9, 10):
        soma = sum(int(d[i]) * (n + 1 - i) for i in range(n))
        if (soma * 10 % 11) % 10 != int(d[n]):
            return False
    return True


def cnpj_valido(cnpj: str) -> bool:
    """Valida CNPJ numérico e alfanumérico (IN RFB 2.229/2024, vigente desde jul/2026)."""
    d = so_alfanumerico(cnpj)
    if len(d) != 14 or not d[12:].isdigit() or d == d[0] * 14:
        return False
    valores = [ord(c) - 48 for c in d]
    pesos1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    for pesos, n in ((pesos1, 12), ([6] + pesos1, 13)):
        resto = sum(valores[i] * pesos[i] for i in range(n)) % 11
        if (0 if resto < 2 else 11 - resto) != valores[n]:
            return False
    return True


def pis_valido(pis: str) -> bool:
    """PIS/PASEP/NIT: 10 dígitos + DV módulo 11 (pesos 3,2,9,8,7,6,5,4,3,2)."""
    d = so_digitos(pis)
    if len(d) != 11 or d == d[0] * 11:
        return False
    resto = sum(int(d[i]) * p for i, p in enumerate((3, 2, 9, 8, 7, 6, 5, 4, 3, 2))) % 11
    dv = 11 - resto
    return (0 if dv >= 10 else dv) == int(d[10])


def gtin_valido(gtin: str) -> bool:
    """GTIN-8/12/13/14 (EAN): DV módulo 10 com pesos 3 e 1 da direita para a esquerda."""
    if gtin.upper() == "SEM GTIN":
        return True
    d = so_digitos(gtin)
    if len(d) not in (8, 12, 13, 14) or len(d) != len(gtin):
        return False
    corpo = d[:-1][::-1]
    soma = sum(int(c) * (3 if i % 2 == 0 else 1) for i, c in enumerate(corpo))
    return (10 - soma % 10) % 10 == int(d[-1])


def mod11_chave(corpo: str) -> int:
    """DV da chave de acesso da NF-e (pesos 2 a 9 da direita para a esquerda)."""
    soma = sum(int(c) * (2 + i % 8) for i, c in enumerate(reversed(corpo)))
    resto = soma % 11
    return 0 if resto < 2 else 11 - resto


def chave_nfe_valida(chave: str) -> bool:
    d = so_digitos(chave)
    return len(d) == 44 and mod11_chave(d[:43]) == int(d[43]) and d[0:2] in CODIGO_UF.values()


CODIGO_UF = {
    "RO": "11", "AC": "12", "AM": "13", "RR": "14", "PA": "15", "AP": "16", "TO": "17", "MA": "21", "PI": "22",
    "CE": "23", "RN": "24", "PB": "25", "PE": "26", "AL": "27", "SE": "28", "BA": "29", "MG": "31", "ES": "32",
    "RJ": "33", "SP": "35", "PR": "41", "SC": "42", "RS": "43", "MS": "50", "MT": "51", "GO": "52", "DF": "53",
}
UFS = tuple(CODIGO_UF)


def cfop_valido(cfop: str, operacao: str | None = None, interestadual: bool | None = None) -> bool:
    """CFOP com 4 dígitos; 1/2/3 = entradas, 5/6/7 = saídas; 1/5 internas, 2/6 interestaduais, 3/7 exterior."""
    if not re.fullmatch(r"[123567]\d{3}", cfop or ""):
        return False
    if operacao is not None and (cfop[0] in "123") != (operacao == "ENTRADA"):
        return False
    if interestadual is not None and cfop[0] not in "37" and (cfop[0] in "26") != interestadual:
        return False
    return True


# Inscrição estadual: tamanho por UF e DV para as UFs com algoritmo implementado.
_IE_TAMANHOS = {
    "AC": (13,), "AL": (9,), "AP": (9,), "AM": (9,), "BA": (8, 9), "CE": (9,), "DF": (13,), "ES": (9,),
    "GO": (9,), "MA": (9,), "MT": (11,), "MS": (9,), "MG": (13,), "PA": (9,), "PB": (9,), "PR": (10,),
    "PE": (9, 14), "PI": (9,), "RJ": (8,), "RN": (9, 10), "RS": (10,), "RO": (9, 14), "RR": (9,),
    "SC": (9,), "SP": (12,), "SE": (9,), "TO": (9, 11),
}
_IE_PREFIXO = {"MS": ("28", "50"), "MA": ("12",), "PA": ("15",)}
_IE_PADRAO_MOD11 = {"CE", "ES", "PB", "PI", "SC", "SE", "MS", "MA", "PA"}
IE_UFS_COM_DV = _IE_PADRAO_MOD11 | {"SP", "PR"}


def _dv_mod11(digitos: str, pesos) -> int:
    resto = sum(int(c) * p for c, p in zip(digitos, pesos)) % 11
    return 0 if resto < 2 else 11 - resto


def ie_valida(ie: str | None, uf: str | None) -> bool:
    """Valida IE. 'ISENTO' é aceito. DV conferido em SP, PR e UFs de módulo 11 padrão; demais, só formato."""
    if not ie or not uf:
        return False
    if ie.strip().upper() == "ISENTO":
        return True
    uf = uf.upper()
    d = so_digitos(ie)
    if uf == "SP" and ie.strip().upper().startswith("P"):
        return len(d) == 12  # produtor rural (P-0MMMSSSSD.DDD)
    if uf not in _IE_TAMANHOS or len(d) not in _IE_TAMANHOS[uf]:
        return False
    if uf in _IE_PREFIXO and not d.startswith(_IE_PREFIXO[uf]):
        return False
    if uf in _IE_PADRAO_MOD11:
        return _dv_mod11(d[:8], range(9, 1, -1)) == int(d[8])
    if uf == "PR":
        return (_dv_mod11(d[:8], (3, 2, 7, 6, 5, 4, 3, 2)) == int(d[8])
                and _dv_mod11(d[:9], (4, 3, 2, 7, 6, 5, 4, 3, 2)) == int(d[9]))
    if uf == "SP":
        dv1 = sum(int(c) * p for c, p in zip(d[:8], (1, 3, 4, 5, 6, 7, 8, 10))) % 11 % 10
        dv2 = sum(int(c) * p for c, p in zip(d[:11], (3, 2, 10, 9, 8, 7, 6, 5, 4, 3, 2))) % 11 % 10
        return dv1 == int(d[8]) and dv2 == int(d[11])
    return True


# ---- Calendário ------------------------------------------------------------

def pascoa(ano: int) -> date:
    a, b, c = ano % 19, ano // 100, ano % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes = (h + l - 7 * m + 114) // 31
    dia = (h + l - 7 * m + 114) % 31 + 1
    return date(ano, mes, dia)


def feriados_nacionais(ano: int) -> set[date]:
    """Feriados nacionais (Lei 662/1949, Lei 6.802/1980, Lei 14.759/2023) + Sexta-feira da Paixão."""
    fixos = {(1, 1), (4, 21), (5, 1), (9, 7), (10, 12), (11, 2), (11, 15), (11, 20), (12, 25)}
    return {date(ano, m, d) for m, d in fixos} | {pascoa(ano) - timedelta(days=2)}


def ultimo_dia_mes(ano: int, mes: int) -> date:
    return (date(ano + mes // 12, mes % 12 + 1, 1)) - timedelta(days=1)


def competencia(valor: str) -> tuple[int, int]:
    m = re.fullmatch(r"(\d{4})-(\d{2})", valor or "")
    if not m or not 1 <= int(m.group(2)) <= 12:
        raise RegraNegocio("Competência inválida; use AAAA-MM")
    return int(m.group(1)), int(m.group(2))
