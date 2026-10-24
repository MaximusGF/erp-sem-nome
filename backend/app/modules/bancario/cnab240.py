"""Geração e leitura de CNAB 240 de pagamentos (layout Febraban).

Registros usados: header de arquivo (0), header de lote (1), segmento A (3/A), segmento B (3/B, quando o
pagamento é Pix por chave), trailer de lote (5) e trailer de arquivo (9). Toda linha tem exatamente 240
posições; o módulo falha alto se alguma não tiver, porque banco nenhum aceita arquivo torto.

A versão do leiaute, o código do convênio e os códigos de ocorrência variam por banco e contrato: o que
está aqui é o padrão Febraban e precisa ser conferido com o manual do banco antes de produção.
"""
from datetime import date, datetime
from decimal import Decimal

from app.common import RegraNegocio, q

LINHA = 240

# forma de lançamento (posições 12-13 do header de lote) por meio de pagamento
FORMA_LANCAMENTO = {
    "CREDITO_CONTA": "01",  # crédito em conta no mesmo banco
    "DOC": "03",
    "TED": "41",
    "PIX": "45",  # Pix transferência
    "BOLETO": "31",  # pagamento de título em outro banco
}
# finalidade da TED (posições 220-224 do segmento A)
FINALIDADE_TED = {"TED": "00001", "PIX": "00001"}

# ocorrências mais comuns do retorno de pagamento (posições 231-240 do segmento A)
OCORRENCIAS = {
    "00": ("LIQUIDADA", "Crédito ou débito efetivado"),
    "BD": ("ACEITA", "Pagamento agendado"),
    "01": ("REJEITADA", "Insuficiência de fundos"),
    "02": ("REJEITADA", "Crédito ou débito cancelado pelo pagador"),
    "03": ("REJEITADA", "Débito autorizado pela agência, efetuado"),
    "AE": ("ACEITA", "Pagamento aceito/acatado"),
    "AG": ("ACEITA", "Agendado"),
    "AI": ("REJEITADA", "Conta do favorecido inválida"),
    "AJ": ("REJEITADA", "Tipo de movimento inválido"),
    "BC": ("REJEITADA", "Agência/conta corrente do favorecido inválida"),
    "BE": ("REJEITADA", "CPF/CNPJ do favorecido inválido"),
    "CI": ("REJEITADA", "Chave Pix não encontrada"),
    "DV": ("DEVOLVIDA", "Pagamento devolvido pelo banco do favorecido"),
    "HA": ("REJEITADA", "Lote não aceito"),
    "ZB": ("REJEITADA", "Divergência entre o primeiro e último nome do beneficiário"),
}


def _texto(valor, tamanho: int) -> str:
    """Alfanumérico: alinhado à esquerda, maiúsculo, sem acento, preenchido com espaço."""
    bruto = "" if valor is None else str(valor)
    limpo = (bruto.upper().replace("Á", "A").replace("À", "A").replace("Â", "A").replace("Ã", "A")
             .replace("É", "E").replace("Ê", "E").replace("Í", "I").replace("Ó", "O").replace("Ô", "O")
             .replace("Õ", "O").replace("Ú", "U").replace("Ç", "C"))
    limpo = "".join(c for c in limpo if 32 <= ord(c) < 127)
    return limpo[:tamanho].ljust(tamanho)


def _num(valor, tamanho: int, decimais: int = 0) -> str:
    """Numérico: alinhado à direita com zeros; decimais entram sem separador."""
    if valor is None or valor == "":
        inteiro = 0
    elif decimais:
        inteiro = int((q(Decimal(str(valor)), decimais) * (10 ** decimais)).to_integral_value())
    else:
        digitos = "".join(c for c in str(valor) if c.isdigit())
        inteiro = int(digitos or 0)
    texto = str(inteiro)
    if len(texto) > tamanho:
        raise RegraNegocio(f"Valor {valor} não cabe em {tamanho} posições do CNAB")
    return texto.rjust(tamanho, "0")


def _data(valor: date | None) -> str:
    return valor.strftime("%d%m%Y") if valor else "0" * 8


