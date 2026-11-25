"""Montagem dos XML de eventos da NF-e (cancelamento, CC-e), inutilização e do nfeProc final."""
from datetime import datetime

from app.common import CODIGO_UF

NS_NFE = "http://www.portalfiscal.inf.br/nfe"

CANCELAMENTO, CARTA_CORRECAO = "110111", "110110"
COND_USO_CCE = (
    "A Carta de Correcao e disciplinada pelo paragrafo 1o-A do art. 7o do Convenio S/N, de 15 de dezembro de "
    "1970 e pode ser utilizada para regularizacao de erro ocorrido na emissao de documento fiscal, desde que o "
    "erro nao esteja relacionado com: I - as variaveis que determinam o valor do imposto tais como: base de "
    "calculo, aliquota, diferenca de preco, quantidade, valor da operacao ou da prestacao; II - a correcao de "
    "dados cadastrais que implique mudanca do remetente ou do destinatario; III - a data de emissao ou de saida.")


def _agora_iso(uf: str = "AM") -> str:
    from app.modules.fiscal import fuso  # claude-2 — o servidor roda em UTC: hora convertida para o fuso da UF
    return fuso.iso(uf)


def _evento(chave: str, cnpj: str, uf: str, ambiente: int, tp_evento: str, seq: int, det: str) -> tuple[str, str]:
    """Monta o <evento> e devolve (xml, id_do_infEvento)."""
    id_evento = f"ID{tp_evento}{chave}{seq:02d}"
    corpo = (f'<evento versao="1.00" xmlns="{NS_NFE}"><infEvento Id="{id_evento}">'
             f'<cOrgao>{CODIGO_UF.get(uf, "13")}</cOrgao><tpAmb>{ambiente}</tpAmb><CNPJ>{cnpj}</CNPJ>'
             f'<chNFe>{chave}</chNFe><dhEvento>{_agora_iso(uf)}</dhEvento><tpEvento>{tp_evento}</tpEvento>'
             f'<nSeqEvento>{seq}</nSeqEvento><verEvento>1.00</verEvento>'
             f'<detEvento versao="1.00">{det}</detEvento></infEvento></evento>')
    return corpo, id_evento


def montar_cancelamento(chave: str, cnpj: str, uf: str, ambiente: int, protocolo: str, justificativa: str):
    det = (f'<descEvento>Cancelamento</descEvento><nProt>{protocolo}</nProt>'
           f'<xJust>{_escapar(justificativa)}</xJust>')
    return _evento(chave, cnpj, uf, ambiente, CANCELAMENTO, 1, det)


def montar_carta_correcao(chave: str, cnpj: str, uf: str, ambiente: int, texto: str, seq: int):
    det = (f'<descEvento>Carta de Correcao</descEvento><xCorrecao>{_escapar(texto)}</xCorrecao>'
           f'<xCondUso>{COND_USO_CCE}</xCondUso>')
    return _evento(chave, cnpj, uf, ambiente, CARTA_CORRECAO, seq, det)


def montar_inutilizacao(cnpj: str, uf: str, ambiente: int, ano: int, modelo: str, serie: int,
                        num_inicial: int, num_final: int, justificativa: str) -> tuple[str, str]:
    cuf = CODIGO_UF.get(uf, "13")
    id_inut = f"ID{cuf}{ano % 100:02d}{cnpj:0>14}{modelo:0>2}{serie:03d}{num_inicial:09d}{num_final:09d}"
    xml = (f'<inutNFe versao="4.00" xmlns="{NS_NFE}"><infInut Id="{id_inut}"><tpAmb>{ambiente}</tpAmb>'
           f'<xServ>INUTILIZAR</xServ><cUF>{cuf}</cUF><ano>{ano % 100:02d}</ano><CNPJ>{cnpj}</CNPJ>'
           f'<mod>{modelo}</mod><serie>{serie}</serie><nNFIni>{num_inicial}</nNFIni><nNFFin>{num_final}</nNFFin>'
           f'<xJust>{_escapar(justificativa)}</xJust></infInut></inutNFe>')
    return xml, id_inut


def montar_nfeproc(xml_nfe_assinado: str, protocolo_xml: str, ambiente: int = 2) -> str:
    nfe = _sem_declaracao(xml_nfe_assinado)
    prot = _sem_declaracao(protocolo_xml)
    return (f'<?xml version="1.0" encoding="UTF-8"?>'
            f'<nfeProc versao="4.00" xmlns="{NS_NFE}">{nfe}{prot}</nfeProc>')


def _sem_declaracao(xml: str) -> str:
    xml = xml.strip()
    if xml.startswith("<?xml"):
        xml = xml[xml.index("?>") + 2:].lstrip()
    return xml


def _escapar(texto: str) -> str:
    return (texto.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;").replace("'", "&apos;"))
