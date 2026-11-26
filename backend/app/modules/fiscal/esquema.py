"""claude-2 — Confere o XML da NF-e com o esquema oficial (XSD) antes de enviar à SEFAZ.

Esquemas: pacote de liberação PL_010_V1 (NT 2025.002, com os grupos da reforma tributária), o mesmo do emissor que a
empresa já usa e que teve notas autorizadas na SEFAZ-AM. Arquivos oficiais do Portal Nacional da NF-e, em esquemas/.
Erro de esquema volta como lista legível; a nota não é enviada (a SEFAZ rejeitaria com 215/225).
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from lxml import etree

PACOTE = "PL_010_V1"
PASTA = Path(__file__).parent / "esquemas" / PACOTE


@lru_cache(maxsize=1)
def _esquema() -> etree.XMLSchema:
    return etree.XMLSchema(etree.parse(str(PASTA / "nfe_v4.00.xsd")))


def erros(xml: str) -> list[str]:
    """Erros do XML da NF-e (<NFe> assinada) contra o esquema; lista vazia = válido."""
    try:
        doc = etree.fromstring(xml.encode() if isinstance(xml, str) else xml)
    except etree.XMLSyntaxError as e:
        return [f"XML mal formado: {e}"]
    if etree.QName(doc).localname != "NFe":  # aceita o <nfeProc>/<enviNFe> e confere só a <NFe>
        nfe = doc.find(".//{http://www.portalfiscal.inf.br/nfe}NFe")
        if nfe is None:
            return ["XML sem o elemento NFe"]
        doc = nfe
    esq = _esquema()
    if esq.validate(doc):
        return []
    out = []
    for e in esq.error_log:
        campo = e.path.split("/")[-1].split("}")[-1].replace("nfe:", "") if e.path else ""
        out.append(f"{campo}: {e.message.replace('{http://www.portalfiscal.inf.br/nfe}', '')}"[:300])
    return out[:20]
