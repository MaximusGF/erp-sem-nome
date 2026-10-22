"""DANFE — Documento Auxiliar da NF-e (representação impressa, retrato).

Segue o leiaute do Manual de Orientação do Contribuinte: canhoto de recebimento, bloco do emitente
com a chave de acesso, destinatário, duplicatas, cálculo do imposto, transporte, itens e dados
adicionais. Em homologação sai com a tarja "SEM VALOR FISCAL"; sem protocolo, com a tarja de
"NF-E NAO AUTORIZADA".
"""
import io
from decimal import Decimal

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

PEQ = ParagraphStyle("peq", fontName="Helvetica", fontSize=6, leading=7)
PEQ_B = ParagraphStyle("peqb", fontName="Helvetica-Bold", fontSize=6, leading=7)
MED = ParagraphStyle("med", fontName="Helvetica", fontSize=7.5, leading=9)
TIT = ParagraphStyle("tit", fontName="Helvetica-Bold", fontSize=11, leading=13, alignment=1)
CENTRO = ParagraphStyle("centro", fontName="Helvetica", fontSize=6, leading=7, alignment=1)


def _d(v) -> str:
    texto = f"{Decimal(v or 0):,.2f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


def _q(v, casas=4) -> str:
    texto = f"{Decimal(v or 0):,.{casas}f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


def _doc(valor: str | None) -> str:
    v = valor or ""
    if len(v) == 14:
        return f"{v[:2]}.{v[2:5]}.{v[5:8]}/{v[8:12]}-{v[12:]}"
    if len(v) == 11:
        return f"{v[:3]}.{v[3:6]}.{v[6:9]}-{v[9:]}"
    return v


def _chave_formatada(chave: str) -> str:
    return " ".join(chave[i:i + 4] for i in range(0, len(chave), 4))


def _campo(rotulo: str, valor: str, estilo=MED) -> list:
    return [Paragraph(rotulo, PEQ), Paragraph(valor or "", estilo)]


