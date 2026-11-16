"""Exportação de qualquer grade/relatório para Excel (xlsx), PDF ou CSV."""
from app.download_seguro import celula_segura, linha_segura  # claude-2 — pentest PT17
import csv
import io
import unicodedata
from datetime import datetime

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.common import RegraNegocio

MAX_LINHAS = 100000


def _valor_texto(v, tipo: str) -> str:
    if v is None or v == "":
        return ""
    if tipo in ("moeda", "numero") and isinstance(v, (int, float)):
        texto = f"{v:,.2f}" if tipo == "moeda" or not float(v).is_integer() else f"{int(v):,}"
        return texto.replace(",", "X").replace(".", ",").replace("X", ".")
    if tipo == "data" and isinstance(v, str) and len(v) >= 10 and v[4] == "-":
        return f"{v[8:10]}/{v[5:7]}/{v[0:4]}"
    return str(v)


def exportar(titulo: str, subtitulo: str | None, colunas: list[dict], linhas: list[dict], formato: str,
             usuario: str, totais: dict | None = None) -> tuple[bytes, str, str]:
    if not colunas:
        raise RegraNegocio("Informe as colunas do relatório")
    if len(linhas) > MAX_LINHAS:
        raise RegraNegocio(f"Máximo de {MAX_LINHAS} linhas por exportação")
    # o nome vai no cabeçalho Content-Disposition: só ASCII
    sem_acento = unicodedata.normalize("NFKD", titulo.lower()).encode("ascii", "ignore").decode()
    nome = "".join(c if c.isalnum() else "_" for c in sem_acento)[:50] or "relatorio"
    gerado = f"Gerado em {datetime.now():%d/%m/%Y %H:%M} por {usuario}"
    if formato == "csv":
        buf = io.StringIO()
        w = csv.writer(buf, delimiter=";")
        w.writerow([c["rotulo"] for c in colunas])
        for linha in linhas:
            w.writerow(linha_segura([_valor_texto(linha.get(c["chave"]), c.get("tipo", "texto")) for c in colunas]))
        return buf.getvalue().encode("utf-8-sig"), f"{nome}.csv", "text/csv"
    if formato == "xlsx":
        wb = Workbook()
        ws = wb.active
        ws.title = titulo[:31] or "Relatório"
        ws.append([celula_segura(titulo)])
        ws["A1"].font = Font(bold=True, size=13)
        ws.append([celula_segura(subtitulo or "")])
        ws.append([gerado])
        ws.append([])
        ws.append([c["rotulo"] for c in colunas])
        cab = ws.max_row
        for i, _ in enumerate(colunas, start=1):
            cel = ws.cell(row=cab, column=i)
            cel.font = Font(bold=True, color="FFFFFF")
            cel.fill = PatternFill("solid", fgColor="1F5EFF")
            cel.alignment = Alignment(horizontal="center")
        for linha in linhas:
            ws.append(linha_segura([linha.get(c["chave"]) for c in colunas]))
        for i, c in enumerate(colunas, start=1):
            letra = get_column_letter(i)
            fmt = {"moeda": '#,##0.00', "numero": '#,##0.##', "data": "DD/MM/YYYY"}.get(c.get("tipo", "texto"))
            for row in range(cab + 1, ws.max_row + 1):
                cel = ws[f"{letra}{row}"]
                if c.get("tipo") == "data" and isinstance(cel.value, str) and len(cel.value) >= 10:
                    try:
                        cel.value = datetime.strptime(cel.value[:10], "%Y-%m-%d")
                    except ValueError:
                        pass
                if fmt:
                    cel.number_format = fmt
            largura = max([len(str(c["rotulo"]))] + [len(str(linha.get(c["chave"]) or "")) for linha in linhas[:500]])
            ws.column_dimensions[letra].width = min(60, max(10, largura + 2))
        if totais:
            ws.append([totais.get(c["chave"], "Total" if i == 0 else None) for i, c in enumerate(colunas)])
            for i in range(1, len(colunas) + 1):
                ws.cell(row=ws.max_row, column=i).font = Font(bold=True)
        ws.freeze_panes = ws.cell(row=cab + 1, column=1)
        ws.auto_filter.ref = f"A{cab}:{get_column_letter(len(colunas))}{ws.max_row}"
        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue(), f"{nome}.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    if formato == "pdf":
        buf = io.BytesIO()
        pagina = landscape(A4) if len(colunas) > 5 else A4
        doc = SimpleDocTemplate(buf, pagesize=pagina, leftMargin=10 * mm, rightMargin=10 * mm, topMargin=12 * mm,
                                bottomMargin=12 * mm, title=titulo)
        estilos = getSampleStyleSheet()
        pequeno = estilos["BodyText"].clone("pequeno", fontSize=7, leading=8.5)
        dados = [[Paragraph(f"<b>{c['rotulo']}</b>", pequeno) for c in colunas]]
        for linha in linhas:
            dados.append([Paragraph(_valor_texto(linha.get(c["chave"]), c.get("tipo", "texto")), pequeno)
                          for c in colunas])
        if totais:
            dados.append([Paragraph(f"<b>{_valor_texto(totais.get(c['chave']), c.get('tipo', 'texto')) or ('Total' if i == 0 else '')}</b>",
                                    pequeno) for i, c in enumerate(colunas)])
        largura_util = pagina[0] - 20 * mm
        tabela = Table(dados, repeatRows=1, colWidths=[largura_util / len(colunas)] * len(colunas))
        estilo = [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F5EFF")),
                  ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                  ("VALIGN", (0, 0), (-1, -1), "TOP"),
                  ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F4F6FA")])]
        for i, c in enumerate(colunas):
            if c.get("tipo") in ("moeda", "numero"):
                estilo.append(("ALIGN", (i, 0), (i, -1), "RIGHT"))
        tabela.setStyle(TableStyle(estilo))

        def rodape(canvas, d):
            canvas.saveState()
            canvas.setFont("Helvetica", 7)
            canvas.drawString(10 * mm, 6 * mm, gerado)
            canvas.drawRightString(pagina[0] - 10 * mm, 6 * mm, f"Página {d.page}")
            canvas.restoreState()

        historia = [Paragraph(f"<b>{titulo}</b>", estilos["Title"])]
        if subtitulo:
            historia.append(Paragraph(subtitulo, estilos["BodyText"]))
        historia += [Spacer(1, 4 * mm), tabela]
        doc.build(historia, onFirstPage=rodape, onLaterPages=rodape)
        return buf.getvalue(), f"{nome}.pdf", "application/pdf"
    raise RegraNegocio("Formato inválido; use xlsx, pdf ou csv")
