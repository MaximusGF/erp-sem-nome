"""PDFs simples do domínio documental (documento gerado, termo de descarte e manifesto de assinaturas)."""
import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def _estilos():
    e = getSampleStyleSheet()
    e["Normal"].fontSize = 10
    e["Normal"].leading = 14
    return e


def montar(titulo: str, *, cabecalho: str = "", paragrafos: list[str] = (), tabelas: list[tuple[str, list[list[str]]]] = (),
           rodape: str = "") -> bytes:
    """Título, cabeçalho da empresa, parágrafos (texto puro) e tabelas [(subtítulo, linhas)]."""
    buf = io.BytesIO()
    est = _estilos()
    corpo = []
    if cabecalho:
        corpo += [Paragraph(f"<b>{escape(cabecalho)}</b>", est["Normal"]), Spacer(1, 4 * mm)]
    corpo += [Paragraph(escape(titulo), est["Title"]), Spacer(1, 4 * mm)]
    for p in paragrafos:
        corpo.append(Paragraph(escape(p).replace("\n", "<br/>") or "&nbsp;", est["Normal"]))
        corpo.append(Spacer(1, 3 * mm))
    for subtitulo, linhas in tabelas:
        if subtitulo:
            corpo += [Spacer(1, 3 * mm), Paragraph(f"<b>{escape(subtitulo)}</b>", est["Normal"]), Spacer(1, 2 * mm)]
        if linhas:
            celulas = [[Paragraph(escape(str(c)), est["Normal"]) for c in linha] for linha in linhas]
            t = Table(celulas, repeatRows=1)
            t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                                   ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eeeeee")),
                                   ("VALIGN", (0, 0), (-1, -1), "TOP")]))
            corpo.append(t)

    def _rodape(canvas, doc):
        if rodape:
            canvas.saveState()
            canvas.setFont("Helvetica", 7)
            canvas.drawString(15 * mm, 10 * mm, rodape[:180])
            canvas.drawRightString(195 * mm, 10 * mm, f"Página {doc.page}")
            canvas.restoreState()

    SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=18 * mm,
                      bottomMargin=18 * mm, title=titulo[:120]).build(corpo, onFirstPage=_rodape, onLaterPages=_rodape)
    return buf.getvalue()
