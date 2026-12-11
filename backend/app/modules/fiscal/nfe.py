"""Geração da chave de acesso e do XML da NF-e (layout 4.00).

O XML sai sem assinatura digital: assinar (certificado A1) e transmitir à SEFAZ ficam a cargo do
serviço de mensageria, que é a próxima etapa da integração.
"""
import secrets
from datetime import datetime
from decimal import Decimal
from xml.etree import ElementTree as ET

from sqlalchemy.orm import object_session

from app.common import CODIGO_UF, mod11_chave

NS = "http://www.portalfiscal.inf.br/nfe"


def montar_chave(uf: str, emissao: datetime, cnpj: str, modelo: str, serie: str, numero: int, tp_emis: int = 1,
                 codigo_numerico: str | None = None) -> str:
    if codigo_numerico is None:
        while True:  # cNF não pode coincidir com o nNF (regra de validação da SEFAZ)
            codigo_numerico = f"{secrets.randbelow(10**8):08d}"
            if int(codigo_numerico) != numero:
                break
    corpo = (f"{CODIGO_UF[uf]}{emissao:%y%m}{cnpj:0>14}{modelo:0>2}{int(serie):03d}{numero:09d}{tp_emis}"
             f"{codigo_numerico}")
    return corpo + str(mod11_chave(corpo))


def _v(valor: Decimal | None, casas: int = 2) -> str:
    return f"{Decimal(valor or 0):.{casas}f}"


def _resp_tec(inf, filial=None) -> None:
    """claude-2 — infRespTec (ZD01, NT 2018.005): quem responde pelo software emissor. A SEFAZ-AM exige; sem os dados
    configurados, o envio real é recusado aqui com orientação em vez de voltar rejeitado. O sistema é do próprio Grupo:
    sem CNPJ/telefone configurados, valem os da empresa emitente (cadastro da filial)."""
    from app.common import RegraNegocio
    from app.config import settings
    cnpj = settings.fiscal_resp_tec_cnpj or "".join(c for c in (getattr(filial, "cnpj", "") or "") if c.isalnum())
    fone = settings.fiscal_resp_tec_fone or "".join(c for c in (getattr(filial, "telefone", "") or "") if c.isdigit())
    dados = (("CNPJ", cnpj), ("xContato", settings.fiscal_resp_tec_contato),
             ("email", settings.fiscal_resp_tec_email), ("fone", fone[-14:]))
    if all(v for _, v in dados):
        rt = _sub(inf, "infRespTec")
        for tag, val in dados:
            _sub(rt, tag, val[:60])
    elif settings.fiscal_sefaz_modo == "REAL":
        faltam = [n for n, (_, v) in zip(("CNPJ", "contato", "e-mail", "telefone (cadastro da empresa)"), dados) if not v]
        raise RegraNegocio(f"Responsável técnico da NF-e incompleto: falta {', '.join(faltam)}. A SEFAZ rejeita a nota "
                           "sem ele (contato e e-mail em FISCAL_RESP_TEC_*; CNPJ e telefone vêm da empresa emitente)")


def _sub(pai, tag, texto=None):
    el = ET.SubElement(pai, f"{{{NS}}}{tag}")
    if texto is not None:
        el.text = str(texto)
    return el


