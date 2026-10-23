"""Comprovante de pagamento de uma ordem bancária liquidada (ERP-0131), em PDF.

Só sai para ordem liquidada ou conciliada: o comprovante é a prova do que o banco confirmou (protocolo,
autenticação, endToEndId do Pix), não do que o ERP pediu. A ordem que ainda está no banco não tem comprovante.
"""
import io

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.bancario.models import CONCILIADA, LIQUIDADA, LIQUIDADA_PARCIAL, ConvenioBancario, Favorecido, OrdemBancaria
from app.modules.core.models import Filial
from app.modules.financeiro.models import Titulo


def _doc(numero: str) -> str:
    n = "".join(c for c in numero or "" if c.isdigit())
    if len(n) == 14:
        return f"{n[:2]}.{n[2:5]}.{n[5:8]}/{n[8:12]}-{n[12:]}"
    if len(n) == 11:
        return f"{n[:3]}.{n[3:6]}.{n[6:9]}-{n[9:]}"
    return numero or ""


def _moeda(v) -> str:
    texto = f"{v:,.2f}"
    return "R$ " + texto.replace(",", "X").replace(".", ",").replace("X", ".")


def gerar(db: Session, ordem: OrdemBancaria) -> tuple[bytes, str]:
    if ordem.estado not in (LIQUIDADA, LIQUIDADA_PARCIAL, CONCILIADA):
        raise RegraNegocio(f"Ordem {ordem.estado.lower()}: comprovante só depois da liquidação confirmada pelo banco")
    conv = db.get(ConvenioBancario, ordem.convenio_id)
    fav = db.get(Favorecido, ordem.favorecido_id)
    pagador = db.get(Filial, conv.filial_id)
    titulo = db.get(Titulo, ordem.titulo_id) if ordem.titulo_id else None

    estilos = getSampleStyleSheet()
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=18 * mm,
                            bottomMargin=18 * mm, title=f"Comprovante {ordem.seu_numero}")
    if ordem.meio == "PIX" and fav.chave_pix:
        destino = f"Chave Pix ({fav.tipo_chave_pix or 'chave'}): {fav.chave_pix}"
    else:
        destino = (f"Banco {fav.codigo_banco or '-'} · Agência {fav.agencia or '-'}{'-' + fav.agencia_dv if fav.agencia_dv else ''}"
                   f" · Conta {fav.conta or '-'}{'-' + fav.conta_dv if fav.conta_dv else ''} ({fav.tipo_conta.lower()})")
    linhas = [
        ["Pagador", f"{pagador.razao_social} — CNPJ {_doc(pagador.cnpj)}"],
        ["Conta debitada", f"Banco {conv.codigo_banco} · Agência {conv.agencia} · Conta {conv.conta}"],
        ["Favorecido", f"{fav.nome} — {_doc(fav.cpf_cnpj)}"],
        ["Destino", destino],
        ["Forma", ordem.meio],
        ["Valor pago", _moeda(ordem.valor_efetivado or ordem.valor)],
        ["Data do pagamento", ordem.data_liquidacao.strftime("%d/%m/%Y") if ordem.data_liquidacao else "-"],
        ["Identificação no arquivo", ordem.seu_numero],
        ["Protocolo / autenticação", ordem.protocolo_banco or "-"],
    ]
    if ordem.e2e_id:
        linhas.append(["EndToEndId (Pix)", ordem.e2e_id])
    if ordem.linha_digitavel:
        linhas.append(["Linha digitável", ordem.linha_digitavel])
    if titulo:
        linhas.append(["Título quitado", f"{titulo.prefixo}{titulo.numero}/{titulo.parcela} — venc. "
                                         f"{titulo.vencimento:%d/%m/%Y}"])
    tabela = Table([[Paragraph(f"<b>{a}</b>", estilos["Normal"]), Paragraph(str(b), estilos["Normal"])]
                    for a, b in linhas], colWidths=[50 * mm, 124 * mm])
    tabela.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                                ("BACKGROUND", (0, 0), (0, -1), colors.whitesmoke),
                                ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    doc.build([
        Paragraph("Comprovante de pagamento", estilos["Title"]),
        Paragraph(f"Ordem bancária {ordem.id} · situação {ordem.estado}", estilos["Normal"]),
        Spacer(1, 8 * mm), tabela, Spacer(1, 8 * mm),
        Paragraph("Emitido pelo ERP a partir da confirmação de liquidação recebida do banco (retorno, consulta ou "
                  "evidência registrada). Não substitui o comprovante oficial do banco quando este for exigido.",
                  estilos["Italic"]),
    ])
    return buffer.getvalue(), f"comprovante-{ordem.seu_numero}.pdf"
