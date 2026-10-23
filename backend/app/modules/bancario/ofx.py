"""Leitura de extrato OFX (1.x SGML e 2.x XML) — o extrato que o banco entrega para conciliação.

Lê a conta (BANKID/ACCTID), o saldo (LEDGERBAL) e as transações (STMTTRN): FITID, data, valor com sinal,
tipo, documento e descrição. Não depende de biblioteca externa: o OFX 1.x não é XML válido (tags sem
fechamento), então o parser trabalha por tag.
"""
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from app.common import RegraNegocio


@dataclass
class TransacaoOfx:
    fitid: str
    data: date
    valor: Decimal  # positivo = crédito, negativo = débito
    tipo: str
    documento: str | None
    descricao: str


@dataclass
class ExtratoOfx:
    banco: str | None
    agencia: str | None
    conta: str | None
    inicio: date | None
    fim: date | None
    saldo: Decimal | None
    data_saldo: date | None
    transacoes: list[TransacaoOfx] = field(default_factory=list)


def _tag(bloco: str, nome: str) -> str | None:
    m = re.search(rf"<{nome}>([^<\r\n]*)", bloco, re.IGNORECASE)
    return m.group(1).strip() if m and m.group(1).strip() else None


def _data(texto: str | None) -> date | None:
    if not texto:
        return None
    try:
        return datetime.strptime(texto[:8], "%Y%m%d").date()
    except ValueError:
        return None


def _valor(texto: str | None) -> Decimal | None:
    if texto is None:
        return None
    try:
        return Decimal(texto.replace(",", "."))
    except InvalidOperation:
        raise RegraNegocio(f"Valor inválido no OFX: {texto}") from None


def ler(conteudo: str) -> ExtratoOfx:
    if "<OFX>" not in conteudo.upper():
        raise RegraNegocio("Arquivo não é OFX (falta a tag <OFX>)")
    corpo = conteudo[conteudo.upper().index("<OFX>"):]
    conta = re.search(r"<BANKACCTFROM>(.*?)</BANKACCTFROM>", corpo, re.IGNORECASE | re.DOTALL)
    bloco_conta = conta.group(1) if conta else corpo
    lista = re.search(r"<BANKTRANLIST>(.*?)</BANKTRANLIST>", corpo, re.IGNORECASE | re.DOTALL)
    bloco_lista = lista.group(1) if lista else corpo
    saldo = re.search(r"<LEDGERBAL>(.*?)</LEDGERBAL>", corpo, re.IGNORECASE | re.DOTALL)
    extrato = ExtratoOfx(banco=_tag(bloco_conta, "BANKID"), agencia=_tag(bloco_conta, "BRANCHID"),
                         conta=_tag(bloco_conta, "ACCTID"), inicio=_data(_tag(bloco_lista, "DTSTART")),
                         fim=_data(_tag(bloco_lista, "DTEND")),
                         saldo=_valor(_tag(saldo.group(1), "BALAMT")) if saldo else None,
                         data_saldo=_data(_tag(saldo.group(1), "DTASOF")) if saldo else None)
    # OFX 1.x pode não fechar STMTTRN: corta pelo início de cada transação
    partes = re.split(r"<STMTTRN>", bloco_lista, flags=re.IGNORECASE)[1:]
    vistos = set()
    for parte in partes:
        parte = re.split(r"</STMTTRN>", parte, flags=re.IGNORECASE)[0]
        valor, data_mov = _valor(_tag(parte, "TRNAMT")), _data(_tag(parte, "DTPOSTED"))
        if valor is None or data_mov is None:
            raise RegraNegocio("Transação do OFX sem valor ou data")
        fitid = _tag(parte, "FITID") or f"{data_mov:%Y%m%d}-{valor}-{len(extrato.transacoes)}"
        if fitid in vistos:
            continue  # alguns bancos repetem a transação no mesmo arquivo
        vistos.add(fitid)
        descricao = " ".join(filter(None, [_tag(parte, "NAME"), _tag(parte, "MEMO")])) or "(sem descrição)"
        extrato.transacoes.append(TransacaoOfx(
            fitid=fitid, data=data_mov, valor=valor, tipo=(_tag(parte, "TRNTYPE") or "").upper(),
            documento=_tag(parte, "CHECKNUM") or _tag(parte, "REFNUM"), descricao=descricao[:200]))
    return extrato
