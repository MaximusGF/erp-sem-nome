"""Documentos fiscais recebidos: distribuição DF-e e manifestação do destinatário (ERP-0134, 0139, 0140).

- **Distribuição DF-e** (Ambiente Nacional, NFeDistribuicaoDFe): consulta por último NSU e grava os resumos e os
  XML completos (docZip = base64 de gzip). No modo SIMULADO da SEFAZ a consulta responde "nenhum documento".
- **Manifestação**: ciência (210210), confirmação (210200), desconhecimento (210220) e operação não realizada
  (210240, exige justificativa). Eventos conclusivos não se repetem; ciência não vem depois de conclusivo.
  Prazo de 180 dias da emissão para o conclusivo.
- Também entram pelo XML importado e pela chave digitada (resumo montado a partir da chave).
"""
import base64
import gzip
from datetime import date, datetime, timedelta
from decimal import Decimal

from lxml import etree
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.config import settings
from app.modules.core.models import Filial
from app.modules.fiscal import sefaz
from app.modules.fiscal.models import ControleNsu, DocumentoRecebido

NS = "http://www.portalfiscal.inf.br/nfe"
MANIFESTACOES = {
    "CIENCIA": ("210210", "Ciencia da Operacao"),
    "CONFIRMADA": ("210200", "Confirmacao da Operacao"),
    "DESCONHECIDA": ("210220", "Desconhecimento da Operacao"),
    "NAO_REALIZADA": ("210240", "Operacao nao Realizada"),
}
CONCLUSIVAS = {"CONFIRMADA", "DESCONHECIDA", "NAO_REALIZADA"}
PRAZO_CONCLUSIVO = timedelta(days=180)
AN = {"evento": {1: "https://www.nfe.fazenda.gov.br/NFeRecepcaoEvento4/NFeRecepcaoEvento4.asmx",
                 2: "https://hom1.nfe.fazenda.gov.br/NFeRecepcaoEvento4/NFeRecepcaoEvento4.asmx"},
      "distribuicao": {1: "https://www1.nfe.fazenda.gov.br/NFeDistribuicaoDFe/NFeDistribuicaoDFe.asmx",
                       2: "https://hom1.nfe.fazenda.gov.br/NFeDistribuicaoDFe/NFeDistribuicaoDFe.asmx"}}


def validar_chave(chave: str) -> str:
    chave = "".join(c for c in chave if c.isdigit())
    if len(chave) != 44:
        raise RegraNegocio("Chave de acesso com 44 dígitos")
    soma, peso = 0, 2
    for d in reversed(chave[:43]):
        soma += int(d) * peso
        peso = 2 if peso == 9 else peso + 1
    dv = 11 - soma % 11
    if (0 if dv >= 10 else dv) != int(chave[43]):
        raise RegraNegocio("Chave de acesso com dígito verificador inválido")
    if chave[20:22] != "55":
        raise RegraNegocio("Chave não é de NF-e (modelo 55)")
    return chave


def _texto(raiz, nome: str) -> str | None:
    el = raiz.find(f".//{{{NS}}}{nome}")
    return el.text if el is not None else None


def _data(texto: str | None) -> date | None:
    try:
        return datetime.fromisoformat(texto[:19]).date() if texto else None
    except ValueError:
        return None


def _guardar(db: Session, filial: Filial, chave: str, **campos) -> DocumentoRecebido:
    doc = db.scalar(select(DocumentoRecebido).where(DocumentoRecebido.filial_id == filial.id,
                                                    DocumentoRecebido.chave == chave))
    if doc is None:
        doc = DocumentoRecebido(filial_id=filial.id, chave=chave, cnpj_emitente=campos.get("cnpj_emitente") or chave[6:20])
        db.add(doc)
    for k, v in campos.items():
        if v is not None and (k != "xml" or not doc.xml):
            setattr(doc, k, v)
    db.flush()
    return doc


def registrar_xml(db: Session, filial: Filial, xml: str, origem: str = "XML", nsu: str | None = None,
                  movimento_id: int | None = None) -> DocumentoRecebido:
    raiz = etree.fromstring(xml.encode() if isinstance(xml, str) else xml)
    inf = raiz.find(f".//{{{NS}}}infNFe")
    if inf is None:
        raise RegraNegocio("XML não é uma NF-e")
    chave = validar_chave((inf.get("Id") or "")[3:])
    dest = raiz.find(f".//{{{NS}}}dest")
    if dest is not None and _texto(dest, "CNPJ") and _texto(dest, "CNPJ") != filial.cnpj:
        raise RegraNegocio("NF-e não é destinada a esta filial")
    emit = raiz.find(f".//{{{NS}}}emit")
    total = raiz.find(f".//{{{NS}}}ICMSTot")
    return _guardar(db, filial, chave, origem=origem, nsu=nsu, cnpj_emitente=_texto(emit, "CNPJ"),
                    nome_emitente=_texto(emit, "xNome"), ie_emitente=_texto(emit, "IE"),
                    data_emissao=_data(_texto(raiz, "dhEmi")),
                    valor=Decimal(_texto(total, "vNF")) if total is not None and _texto(total, "vNF") else None,
                    xml=xml if isinstance(xml, str) else xml.decode(), movimento_id=movimento_id)


