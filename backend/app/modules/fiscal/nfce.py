"""NFC-e (modelo 65, ERP-0135): venda do PDV, QR Code, contingência off-line e DANFE NFC-e de 80 mm.

O XML é o mesmo gerador da NF-e (`fiscal.nfe.gerar_xml`, que trata o modelo 65). Depois da assinatura entra o
grupo `infNFeSupl` (QR Code e URL de consulta) entre a infNFe e a Signature, como o leiaute exige.

QR Code:
- versão 2 (com CSC): p = chave|2|tpAmb|cIdToken|hash, com hash = SHA-1(chave|2|tpAmb|cIdToken + CSC);
  em contingência off-line, p = chave|2|tpAmb|dia|vNF|digVal|cIdToken|hash.
- versão 3 (NT 2025.001, emissão on-line): p = chave|3|tpAmb, sem CSC.
"""
import base64
import hashlib
import io
from datetime import datetime
from decimal import Decimal

from lxml import etree
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio, q
from app.modules.fiscal.documentos_models import ConfigNFCe, PagamentoNFCe, VendaNFCe

NS = "http://www.portalfiscal.inf.br/nfe"
NS_DS = "http://www.w3.org/2000/09/xmldsig#"
FORMAS = {"01": "Dinheiro", "02": "Cheque", "03": "Cartão de crédito", "04": "Cartão de débito", "05": "Crédito loja",
          "10": "Vale alimentação", "11": "Vale refeição", "15": "Boleto", "16": "Depósito", "17": "Pix",
          "18": "Transferência", "99": "Outros"}
FORMA_FINANCEIRO = {"01": "DINHEIRO", "02": "CHEQUE", "03": "CARTAO", "04": "CARTAO", "17": "PIX", "15": "BOLETO",
                    "18": "TED", "16": "TED"}
# URLs padrão do Amazonas (consulta pública por QR e por chave)
URL_QR_AM = {2: "https://sistemas.sefaz.am.gov.br/nfceweb-hom/consultarNFCe.jsp",
             1: "https://sistemas.sefaz.am.gov.br/nfceweb/consultarNFCe.jsp"}
URL_CONSULTA_AM = "www.sefaz.am.gov.br/nfce/consulta"


def config(db: Session, filial_id: int) -> ConfigNFCe:
    cfg = db.scalar(select(ConfigNFCe).where(ConfigNFCe.filial_id == filial_id))
    if cfg is None:
        raise RegraNegocio("Configure a NFC-e da filial (CSC, tipo de movimento, caixa e consumidor)")
    return cfg


def _csc(cfg: ConfigNFCe) -> str:
    from app.modules.fiscal.certificados import decifrar
    return decifrar(cfg.csc).decode()


def parametro_qr(cfg: ConfigNFCe, chave: str, ambiente: int, *, offline: bool = False, dia: int | None = None,
                 valor: Decimal | None = None, digest_b64: str | None = None) -> str:
    if cfg.versao_qrcode == "3" and not offline:
        return f"{chave}|3|{ambiente}"
    cid = str(int(cfg.csc_id))
    if offline:
        # claude-2 — digVal = o DigestValue em base64 (28 caracteres) convertido para hexadecimal, 56 dígitos, como
        # pede o padrão do esquema oficial (PL_010_V1); antes ia o resumo bruto (40) e a SEFAZ rejeitaria a nota
        dig_hex = (digest_b64 or "").encode().hex() if digest_b64 else ""
        corpo = f"{chave}|2|{ambiente}|{dia:02d}|{q(valor):.2f}|{dig_hex}|{cid}"
    else:
        corpo = f"{chave}|2|{ambiente}|{cid}"
    return f"{corpo}|{hashlib.sha1((corpo + _csc(cfg)).encode()).hexdigest().upper()}"


def inserir_suplemento(db: Session, filial, mov, xml_assinado: str, ambiente: int) -> str:
    """Põe o infNFeSupl (qrCode + urlChave) entre a infNFe e a Signature."""
    cfg = config(db, filial.id)
    raiz = etree.fromstring(xml_assinado.encode())
    nfe = raiz if etree.QName(raiz).localname == "NFe" else raiz.find(f".//{{{NS}}}NFe")
    inf = nfe.find(f"{{{NS}}}infNFe")
    antigo = nfe.find(f"{{{NS}}}infNFeSupl")
    if antigo is not None:
        nfe.remove(antigo)
    offline = mov.chave_acesso[34] == "9"
    digest = raiz.findtext(f".//{{{NS_DS}}}DigestValue")
    emissao = mov.data_emissao
    p = parametro_qr(cfg, mov.chave_acesso, ambiente, offline=offline, dia=emissao.day, valor=mov.valor_total,
                     digest_b64=digest)
    supl = etree.Element(f"{{{NS}}}infNFeSupl")
    etree.SubElement(supl, f"{{{NS}}}qrCode").text = f"{cfg.url_qrcode}?p={p}"
    etree.SubElement(supl, f"{{{NS}}}urlChave").text = cfg.url_consulta
    nfe.insert(list(nfe).index(inf) + 1, supl)
    return etree.tostring(raiz, encoding="unicode")