def _bloco(linhas: list[list], larguras: list[float], extra_estilo=None) -> Table:
    t = Table(linhas, colWidths=larguras)
    estilo = [("GRID", (0, 0), (-1, -1), 0.4, colors.black),
              ("VALIGN", (0, 0), (-1, -1), "TOP"),
              ("LEFTPADDING", (0, 0), (-1, -1), 2), ("RIGHTPADDING", (0, 0), (-1, -1), 2),
              ("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]
    t.setStyle(TableStyle(estilo + (extra_estilo or [])))
    return t


def gerar(mov, filial, eventos_cce: list | None = None) -> bytes:
    """Monta o PDF do DANFE de um movimento com NF-e. Devolve os bytes."""
    buf = io.BytesIO()
    largura_util = A4[0] - 20 * mm
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=10 * mm, rightMargin=10 * mm,
                            topMargin=8 * mm, bottomMargin=8 * mm,
                            title=f"DANFE {mov.numero}", author=filial.razao_social)
    hist = []
    autorizada = mov.status_nfe == "AUTORIZADA"
    cancelada = mov.status_nfe == "CANCELADA"
    homologacao = (mov.xml_autorizado or mov.xml_nfe or "").find("<tpAmb>2</tpAmb>") >= 0

    # ---- Canhoto de recebimento
    recebimento = (f"RECEBEMOS DE {filial.razao_social} OS PRODUTOS CONSTANTES DA NOTA FISCAL "
                   f"INDICADA AO LADO")
    hist.append(_bloco([[Paragraph(recebimento, PEQ),
                         Paragraph("DATA DE RECEBIMENTO", PEQ),
                         Paragraph("IDENTIFICACAO E ASSINATURA DO RECEBEDOR", PEQ),
                         Paragraph(f"<b>NF-e</b><br/>Nº {mov.numero}<br/>SÉRIE {mov.serie}", CENTRO)]],
                       [largura_util * 0.50, largura_util * 0.14, largura_util * 0.22, largura_util * 0.14]))
    hist.append(Spacer(1, 2 * mm))

    # ---- Identificação do emitente + chave de acesso
    tarjas = []
    if homologacao:
        tarjas.append("AMBIENTE DE HOMOLOGACAO - SEM VALOR FISCAL")
    if cancelada:
        tarjas.append("NF-E CANCELADA")
    elif not autorizada:
        tarjas.append("NF-E NAO AUTORIZADA - SEM VALOR FISCAL")
    tarja = Paragraph(f"<b>{' / '.join(tarjas)}</b>", CENTRO) if tarjas else Paragraph("", CENTRO)

    emitente = (f"<b>{filial.razao_social}</b><br/>{filial.logradouro or ''}, {filial.numero or 'S/N'} - "
                f"{filial.bairro or ''}<br/>{filial.cidade or ''} - {filial.uf} - CEP {filial.cep or ''}<br/>"
                f"CNPJ {_doc(filial.cnpj)} - IE {filial.inscricao_estadual or 'ISENTO'}")
    danfe_box = (f"<b>DANFE</b><br/>Documento Auxiliar da<br/>Nota Fiscal Eletronica<br/><br/>"
                 f"0 - ENTRADA<br/>1 - SAIDA<br/><br/><b>Nº {mov.numero}</b><br/><b>SÉRIE {mov.serie}</b>")
    chave_box = [Paragraph("CHAVE DE ACESSO", PEQ),
                 Paragraph(f"<b>{_chave_formatada(mov.chave_acesso or '')}</b>", MED),
                 Paragraph("Consulta de autenticidade no portal nacional da NF-e "
                           "www.nfe.fazenda.gov.br/portal ou no site da Sefaz autorizadora", PEQ)]
    protocolo = (f"Protocolo de autorização: {mov.protocolo_nfe} - "
                 f"{mov.data_autorizacao:%d/%m/%Y %H:%M:%S}") if autorizada and mov.data_autorizacao else \
        (mov.motivo_nfe or "Documento ainda não transmitido à SEFAZ")
    hist.append(_bloco([[Paragraph(emitente, MED), Paragraph(danfe_box, CENTRO),
                         [tarja, *chave_box, Paragraph(protocolo, PEQ)]]],
                       [largura_util * 0.40, largura_util * 0.17, largura_util * 0.43]))

    # ---- Natureza da operação / inscrições
    hist.append(_bloco([[*_campo("NATUREZA DA OPERACAO", mov.tipo.natureza_operacao or mov.tipo.descricao)],
                        ],
                       [largura_util * 0.25, largura_util * 0.75]))
    hist.append(_bloco([_campo("INSCRICAO ESTADUAL", filial.inscricao_estadual or "ISENTO")
                        + _campo("INSC. ESTADUAL DO SUBST. TRIBUTARIO", "")
                        + _campo("CNPJ", _doc(filial.cnpj))],
                       [largura_util * 0.16, largura_util * 0.17, largura_util * 0.17,
                        largura_util * 0.17, largura_util * 0.16, largura_util * 0.17]))

    # ---- Destinatário
    p = mov.parceiro
    hist.append(Paragraph("<b>DESTINATARIO / REMETENTE</b>", PEQ_B))
    if p is not None:
        hist.append(_bloco([_campo("NOME / RAZAO SOCIAL", p.nome) + _campo("CNPJ / CPF", _doc(p.cpf_cnpj))
                            + _campo("DATA DA EMISSAO", f"{mov.data_emissao:%d/%m/%Y}")],
                           [largura_util * 0.20, largura_util * 0.30, largura_util * 0.12,
                            largura_util * 0.14, largura_util * 0.12, largura_util * 0.12]))
        hist.append(_bloco([_campo("ENDERECO", f"{p.logradouro or ''}, {p.numero or 'S/N'}")
                            + _campo("BAIRRO", p.bairro or "")
                            + _campo("CEP", p.cep or "")],
                           [largura_util * 0.12, largura_util * 0.38, largura_util * 0.10,
                            largura_util * 0.18, largura_util * 0.08, largura_util * 0.14]))
        hist.append(_bloco([_campo("MUNICIPIO", p.cidade or "") + _campo("UF", p.uf or "")
                            + _campo("INSCRICAO ESTADUAL", p.inscricao_estadual or "ISENTO")
                            + _campo("DATA DA SAIDA/ENTRADA", f"{mov.data_entrada_saida:%d/%m/%Y}")],
                           [largura_util * 0.12, largura_util * 0.26, largura_util * 0.04, largura_util * 0.06,
                            largura_util * 0.14, largura_util * 0.16, largura_util * 0.12, largura_util * 0.10]))

    # ---- Duplicatas
    if getattr(mov, "condicao_pagamento", None) and not mov.tipo.devolucao:
        from app.common import dividir
        vencs = mov.condicao_pagamento.vencimentos(mov.data_emissao)
        parcelas = list(zip(vencs, dividir(mov.valor_total, len(vencs))))
        if parcelas:
            hist.append(Paragraph("<b>FATURA / DUPLICATAS</b>", PEQ_B))
            celulas, larguras = [], []
            for n, (venc, valor) in enumerate(parcelas[:6], start=1):
                celulas += [Paragraph(f"<b>{n:03d}</b><br/>{venc:%d/%m/%Y}<br/>R$ {_d(valor)}", PEQ)]
                larguras.append(largura_util / min(len(parcelas), 6))
            hist.append(_bloco([celulas], larguras))

    # ---- Cálculo do imposto
    hist.append(Paragraph("<b>CALCULO DO IMPOSTO</b>", PEQ_B))
    l6 = [largura_util / 6] * 6
    hist.append(_bloco([_campo("BASE DE CALCULO DO ICMS", _d(mov.bc_icms))
                        + _campo("VALOR DO ICMS", _d(mov.valor_icms))
                        + _campo("BASE DE CALCULO DO ICMS ST", _d(mov.bc_icms_st))], l6))
    hist.append(_bloco([_campo("VALOR DO ICMS SUBSTITUICAO", _d(mov.valor_icms_st))
                        + _campo("VALOR TOTAL DOS PRODUTOS", _d(mov.valor_produtos))
                        + _campo("VALOR DO FRETE", _d(mov.valor_frete))], l6))
    hist.append(_bloco([_campo("VALOR DO SEGURO", _d(mov.valor_seguro))
                        + _campo("DESCONTO", _d(mov.valor_desconto))
                        + _campo("OUTRAS DESPESAS", _d(mov.valor_outras))], l6))
    hist.append(_bloco([_campo("VALOR DO IPI", _d(mov.valor_ipi))
                        + _campo("VALOR DO PIS", _d(mov.valor_pis))
                        + _campo("VALOR TOTAL DA NOTA", _d(mov.valor_total), PEQ_B)], l6))

    # ---- Transporte
    hist.append(Paragraph("<b>TRANSPORTADOR / VOLUMES TRANSPORTADOS</b>", PEQ_B))
    frete = {0: "0-EMITENTE", 1: "1-DESTINATARIO", 2: "2-TERCEIROS", 3: "3-PROPRIO REMETENTE",
             4: "4-PROPRIO DESTINATARIO", 9: "9-SEM FRETE"}.get(mov.modalidade_frete, "9-SEM FRETE")
    hist.append(_bloco([_campo("FRETE POR CONTA", frete) + _campo("PLACA DO VEICULO", "")
                        + _campo("UF", "")], [largura_util * 0.14, largura_util * 0.20, largura_util * 0.14,
                                              largura_util * 0.20, largura_util * 0.06, largura_util * 0.26]))

    # ---- Itens
    hist.append(Paragraph("<b>DADOS DOS PRODUTOS / SERVICOS</b>", PEQ_B))
    cab = ["CODIGO", "DESCRICAO", "NCM/SH", "CST", "CFOP", "UN", "QUANT", "VL UNIT", "VL TOTAL",
           "BC ICMS", "VL ICMS", "VL IPI", "%ICMS", "%IPI"]
    linhas = [[Paragraph(f"<b>{c}</b>", PEQ) for c in cab]]
    for it in mov.itens:
        prod = it.produto
        linhas.append([
            Paragraph(prod.codigo, PEQ), Paragraph(prod.descricao, PEQ), Paragraph(prod.ncm or "", PEQ),
            Paragraph(it.cst_icms or "", PEQ), Paragraph(it.cfop or "", PEQ), Paragraph(prod.unidade, PEQ),
            Paragraph(_q(it.quantidade), PEQ), Paragraph(_q(it.preco_unitario), PEQ),
            Paragraph(_d(it.valor_bruto), PEQ), Paragraph(_d(it.bc_icms), PEQ), Paragraph(_d(it.valor_icms), PEQ),
            Paragraph(_d(it.valor_ipi), PEQ), Paragraph(_q(it.aliq_icms, 2), PEQ), Paragraph(_q(it.aliq_ipi, 2), PEQ),
        ])
    pesos = [0.07, 0.22, 0.07, 0.03, 0.04, 0.03, 0.07, 0.07, 0.08, 0.08, 0.07, 0.06, 0.055, 0.045]
    tabela_itens = Table(linhas, colWidths=[largura_util * p for p in pesos], repeatRows=1)
    tabela_itens.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, colors.black), ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EBE9E1")),
        ("ALIGN", (6, 1), (-1, -1), "RIGHT"),
        ("LEFTPADDING", (0, 0), (-1, -1), 1.5), ("RIGHTPADDING", (0, 0), (-1, -1), 1.5),
        ("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))
    hist.append(tabela_itens)

    # ---- Dados adicionais (inclui as cartas de correção registradas)
    adicionais = []
    if mov.observacao:
        adicionais.append(mov.observacao)
    if mov.valor_difal or mov.valor_fcp_destino:
        adicionais.append(f"ICMS DIFAL R$ {_d(mov.valor_difal)} - FCP R$ {_d(mov.valor_fcp_destino)}")
    for ev in (eventos_cce or []):
        adicionais.append(f"CARTA DE CORRECAO {ev.sequencia:02d} ({ev.protocolo}): {ev.justificativa}")
    if cancelada and mov.protocolo_cancelamento:
        adicionais.append(f"CANCELAMENTO HOMOLOGADO - PROTOCOLO {mov.protocolo_cancelamento}")
    hist.append(Paragraph("<b>DADOS ADICIONAIS</b>", PEQ_B))
    hist.append(_bloco([[Paragraph(" | ".join(adicionais)[:3000], PEQ),
                         Paragraph("RESERVADO AO FISCO", PEQ)]],
                       [largura_util * 0.70, largura_util * 0.30]))

    doc.build(hist)
    return buf.getvalue()
