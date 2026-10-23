"""CNAB 400 de cobrança — remessa (registro de boletos) e leitura do retorno.

Leiaute de referência: cobrança Bradesco 400 posições (o mais usado como base do CNAB 400). Cada banco tem
variações de posição e de códigos de ocorrência: antes da produção, homologar o arquivo com o banco e ajustar as
posições aqui. Registros: 0 = header, 1 = detalhe (um boleto), 9 = trailer.
"""
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from app.common import RegraNegocio

# ocorrências de remessa
REGISTRAR, PEDIR_BAIXA, ALTERAR_VENCIMENTO = "01", "02", "06"
# ocorrências de retorno
OCORRENCIAS_RETORNO = {
    "02": "Entrada confirmada", "03": "Entrada rejeitada", "06": "Liquidação normal",
    "09": "Baixado automaticamente", "10": "Baixado conforme instrução", "12": "Abatimento concedido",
    "14": "Vencimento alterado", "15": "Liquidação em cartório", "17": "Liquidação após baixa",
    "19": "Instrução de protesto confirmada", "23": "Entrada em cartório", "24": "Instrução rejeitada",
    "28": "Débito de tarifas",
}
LIQUIDACOES = {"06", "15", "17"}
BAIXAS = {"09", "10"}


def _a(valor, tamanho: int) -> str:
    import unicodedata
    texto = unicodedata.normalize("NFKD", str(valor or "")).encode("ascii", "ignore").decode().upper()
    return texto[:tamanho].ljust(tamanho)


def _n(valor, tamanho: int, decimais: int = 0) -> str:
    if isinstance(valor, Decimal) or decimais:
        valor = int((Decimal(valor or 0) * (10 ** decimais)).quantize(Decimal(1)))
    texto = "".join(c for c in str(valor or 0) if c.isdigit())
    if len(texto) > tamanho:
        raise RegraNegocio(f"Valor numérico '{valor}' não cabe em {tamanho} posições")
    return texto.zfill(tamanho)


def _d(valor: date | None) -> str:
    return valor.strftime("%d%m%y") if valor else "000000"


def _linha(texto: str) -> str:
    if len(texto) != 400:
        raise RegraNegocio(f"Registro CNAB 400 com {len(texto)} posições")
    return texto


@dataclass
class Cedente:
    codigo_empresa: str  # código do beneficiário no banco
    nome: str
    banco: str
    nome_banco: str
    carteira: str
    agencia: str
    conta: str
    conta_dv: str
    cnpj: str


@dataclass
class TituloCobranca:
    ocorrencia: str
    nosso_numero: str
    documento: str
    controle: str  # identificação do título no ERP (volta no retorno)
    vencimento: date
    valor: Decimal
    emissao: date
    juros_dia: Decimal
    multa_percentual: Decimal
    pagador_documento: str
    pagador_nome: str
    pagador_endereco: str
    pagador_cep: str
    desconto: Decimal = Decimal(0)
    data_desconto: date | None = None
    dias_protesto: int = 0


def header(c: Cedente, sequencial_remessa: int, data: date) -> str:
    return _linha("0" + "1" + "REMESSA" + "01" + _a("COBRANCA", 15) + _n(c.codigo_empresa, 20) + _a(c.nome, 30)
                  + _n(c.banco, 3) + _a(c.nome_banco, 15) + _d(data) + " " * 8 + "MX" + _n(sequencial_remessa, 7)
                  + " " * 277 + _n(1, 6))


def detalhe(c: Cedente, t: TituloCobranca, sequencial: int) -> str:
    doc = "".join(ch for ch in t.pagador_documento if ch.isdigit())
    instrucao_protesto = ("06", f"{t.dias_protesto:02d}") if t.dias_protesto else ("00", "00")
    return _linha(
        "1" + "00000" + " " + "00000" + "0000000" + " "
        + "0" + _n(c.carteira, 3) + _n(c.agencia, 5) + _n(c.conta, 7) + _n(c.conta_dv, 1)
        + _a(t.controle, 25) + "000"
        + ("2" if t.multa_percentual else "0") + _n(t.multa_percentual, 4, 2)
        + _n(t.nosso_numero[-11:], 11) + "0" + _n(0, 10)
        + "2" + "N" + " " * 10 + " " + "2" + " " * 2
        + _n(t.ocorrencia, 2) + _a(t.documento, 10) + _d(t.vencimento) + _n(t.valor, 13, 2)
        + "000" + "00000" + "01" + "N" + _d(t.emissao) + instrucao_protesto[0] + instrucao_protesto[1]
        + _n(t.juros_dia, 13, 2) + _d(t.data_desconto) + _n(t.desconto, 13, 2) + _n(0, 13) + _n(0, 13)
        + ("01" if len(doc) == 11 else "02") + _n(doc, 14) + _a(t.pagador_nome, 40) + _a(t.pagador_endereco, 40)
        + " " * 12 + _n("".join(ch for ch in t.pagador_cep if ch.isdigit()), 8) + " " * 60 + _n(sequencial, 6))