def _validar(linha: str) -> str:
    if len(linha) != LINHA:
        raise RegraNegocio(f"Registro CNAB com {len(linha)} posições (esperado {LINHA}): {linha[:40]}…")
    return linha


class Empresa:
    """Dados do pagador que vão no header (vêm do convênio e da filial)."""

    def __init__(self, cnpj: str, nome: str, codigo_banco: str, nome_banco: str, agencia: str, agencia_dv: str,
                 conta: str, conta_dv: str, convenio: str, cidade: str = "", uf: str = "", cep: str = "",
                 logradouro: str = "", numero: str = ""):
        self.cnpj, self.nome = cnpj, nome
        self.codigo_banco, self.nome_banco = codigo_banco, nome_banco
        self.agencia, self.agencia_dv = agencia, agencia_dv
        self.conta, self.conta_dv = conta, conta_dv
        self.convenio = convenio
        self.cidade, self.uf, self.cep = cidade, uf, cep
        self.logradouro, self.numero = logradouro, numero


class ItemPagamento:
    """Uma ordem no arquivo: favorecido, meio, data e valor."""

    def __init__(self, seu_numero: str, favorecido_nome: str, favorecido_documento: str, meio: str,
                 data_pagamento: date, valor: Decimal, codigo_banco: str | None = None,
                 agencia: str | None = None, agencia_dv: str = "", conta: str | None = None,
                 conta_dv: str = "", chave_pix: str | None = None, historico: str = "",
                 codigo_barras: str | None = None, vencimento: date | None = None, valor_titulo: Decimal | None = None):
        self.seu_numero, self.favorecido_nome = seu_numero, favorecido_nome
        self.favorecido_documento, self.meio = favorecido_documento, meio
        self.data_pagamento, self.valor = data_pagamento, valor
        self.codigo_banco, self.agencia, self.agencia_dv = codigo_banco, agencia, agencia_dv
        self.conta, self.conta_dv = conta, conta_dv
        self.chave_pix, self.historico = chave_pix, historico
        self.codigo_barras, self.vencimento, self.valor_titulo = codigo_barras, vencimento, valor_titulo


def header_arquivo(e: Empresa, sequencial: int, versao: str, geracao: datetime) -> str:
    linha = (
        _num(e.codigo_banco, 3) + _num(0, 4) + "0" + " " * 9
        + "2" + _num(e.cnpj, 14) + _texto(e.convenio, 20)
        + _num(e.agencia, 5) + _texto(e.agencia_dv, 1) + _num(e.conta, 12) + _texto(e.conta_dv, 1) + " "
        + _texto(e.nome, 30) + _texto(e.nome_banco, 30) + " " * 10
        + "1" + geracao.strftime("%d%m%Y") + geracao.strftime("%H%M%S")
        + _num(sequencial, 6) + _num(versao, 3) + _num(0, 5)
        + " " * 20 + " " * 20 + " " * 29)
    return _validar(linha)


def header_lote(e: Empresa, lote: int, tipo_servico: str, meio: str, versao_lote: str) -> str:
    forma = FORMA_LANCAMENTO.get(meio)
    if not forma:
        raise RegraNegocio(f"Meio de pagamento {meio} sem forma de lançamento CNAB mapeada")
    linha = (
        _num(e.codigo_banco, 3) + _num(lote, 4) + "1" + "C" + _num(tipo_servico, 2) + forma
        + _num(versao_lote, 3) + " "
        + "2" + _num(e.cnpj, 14) + _texto(e.convenio, 20)
        + _num(e.agencia, 5) + _texto(e.agencia_dv, 1) + _num(e.conta, 12) + _texto(e.conta_dv, 1) + " "
        + _texto(e.nome, 30) + _texto("", 40)
        + _texto(e.logradouro, 30) + _num(e.numero or 0, 5) + _texto("", 15)
        + _texto(e.cidade, 20) + _num(e.cep, 8) + _texto(e.uf, 2)
        + " " * 8 + " " * 10)
    return _validar(linha)