def qr_do_xml(xml: str | None) -> str | None:
    if not xml:
        return None
    raiz = etree.fromstring(xml.encode())
    return raiz.findtext(f".//{{{NS}}}qrCode")


def vender(db: Session, filial, *, pdv: str, cpf: str | None, nome: str | None, itens: list[dict],
           pagamentos: list[dict], contingencia: bool, justificativa: str | None, usuario_id: int | None):
    """Venda do PDV: gera o movimento do tipo NFC-e (estoque, financeiro, impostos e XML), registra os pagamentos,
    baixa o título no caixa e, em contingência, refaz a chave com tpEmis 9 para emitir sem a SEFAZ."""
    from app.modules.financeiro import service as financeiro
    from app.modules.financeiro.models import PENDENTES, Titulo
    from app.modules.financeiro.schemas import BaixaIn
    from app.modules.fiscal import nfe
    from app.modules.movimentos import service as movimentos
    from app.modules.movimentos.schemas import ItemIn, MovimentoIn
    from app.config import settings
    cfg = config(db, filial.id)
    if not itens:
        raise RegraNegocio("Venda sem itens")
    if not pagamentos:
        raise RegraNegocio("Informe a forma de pagamento")
    if contingencia and len((justificativa or "").strip()) < 15:
        raise RegraNegocio("Contingência exige justificativa (mínimo 15 caracteres)")
    doc = None
    if cpf:
        from app.common import cnpj_valido, cpf_valido
        doc = "".join(c for c in cpf if c.isdigit())
        if not ((len(doc) == 11 and cpf_valido(doc)) or (len(doc) == 14 and cnpj_valido(doc))):
            raise RegraNegocio("CPF/CNPJ do consumidor inválido")
    # o movimento fica no consumidor genérico; o consumidor identificado vai só no XML (CPF e nome)
    mov = movimentos.salvar(db, filial, MovimentoIn(
        tipo_id=cfg.tipo_movimento_id, parceiro_id=cfg.parceiro_consumidor_id, condicao_pagamento_id=cfg.condicao_id,
        observacao=f"PDV {pdv}"[:2000], itens=[ItemIn(**i) for i in itens]))
    total_pago = q(sum((Decimal(str(p["valor"])) for p in pagamentos), Decimal(0)))
    if total_pago < mov.valor_total:
        raise RegraNegocio(f"Pagamento ({total_pago}) menor que o total da venda ({mov.valor_total})")
    troco = q(total_pago - mov.valor_total)
    if troco and not any(p["forma"] == "01" for p in pagamentos):
        raise RegraNegocio("Troco só em pagamento com dinheiro")
    agora = datetime.now()
    db.add(VendaNFCe(movimento_id=mov.id, pdv=pdv[:20], cpf_cnpj=doc, nome=(nome or None) and nome[:150],
                     contingencia=contingencia, justificativa_contingencia=justificativa if contingencia else None,
                     contingencia_em=agora if contingencia else None))
    primeiro_dinheiro = next((i for i, x in enumerate(pagamentos) if x["forma"] == "01"), None)
    for n, p in enumerate(pagamentos):
        db.add(PagamentoNFCe(movimento_id=mov.id, forma=p["forma"], valor=q(Decimal(str(p["valor"]))),
                             troco=troco if n == primeiro_dinheiro else 0,
                             bandeira=p.get("bandeira"), autorizacao=p.get("autorizacao")))
    db.flush()
    mov = movimentos.concluir(db, filial, mov)
    if contingencia:
        mov.chave_acesso = nfe.montar_chave(filial.uf, agora, filial.cnpj, "65", mov.serie, mov.numero, tp_emis=9)
        mov.xml_nfe = nfe.gerar_xml(mov, filial, mov.chave_acesso, ambiente=settings.fiscal_ambiente)
        mov.status_nfe = "CONTINGENCIA"
    # recebimento no caixa: o PDV já recebeu
    for t in db.scalars(select(Titulo).where(Titulo.origem == "MOVIMENTO", Titulo.origem_id == mov.id,
                                             Titulo.status.in_(PENDENTES))):
        restante = t.saldo
        for n, p in enumerate(pagamentos):
            if restante <= 0:
                break
            valor = min(q(Decimal(str(p["valor"]))) - (troco if n == primeiro_dinheiro else 0), restante)
            if valor <= 0:
                continue
            financeiro.baixar(db, t, BaixaIn(conta_bancaria_id=cfg.conta_caixa_id, data=mov.data_emissao, valor=valor,
                                             forma_pagamento=FORMA_FINANCEIRO.get(p["forma"], "OUTROS"),
                                             numero_documento=p.get("autorizacao"),
                                             historico=f"NFC-e {mov.numero} PDV {pdv} — {FORMAS.get(p['forma'], p['forma'])}"),
                              usuario_id)
            restante -= valor
    db.flush()
    return mov