def registrar_chave(db: Session, filial: Filial, chave: str) -> DocumentoRecebido:
    chave = validar_chave(chave)
    if chave[6:20] == filial.cnpj:
        raise RegraNegocio("Chave é de nota emitida pela própria filial")
    ano, mes = 2000 + int(chave[2:4]), int(chave[4:6])
    return _guardar(db, filial, chave, origem="MANUAL", cnpj_emitente=chave[6:20], data_emissao=date(ano, mes, 1))


# ---- distribuição DF-e ---------------------------------------------------------------------

def _pedido_distribuicao(filial: Filial, ult_nsu: str, ambiente: int) -> str:
    from app.common import CODIGO_UF
    return (f'<distDFeInt versao="1.01" xmlns="{NS}"><tpAmb>{ambiente}</tpAmb>'
            f'<cUFAutor>{CODIGO_UF.get(filial.uf, "13")}</cUFAutor><CNPJ>{filial.cnpj}</CNPJ>'
            f'<distNSU><ultNSU>{ult_nsu}</ultNSU></distNSU></distDFeInt>')


def _enviar_an(servico: str, corpo: str, ambiente: int, credencial) -> str:
    import httpx
    if servico == "distribuicao":
        envelope = ('<?xml version="1.0" encoding="utf-8"?><soap12:Envelope '
                    'xmlns:soap12="http://www.w3.org/2003/05/soap-envelope"><soap12:Body>'
                    '<nfeDistDFeInteresse xmlns="http://www.portalfiscal.inf.br/nfe/wsdl/NFeDistribuicaoDFe">'
                    f'<nfeDadosMsg>{corpo}</nfeDadosMsg></nfeDistDFeInteresse></soap12:Body></soap12:Envelope>')
    else:
        envelope = sefaz._soap("http://www.portalfiscal.inf.br/nfe/wsdl/NFeRecepcaoEvento4", corpo)
    pfx, senha = credencial
    with httpx.Client(verify=sefaz._contexto_tls(pfx, senha), timeout=settings.fiscal_timeout) as cli:
        r = cli.post(AN[servico][ambiente], content=envelope.encode("utf-8"),
                     headers={"Content-Type": "application/soap+xml; charset=utf-8"})
        r.raise_for_status()
        return r.text


def processar_distribuicao(db: Session, filial: Filial, resposta: str) -> dict:
    """Lê o retDistDFeInt: grava resumos (resNFe), notas completas (procNFe) e cancelamentos (resEvento)."""
    raiz = etree.fromstring(resposta.encode())
    ret = raiz if etree.QName(raiz).localname == "retDistDFeInt" else raiz.find(f".//{{{NS}}}retDistDFeInt")
    if ret is None:
        raise RegraNegocio("Resposta sem retDistDFeInt")
    cstat, motivo = _texto(ret, "cStat"), _texto(ret, "xMotivo")
    gravados = 0
    for doc in ret.iter(f"{{{NS}}}docZip"):
        conteudo = gzip.decompress(base64.b64decode(doc.text)).decode("utf-8")
        schema, nsu = doc.get("schema") or "", doc.get("NSU")
        x = etree.fromstring(conteudo.encode())
        if schema.startswith("procNFe"):
            registrar_xml(db, filial, conteudo, "DFE", nsu)
        elif schema.startswith("resNFe"):
            situacao = {"1": "AUTORIZADA", "2": "DENEGADA", "3": "CANCELADA"}.get(_texto(x, "cSitNFe") or "1")
            _guardar(db, filial, validar_chave(_texto(x, "chNFe")), origem="DFE", nsu=nsu,
                     cnpj_emitente=_texto(x, "CNPJ"), nome_emitente=_texto(x, "xNome"), ie_emitente=_texto(x, "IE"),
                     data_emissao=_data(_texto(x, "dhEmi")), valor=Decimal(_texto(x, "vNF") or "0"),
                     situacao_sefaz=situacao)
        elif schema.startswith("resEvento") and _texto(x, "tpEvento") == "110111":
            existente = db.scalar(select(DocumentoRecebido).where(DocumentoRecebido.filial_id == filial.id,
                                                                  DocumentoRecebido.chave == _texto(x, "chNFe")))
            if existente:
                existente.situacao_sefaz = "CANCELADA"
        else:
            continue
        gravados += 1
    controle = db.get(ControleNsu, filial.id) or ControleNsu(filial_id=filial.id)
    db.add(controle)
    controle.ultimo_nsu = _texto(ret, "ultNSU") or controle.ultimo_nsu
    controle.ultima_consulta, controle.ultimo_status = datetime.now(), f"{cstat} {motivo}"[:120]
    db.flush()
    return {"cstat": cstat, "motivo": motivo, "documentos": gravados, "ultimo_nsu": controle.ultimo_nsu,
            "max_nsu": _texto(ret, "maxNSU")}