def _grupo_icms(imposto, it, simples: bool):
    icms = _sub(imposto, "ICMS")
    cst = it.cst_icms
    if simples:
        grupo = {"101": "101", "102": "102", "103": "102", "300": "102", "400": "102", "201": "201", "202": "202",
                 "203": "202", "500": "500", "900": "900"}[cst]
        g = _sub(icms, f"ICMSSN{grupo}")
        _sub(g, "orig", it.origem)
        _sub(g, "CSOSN", cst)
        if cst == "101":
            _sub(g, "pCredSN", _v(it.valor_cred_sn and it.valor_cred_sn / max(it.valor_bruto, Decimal(1)) * 100, 4))
            _sub(g, "vCredICMSSN", _v(it.valor_cred_sn))
        if grupo in ("201", "202", "900") and it.valor_icms_st:
            for tag, val in (("modBCST", "4"), ("pMVAST", _v(it.mva_st, 4)), ("vBCST", _v(it.bc_icms_st)),
                             ("pICMSST", _v(it.aliq_icms_st, 4)), ("vICMSST", _v(it.valor_icms_st))):
                _sub(g, tag, val)
        if grupo == "900" and it.valor_icms:
            for tag, val in (("modBC", "3"), ("vBC", _v(it.bc_icms)), ("pICMS", _v(it.aliq_icms, 4)),
                             ("vICMS", _v(it.valor_icms))):
                _sub(g, tag, val)
        return
    grupo = {"41": "40", "50": "40"}.get(cst, cst)
    g = _sub(icms, f"ICMS{grupo}")
    _sub(g, "orig", it.origem)
    _sub(g, "CST", cst)
    if cst in ("00", "10", "20", "51", "70", "90"):
        _sub(g, "modBC", "3")
        if cst in ("20", "70"):
            _sub(g, "pRedBC", _v(it.red_bc_icms, 4))
        _sub(g, "vBC", _v(it.bc_icms))
        _sub(g, "pICMS", _v(it.aliq_icms, 4))
        _sub(g, "vICMS", _v(it.valor_icms))
    if cst in ("10", "30", "70", "90") and (it.valor_icms_st or cst != "90"):
        _sub(g, "modBCST", "4")
        _sub(g, "pMVAST", _v(it.mva_st, 4))
        _sub(g, "vBCST", _v(it.bc_icms_st))
        _sub(g, "pICMSST", _v(it.aliq_icms_st, 4))
        _sub(g, "vICMSST", _v(it.valor_icms_st))


def _grupo_pis_cofins(imposto, nome, cst, bc, aliq, valor):
    g = _sub(imposto, nome)
    sufixo = "PIS" if nome == "PIS" else "COFINS"
    if cst in ("01", "02"):
        s = _sub(g, f"{sufixo}Aliq")
    elif cst in ("04", "05", "06", "07", "08", "09"):
        s = _sub(g, f"{sufixo}NT")
        _sub(s, "CST", cst)
        return
    else:
        s = _sub(g, f"{sufixo}Outr")
    _sub(s, "CST", cst)
    _sub(s, "vBC", _v(bc))
    _sub(s, f"p{sufixo}", _v(aliq, 4))
    _sub(s, f"v{sufixo}", _v(valor))


def _contexto_nfce(mov, filial) -> dict:
    """Pagamentos do PDV, consumidor identificado ou não e dados de contingência (modelo 65)."""
    from sqlalchemy import select
    from sqlalchemy.orm import object_session

    from app.modules.fiscal.documentos_models import ConfigNFCe, PagamentoNFCe, VendaNFCe
    db = object_session(mov)
    if db is None:
        return {"pagamentos": [], "anonimo": False, "contingencia": None, "consumidor": None}
    cfg = db.scalar(select(ConfigNFCe).where(ConfigNFCe.filial_id == filial.id))
    pags = list(db.scalars(select(PagamentoNFCe).where(PagamentoNFCe.movimento_id == mov.id).order_by(PagamentoNFCe.id)))
    venda = db.scalar(select(VendaNFCe).where(VendaNFCe.movimento_id == mov.id))
    anonimo = bool(cfg and mov.parceiro_id == cfg.parceiro_consumidor_id)
    return {"pagamentos": pags, "anonimo": anonimo, "contingencia": venda if venda and venda.contingencia else None,
            "consumidor": venda if venda and venda.cpf_cnpj else None}


def _cbenef(db, ncm: str | None, data, operacao: str) -> str | None:
    """Código de benefício fiscal (cBenef) da classificação fiscal vigente do NCM."""
    if db is None or not ncm:
        return None
    from app.modules.cadastros.mestres import classificacao_vigente
    c = classificacao_vigente(db, ncm, data, operacao)
    return c.beneficio_fiscal if c and c.beneficio_fiscal else None