def segmento_a(e: Empresa, lote: int, sequencial: int, item: ItemPagamento) -> str:
    camara = "018" if item.meio in ("TED", "PIX") else "000"
    linha = (
        _num(e.codigo_banco, 3) + _num(lote, 4) + "3" + _num(sequencial, 5) + "A" + "000"
        + camara + _num(item.codigo_banco or 0, 3)
        + _num(item.agencia or 0, 5) + _texto(item.agencia_dv, 1)
        + _num(item.conta or 0, 12) + _texto(item.conta_dv, 1) + " "
        + _texto(item.favorecido_nome, 30) + _texto(item.seu_numero, 20)
        + _data(item.data_pagamento) + "BRL" + _num(0, 15) + _num(item.valor, 15, 2)
        + _texto("", 20) + _data(None) + _num(0, 15)
        + _texto(item.historico, 40)
        + "00" + _texto(FINALIDADE_TED.get(item.meio, ""), 5) + " " * 5 + "0" + " " * 10)
    return _validar(linha)


def segmento_j(e: Empresa, lote: int, sequencial: int, item: ItemPagamento) -> str:
    """Pagamento de boleto (título de cobrança): código de barras de 44 posições, vencimento e valores."""
    if not item.codigo_barras or len(item.codigo_barras) != 44:
        raise RegraNegocio(f"Ordem {item.seu_numero}: boleto sem código de barras de 44 dígitos")
    titulo = item.valor_titulo if item.valor_titulo is not None else item.valor
    linha = (
        _num(e.codigo_banco, 3) + _num(lote, 4) + "3" + _num(sequencial, 5) + "J" + "0" + "00"
        + _num(item.codigo_barras, 44) + _texto(item.favorecido_nome, 30) + _data(item.vencimento or item.data_pagamento)
        + _num(titulo, 15, 2) + _num(max(titulo - item.valor, 0), 15, 2) + _num(max(item.valor - titulo, 0), 15, 2)
        + _data(item.data_pagamento) + _num(item.valor, 15, 2) + _num(0, 15) + _texto(item.seu_numero, 20)
        + _texto("", 20) + "09" + " " * 6 + " " * 10)
    return _validar(linha)


def segmento_b(e: Empresa, lote: int, sequencial: int, item: ItemPagamento) -> str:
    """Complemento do favorecido.

    Duas variantes: a padrão leva endereço, vencimento e valores; a de Pix por chave usa as posições
    128-204 para a chave (como fazem os bancos que suportam a forma 45). Confirmar com o manual do banco.
    """
    tipo_inscricao = "1" if len(item.favorecido_documento) == 11 else "2"
    inicio = (_num(e.codigo_banco, 3) + _num(lote, 4) + "3" + _num(sequencial, 5) + "B" + " " * 3
              + tipo_inscricao + _num(item.favorecido_documento, 14))
    if item.meio == "PIX" and item.chave_pix:
        linha = inicio + _texto("", 95) + _texto(item.chave_pix, 77) + _texto("", 36)
    else:
        linha = (inicio
                 + _texto("", 30) + _texto("", 5) + _texto("", 15) + _texto("", 15) + _texto("", 20)
                 + _num(e.cep, 8) + _texto(e.uf, 2)
                 + _data(item.data_pagamento) + _num(item.valor, 15, 2) + _num(0, 15) + _num(0, 15)
                 + _num(0, 15) + _num(0, 15) + _texto("", 15))
    return _validar(linha)


def trailer_lote(e: Empresa, lote: int, quantidade_registros: int, valor_total: Decimal) -> str:
    linha = (
        _num(e.codigo_banco, 3) + _num(lote, 4) + "5" + " " * 9
        + _num(quantidade_registros, 6) + _num(valor_total, 18, 2) + _num(0, 18, 5)
        + _num(0, 6) + " " * 165 + " " * 10)
    return _validar(linha)


def trailer_arquivo(e: Empresa, quantidade_lotes: int, quantidade_registros: int) -> str:
    linha = (
        _num(e.codigo_banco, 3) + _num(9999, 4) + "9" + " " * 9
        + _num(quantidade_lotes, 6) + _num(quantidade_registros, 6) + _num(0, 6) + " " * 205)
    return _validar(linha)


