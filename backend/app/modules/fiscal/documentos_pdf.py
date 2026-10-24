"""Documentos auxiliares em PDF (A4): DACTE, DAMDFE, DANFSe e DANFE da NF-e complementar.

Cabeçalho do emitente, dados do documento, código de barras da chave (Code 128C) e QR Code de consulta, mais as
seções de cada documento. A validade jurídica é do XML autorizado; o PDF acompanha a carga ou o serviço."""
import io
import json

from reportlab.graphics import renderPDF
from reportlab.graphics.barcode import code128
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas


class _Folha:
    def __init__(self, titulo: str, subtitulo: str):
        self.buf = io.BytesIO()
        self.c = canvas.Canvas(self.buf, pagesize=A4)
        self.w, self.h = A4
        self.y = self.h - 15 * mm
        self.c.setFont("Helvetica-Bold", 13)
        self.c.drawString(12 * mm, self.y, titulo)
        self.c.setFont("Helvetica", 8)
        self.c.drawRightString(self.w - 12 * mm, self.y, subtitulo)
        self.y -= 6 * mm

    def linha(self):
        self.c.line(12 * mm, self.y, self.w - 12 * mm, self.y)
        self.y -= 4 * mm

    def secao(self, nome: str):
        if self.y < 40 * mm:
            self.c.showPage()
            self.y = self.h - 15 * mm
        self.y -= 2 * mm
        self.c.setFont("Helvetica-Bold", 8.5)
        self.c.drawString(12 * mm, self.y, nome.upper())
        self.y -= 1.5 * mm
        self.linha()

    def campo(self, rotulo: str, valor, x_mm: float = 12, nova: bool = True):
        self.c.setFont("Helvetica", 6.5)
        self.c.drawString(x_mm * mm, self.y + 3.2 * mm, rotulo)
        self.c.setFont("Helvetica", 8.5)
        self.c.drawString(x_mm * mm, self.y, str(valor if valor is not None else "")[:95])
        if nova:
            self.y -= 8 * mm

    def texto(self, t: str, tam: float = 8):
        self.c.setFont("Helvetica", tam)
        largura = int((self.w - 24 * mm) / (tam * 0.5))
        for i in range(0, len(t), largura):
            if self.y < 20 * mm:
                self.c.showPage()
                self.y = self.h - 15 * mm
            self.c.drawString(12 * mm, self.y, t[i:i + largura])
            self.y -= tam * 1.4

    def chave(self, chave: str | None, qr: str | None):
        if chave:
            bc = code128.Code128(chave, barHeight=11 * mm, barWidth=0.27 * mm)
            bc.drawOn(self.c, 12 * mm, self.y - 11 * mm)
            self.c.setFont("Helvetica", 7.5)
            self.c.drawString(12 * mm, self.y - 15 * mm, " ".join(chave[i:i + 4] for i in range(0, len(chave), 4)))
        if qr:
            w = QrCodeWidget(qr)
            b = w.getBounds()
            lado = 26 * mm
            d = Drawing(lado, lado, transform=[lado / (b[2] - b[0]), 0, 0, lado / (b[3] - b[1]), 0, 0])
            d.add(w)
            renderPDF.draw(d, self.c, self.w - 12 * mm - lado, self.y - lado + 4 * mm)
        self.y -= 30 * mm

    def fim(self) -> bytes:
        self.c.setFont("Helvetica", 6.5)
        self.c.drawString(12 * mm, 10 * mm, "Documento auxiliar gerado pelo ERP. Consulte a autenticidade pela chave de acesso.")
        self.c.showPage()
        self.c.save()
        return self.buf.getvalue()


def _cabecalho(f: _Folha, filial):
    f.campo("EMITENTE", filial.razao_social, nova=False)
    f.campo("CNPJ", filial.cnpj, 130, nova=False)
    f.campo("IE", filial.inscricao_estadual or "", 165)
    f.campo("ENDEREÇO", f"{filial.logradouro or ''}, {filial.numero or ''} - {filial.bairro or ''} - {filial.cidade}/{filial.uf}")


def _situacao(doc) -> str:
    base = {"AUTORIZADO": "Autorizado", "CANCELADO": "CANCELADO", "ENCERRADO": "Encerrado", "REJEITADO": "REJEITADO",
            "RASCUNHO": "SEM VALOR FISCAL (não transmitido)"}.get(doc.estado, doc.estado)
    return f"{base}{' · protocolo ' + doc.protocolo if doc.protocolo else ''}"


def dacte(c, filial, remetente, destinatario) -> bytes:
    from app.modules.fiscal.documentos import qr_cte
    f = _Folha("DACTE", f"CT-e nº {c.numero} série {c.serie} · modal rodoviário")
    _cabecalho(f, filial)
    f.chave(c.chave, qr_cte(c.chave) if c.chave else None)
    f.campo("SITUAÇÃO", _situacao(c))
    f.secao("Prestação")
    f.campo("CFOP / NATUREZA", f"{c.cfop} - {c.natureza_operacao}")
    f.campo("INÍCIO", f"{c.municipio_inicio}/{c.uf_inicio}", nova=False)
    f.campo("FIM", f"{c.municipio_fim}/{c.uf_fim}", 80, nova=False)
    f.campo("RNTRC", c.rntrc, 140)
    f.secao("Remetente e destinatário")
    f.campo("REMETENTE", f"{remetente.nome} - {remetente.cpf_cnpj}")
    f.campo("DESTINATÁRIO", f"{destinatario.nome} - {destinatario.cpf_cnpj}")
    f.secao("Carga")
    f.campo("PRODUTO PREDOMINANTE", c.produto_predominante, nova=False)
    f.campo("VALOR DA CARGA", f"R$ {c.valor_carga:.2f}", 110, nova=False)
    f.campo("PESO (kg)", f"{c.peso_kg:.3f}", 160)
    for d in json.loads(c.documentos or "[]"):
        f.texto(f"NF-e {d['chave']}  valor {d.get('valor', '')}  peso {d.get('peso', '')}", 7.5)
    f.secao("Valores da prestação")
    for comp in json.loads(c.componentes or "[]"):
        f.texto(f"{comp['nome']}: R$ {float(comp['valor']):.2f}", 8)
    f.campo("TOTAL DA PRESTAÇÃO", f"R$ {c.valor_prestacao:.2f}", nova=False)
    f.campo("A RECEBER", f"R$ {c.valor_receber:.2f}", 80, nova=False)
    f.campo("ICMS", f"CST {c.cst_icms} {c.aliquota_icms}% R$ {c.valor_icms:.2f}", 140)
    return f.fim()