def gerar_xml(mov, filial, chave: str, ambiente: int = 2, chave_referenciada: str | None = None) -> str:
    nfce = mov.tipo.modelo == "65"
    ctx65 = _contexto_nfce(mov, filial) if nfce else {}
    parceiro = None if ctx65.get("anonimo") else mov.parceiro
    saida = mov.tipo.efeito_fiscal == "SAIDA"
    simples = filial.crt in (1, 2)
    interestadual = parceiro is not None and parceiro.uf != filial.uf
    nfe = ET.Element(f"{{{NS}}}NFe")
    inf = _sub(nfe, "infNFe")
    inf.set("versao", "4.00")
    inf.set("Id", f"NFe{chave}")

    ide = _sub(inf, "ide")
    emissao = mov.data_conclusao or datetime.now()
    from app.modules.fiscal import fuso  # claude-2 — hora no fuso do emitente (Manaus -04:00), não a do servidor
    _hora = fuso.local(filial.uf, emissao)
    _offset = fuso.iso(filial.uf, emissao)[-6:]
    for tag, val in (
        ("cUF", CODIGO_UF[filial.uf]), ("cNF", chave[35:43]), ("natOp", mov.tipo.natureza_operacao or mov.tipo.descricao),
        ("mod", mov.tipo.modelo), ("serie", int(mov.serie)), ("nNF", mov.numero),
        ("dhEmi", f"{mov.data_emissao}T{_hora:%H:%M:%S}{_offset}"),  # claude-2
        ("dhSaiEnt", f"{mov.data_entrada_saida}T{_hora:%H:%M:%S}{_offset}"),  # claude-2
        ("tpNF", 1 if saida else 0), ("idDest", 2 if interestadual else 1), ("cMunFG", filial.codigo_ibge),
        ("tpImp", 4 if nfce else 1), ("tpEmis", int(chave[34])), ("cDV", chave[-1]), ("tpAmb", ambiente),
        ("finNFe", 4 if mov.tipo.devolucao else 1),
        ("indFinal", 1 if nfce or (parceiro and parceiro.consumidor_final) else 0),
        ("indPres", 0 if mov.tipo.devolucao else 1), ("procEmi", 0), ("verProc", "ERP 1.0"),
    ):
        if nfce and tag == "dhSaiEnt":
            continue  # NFC-e não tem data de saída
        _sub(ide, tag, val)
    cont = ctx65.get("contingencia")
    if cont is not None:
        _sub(ide, "dhCont", f"{cont.contingencia_em:%Y-%m-%dT%H:%M:%S}-03:00")
        _sub(ide, "xJust", cont.justificativa_contingencia or "Falha de comunicacao com a SEFAZ")
    if chave_referenciada:
        _sub(_sub(ide, "NFref"), "refNFe", chave_referenciada)

    emit = _sub(inf, "emit")
    _sub(emit, "CNPJ", filial.cnpj)
    _sub(emit, "xNome", filial.razao_social)
    if filial.nome_fantasia:
        _sub(emit, "xFant", filial.nome_fantasia)
    ender = _sub(emit, "enderEmit")
    for tag, val in (("xLgr", filial.logradouro or "NAO INFORMADO"), ("nro", filial.numero or "S/N"),
                     ("xBairro", filial.bairro or "NAO INFORMADO"), ("cMun", filial.codigo_ibge),
                     ("xMun", filial.cidade), ("UF", filial.uf), ("CEP", filial.cep or "00000000"),
                     ("cPais", "1058"), ("xPais", "BRASIL")):
        _sub(ender, tag, val)
    _sub(emit, "IE", filial.inscricao_estadual or "ISENTO")
    _sub(emit, "CRT", filial.crt)

    consumidor = ctx65.get("consumidor")
    if nfce and consumidor is not None:  # consumidor identificado no PDV: só documento e nome
        dest = _sub(inf, "dest")
        _sub(dest, "CPF" if len(consumidor.cpf_cnpj) == 11 else "CNPJ", consumidor.cpf_cnpj)
        if consumidor.nome or ambiente == 2:
            _sub(dest, "xNome", "NF-E EMITIDA EM AMBIENTE DE HOMOLOGACAO - SEM VALOR FISCAL" if ambiente == 2
                 else consumidor.nome)
        _sub(dest, "indIEDest", 9)
    if parceiro:
        dest = _sub(inf, "dest")
        _sub(dest, "CPF" if parceiro.tipo_pessoa == "F" else "CNPJ", parceiro.cpf_cnpj)
        _sub(dest, "xNome", "NF-E EMITIDA EM AMBIENTE DE HOMOLOGACAO - SEM VALOR FISCAL" if ambiente == 2
             else parceiro.nome)
        if nfce:  # consumidor identificado: só documento e nome (sem endereço)
            _sub(dest, "indIEDest", 9)
            parceiro_endereco = False
        else:
            parceiro_endereco = True
    if parceiro and parceiro_endereco:
        ender = _sub(dest, "enderDest")
        for tag, val in (("xLgr", parceiro.logradouro or "NAO INFORMADO"), ("nro", parceiro.numero or "S/N"),
                         ("xBairro", parceiro.bairro or "NAO INFORMADO"),
                         ("cMun", parceiro.codigo_ibge or "9999999"), ("xMun", parceiro.cidade or "NAO INFORMADO"),
                         ("UF", parceiro.uf), ("CEP", parceiro.cep or "00000000"), ("cPais", "1058"),
                         ("xPais", "BRASIL")):
            _sub(ender, tag, val)
        _sub(dest, "indIEDest", parceiro.contribuinte_icms)
        if parceiro.contribuinte_icms == 1:
            _sub(dest, "IE", parceiro.inscricao_estadual)

    db_sessao = object_session(mov)
    param_reforma = None
    if db_sessao is not None and not simples and any(i.bc_ibs_cbs for i in mov.itens):
        from app.modules.fiscal import reforma
        param_reforma = reforma.parametro(db_sessao, mov.data_emissao.year)
        if not param_reforma.informar_no_xml:
            param_reforma = None
    detalhes_reforma = []
    # claude-2 — 11/12/2026: Lei 12.741/2012 — valor aproximado dos tributos (IBPT) na venda a consumidor final
    lei_12741 = saida and not mov.tipo.devolucao and bool(nfce or (parceiro and parceiro.consumidor_final))  # claude-2
    aprox_total = None  # claude-2
    for it in mov.itens:
        det = _sub(inf, "det")
        det.set("nItem", str(it.item))
        prod = _sub(det, "prod")
        p = it.produto
        descricao = p.descricao
        if nfce and ambiente == 2 and it.item == 1:  # regra da NFC-e em homologação (rejeição 373)
            descricao = "NOTA FISCAL EMITIDA EM AMBIENTE DE HOMOLOGACAO - SEM VALOR FISCAL"
        for tag, val in (("cProd", p.codigo), ("cEAN", p.gtin or "SEM GTIN"), ("xProd", descricao),
                         ("NCM", p.ncm), ("CFOP", it.cfop), ("uCom", p.unidade), ("qCom", _v(it.quantidade, 4)),
                         ("vUnCom", _v(it.preco_unitario, 4)), ("vProd", _v(it.valor_bruto)),
                         ("cEANTrib", p.gtin or "SEM GTIN"), ("uTrib", p.unidade), ("qTrib", _v(it.quantidade, 4)),
                         ("vUnTrib", _v(it.preco_unitario, 4))):
            _sub(prod, tag, val)
        if p.cest:  # CEST vem logo após o NCM
            cest = ET.Element(f"{{{NS}}}CEST")
            cest.text = p.cest
            prod.insert(4, cest)
        beneficio = _cbenef(db_sessao, p.ncm, mov.data_emissao, "SAIDA" if saida else "ENTRADA")
        if beneficio:  # cBenef vem depois do NCM/CEST e antes do CFOP
            el = ET.Element(f"{{{NS}}}cBenef")
            el.text = beneficio
            prod.insert(5 if p.cest else 4, el)
        for tag, val in (("vFrete", it.valor_frete), ("vSeg", it.valor_seguro), ("vDesc", it.valor_desconto),
                         ("vOutro", it.valor_outras)):
            if val:
                _sub(prod, tag, _v(val))
        _sub(prod, "indTot", 1)
        imposto = _sub(det, "imposto")
        if lei_12741 and db_sessao is not None:  # claude-2 — vTotTrib é o primeiro campo do grupo imposto
            from app.modules.fiscal import ibpt  # claude-2
            aprox = ibpt.valores_item(ibpt.vigente(db_sessao, p.ncm, filial.uf), it.valor_bruto - (it.valor_desconto or 0),
                                      it.origem)  # claude-2
            if aprox:  # claude-2
                _sub(imposto, "vTotTrib", _v(aprox["total"]))  # claude-2
                aprox_total = aprox if aprox_total is None else {**aprox_total, **{  # claude-2
                    k: aprox_total[k] + aprox[k] for k in ("federal", "estadual", "municipal", "total")}}  # claude-2
        _grupo_icms(imposto, it, simples)
        if it.cst_ipi:
            ipi = _sub(imposto, "IPI")
            _sub(ipi, "cEnq", "999")
            if it.cst_ipi in ("00", "49", "50", "99"):
                trib = _sub(ipi, "IPITrib")
                _sub(trib, "CST", it.cst_ipi)
                _sub(trib, "vBC", _v(it.bc_ipi))
                _sub(trib, "pIPI", _v(it.aliq_ipi, 4))
                _sub(trib, "vIPI", _v(it.valor_ipi))
            else:
                _sub(_sub(ipi, "IPINT"), "CST", it.cst_ipi)
        _grupo_pis_cofins(imposto, "PIS", it.cst_pis or "49", it.bc_pis, it.aliq_pis, it.valor_pis)
        _grupo_pis_cofins(imposto, "COFINS", it.cst_cofins or "49", it.bc_cofins, it.aliq_cofins, it.valor_cofins)
        if it.valor_difal or it.valor_fcp_destino:
            dif = _sub(imposto, "ICMSUFDest")
            for tag, val in (("vBCUFDest", _v(it.bc_difal)), ("vBCFCPUFDest", _v(it.bc_difal)),
                             ("pFCPUFDest", _v(it.valor_fcp_destino / it.bc_difal * 100 if it.bc_difal else 0, 4)),
                             ("pICMSUFDest", _v(it.aliq_interna_destino, 4)), ("pICMSInter", _v(it.aliq_icms, 2)),
                             ("pICMSInterPart", "100.0000"), ("vFCPUFDest", _v(it.valor_fcp_destino)),
                             ("vICMSUFDest", _v(it.valor_difal)), ("vICMSUFRemet", "0.00")):
                _sub(dif, tag, val)
        if param_reforma is not None:
            from app.modules.fiscal import reforma
            d = reforma.item(db_sessao, it, mov.data_emissao, param_reforma)
            reforma.grupos_item(_sub, imposto, d)
            detalhes_reforma.append(d)

    total_el = _sub(inf, "total")
    tot = _sub(total_el, "ICMSTot")
    for tag, val in (
        ("vBC", mov.bc_icms), ("vICMS", mov.valor_icms), ("vICMSDeson", 0), ("vFCPUFDest", mov.valor_fcp_destino),
        ("vICMSUFDest", mov.valor_difal), ("vICMSUFRemet", 0), ("vFCP", 0), ("vBCST", mov.bc_icms_st),
        ("vST", mov.valor_icms_st), ("vFCPST", 0), ("vFCPSTRet", 0), ("vProd", mov.valor_produtos),
        ("vFrete", mov.valor_frete), ("vSeg", mov.valor_seguro), ("vDesc", mov.valor_desconto), ("vII", 0),
        ("vIPI", mov.valor_ipi), ("vIPIDevol", 0), ("vPIS", mov.valor_pis), ("vCOFINS", mov.valor_cofins),
        ("vOutro", mov.valor_outras), ("vNF", mov.valor_total),
    ):
        _sub(tot, tag, _v(val))
    if aprox_total:  # claude-2 — vTotTrib fecha o ICMSTot
        _sub(tot, "vTotTrib", _v(aprox_total["total"]))  # claude-2
    if detalhes_reforma:
        from app.modules.fiscal import reforma
        reforma.grupos_total(_sub, total_el, detalhes_reforma)

    _sub(_sub(inf, "transp"), "modFrete", mov.modalidade_frete)

    cond = mov.condicao_pagamento
    if not nfce and cond and not mov.tipo.devolucao and mov.tipo.efeito_financeiro != "NENHUM" and not cond.a_vista:
        cobr = _sub(inf, "cobr")
        fat = _sub(cobr, "fat")
        for tag, val in (("nFat", mov.numero), ("vOrig", _v(mov.valor_total)), ("vDesc", "0.00"),
                         ("vLiq", _v(mov.valor_total))):
            _sub(fat, tag, val)
        from app.common import dividir
        vencs = cond.vencimentos(mov.data_emissao)
        for n, (venc, valor) in enumerate(zip(vencs, dividir(mov.valor_total, len(vencs))), start=1):
            dup = _sub(cobr, "dup")
            _sub(dup, "nDup", f"{n:03d}")
            _sub(dup, "dVenc", venc.isoformat())
            _sub(dup, "vDup", _v(valor))
    pag = _sub(inf, "pag")
    if nfce and ctx65.get("pagamentos"):
        troco = Decimal(0)
        for pg in ctx65["pagamentos"]:
            dp = _sub(pag, "detPag")
            _sub(dp, "indPag", 0)
            _sub(dp, "tPag", pg.forma)
            _sub(dp, "vPag", _v(pg.valor))
            if pg.forma in ("03", "04", "17") and pg.bandeira:
                card = _sub(dp, "card")
                _sub(card, "tpIntegra", 2)
                _sub(card, "tBand", pg.bandeira)
                if pg.autorizacao:
                    _sub(card, "cAut", pg.autorizacao)
            troco += pg.troco or 0
        if troco:
            _sub(pag, "vTroco", _v(troco))
        det_pag = None
    else:
        det_pag = _sub(pag, "detPag")
    if det_pag is None:
        pass
    elif mov.tipo.devolucao or mov.tipo.efeito_financeiro == "NENHUM" or cond is None:
        _sub(det_pag, "tPag", "90")
        _sub(det_pag, "vPag", "0.00")
    else:
        _sub(det_pag, "indPag", 0 if cond.a_vista else 1)
        _sub(det_pag, "tPag", cond.meio_pagamento)
        _sub(det_pag, "vPag", _v(mov.valor_total))

    obs = []
    if simples:
        obs.append("DOCUMENTO EMITIDO POR ME OU EPP OPTANTE PELO SIMPLES NACIONAL. "
                   "NAO GERA DIREITO A CREDITO FISCAL DE IPI.")
    if (mov.valor_cbs or mov.valor_ibs) and not detalhes_reforma:
        obs.append(f"IBS/CBS 2026 (informativo LC 214/2025): CBS {_v(mov.valor_cbs)} IBS {_v(mov.valor_ibs)}")
    if aprox_total:  # claude-2 — Lei 12.741/2012
        from app.modules.fiscal import ibpt  # claude-2
        obs.append(ibpt.texto_nota(aprox_total))  # claude-2
    if mov.observacao:
        obs.append(mov.observacao)
    if obs:
        _sub(_sub(inf, "infAdic"), "infCpl", " | ".join(obs)[:5000])
    _resp_tec(inf, filial)  # claude-2

    ET.register_namespace("", NS)
    return '<?xml version="1.0" encoding="UTF-8"?>' + ET.tostring(nfe, encoding="unicode")
