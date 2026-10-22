"""Leitura do XML de NF-e de fornecedor para pré-lançar a nota de entrada."""
from datetime import date
from decimal import Decimal

from defusedxml import ElementTree as ET
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio, chave_nfe_valida, q
from app.modules.cadastros.models import Parceiro, ProdutoFornecedor

NS = {"n": "http://www.portalfiscal.inf.br/nfe"}


def _t(el, caminho: str, padrao=None):
    achado = el.find(caminho, NS)
    return achado.text if achado is not None and achado.text is not None else padrao


def _d(el, caminho: str) -> Decimal:
    return Decimal(_t(el, caminho, "0"))


def ler_xml(db: Session, conteudo: bytes, tipo_id: int, condicao_pagamento_id: int | None) -> dict:
    try:
        raiz = ET.fromstring(conteudo)
    except Exception as exc:  # noqa: BLE001 - XML malformado ou com construções proibidas
        raise RegraNegocio(f"XML inválido: {exc}") from exc
    inf = raiz.find(".//n:infNFe", NS)
    if inf is None:
        raise RegraNegocio("Arquivo não é um XML de NF-e (infNFe não encontrado)")
    chave = (inf.get("Id") or "").removeprefix("NFe")
    if not chave_nfe_valida(chave):
        raise RegraNegocio("Chave de acesso do XML inválida")
    if raiz.find(".//n:protNFe", NS) is None:
        aviso_protocolo = "XML sem protocolo de autorização (procNFe); confirme a autorização na SEFAZ"
    else:
        aviso_protocolo = None
        cstat = _t(raiz, ".//n:protNFe/n:infProt/n:cStat")
        if cstat not in ("100", "150"):
            raise RegraNegocio(f"NF-e não autorizada (cStat {cstat})")
    cnpj = _t(inf, "n:emit/n:CNPJ") or _t(inf, "n:emit/n:CPF")
    fornecedor = db.scalar(select(Parceiro).where(Parceiro.cpf_cnpj == cnpj))
    if fornecedor is None or not fornecedor.eh_fornecedor:
        raise RegraNegocio(f"Emitente {_t(inf, 'n:emit/n:xNome')} ({cnpj}) não cadastrado como fornecedor")
    itens, pendencias = [], []
    for det in inf.findall("n:det", NS):
        prod = det.find("n:prod", NS)
        codigo = _t(prod, "n:cProd")
        amarracao = db.scalar(select(ProdutoFornecedor).where(
            ProdutoFornecedor.parceiro_id == fornecedor.id, ProdutoFornecedor.codigo_fornecedor == codigo))
        if amarracao is None:
            pendencias.append({"item": det.get("nItem"), "codigo_fornecedor": codigo,
                               "descricao": _t(prod, "n:xProd"), "ncm": _t(prod, "n:NCM"),
                               "ean": _t(prod, "n:cEAN")})
            continue
        fator = amarracao.fator_conversao
        qtd, vprod = _d(prod, "n:qCom"), _d(prod, "n:vProd")
        icms = det.find("n:imposto/n:ICMS/*", NS)
        ipi = det.find("n:imposto/n:IPI/n:IPITrib", NS)
        itens.append({
            "produto_id": amarracao.produto_id, "quantidade": float(q(qtd * fator, 4)),
            "preco_unitario": float(q(vprod / (qtd * fator), 4)) if qtd else 0,
            "desconto_percentual": float(q(_d(prod, "n:vDesc") / vprod * 100)) if vprod else 0,
            "impostos": {
                "bc_icms": float(_d(icms, "n:vBC")) if icms is not None else 0,
                "aliq_icms": float(_d(icms, "n:pICMS")) if icms is not None else 0,
                "valor_icms": float(_d(icms, "n:vICMS")) if icms is not None else 0,
                "bc_icms_st": float(_d(icms, "n:vBCST")) if icms is not None else 0,
                "valor_icms_st": float(_d(icms, "n:vICMSST")) if icms is not None else 0,
                "aliq_ipi": float(_d(ipi, "n:pIPI")) if ipi is not None else 0,
                "valor_ipi": float(_d(ipi, "n:vIPI")) if ipi is not None else 0,
            },
        })
    tot = inf.find("n:total/n:ICMSTot", NS)
    emissao = (_t(inf, "n:ide/n:dhEmi") or "")[:10]
    movimento = {
        "tipo_id": tipo_id, "data_emissao": emissao, "data_entrada_saida": date.today().isoformat(),
        "parceiro_id": fornecedor.id, "condicao_pagamento_id": condicao_pagamento_id,
        "numero": int(_t(inf, "n:ide/n:nNF")), "serie": _t(inf, "n:ide/n:serie"), "chave_acesso": chave,
        "valor_frete": float(_d(tot, "n:vFrete")), "valor_seguro": float(_d(tot, "n:vSeg")),
        "valor_outras": float(_d(tot, "n:vOutro")), "modalidade_frete": int(_t(inf, "n:transp/n:modFrete", "9")),
        "itens": itens,
    }
    return {"movimento": movimento, "pendencias": pendencias, "valor_nota": float(_d(tot, "n:vNF")),
            "fornecedor": fornecedor.nome, "aviso": aviso_protocolo}