def danfe(mov, filial, xml: str | None) -> bytes:
    """DANFE NFC-e em bobina de 80 mm: emitente, itens, totais, pagamentos, chave, consumidor e QR Code."""
    from reportlab.graphics import renderPDF
    from reportlab.graphics.barcode.qr import QrCodeWidget
    from reportlab.graphics.shapes import Drawing
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas
    largura = 80 * mm
    linhas = 40 + len(mov.itens) * 2
    altura = max(160, linhas * 4.2) * mm
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(largura, altura))
    y = altura - 6 * mm

    def txt(t, tam=7, negrito=False, centro=False):
        nonlocal y
        c.setFont("Helvetica-Bold" if negrito else "Helvetica", tam)
        if centro:
            c.drawCentredString(largura / 2, y, t[:60])
        else:
            c.drawString(3 * mm, y, t[:62])
        y -= (tam + 2.2)

    txt(filial.razao_social, 8, True, True)
    txt(f"CNPJ {filial.cnpj}  IE {filial.inscricao_estadual or ''}", 6.5, centro=True)
    txt(f"{filial.logradouro or ''}, {filial.numero or ''} - {filial.cidade}/{filial.uf}", 6.5, centro=True)
    txt("Documento Auxiliar da Nota Fiscal de Consumidor Eletrônica", 6.5, True, True)
    if mov.chave_acesso and mov.chave_acesso[34] == "9":
        txt("EMITIDA EM CONTINGÊNCIA — pendente de autorização", 6.5, True, True)
    txt("-" * 70, 6)
    txt("Código  Descrição          Qtde  Un   Vl.Unit   Vl.Total", 6)
    for it in mov.itens:
        txt(f"{it.produto.codigo}  {it.produto.descricao[:28]}", 6.5)
        txt(f"        {it.quantidade.normalize()} {it.produto.unidade} x {it.preco_unitario:.2f} = {it.valor_bruto:.2f}", 6.5)
    txt("-" * 70, 6)
    txt(f"Qtde. total de itens: {len(mov.itens)}", 7)
    txt(f"Valor total R$ {mov.valor_total:.2f}", 8, True)
    if mov.valor_desconto:
        txt(f"Descontos R$ {mov.valor_desconto:.2f}", 7)
    from sqlalchemy.orm import object_session
    db = object_session(mov)
    pags = db.scalars(select(PagamentoNFCe).where(PagamentoNFCe.movimento_id == mov.id)).all() if db else []
    txt("FORMA DE PAGAMENTO             VALOR PAGO R$", 6.5, True)
    for p in pags:
        txt(f"{FORMAS.get(p.forma, p.forma):<30} {p.valor:.2f}", 6.5)
    troco = sum((p.troco for p in pags), Decimal(0))
    if troco:
        txt(f"Troco R$ {troco:.2f}", 7)
    # claude-2 — 11/12/2026: o valor da Lei 12.741 é o aproximado do IBPT gravado na nota (vTotTrib do total), não a
    # soma de ICMS+PIS+COFINS; sem tabela do IBPT, a linha não sai
    import re as _re  # claude-2
    _aprox = _re.findall(r"<vTotTrib>([\d.]+)</vTotTrib>", xml or "")  # claude-2
    if _aprox:  # claude-2
        txt(f"Tributos aproximados (Lei 12.741/2012, fonte IBPT): R$ {Decimal(_aprox[-1]):.2f}", 6)  # claude-2
    txt("-" * 70, 6)
    txt(f"NFC-e nº {mov.numero}  Série {mov.serie}  {mov.data_emissao:%d/%m/%Y}", 7, True, True)
    txt("Consulte pela Chave de Acesso em", 6.5, centro=True)
    from app.modules.fiscal.documentos_models import ConfigNFCe as Cfg
    cfg = db.scalar(select(Cfg).where(Cfg.filial_id == filial.id)) if db else None
    txt(cfg.url_consulta if cfg else URL_CONSULTA_AM, 6.5, centro=True)
    chave = mov.chave_acesso or ""
    txt(" ".join(chave[i:i + 4] for i in range(0, 44, 4)), 6.5, True, True)
    venda = db.scalar(select(VendaNFCe).where(VendaNFCe.movimento_id == mov.id)) if db else None
    if venda and venda.cpf_cnpj:
        txt(f"CONSUMIDOR - CPF/CNPJ {venda.cpf_cnpj}  {(venda.nome or '')[:30]}", 6.5, centro=True)
    else:
        txt("CONSUMIDOR NÃO IDENTIFICADO", 6.5, centro=True)
    if mov.protocolo_nfe:
        txt(f"Protocolo de autorização {mov.protocolo_nfe}", 6.5, centro=True)
    qr = qr_do_xml(xml)
    if qr:
        w = QrCodeWidget(qr)
        b = w.getBounds()
        lado = 32 * mm
        d = Drawing(lado, lado, transform=[lado / (b[2] - b[0]), 0, 0, lado / (b[3] - b[1]), 0, 0])
        d.add(w)
        y -= lado
        renderPDF.draw(d, c, (largura - lado) / 2, y)
    c.showPage()
    c.save()
    return buf.getvalue()
