"""Comunicação com os webservices da SEFAZ (NF-e 4.00).

Dois modos (config FISCAL_SEFAZ_MODO):
  - REAL: monta o envelope SOAP 1.2, abre TLS mútuo com o certificado A1 da filial e envia ao
          autorizador da UF (AM usa o próprio: services2/services/...). Mesma abordagem do
          sistema de emissão de notas do grupo.
  - SIMULADO (padrão): assina de verdade, mas devolve a autorização/evento localmente (cStat 100,
          protocolo gerado), para operar sem conectividade/liberação de homologação.

O retorno é sempre normalizado em `Retorno` (cStat, xMotivo, protocolo, chave, dh e o XML do
protocolo/evento), não importa o modo.
"""
import secrets
import ssl
import tempfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from lxml import etree

from app.common import RegraNegocio
from app.config import settings

NS_NFE = "http://www.portalfiscal.inf.br/nfe"

# Autorizadores. AM é próprio (endpoints do sistema de emissão do grupo); os demais caem no SVRS.
# base[ambiente] -> URL base; o serviço é concatenado.
_AM = {2: "https://homnfe.sefaz.am.gov.br/services2/services",
       1: "https://nfe.sefaz.am.gov.br/services2/services"}
_SVRS = {2: "https://nfe-homologacao.svrs.rs.gov.br/ws",
         1: "https://nfe.svrs.rs.gov.br/ws"}
AUTORIZADORES = {"AM": _AM, "SVRS": _SVRS}
# NFC-e (modelo 65) tem webservices próprios
_AM_NFCE = {2: "https://homnfce.sefaz.am.gov.br/nfce-services/services",
            1: "https://nfce.sefaz.am.gov.br/nfce-services/services"}
_SVRS_NFCE = {2: "https://nfce-homologacao.svrs.rs.gov.br/ws", 1: "https://nfce.svrs.rs.gov.br/ws"}
AUTORIZADORES_NFCE = {"AM": _AM_NFCE, "SVRS": _SVRS_NFCE}
# UF -> autorizador (apenas AM é próprio aqui; as demais seguem para o SVRS neste ERP).
UF_PARA_AUTORIZADOR = {"AM": "AM"}

# serviço -> (sufixo do path no autorizador AM, namespace wsdl, nome do elemento raiz do lote)
SERVICOS = {
    "autorizacao": ("NfeAutorizacao4", "http://www.portalfiscal.inf.br/nfe/wsdl/NFeAutorizacao4"),
    "evento": ("RecepcaoEvento4", "http://www.portalfiscal.inf.br/nfe/wsdl/RecepcaoEvento4"),
    "inutilizacao": ("NfeInutilizacao4", "http://www.portalfiscal.inf.br/nfe/wsdl/NFeInutilizacao4"),
    "consulta": ("NfeConsultaProtocolo4", "http://www.portalfiscal.inf.br/nfe/wsdl/NFeConsultaProtocolo4"),
    "status": ("NfeStatusServico4", "http://www.portalfiscal.inf.br/nfe/wsdl/NFeStatusServico4"),
}

# cStat de sucesso por operação
AUTORIZADA = ("100", "150")                 # uso autorizado (150 = autorizado fora de prazo)
DENEGADA = ("110", "301", "302", "303")     # uso denegado
EVENTO_OK = ("135", "136", "155")           # evento registrado (155 = cancelamento fora do prazo)
INUT_OK = ("102",)
SERVICO_OK = ("107",)


@dataclass
class Retorno:
    cstat: str
    motivo: str
    protocolo: str | None = None
    chave: str | None = None
    dh: str | None = None
    xml_protocolo: str | None = None   # <protNFe>/<retEvento>/<retInutNFe> para arquivar
    bruto: str = ""
    extra: dict = field(default_factory=dict)


# ---- utilidades de parsing ---------------------------------------------------

def _texto(raiz, local: str) -> str | None:
    # ".//" é relativo ao elemento; "//" buscaria na raiz do documento e pegaria a tag errada
    achados = raiz.xpath(f".//*[local-name()='{local}']")
    return achados[0].text if achados else None


def _elemento(raiz, local: str):
    achados = raiz.xpath(f".//*[local-name()='{local}']")
    return achados[0] if achados else None


def _base_url(uf: str, ambiente: int, modelo: str = "55") -> str:
    aut = settings.fiscal_uf_autorizador or UF_PARA_AUTORIZADOR.get(uf, "SVRS")
    if modelo == "65":
        return AUTORIZADORES_NFCE.get(aut, _SVRS_NFCE)[ambiente]
    base = AUTORIZADORES.get(aut, _SVRS)
    return base[ambiente]