def trailer(sequencial: int) -> str:
    return _linha("9" + " " * 393 + _n(sequencial, 6))


def gerar(c: Cedente, titulos: list[TituloCobranca], sequencial_remessa: int, data: date | None = None) -> str:
    if not titulos:
        raise RegraNegocio("Remessa sem boletos")
    linhas = [header(c, sequencial_remessa, data or date.today())]
    for i, t in enumerate(titulos, start=2):
        linhas.append(detalhe(c, t, i))
    linhas.append(trailer(len(linhas) + 1))
    return "\r\n".join(linhas) + "\r\n"


def _decimal(texto: str) -> Decimal:
    return Decimal(int(texto or "0")) / 100 if texto.strip().isdigit() else Decimal(0)


def _data(texto: str) -> date | None:
    try:
        return datetime.strptime(texto, "%d%m%y").date() if texto.strip("0 ") else None
    except ValueError:
        return None


def ler_retorno(conteudo: str) -> list[dict]:
    """Detalhes do retorno: nosso número, ocorrência, datas e valores (pago, juros, tarifa)."""
    linhas = [l for l in conteudo.replace("\r", "").split("\n") if l.strip()]
    if not linhas or not linhas[0].startswith("02RETORNO"):
        raise RegraNegocio("Arquivo não é retorno CNAB 400 de cobrança (header 02RETORNO)")
    itens = []
    for linha in linhas[1:]:
        if len(linha) != 400:
            raise RegraNegocio(f"Registro com {len(linha)} posições no retorno CNAB 400")
        if linha[0] != "1":
            continue
        ocorrencia = linha[108:110]
        itens.append({
            "controle": linha[37:62].strip(), "nosso_numero": linha[70:81], "ocorrencia": ocorrencia,
            "descricao": OCORRENCIAS_RETORNO.get(ocorrencia, f"Ocorrência {ocorrencia}"),
            "data_ocorrencia": _data(linha[110:116]), "documento": linha[116:126].strip(),
            "vencimento": _data(linha[146:152]), "valor_titulo": _decimal(linha[152:165]),
            "tarifa": _decimal(linha[175:188]), "valor_pago": _decimal(linha[253:266]),
            "juros": _decimal(linha[266:279]), "data_credito": _data(linha[295:301]),
            "motivos": linha[318:328].strip(),
        })
    return itens


def montar_retorno(c: Cedente, itens: list[dict], data: date | None = None) -> str:
    """Retorno no mesmo leiaute que `ler_retorno` lê — para homologar o processamento sem o banco.

    Cada item: nosso_numero, ocorrencia, valor_titulo, valor_pago, juros, tarifa, data_credito, controle.
    """
    data = data or date.today()
    linhas = [_linha("0" + "2" + "RETORNO" + "01" + _a("COBRANCA", 15) + _n(c.codigo_empresa, 20)
                     + _a(c.nome, 30) + _n(c.banco, 3) + _a(c.nome_banco, 15) + _d(data) + " " * 294
                     + _n(1, 6))]
    for i, it in enumerate(itens, start=2):
        linha = (" " * 37 + _a(it.get("controle", ""), 25) + " " * 8 + _n(it["nosso_numero"][-11:], 11)
                 + " " * 27 + _n(it["ocorrencia"], 2) + _d(it.get("data_ocorrencia", data))
                 + _a(it.get("documento", ""), 10) + " " * 20 + _d(it.get("vencimento"))
                 + _n(it.get("valor_titulo", 0), 13, 2) + " " * 10 + _n(it.get("tarifa", 0), 13, 2)
                 + " " * 65 + _n(it.get("valor_pago", 0), 13, 2) + _n(it.get("juros", 0), 13, 2)
                 + " " * 16 + _d(it.get("data_credito", data)) + " " * 17 + _a(it.get("motivos", ""), 10))
        linha = "1" + linha[1:]
        linhas.append(_linha(linha.ljust(394) + _n(i, 6)))
    linhas.append(trailer(len(linhas) + 1))
    return "\r\n".join(linhas) + "\r\n"