def consultar_distribuicao(db: Session, filial: Filial, credencial=None) -> dict:
    controle = db.get(ControleNsu, filial.id)
    ult = controle.ultimo_nsu if controle else "000000000000000"
    ambiente = settings.fiscal_ambiente
    if settings.fiscal_sefaz_modo == "REAL":
        if credencial is None:
            raise RegraNegocio("Consulta ao Ambiente Nacional exige o certificado da filial")
        resposta = _enviar_an("distribuicao", _pedido_distribuicao(filial, ult, ambiente), ambiente, credencial)
    else:
        resposta = (f'<retDistDFeInt versao="1.01" xmlns="{NS}"><tpAmb>{ambiente}</tpAmb><verAplic>SIMULADO</verAplic>'
                    f'<cStat>137</cStat><xMotivo>Nenhum documento localizado (modo simulado)</xMotivo>'
                    f'<dhResp>{sefaz._agora_iso()}</dhResp><ultNSU>{ult}</ultNSU><maxNSU>{ult}</maxNSU></retDistDFeInt>')
    return processar_distribuicao(db, filial, resposta)


# ---- manifestação --------------------------------------------------------------------------

def montar_manifestacao(doc: DocumentoRecebido, filial: Filial, tipo: str, justificativa: str | None,
                        ambiente: int) -> tuple[str, str]:
    tp, descricao = MANIFESTACOES[tipo]
    ident = f"ID{tp}{doc.chave}01"
    just = f"<xJust>{justificativa}</xJust>" if tipo == "NAO_REALIZADA" else ""
    xml = (f'<evento versao="1.00" xmlns="{NS}"><infEvento Id="{ident}"><cOrgao>91</cOrgao><tpAmb>{ambiente}</tpAmb>'
           f'<CNPJ>{filial.cnpj}</CNPJ><chNFe>{doc.chave}</chNFe><dhEvento>{sefaz._agora_iso()}</dhEvento>'
           f'<tpEvento>{tp}</tpEvento><nSeqEvento>1</nSeqEvento><verEvento>1.00</verEvento>'
           f'<detEvento versao="1.00"><descEvento>{descricao}</descEvento>{just}</detEvento></infEvento></evento>')
    return xml, ident


def manifestar(db: Session, doc: DocumentoRecebido, filial: Filial, tipo: str, justificativa: str | None,
               assinar, credencial=None) -> DocumentoRecebido:
    if tipo not in MANIFESTACOES:
        raise RegraNegocio("Manifestação inválida")
    if doc.manifestacao in CONCLUSIVAS:
        raise RegraNegocio(f"Documento já tem manifestação conclusiva ({doc.manifestacao.lower()})")
    if tipo == "CIENCIA" and doc.manifestacao == "CIENCIA":
        raise RegraNegocio("Ciência já registrada")
    if tipo == "NAO_REALIZADA" and not (15 <= len((justificativa or "").strip()) <= 255):
        raise RegraNegocio("Operação não realizada exige justificativa de 15 a 255 caracteres")
    if tipo in CONCLUSIVAS and doc.data_emissao and date.today() - doc.data_emissao > PRAZO_CONCLUSIVO:
        raise RegraNegocio("Prazo de 180 dias para a manifestação conclusiva vencido")
    if doc.situacao_sefaz == "CANCELADA" and tipo == "CONFIRMADA":
        raise RegraNegocio("NF-e cancelada pelo emitente não pode ser confirmada")
    ambiente = settings.fiscal_ambiente
    xml, ident = montar_manifestacao(doc, filial, tipo, justificativa, ambiente)
    assinado = assinar(xml, ident)
    if settings.fiscal_sefaz_modo == "REAL":
        bruto = _enviar_an("evento", f'<envEvento versao="1.00" xmlns="{NS}"><idLote>1</idLote>'
                                     f'{sefaz._corpo(assinado)}</envEvento>', ambiente, credencial)
        ret = sefaz._retorno_evento(bruto)
    else:
        ret = sefaz.enviar_evento(assinado, filial.uf, ambiente)
    if ret.cstat not in sefaz.EVENTO_OK:
        raise RegraNegocio(f"SEFAZ recusou a manifestação: {ret.cstat} {ret.motivo}")
    doc.manifestacao, doc.data_manifestacao, doc.protocolo_manifestacao = tipo, datetime.now(), ret.protocolo
    doc.justificativa = justificativa if tipo == "NAO_REALIZADA" else None
    db.flush()
    return doc