def gerar(e: Empresa, itens: list[ItemPagamento], sequencial: int, tipo_servico: str = "20",
          versao_arquivo: str = "103", versao_lote: str = "046",
          geracao: datetime | None = None) -> tuple[str, dict]:
    """Monta o arquivo inteiro. Um lote por meio de pagamento, porque a forma de lançamento é do lote."""
    if not itens:
        raise RegraNegocio("Remessa sem itens")
    geracao = geracao or datetime.now()
    linhas = [header_arquivo(e, sequencial, versao_arquivo, geracao)]
    por_meio: dict[str, list[ItemPagamento]] = {}
    for item in itens:
        por_meio.setdefault(item.meio, []).append(item)

    numero_lote = 0
    total_geral = Decimal(0)
    for meio, grupo in por_meio.items():
        numero_lote += 1
        linhas.append(header_lote(e, numero_lote, tipo_servico, meio, versao_lote))
        sequencial_registro = 0
        total_lote = Decimal(0)
        for item in grupo:
            sequencial_registro += 1
            linhas.append(segmento_j(e, numero_lote, sequencial_registro, item) if item.meio == "BOLETO"
                          else segmento_a(e, numero_lote, sequencial_registro, item))
            if item.meio == "PIX" and item.chave_pix:
                sequencial_registro += 1
                linhas.append(segmento_b(e, numero_lote, sequencial_registro, item))
            total_lote += q(item.valor)
        # o trailer conta o header do lote, os segmentos e o próprio trailer
        linhas.append(trailer_lote(e, numero_lote, sequencial_registro + 2, total_lote))
        total_geral += total_lote
    linhas.append(trailer_arquivo(e, numero_lote, len(linhas) + 1))
    conteudo = "\r\n".join(linhas) + "\r\n"
    return conteudo, {"linhas": len(linhas), "lotes": numero_lote, "valor_total": q(total_geral),
                      "itens": len(itens)}


def ler_retorno(conteudo: str) -> list[dict]:
    """Extrai de cada segmento A (transferências) e J (boletos) o seu número, o valor efetivado, a data e a
    ocorrência do banco."""
    itens = []
    for linha in conteudo.replace("\r", "").split("\n"):
        if len(linha) >= 240 and linha[7] == "3" and linha[13] == "J":
            ocorrencias = linha[230:240].strip()
            codigo = ocorrencias[:2] if ocorrencias else ""
            estado, mensagem = OCORRENCIAS.get(codigo, ("RESULTADO_DESCONHECIDO",
                                                        f"Ocorrência {codigo or '(vazia)'} não mapeada"))
            itens.append({
                "lote": int(linha[3:7] or 0), "sequencial": int(linha[8:13] or 0),
                "seu_numero": linha[182:202].strip(), "favorecido": linha[61:91].strip(),
                "data_pagamento": linha[144:152], "valor": Decimal(linha[152:167] or 0) / 100,
                "data_efetiva": linha[144:152], "valor_efetivo": Decimal(linha[152:167] or 0) / 100,
                "nosso_numero": linha[202:222].strip(), "ocorrencias": ocorrencias, "codigo_barras": linha[17:61],
                "codigo": codigo, "estado": estado, "mensagem": mensagem,
            })
            continue
        if len(linha) < 240 or linha[7] != "3" or linha[13] != "A":
            continue
        ocorrencias = linha[230:240].strip()
        codigo = ocorrencias[:2] if ocorrencias else ""
        estado, mensagem = OCORRENCIAS.get(codigo, ("RESULTADO_DESCONHECIDO",
                                                    f"Ocorrência {codigo or '(vazia)'} não mapeada"))
        valor_efetivo = Decimal(linha[162:177] or 0) / 100
        itens.append({
            "lote": int(linha[3:7] or 0), "sequencial": int(linha[8:13] or 0),
            "seu_numero": linha[73:93].strip(), "favorecido": linha[43:73].strip(),
            "data_pagamento": linha[93:101], "valor": Decimal(linha[119:134] or 0) / 100,
            "data_efetiva": linha[154:162], "valor_efetivo": valor_efetivo,
            "nosso_numero": linha[134:154].strip(), "ocorrencias": ocorrencias,
            "codigo": codigo, "estado": estado, "mensagem": mensagem,
        })
    return itens