# ---- envelope SOAP + transporte ---------------------------------------------

def _soap(ns_wsdl: str, payload: str) -> str:
    return ('<?xml version="1.0" encoding="utf-8"?>'
            '<soap12:Envelope xmlns:soap12="http://www.w3.org/2003/05/soap-envelope">'
            '<soap12:Body>'
            f'<nfeDadosMsg xmlns="{ns_wsdl}">{payload}</nfeDadosMsg>'
            '</soap12:Body></soap12:Envelope>')


def _enviar_real(servico: str, payload: str, uf: str, ambiente: int, pfx_bytes: bytes, senha: str) -> str:
    import httpx  # import tardio: só o modo REAL depende de rede
    sufixo, ns = SERVICOS[servico]
    import re
    chave = re.search(r"(?<!\d)(\d{44})(?!\d)", payload)  # modelo nas posições 21-22 da chave
    modelo = "65" if "<mod>65</mod>" in payload or (chave and chave.group(1)[20:22] == "65") else "55"
    url = f"{_base_url(uf, ambiente, modelo)}/{sufixo}"
    ctx = _contexto_tls(pfx_bytes, senha)
    with httpx.Client(verify=ctx, timeout=settings.fiscal_timeout) as cli:
        resp = cli.post(url, content=_soap(ns, payload).encode("utf-8"),
                        headers={"Content-Type": "application/soap+xml; charset=utf-8"})
        resp.raise_for_status()
        return resp.text


