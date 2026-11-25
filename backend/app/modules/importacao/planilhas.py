"""claude-2 — Leitura de planilhas pelo CONTEÚDO do arquivo, não só pelo nome.

- XLSX/XLSM (Excel 2007+): openpyxl. Reconhecido pela extensão ou pela assinatura ZIP ("PK").
- XLS (Excel 97-2003, binário OLE2 "D0 CF 11 E0"): xlrd. Muitos relatórios do TOTVS e de bancos saem assim.
- XLS que na verdade é página HTML (exportação comum de sistemas web): tabela lida com o parser da biblioteca padrão.

Antes, qualquer arquivo que não terminasse em .xlsx/.xlsm era lido como texto CSV: um .xls virava "linhas" de bytes
sem sentido, todas rejeitadas.
"""
from __future__ import annotations

import io
from html.parser import HTMLParser

from app.common import RegraNegocio

OLE2 = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
ZIP = b"PK\x03\x04"


def tipo(nome: str, conteudo: bytes) -> str | None:
    """XLSX | XLS | HTML, ou None quando não é planilha (CSV, XML, ZIP de XML, AFD)."""
    baixo = nome.lower()
    if baixo.endswith((".xlsx", ".xlsm")) or (conteudo[:4] == ZIP and baixo.endswith((".xls", ".csv"))):
        return "XLSX"
    if conteudo[:8] == OLE2:
        return "XLS"
    if baixo.endswith((".xls", ".htm", ".html")):
        inicio = conteudo[:4096].decode("latin-1", errors="ignore").lower()
        if "<table" in inicio or "<html" in inicio:
            return "HTML"
    return None


def linhas(fmt: str, conteudo: bytes, aba: str | None = None) -> list[tuple]:
    """Linhas brutas da aba pedida (ou da primeira), na ordem do arquivo."""
    if fmt == "XLSX":
        from openpyxl import load_workbook
        wb = load_workbook(io.BytesIO(conteudo), read_only=True, data_only=True)
        ws = wb[aba] if aba and aba in wb.sheetnames else wb.worksheets[0]
        bruto = [tuple(linha) for linha in ws.iter_rows(values_only=True)]
        wb.close()
        return bruto
    if fmt == "XLS":
        return _xls(conteudo, aba)
    if fmt == "HTML":
        return _html(conteudo)
    raise RegraNegocio(f"Formato de planilha desconhecido: {fmt}")


def _xls(conteudo: bytes, aba: str | None) -> list[tuple]:
    try:
        import xlrd
    except ImportError:  # o servidor sobe com o requirements.txt, que inclui o xlrd
        raise RegraNegocio("Este arquivo é do Excel antigo (.xls). Abra no Excel e salve como \"Pasta de Trabalho do "
                           "Excel (.xlsx)\" ou CSV e envie de novo") from None
    try:
        wb = xlrd.open_workbook(file_contents=conteudo, on_demand=True)
    except xlrd.biffh.XLRDError as exc:
        if "encrypt" in str(exc).lower():
            raise RegraNegocio("A planilha está protegida por senha: tire a senha no Excel e envie de novo") from None
        raise RegraNegocio(f"Não foi possível ler o .xls ({exc}). Salve como .xlsx e envie de novo") from None
    except Exception:  # noqa: BLE001 — OLE2 que não é planilha (ex.: .doc renomeado, xlsx com senha)
        raise RegraNegocio("Não foi possível ler este arquivo como planilha do Excel. Se ele tiver senha, tire a "
                           "senha; se não, salve como .xlsx e envie de novo") from None
    try:
        nomes = wb.sheet_names()
        ws = wb.sheet_by_name(aba) if aba and aba in nomes else wb.sheet_by_index(0)
        out = []
        for r in range(ws.nrows):
            valores = []
            for c in ws.row(r):
                if c.ctype == xlrd.XL_CELL_DATE:
                    try:
                        v = xlrd.xldate.xldate_as_datetime(c.value, wb.datemode)
                    except Exception:  # noqa: BLE001 — data inválida fica como número
                        v = c.value
                elif c.ctype == xlrd.XL_CELL_NUMBER:
                    v = int(c.value) if float(c.value).is_integer() else c.value
                elif c.ctype == xlrd.XL_CELL_BOOLEAN:
                    v = bool(c.value)
                elif c.ctype in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK, xlrd.XL_CELL_ERROR):
                    v = None
                else:
                    v = c.value
                valores.append(v)
            out.append(tuple(valores))
        return out
    finally:
        wb.release_resources()


class _Tabela(HTMLParser):
    """Primeira <table> do documento: cada <tr> vira uma linha; <td>/<th> com colspan repetem a célula vazia."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.linhas: list[list[str]] = []
        self._linha: list[str] | None = None
        self._celula: list[str] | None = None
        self._span = 1
        self._tabelas = 0
        self._fim = False

    def handle_starttag(self, tag, attrs):
        if self._fim:
            return
        if tag == "table":
            self._tabelas += 1
        elif tag == "tr" and self._tabelas == 1:
            self._linha = []
        elif tag in ("td", "th") and self._linha is not None:
            self._celula = []
            try:
                self._span = max(1, min(50, int(dict(attrs).get("colspan") or 1)))
            except ValueError:
                self._span = 1
        elif tag == "br" and self._celula is not None:
            self._celula.append(" ")

    def handle_endtag(self, tag):
        if self._fim:
            return
        if tag in ("td", "th") and self._celula is not None and self._linha is not None:
            texto = " ".join("".join(self._celula).split())
            self._linha.append(texto)
            self._linha.extend([""] * (self._span - 1))
            self._celula = None
        elif tag == "tr" and self._linha is not None:
            self.linhas.append(self._linha)
            self._linha = None
        elif tag == "table":
            self._tabelas -= 1
            if self._tabelas == 0 and self.linhas:
                self._fim = True

    def handle_data(self, data):
        if self._celula is not None:
            self._celula.append(data)


def _html(conteudo: bytes) -> list[tuple]:
    for cod in ("utf-8", "cp1252"):
        try:
            texto = conteudo.decode(cod)
            break
        except UnicodeDecodeError:
            continue
    p = _Tabela()
    p.feed(texto)
    return [tuple(v if v != "" else None for v in linha) for linha in p.linhas]


def montar(bruto: list[tuple], linha_cabecalho: int = 1) -> list[dict]:
    """Linhas como dicionário pelo cabeçalho (minúsculo, sem espaços nas pontas); ignora linhas vazias."""
    if len(bruto) < linha_cabecalho:
        return []
    cabecalho = [str(c or "").strip().lower() for c in bruto[linha_cabecalho - 1]]
    return [dict(zip(cabecalho, linha)) for linha in bruto[linha_cabecalho:]
            if any(v not in (None, "") for v in linha)]

