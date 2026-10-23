"""Código de barras e linha digitável de boleto (padrão Febraban), sem dependência de banco.

- Código de barras (44 posições): banco(3) moeda(1) DV(1) fator de vencimento(4) valor(10) campo livre(25).
- Fator de vencimento: dias desde 07/10/1997; ao chegar em 9999 (21/02/2025) o fator reinicia em 1000
  a partir de 22/02/2025 (Febraban, reinício do fator).
- Campo livre: cada banco define o seu. `campo_livre_bb_convenio7` implementa o do Banco do Brasil para
  convênio de 7 posições (carteira 17/18). Outro banco exige o campo livre próprio — homologar com o banco.
- `ler_linha_digitavel` decodifica e confere os dígitos de um boleto recebido (contas a pagar).
"""
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from app.common import RegraNegocio

BASE_FATOR = date(1997, 10, 7)
BASE_FATOR_REINICIO = date(2025, 2, 22)  # fator 1000 após o fator 9999 de 21/02/2025


def fator_vencimento(vencimento: date) -> str:
    if vencimento >= BASE_FATOR_REINICIO:
        fator = (vencimento - BASE_FATOR_REINICIO).days + 1000
    else:
        fator = (vencimento - BASE_FATOR).days
    if not 1000 <= fator <= 9999:
        raise RegraNegocio("Vencimento fora da faixa do fator de vencimento Febraban")
    return f"{fator:04d}"


def vencimento_do_fator(fator: str, referencia: date | None = None) -> date | None:
    """O fator é cíclico: escolhe a data mais próxima da referência (hoje)."""
    n = int(fator)
    if n == 0:
        return None
    referencia = referencia or date.today()
    candidatas = [BASE_FATOR + timedelta(days=n), BASE_FATOR_REINICIO + timedelta(days=n - 1000)]
    return min(candidatas, key=lambda d: abs((d - referencia).days))


def modulo10(numero: str) -> int:
    soma, peso = 0, 2
    for digito in reversed(numero):
        produto = int(digito) * peso
        soma += produto // 10 + produto % 10
        peso = 1 if peso == 2 else 2
    return (10 - soma % 10) % 10


def modulo11_barras(numero: str) -> int:
    soma, peso = 0, 2
    for digito in reversed(numero):
        soma += int(digito) * peso
        peso = 2 if peso == 9 else peso + 1
    dv = 11 - soma % 11
    return 1 if dv in (0, 10, 11) else dv


def _valor10(valor: Decimal) -> str:
    centavos = int((valor * 100).quantize(Decimal(1)))
    if centavos < 0 or centavos > 99_999_999_99:
        raise RegraNegocio("Valor do boleto fora do limite do código de barras")
    return f"{centavos:010d}"


def campo_livre_bb_convenio7(convenio: str, sequencial: int, carteira: str) -> tuple[str, str]:
    """(campo livre, nosso número) do Banco do Brasil, convênio de 7 posições: 6 zeros + nosso número(17) + carteira."""
    if not (convenio.isdigit() and len(convenio) == 7):
        raise RegraNegocio("Convênio do Banco do Brasil com 7 dígitos")
    if not 0 < sequencial < 10 ** 10:
        raise RegraNegocio("Sequencial do nosso número esgotado")
    nosso_numero = f"{convenio}{sequencial:010d}"
    return f"000000{nosso_numero}{carteira[-2:].zfill(2)}", nosso_numero


def dv_nosso_numero_bradesco(carteira: str, nosso_numero: str) -> str:
    """Módulo 11 base 7 sobre carteira(2) + nosso número(11); resto 1 vira 'P'."""
    soma, peso = 0, 2
    for digito in reversed(carteira[-2:].zfill(2) + nosso_numero.zfill(11)):
        soma += int(digito) * peso
        peso = 2 if peso == 7 else peso + 1
    resto = soma % 11
    return "0" if resto == 0 else "P" if resto == 1 else str(11 - resto)


def campo_livre_bradesco(agencia: str, carteira: str, sequencial: int, conta: str) -> tuple[str, str]:
    """(campo livre, nosso número) do Bradesco: agência(4) carteira(2) nosso número(11) conta(7) zero."""
    if not 0 < sequencial < 10 ** 11:
        raise RegraNegocio("Sequencial do nosso número esgotado")
    nosso_numero = f"{sequencial:011d}"
    campo = f"{int(agencia):04d}{int(carteira):02d}{nosso_numero}{int(conta):07d}0"
    return campo, nosso_numero


def campo_livre(banco: str, *, convenio: str, agencia: str, conta: str, carteira: str,
                sequencial: int) -> tuple[str, str]:
    if banco == "001":
        return campo_livre_bb_convenio7(convenio, sequencial, carteira)
    if banco == "237":
        return campo_livre_bradesco(agencia, carteira, sequencial, conta)
    raise RegraNegocio(f"Campo livre do banco {banco} ainda não homologado (disponíveis: 001 e 237)")


def codigo_barras(banco: str, valor: Decimal, vencimento: date, campo_livre: str, moeda: str = "9") -> str:
    if len(banco) != 3 or len(campo_livre) != 25 or not (banco + campo_livre).isdigit():
        raise RegraNegocio("Banco com 3 dígitos e campo livre com 25 dígitos")
    sem_dv = banco + moeda + fator_vencimento(vencimento) + _valor10(valor) + campo_livre
    return sem_dv[:4] + str(modulo11_barras(sem_dv)) + sem_dv[4:]


def linha_digitavel(barras: str) -> str:
    """Os três campos com DV módulo 10, o DV geral e fator+valor, no formato impresso no boleto."""
    c1 = barras[0:4] + barras[19:24]
    c2 = barras[24:34]
    c3 = barras[34:44]
    c1, c2, c3 = (c + str(modulo10(c)) for c in (c1, c2, c3))
    return f"{c1[:5]}.{c1[5:]} {c2[:5]}.{c2[5:]} {c3[:5]}.{c3[5:]} {barras[4]} {barras[5:19]}"


@dataclass
class BoletoLido:
    banco: str
    valor: Decimal
    vencimento: date | None
    codigo_barras: str
    campo_livre: str


def ler_linha_digitavel(texto: str, referencia: date | None = None) -> BoletoLido:
    """Aceita linha digitável (47) ou código de barras (44) de boleto bancário e confere todos os DVs."""
    digitos = "".join(c for c in texto if c.isdigit())
    if len(digitos) == 47:
        campos = [digitos[0:10], digitos[10:21], digitos[21:32]]
        for c in campos:
            if modulo10(c[:-1]) != int(c[-1]):
                raise RegraNegocio("Linha digitável com dígito verificador de campo inválido")
        barras = digitos[0:4] + digitos[32] + digitos[33:47] + digitos[4:9] + digitos[10:20] + digitos[21:31]
    elif len(digitos) == 44:
        barras = digitos
    else:
        raise RegraNegocio("Informe a linha digitável (47 dígitos) ou o código de barras (44 dígitos)")
    if barras[0] == "8":
        raise RegraNegocio("Boleto de arrecadação (concessionária/tributo) usa outro leiaute")
    if modulo11_barras(barras[:4] + barras[5:]) != int(barras[4]):
        raise RegraNegocio("Código de barras com dígito verificador geral inválido")
    return BoletoLido(banco=barras[:3], valor=Decimal(int(barras[9:19])) / 100,
                      vencimento=vencimento_do_fator(barras[5:9], referencia), codigo_barras=barras,
                      campo_livre=barras[19:44])