def _contexto_tls(pfx_bytes: bytes, senha: str) -> ssl.SSLContext:
    """TLS mútuo com o A1. Grava o par chave/cert em arquivos temporários (exigência do OpenSSL)."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.serialization import pkcs12
    chave, cert, cadeia = pkcs12.load_key_and_certificates(pfx_bytes, senha.encode())
    ctx = ssl.create_default_context()
    # claude-2 — SEFAZ-AM e SVRS usam a cadeia ICP-Brasil (fora das raízes do sistema): sem isto, "self-signed certificate
    # in certificate chain". As raízes oficiais do ITI são SOMADAS às padrão (Ambiente Nacional e Reinf usam CAs comuns).
    ctx.load_verify_locations(cafile=str(Path(__file__).with_name("icp_brasil_raizes.pem")))  # claude-2
    with tempfile.TemporaryDirectory() as tmp:
        cert_pem = Path(tmp) / "cert.pem"
        key_pem = Path(tmp) / "key.pem"
        pem = cert.public_bytes(serialization.Encoding.PEM)
        for c in (cadeia or []):
            pem += c.public_bytes(serialization.Encoding.PEM)
        cert_pem.write_bytes(pem)
        key_pem.write_bytes(chave.private_bytes(serialization.Encoding.PEM,
                                                serialization.PrivateFormat.TraditionalOpenSSL,
                                                serialization.NoEncryption()))
        ctx.load_cert_chain(certfile=str(cert_pem), keyfile=str(key_pem))
    return ctx


# ---- geração do protocolo (modo SIMULADO) ------------------------------------

def _protocolo() -> str:
    """Nº de protocolo de 15 dígitos, no formato usado pela SEFAZ (região 1 + sequência)."""
    return "1" + datetime.now().strftime("%y%m%d%H%M%S") + f"{secrets.randbelow(100):02d}"


def _agora_iso() -> str:
    from app.modules.fiscal import fuso  # claude-2 — o servidor roda em UTC
    return fuso.iso(settings.fiscal_uf_autorizador or "AM")


def _simular(servico: str, payload: str, ambiente: int) -> str:
    raiz = etree.fromstring(payload.encode())
    dh, prot = _agora_iso(), _protocolo()
    if servico == "autorizacao":
        chave = (_elemento(raiz, "infNFe").get("Id") or "")[3:]
        return (f'<retEnviNFe versao="4.00" xmlns="{NS_NFE}"><tpAmb>{ambiente}</tpAmb>'
                f'<verAplic>SIMULADO</verAplic><cStat>104</cStat><xMotivo>Lote processado</xMotivo>'
                f'<protNFe versao="4.00"><infProt><tpAmb>{ambiente}</tpAmb><verAplic>SIMULADO</verAplic>'
                f'<chNFe>{chave}</chNFe><dhRecbto>{dh}</dhRecbto><nProt>{prot}</nProt>'
                f'<digVal>SIMULADO</digVal><cStat>100</cStat>'
                f'<xMotivo>Autorizado o uso da NF-e</xMotivo></infProt></protNFe></retEnviNFe>')
    if servico == "evento":
        chave = _texto(raiz, "chNFe") or ""
        tp = _texto(raiz, "tpEvento") or ""
        seq = _texto(raiz, "nSeqEvento") or "1"
        cstat = "155" if tp == "110111" else "135"
        return (f'<retEnvEvento versao="1.00" xmlns="{NS_NFE}"><idLote>1</idLote>'
                f'<tpAmb>{ambiente}</tpAmb><verAplic>SIMULADO</verAplic><cOrgao>13</cOrgao>'
                f'<cStat>128</cStat><xMotivo>Lote de evento processado</xMotivo>'
                f'<retEvento versao="1.00"><infEvento><tpAmb>{ambiente}</tpAmb><verAplic>SIMULADO</verAplic>'
                f'<cOrgao>13</cOrgao><cStat>{cstat}</cStat><xMotivo>Evento registrado e vinculado a NF-e</xMotivo>'
                f'<chNFe>{chave}</chNFe><tpEvento>{tp}</tpEvento><nSeqEvento>{seq}</nSeqEvento>'
                f'<dhRegEvento>{dh}</dhRegEvento><nProt>{prot}</nProt></infEvento></retEvento></retEnvEvento>')
    if servico == "inutilizacao":
        return (f'<retInutNFe versao="4.00" xmlns="{NS_NFE}"><infInut><tpAmb>{ambiente}</tpAmb>'
                f'<verAplic>SIMULADO</verAplic><cStat>102</cStat>'
                f'<xMotivo>Inutilizacao de numero homologado</xMotivo><nProt>{prot}</nProt>'
                f'<dhRecbto>{dh}</dhRecbto></infInut></retInutNFe>')
    if servico == "consulta":
        chave = _texto(raiz, "chNFe") or ""
        return (f'<retConsSitNFe versao="4.00" xmlns="{NS_NFE}"><tpAmb>{ambiente}</tpAmb>'
                f'<cStat>100</cStat><xMotivo>Autorizado o uso da NF-e</xMotivo><chNFe>{chave}</chNFe>'
                f'<protNFe versao="4.00"><infProt><tpAmb>{ambiente}</tpAmb><verAplic>SIMULADO</verAplic>'
                f'<chNFe>{chave}</chNFe><dhRecbto>{dh}</dhRecbto><nProt>{prot}</nProt><digVal>SIMULADO</digVal>'
                f'<cStat>100</cStat><xMotivo>Autorizado o uso da NF-e</xMotivo></infProt></protNFe>'
                f'</retConsSitNFe>')  # claude-2 — com o protocolo, como a SEFAZ devolve
    # status
    return (f'<retConsStatServ versao="4.00" xmlns="{NS_NFE}"><tpAmb>{ambiente}</tpAmb>'
            f'<verAplic>SIMULADO</verAplic><cStat>107</cStat><xMotivo>Servico em Operacao</xMotivo>'
            f'<cUF>13</cUF><dhRecbto>{_agora_iso()}</dhRecbto><tMed>1</tMed></retConsStatServ>')


# ---- API de alto nível -------------------------------------------------------

def _transmitir(servico: str, payload: str, uf: str, ambiente: int, credencial) -> str:
    if settings.fiscal_sefaz_modo == "REAL":
        if credencial is None:
            raise RegraNegocio("Transmissão REAL exige o certificado da filial")
        pfx_bytes, senha = credencial
        return _enviar_real(servico, payload, uf, ambiente, pfx_bytes, senha)
    return _simular(servico, payload, ambiente)


def _retorno_autorizacao(bruto: str) -> Retorno:
    raiz = etree.fromstring(bruto.encode())
    prot = _elemento(raiz, "protNFe")
    if prot is not None:
        inf = _elemento(prot, "infProt")
        return Retorno(cstat=_texto(inf, "cStat"), motivo=_texto(inf, "xMotivo"),
                       protocolo=_texto(inf, "nProt"), chave=_texto(inf, "chNFe"),
                       dh=_texto(inf, "dhRecbto"), xml_protocolo=etree.tostring(prot, encoding="unicode"),
                       bruto=bruto)
    return Retorno(cstat=_texto(raiz, "cStat") or "999", motivo=_texto(raiz, "xMotivo") or "Sem retorno",
                   bruto=bruto)


def _retorno_evento(bruto: str) -> Retorno:
    raiz = etree.fromstring(bruto.encode())
    ret = _elemento(raiz, "retEvento")
    inf = _elemento(ret if ret is not None else raiz, "infEvento")
    return Retorno(cstat=_texto(inf, "cStat"), motivo=_texto(inf, "xMotivo"), protocolo=_texto(inf, "nProt"),
                   chave=_texto(inf, "chNFe"), dh=_texto(inf, "dhRegEvento"),
                   xml_protocolo=etree.tostring(ret, encoding="unicode") if ret is not None else None, bruto=bruto)


def autorizar(xml_assinado: str, chave: str, uf: str, ambiente: int, credencial=None) -> Retorno:
    """Envia a NF-e assinada em lote síncrono (indSinc=1) e devolve o protocolo."""
    lote = secrets.randbelow(10**14) + 1
    payload = (f'<enviNFe versao="4.00" xmlns="{NS_NFE}"><idLote>{lote}</idLote>'
               f'<indSinc>1</indSinc>{_corpo(xml_assinado)}</enviNFe>')
    return _retorno_autorizacao(_transmitir("autorizacao", payload, uf, ambiente, credencial))


def enviar_evento(xml_evento_assinado: str, uf: str, ambiente: int, lote: int | None = None,
                  credencial=None) -> Retorno:
    lote = lote or secrets.randbelow(10**14) + 1
    payload = (f'<envEvento versao="1.00" xmlns="{NS_NFE}"><idLote>{lote}</idLote>'
               f'{_corpo(xml_evento_assinado)}</envEvento>')
    return _retorno_evento(_transmitir("evento", payload, uf, ambiente, credencial))


def inutilizar(xml_inut_assinado: str, uf: str, ambiente: int, credencial=None) -> Retorno:
    bruto = _transmitir("inutilizacao", _corpo(xml_inut_assinado), uf, ambiente, credencial)
    raiz = etree.fromstring(bruto.encode())
    inf = _elemento(raiz, "infInut")
    return Retorno(cstat=_texto(inf, "cStat"), motivo=_texto(inf, "xMotivo"), protocolo=_texto(inf, "nProt"),
                   dh=_texto(inf, "dhRecbto"), xml_protocolo=etree.tostring(raiz, encoding="unicode"), bruto=bruto)


def consultar(chave: str, uf: str, ambiente: int, credencial=None) -> Retorno:
    payload = (f'<consSitNFe versao="4.00" xmlns="{NS_NFE}"><tpAmb>{ambiente}</tpAmb>'
               f'<xServ>CONSULTAR</xServ><chNFe>{chave}</chNFe></consSitNFe>')
    bruto = _transmitir("consulta", payload, uf, ambiente, credencial)
    raiz = etree.fromstring(bruto.encode())
    prot = _elemento(raiz, "protNFe")  # claude-2 — autorizada: o protocolo vem junto (guarda sem reenviar a nota)
    if prot is not None:
        inf = _elemento(prot, "infProt")
        return Retorno(cstat=_texto(raiz, "cStat"), motivo=_texto(raiz, "xMotivo"), chave=chave,
                       protocolo=_texto(inf, "nProt"), dh=_texto(inf, "dhRecbto"),
                       xml_protocolo=etree.tostring(prot, encoding="unicode"), bruto=bruto)
    return Retorno(cstat=_texto(raiz, "cStat"), motivo=_texto(raiz, "xMotivo"), chave=chave, bruto=bruto)


def status_servico(uf: str, ambiente: int, credencial=None) -> Retorno:
    from app.common import CODIGO_UF
    payload = (f'<consStatServ versao="4.00" xmlns="{NS_NFE}"><tpAmb>{ambiente}</tpAmb>'
               f'<cUF>{CODIGO_UF.get(uf, "13")}</cUF><xServ>STATUS</xServ></consStatServ>')
    bruto = _transmitir("status", payload, uf, ambiente, credencial)
    raiz = etree.fromstring(bruto.encode())
    return Retorno(cstat=_texto(raiz, "cStat"), motivo=_texto(raiz, "xMotivo"), bruto=bruto)


def _corpo(xml: str) -> str:
    """Remove a declaração <?xml ...?> para embutir o documento dentro de outro XML."""
    xml = xml.strip()
    if xml.startswith("<?xml"):
        xml = xml[xml.index("?>") + 2:].lstrip()
    return xml