def damdfe(m, filial) -> bytes:
    from app.modules.fiscal.documentos import qr_mdfe
    f = _Folha("DAMDFE", f"MDF-e nº {m.numero} série {m.serie}")
    _cabecalho(f, filial)
    f.chave(m.chave, qr_mdfe(m.chave) if m.chave else None)
    f.campo("SITUAÇÃO", _situacao(m))
    f.secao("Trajeto")
    f.campo("UF CARREGAMENTO", m.uf_inicio, nova=False)
    f.campo("UF DESCARREGAMENTO", m.uf_fim, 60, nova=False)
    f.campo("PERCURSO", " > ".join(json.loads(m.percurso or "[]")) or "-", 120)
    f.campo("CARREGAMENTO", ", ".join(x["nome"] for x in json.loads(m.carregamento)))
    f.secao("Veículo e condutores")
    f.campo("PLACA", m.placa, nova=False)
    f.campo("UF", m.uf_veiculo, 50, nova=False)
    f.campo("RNTRC", m.rntrc or "-", 80, nova=False)
    f.campo("TARA (kg)", m.tara_kg, 130)
    for cnd in json.loads(m.condutores):
        f.texto(f"Condutor: {cnd['nome']} - CPF {cnd['cpf']}", 8)
    f.secao("Documentos")
    for d in json.loads(m.descarregamento):
        f.texto(f"Descarregamento em {d['nome']}:", 8)
        for ch in d.get("nfe", []):
            f.texto(f"   NF-e {ch}", 7.5)
        for ch in d.get("cte", []):
            f.texto(f"   CT-e {ch}", 7.5)
    f.campo("VALOR DA CARGA", f"R$ {m.valor_carga:.2f}", nova=False)
    f.campo("PESO (kg)", f"{m.peso_kg:.3f}", 80)
    return f.fim()


def danfse(n, filial, tomador) -> bytes:
    f = _Folha("DANFSe", f"NFS-e nº {n.numero_nfse or '-'} · DPS {n.serie}/{n.numero_dps}")
    _cabecalho(f, filial)
    if n.chave:
        f.chave(n.chave, f"https://www.nfse.gov.br/ConsultaPublica/?tpc=1&chave={n.chave}")
    f.campo("SITUAÇÃO", _situacao(n))
    f.secao("Tomador")
    f.campo("NOME / CPF-CNPJ", f"{tomador.nome} - {tomador.cpf_cnpj}")
    f.secao("Serviço")
    f.campo("CÓDIGO DE TRIBUTAÇÃO NACIONAL", n.codigo_tributacao_nacional, nova=False)
    f.campo("MUNICÍPIO DA PRESTAÇÃO", n.municipio_prestacao, 100, nova=False)
    f.campo("COMPETÊNCIA", f"{n.competencia:%m/%Y}", 160)
    f.texto(n.discriminacao, 8)
    f.secao("Valores")
    for rot, val in (("Valor do serviço", n.valor_servico), ("Deduções", n.deducoes),
                     ("Desconto incondicionado", n.desconto_incondicionado), ("Base do ISS", n.base_iss),
                     (f"ISS ({n.aliquota_iss}%){' retido' if n.iss_retido else ''}", n.valor_iss),
                     ("PIS retido", n.retencao_pis), ("COFINS retida", n.retencao_cofins), ("CSLL retida", n.retencao_csll),
                     ("IRRF retido", n.retencao_irrf), ("INSS retido", n.retencao_inss), ("VALOR LÍQUIDO", n.valor_liquido)):
        if val or rot in ("Valor do serviço", "VALOR LÍQUIDO", "Base do ISS"):
            f.texto(f"{rot}: R$ {val:.2f}", 8.5)
    return f.fim()


def danfe_complementar(c, filial, origem) -> bytes:
    f = _Folha("DANFE — NF-e COMPLEMENTAR", f"NF-e nº {c.numero} série {c.serie}")
    _cabecalho(f, filial)
    f.chave(c.chave, None)
    f.campo("SITUAÇÃO", _situacao(c))
    f.secao("Referência")
    f.campo("NF-E REFERENCIADA", c.chave_referenciada)
    f.campo("DESTINATÁRIO", f"{origem.parceiro_nome or '-'}")
    f.secao("Complemento")
    f.campo("TIPO", c.tipo, nova=False)
    f.campo("CFOP", c.cfop, 60, nova=False)
    f.campo("TOTAL", f"R$ {c.valor_total:.2f}", 110)
    for rot, val in (("Valor dos produtos", c.valor_produtos), ("BC ICMS", c.bc_icms), ("ICMS", c.valor_icms),
                     ("IPI", c.valor_ipi), ("ICMS-ST", c.valor_icms_st)):
        if val:
            f.texto(f"{rot}: R$ {val:.2f}", 8.5)
    f.texto(c.justificativa, 8)
    return f.fim()
