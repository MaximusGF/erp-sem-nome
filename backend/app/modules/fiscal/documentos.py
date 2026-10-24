"""NFS-e (padrão nacional), CT-e 4.00, MDF-e 3.00 e NF-e complementar: XML, assinatura, transmissão e eventos.

Mesmos dois modos da NF-e (`FISCAL_SEFAZ_MODO`):
- REAL: CT-e e MDF-e vão por SOAP 1.2 com TLS mútuo ao SVRS (XML compactado em GZip/Base64, recepção síncrona);
  a NFS-e vai por REST ao Ambiente Nacional (Sefin Nacional), também com TLS mútuo; a complementar usa o mesmo
  webservice da NF-e.
- SIMULADO (padrão): assina de verdade e devolve a autorização localmente, para operar sem homologação.
"""
import base64
import gzip
import json
import secrets
from datetime import date, datetime
from decimal import Decimal

from lxml import etree
from sqlalchemy.orm import Session

from app.common import CODIGO_UF, RegraNegocio, mod11_chave, q
from app.config import settings

NS_CTE = "http://www.portalfiscal.inf.br/cte"
NS_MDFE = "http://www.portalfiscal.inf.br/mdfe"
NS_NFSE = "http://www.sped.fazenda.gov.br/nfse"
NS_NFE = "http://www.portalfiscal.inf.br/nfe"

SVRS_CTE = {2: "https://cte-homologacao.svrs.rs.gov.br/ws", 1: "https://cte.svrs.rs.gov.br/ws"}
SVRS_MDFE = {2: "https://mdfe-homologacao.svrs.rs.gov.br/ws", 1: "https://mdfe.svrs.rs.gov.br/ws"}
SEFIN_NACIONAL = {2: "https://sefin.producaorestrita.nfse.gov.br/SefinNacional", 1: "https://sefin.nfse.gov.br/SefinNacional"}
SERVICOS_SOAP = {
    "cte_autorizacao": (SVRS_CTE, "CTeRecepcaoSincV4/CTeRecepcaoSincV4.asmx", "http://www.portalfiscal.inf.br/cte/wsdl/CTeRecepcaoSincV4", "cteDadosMsg"),
    "cte_evento": (SVRS_CTE, "CTeRecepcaoEventoV4/CTeRecepcaoEventoV4.asmx", "http://www.portalfiscal.inf.br/cte/wsdl/CTeRecepcaoEventoV4", "cteDadosMsg"),
    "mdfe_autorizacao": (SVRS_MDFE, "MDFeRecepcaoSinc/MDFeRecepcaoSinc.asmx", "http://www.portalfiscal.inf.br/mdfe/wsdl/MDFeRecepcaoSinc", "mdfeDadosMsg"),
    "mdfe_evento": (SVRS_MDFE, "MDFeRecepcaoEvento/MDFeRecepcaoEvento.asmx", "http://www.portalfiscal.inf.br/mdfe/wsdl/MDFeRecepcaoEvento", "mdfeDadosMsg"),
}
AUTORIZADO = ("100", "150")
EVENTO_OK = ("135", "136", "155")


def _ambiente() -> int:
    return settings.fiscal_ambiente


def _real() -> bool:
    return settings.fiscal_sefaz_modo == "REAL"


def _v(valor, casas: int = 2) -> str:
    return f"{Decimal(valor or 0):.{casas}f}"


def _sub(pai, ns: str, tag: str, texto=None):
    el = etree.SubElement(pai, f"{{{ns}}}{tag}")
    if texto is not None:
        el.text = str(texto)
    return el


def _agora() -> str:
    return datetime.now().strftime("%Y-%m-%dT%H:%M:%S-04:00")


def _protocolo() -> str:
    return "1" + datetime.now().strftime("%y%m%d%H%M%S") + f"{secrets.randbelow(100):02d}"


def chave_dfe(uf: str, emissao: datetime, cnpj: str, modelo: str, serie: str, numero: int, tp_emis: int = 1) -> str:
    """Chave de 44 posições (mesma regra da NF-e) para CT-e (57), MDF-e (58) e NF-e (55)."""
    codigo = f"{secrets.randbelow(10**8):08d}"
    corpo = f"{CODIGO_UF[uf]}{emissao:%y%m}{cnpj:0>14}{modelo:0>2}{int(serie):03d}{numero:09d}{tp_emis}{codigo}"
    return corpo + str(mod11_chave(corpo))


def _assinar(db: Session, filial_id: int, xml: str, ref_id: str, tag: str, algoritmo: str = "sha1") -> str:
    from app.modules.fiscal import assinatura, certificados
    chave_priv, cert, _ = certificados.carregar_para_assinatura(db, filial_id)
    return assinatura.assinar(xml, ref_id, tag, chave_priv, cert, algoritmo)


def _gzip_b64(xml: str) -> str:
    return base64.b64encode(gzip.compress(xml.encode("utf-8"))).decode()


def _desgzip(b64: str) -> str:
    return gzip.decompress(base64.b64decode(b64)).decode("utf-8")


def _soap(servico: str, payload: str, db: Session, filial_id: int) -> str:
    import httpx

    from app.modules.fiscal import certificados, sefaz
    bases, caminho, ns, elemento = SERVICOS_SOAP[servico]
    pfx, senha = certificados.credencial_tls(db, filial_id)
    corpo = ('<?xml version="1.0" encoding="utf-8"?><soap12:Envelope xmlns:soap12="http://www.w3.org/2003/05/soap-envelope">'
             f'<soap12:Body><{elemento} xmlns="{ns}">{_gzip_b64(payload)}</{elemento}></soap12:Body></soap12:Envelope>')
    with httpx.Client(verify=sefaz._contexto_tls(pfx, senha), timeout=settings.fiscal_timeout) as c:
        r = c.post(f"{bases[_ambiente()]}/{caminho}", content=corpo.encode(),
                   headers={"Content-Type": "application/soap+xml; charset=utf-8"})
        r.raise_for_status()
        return r.text


def _ler(bruto: str, local: str) -> str | None:
    raiz = etree.fromstring(bruto.encode())
    for el in raiz.iter():
        if etree.QName(el).localname == local:
            return el.text
    return None


def _elemento_xml(bruto: str, local: str) -> str | None:
    raiz = etree.fromstring(bruto.encode())
    for el in raiz.iter():
        if etree.QName(el).localname == local:
            return etree.tostring(el, encoding="unicode")
    return None


def _aplicar_retorno(doc, assinado: str, bruto: str, proc_tag: str, ns: str, prot_local: str) -> None:
    doc.cstat, doc.motivo = _ler(bruto, "cStat"), (_ler(bruto, "xMotivo") or "")[:255]
    prot = _elemento_xml(bruto, prot_local)
    # o cStat do protocolo prevalece sobre o do lote
    if prot:
        doc.cstat = _ler(prot, "cStat") or doc.cstat
        doc.motivo = (_ler(prot, "xMotivo") or doc.motivo)[:255]
    if doc.cstat in AUTORIZADO:
        doc.estado, doc.protocolo, doc.autorizado_em = "AUTORIZADO", _ler(prot, "nProt") if prot else None, datetime.now()
        semdecl = assinado.split("?>", 1)[-1] if assinado.startswith("<?xml") else assinado
        doc.xml_autorizado = (f'<?xml version="1.0" encoding="UTF-8"?><{proc_tag} xmlns="{ns}" versao="{"4.00" if ns == NS_CTE else "3.00"}">'
                              f'{semdecl}{prot or ""}</{proc_tag}>')
    else:
        doc.estado = "REJEITADO"


# ---- CT-e 4.00 ------------------------------------------------------------------------------------

def _endereco(pai, ns: str, tag: str, p) -> None:
    e = _sub(pai, ns, tag)
    for t, v in (("xLgr", p.logradouro or "NAO INFORMADO"), ("nro", p.numero or "S/N"), ("xBairro", p.bairro or "NAO INFORMADO"),
                 ("cMun", p.codigo_ibge or "9999999"), ("xMun", p.cidade or "NAO INFORMADO"), ("CEP", p.cep or "00000000"),
                 ("UF", p.uf)):
        _sub(e, ns, t, v)
    if tag != "enderEmit":
        _sub(e, ns, "cPais", "1058")
        _sub(e, ns, "xPais", "BRASIL")


def _participante(pai, ns: str, tag: str, p, ender_tag: str, ambiente: int) -> None:
    el = _sub(pai, ns, tag)
    _sub(el, ns, "CPF" if p.tipo_pessoa == "F" else "CNPJ", p.cpf_cnpj)
    if p.inscricao_estadual and p.contribuinte_icms == 1:
        _sub(el, ns, "IE", p.inscricao_estadual)
    _sub(el, ns, "xNome", "CT-E EMITIDO EM AMBIENTE DE HOMOLOGACAO - SEM VALOR FISCAL" if ambiente == 2 else p.nome)
    _endereco(el, ns, ender_tag, p)


def gerar_cte(cte, filial, remetente, destinatario) -> str:
    ns, amb = NS_CTE, _ambiente()
    raiz = etree.Element(f"{{{ns}}}CTe", nsmap={None: ns})
    inf = _sub(raiz, ns, "infCte")
    inf.set("versao", "4.00")
    inf.set("Id", f"CTe{cte.chave}")
    ide = _sub(inf, ns, "ide")
    mun_ini, mun_fim = cte.municipio_inicio, cte.municipio_fim
    for t, v in (("cUF", CODIGO_UF[filial.uf]), ("cCT", cte.chave[35:43]), ("CFOP", cte.cfop), ("natOp", cte.natureza_operacao),
                 ("mod", "57"), ("serie", int(cte.serie)), ("nCT", cte.numero), ("dhEmi", _agora()), ("tpImp", 1),
                 ("tpEmis", 1), ("cDV", cte.chave[-1]), ("tpAmb", amb), ("tpCTe", 0), ("procEmi", 0), ("verProc", "ERP 1.0"),
                 ("cMunEnv", filial.codigo_ibge), ("xMunEnv", filial.cidade), ("UFEnv", filial.uf), ("modal", "01"),
                 ("tpServ", cte.tipo_servico), ("cMunIni", mun_ini), ("xMunIni", remetente.cidade or filial.cidade),
                 ("UFIni", cte.uf_inicio), ("cMunFim", mun_fim), ("xMunFim", destinatario.cidade or "NAO INFORMADO"),
                 ("UFFim", cte.uf_fim), ("retira", 1), ("indIEToma", 1 if (remetente if cte.tomador == 0 else destinatario).contribuinte_icms == 1 else 9)):
        _sub(ide, ns, t, v)
    _sub(_sub(ide, ns, "toma3"), ns, "toma", cte.tomador)
    emit = _sub(inf, ns, "emit")
    _sub(emit, ns, "CNPJ", filial.cnpj)
    _sub(emit, ns, "IE", filial.inscricao_estadual or "ISENTO")
    _sub(emit, ns, "xNome", filial.razao_social)
    _endereco(emit, ns, "enderEmit", filial)
    _sub(emit, ns, "CRT", filial.crt)
    _participante(inf, ns, "rem", remetente, "enderReme", amb)
    _participante(inf, ns, "dest", destinatario, "enderDest", amb)
    vp = _sub(inf, ns, "vPrest")
    _sub(vp, ns, "vTPrest", _v(cte.valor_prestacao))
    _sub(vp, ns, "vRec", _v(cte.valor_receber))
    for comp in json.loads(cte.componentes or "[]"):
        c = _sub(vp, ns, "Comp")
        _sub(c, ns, "xNome", comp["nome"][:15])
        _sub(c, ns, "vComp", _v(comp["valor"]))
    imp = _sub(_sub(inf, ns, "imp"), ns, "ICMS")
    if filial.crt in (1, 2):
        sn = _sub(imp, ns, "ICMSSN")
        _sub(sn, ns, "CST", "90")
        _sub(sn, ns, "indSN", 1)
    elif cte.cst_icms == "00":
        g = _sub(imp, ns, "ICMS00")
        _sub(g, ns, "CST", "00")
        _sub(g, ns, "vBC", _v(cte.valor_prestacao))
        _sub(g, ns, "pICMS", _v(cte.aliquota_icms))
        _sub(g, ns, "vICMS", _v(cte.valor_icms))
    else:
        _sub(_sub(imp, ns, "ICMS45"), ns, "CST", cte.cst_icms)
    norm = _sub(inf, ns, "infCTeNorm")
    carga = _sub(norm, ns, "infCarga")
    _sub(carga, ns, "vCarga", _v(cte.valor_carga))
    _sub(carga, ns, "proPred", cte.produto_predominante)
    iq = _sub(carga, ns, "infQ")
    _sub(iq, ns, "cUnid", "01")
    _sub(iq, ns, "tpMed", "PESO BRUTO")
    _sub(iq, ns, "qCarga", _v(cte.peso_kg, 4))
    docs = _sub(norm, ns, "infDoc")
    for d in json.loads(cte.documentos or "[]"):
        _sub(_sub(docs, ns, "infNFe"), ns, "chave", d["chave"])
    modal = _sub(norm, ns, "infModal")
    modal.set("versaoModal", "4.00")
    _sub(_sub(modal, ns, "rodo"), ns, "RNTRC", cte.rntrc)
    return '<?xml version="1.0" encoding="UTF-8"?>' + etree.tostring(raiz, encoding="unicode")


def _simular_cte(chave: str) -> str:
    return (f'<retCTe versao="4.00" xmlns="{NS_CTE}"><tpAmb>{_ambiente()}</tpAmb><cUF>13</cUF><verAplic>SIMULADO</verAplic>'
            f'<cStat>100</cStat><xMotivo>Autorizado o uso do CT-e</xMotivo><protCTe versao="4.00"><infProt>'
            f'<tpAmb>{_ambiente()}</tpAmb><verAplic>SIMULADO</verAplic><chCTe>{chave}</chCTe><dhRecbto>{_agora()}</dhRecbto>'
            f'<nProt>{_protocolo()}</nProt><digVal>SIMULADO</digVal><cStat>100</cStat><xMotivo>Autorizado o uso do CT-e</xMotivo>'
            f'</infProt></protCTe></retCTe>')


def transmitir_cte(db: Session, cte, filial, remetente, destinatario) -> None:
    if cte.estado not in ("RASCUNHO", "REJEITADO"):
        raise RegraNegocio(f"CT-e {cte.estado.lower()}")
    if not json.loads(cte.documentos or "[]"):
        raise RegraNegocio("CT-e normal exige ao menos uma NF-e transportada")
    cte.xml = gerar_cte(cte, filial, remetente, destinatario)
    assinado = _assinar(db, filial.id, cte.xml, f"CTe{cte.chave}", "infCte")
    assinado = _suplemento(assinado, NS_CTE, "infCte", "infCTeSupl", "qrCodCTe", qr_cte(cte.chave))
    bruto = _soap("cte_autorizacao", assinado, db, filial.id) if _real() else _simular_cte(cte.chave)
    _aplicar_retorno(cte, assinado, bruto, "cteProc", NS_CTE, "protCTe")


# ---- MDF-e 3.00 -------------------------------------------------------------------------------------

def gerar_mdfe(m, filial) -> str:
    ns, amb = NS_MDFE, _ambiente()
    raiz = etree.Element(f"{{{ns}}}MDFe", nsmap={None: ns})
    inf = _sub(raiz, ns, "infMDFe")
    inf.set("versao", "3.00")
    inf.set("Id", f"MDFe{m.chave}")
    ide = _sub(inf, ns, "ide")
    for t, v in (("cUF", CODIGO_UF[filial.uf]), ("tpAmb", amb), ("tpEmit", m.tipo_emitente), ("mod", "58"),
                 ("serie", int(m.serie)), ("nMDF", m.numero), ("cMDF", m.chave[35:43]), ("cDV", m.chave[-1]), ("modal", 1),
                 ("dhEmi", _agora()), ("tpEmis", 1), ("procEmi", 0), ("verProc", "ERP 1.0"), ("UFIni", m.uf_inicio),
                 ("UFFim", m.uf_fim)):
        _sub(ide, ns, t, v)
    for c in json.loads(m.carregamento):
        mc = _sub(ide, ns, "infMunCarrega")
        _sub(mc, ns, "cMunCarrega", c["codigo_ibge"])
        _sub(mc, ns, "xMunCarrega", c["nome"])
    for uf in json.loads(m.percurso or "[]"):
        _sub(_sub(ide, ns, "infPercurso"), ns, "UFPer", uf)
    emit = _sub(inf, ns, "emit")
    _sub(emit, ns, "CNPJ", filial.cnpj)
    _sub(emit, ns, "IE", filial.inscricao_estadual or "ISENTO")
    _sub(emit, ns, "xNome", filial.razao_social)
    _endereco(emit, ns, "enderEmit", filial)
    modal = _sub(inf, ns, "infModal")
    modal.set("versaoModal", "3.00")
    rodo = _sub(modal, ns, "rodo")
    if m.rntrc:
        _sub(_sub(rodo, ns, "infANTT"), ns, "RNTRC", m.rntrc)
    v = _sub(rodo, ns, "veicTracao")
    _sub(v, ns, "placa", m.placa)
    if m.renavam:
        _sub(v, ns, "RENAVAM", m.renavam)
    _sub(v, ns, "tara", m.tara_kg)
    for cond in json.loads(m.condutores):
        c = _sub(v, ns, "condutor")
        _sub(c, ns, "xNome", cond["nome"])
        _sub(c, ns, "CPF", cond["cpf"])
    _sub(v, ns, "tpRod", m.tipo_rodado)
    _sub(v, ns, "tpCar", m.tipo_carroceria)
    _sub(v, ns, "UF", m.uf_veiculo)
    docs = _sub(inf, ns, "infDoc")
    q_nfe = q_cte = 0
    for d in json.loads(m.descarregamento):
        md = _sub(docs, ns, "infMunDescarga")
        _sub(md, ns, "cMunDescarga", d["codigo_ibge"])
        _sub(md, ns, "xMunDescarga", d["nome"])
        for ch in d.get("cte", []):
            _sub(_sub(md, ns, "infCTe"), ns, "chCTe", ch)
            q_cte += 1
        for ch in d.get("nfe", []):
            _sub(_sub(md, ns, "infNFe"), ns, "chNFe", ch)
            q_nfe += 1
    tot = _sub(inf, ns, "tot")
    if q_cte:
        _sub(tot, ns, "qCTe", q_cte)
    if q_nfe:
        _sub(tot, ns, "qNFe", q_nfe)
    _sub(tot, ns, "vCarga", _v(m.valor_carga))
    _sub(tot, ns, "cUnid", "01")
    _sub(tot, ns, "qCarga", _v(m.peso_kg, 4))
    return '<?xml version="1.0" encoding="UTF-8"?>' + etree.tostring(raiz, encoding="unicode")


def _simular_mdfe(chave: str) -> str:
    return (f'<retMDFe versao="3.00" xmlns="{NS_MDFE}"><tpAmb>{_ambiente()}</tpAmb><cUF>13</cUF><verAplic>SIMULADO</verAplic>'
            f'<cStat>100</cStat><xMotivo>Autorizado o uso do MDF-e</xMotivo><protMDFe versao="3.00"><infProt>'
            f'<tpAmb>{_ambiente()}</tpAmb><verAplic>SIMULADO</verAplic><chMDFe>{chave}</chMDFe><dhRecbto>{_agora()}</dhRecbto>'
            f'<nProt>{_protocolo()}</nProt><cStat>100</cStat><xMotivo>Autorizado o uso do MDF-e</xMotivo></infProt></protMDFe></retMDFe>')


def transmitir_mdfe(db: Session, m, filial) -> None:
    from sqlalchemy import select

    from app.modules.fiscal.documentos_models import Manifesto
    if m.estado not in ("RASCUNHO", "REJEITADO"):
        raise RegraNegocio(f"MDF-e {m.estado.lower()}")
    docs = json.loads(m.descarregamento)
    if not any(d.get("nfe") or d.get("cte") for d in docs):
        raise RegraNegocio("MDF-e sem documento vinculado")
    if not json.loads(m.condutores):
        raise RegraNegocio("Informe ao menos um condutor")
    # a SEFAZ rejeita outro MDF-e aberto para o mesmo veículo com UF de carregamento e descarregamento iguais
    aberto = db.scalar(select(Manifesto.id).where(Manifesto.placa == m.placa, Manifesto.estado == "AUTORIZADO",
                                                  Manifesto.uf_inicio == m.uf_inicio, Manifesto.uf_fim == m.uf_fim,
                                                  Manifesto.id != m.id))
    if aberto:
        raise RegraNegocio(f"Há outro MDF-e aberto para o veículo {m.placa} no mesmo trajeto: encerre-o antes")
    m.xml = gerar_mdfe(m, filial)
    assinado = _assinar(db, filial.id, m.xml, f"MDFe{m.chave}", "infMDFe")
    assinado = _suplemento(assinado, NS_MDFE, "infMDFe", "infMDFeSupl", "qrCodMDFe", qr_mdfe(m.chave))
    bruto = _soap("mdfe_autorizacao", assinado, db, filial.id) if _real() else _simular_mdfe(m.chave)
    _aplicar_retorno(m, assinado, bruto, "mdfeProc", NS_MDFE, "protMDFe")


# ---- eventos CT-e / MDF-e ------------------------------------------------------------------------------

def _evento(db: Session, filial, ns: str, raiz_tag: str, inf_tag: str, chave_tag: str, chave: str, tp: str,
            det_xml: str, servico: str, versao: str) -> tuple[str, str | None, str]:
    id_ev = f"ID{tp}{chave}01"
    xml = (f'<{raiz_tag} xmlns="{ns}" versao="{versao}"><{inf_tag} Id="{id_ev}"><cOrgao>{CODIGO_UF[filial.uf]}</cOrgao>'
           f'<tpAmb>{_ambiente()}</tpAmb><CNPJ>{filial.cnpj}</CNPJ><{chave_tag}>{chave}</{chave_tag}><dhEvento>{_agora()}</dhEvento>'
           f'<tpEvento>{tp}</tpEvento><nSeqEvento>1</nSeqEvento><detEvento versaoEvento="{versao}">{det_xml}</detEvento>'
           f'</{inf_tag}></{raiz_tag}>')
    assinado = _assinar(db, filial.id, xml, id_ev, inf_tag)
    if _real():
        bruto = _soap(servico, assinado, db, filial.id)
        cstat = _ler(bruto, "cStat")
        prot = _ler(bruto, "nProt")
    else:
        cstat, prot = "135", _protocolo()
    return cstat, prot, assinado


def cancelar_cte(db: Session, cte, filial, justificativa: str) -> tuple[str, str | None, str]:
    if cte.estado != "AUTORIZADO":
        raise RegraNegocio("Só CT-e autorizado é cancelado")
    det = (f'<evCancCTe><descEvento>Cancelamento</descEvento><nProt>{cte.protocolo}</nProt>'
           f'<xJust>{_escapar(justificativa)}</xJust></evCancCTe>')
    r = _evento(db, filial, NS_CTE, "eventoCTe", "infEvento", "chCTe", cte.chave, "110111", det, "cte_evento", "4.00")
    if r[0] in EVENTO_OK:
        cte.estado = "CANCELADO"
    return r


def cancelar_mdfe(db: Session, m, filial, justificativa: str) -> tuple[str, str | None, str]:
    if m.estado != "AUTORIZADO":
        raise RegraNegocio("Só MDF-e autorizado (não encerrado) é cancelado")
    det = (f'<evCancMDFe><descEvento>Cancelamento</descEvento><nProt>{m.protocolo}</nProt>'
           f'<xJust>{_escapar(justificativa)}</xJust></evCancMDFe>')
    r = _evento(db, filial, NS_MDFE, "eventoMDFe", "infEvento", "chMDFe", m.chave, "110111", det, "mdfe_evento", "3.00")
    if r[0] in EVENTO_OK:
        m.estado = "CANCELADO"
    return r


def encerrar_mdfe(db: Session, m, filial, data: date, municipio: str) -> tuple[str, str | None, str]:
    if m.estado != "AUTORIZADO":
        raise RegraNegocio("Só MDF-e autorizado é encerrado")
    det = (f'<evEncMDFe><descEvento>Encerramento</descEvento><nProt>{m.protocolo}</nProt><dtEnc>{data:%Y-%m-%d}</dtEnc>'
           f'<cUF>{CODIGO_UF[m.uf_fim]}</cUF><cMun>{municipio}</cMun></evEncMDFe>')
    r = _evento(db, filial, NS_MDFE, "eventoMDFe", "infEvento", "chMDFe", m.chave, "110112", det, "mdfe_evento", "3.00")
    if r[0] in EVENTO_OK:
        m.estado, m.encerrado_em, m.municipio_encerramento = "ENCERRADO", data, municipio
    return r


def _suplemento(assinado: str, ns: str, inf_tag: str, supl_tag: str, qr_tag: str, url: str) -> str:
    """Grupo de QR Code (obrigatório no CT-e 4.00 e no MDF-e 3.00) entre o grupo assinado e a Signature."""
    raiz = etree.fromstring(assinado.encode())
    inf = raiz.find(f"{{{ns}}}{inf_tag}")
    supl = etree.Element(f"{{{ns}}}{supl_tag}")
    etree.SubElement(supl, f"{{{ns}}}{qr_tag}").text = url
    raiz.insert(list(raiz).index(inf) + 1, supl)
    return '<?xml version="1.0" encoding="UTF-8"?>' + etree.tostring(raiz, encoding="unicode")


def qr_cte(chave: str) -> str:
    return f"https://dfe-portal.svrs.rs.gov.br/cte/qrCode?chCTe={chave}&tpAmb={_ambiente()}"


def qr_mdfe(chave: str) -> str:
    return f"https://dfe-portal.svrs.rs.gov.br/mdfe/qrCode?chMDFe={chave}&tpAmb={_ambiente()}"


def _escapar(texto: str) -> str:
    return texto.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# ---- NFS-e padrão nacional ---------------------------------------------------------------------------

def calcular_nfse(n) -> None:
    """ISS sobre (serviço − deduções − desconto incondicionado); líquido desconta o ISS retido e as retenções."""
    base = q(n.valor_servico - n.deducoes - n.desconto_incondicionado)
    if base < 0:
        raise RegraNegocio("Deduções e descontos maiores que o valor do serviço")
    if not 0 <= n.aliquota_iss <= 5:
        raise RegraNegocio("Alíquota do ISS entre 0% e 5% (LC 116/2003)")
    if n.aliquota_iss and n.aliquota_iss < 2 and n.regime_especial != 6:
        raise RegraNegocio("Alíquota mínima do ISS é 2% (LC 157/2016), exceto Simples Nacional")
    n.base_iss = base
    n.valor_iss = q(base * n.aliquota_iss / 100)
    retencoes = n.retencao_pis + n.retencao_cofins + n.retencao_csll + n.retencao_irrf + n.retencao_inss
    n.valor_liquido = q(n.valor_servico - n.desconto_incondicionado - n.desconto_condicionado - retencoes
                        - (n.valor_iss if n.iss_retido else 0))


def id_dps(filial, serie: str, numero: int) -> str:
    return f"DPS{filial.codigo_ibge}2{filial.cnpj:0>14}{int(serie):05d}{numero:015d}"


def gerar_dps(n, filial, tomador) -> str:
    ns, amb = NS_NFSE, _ambiente()
    raiz = etree.Element(f"{{{ns}}}DPS", nsmap={None: ns})
    raiz.set("versao", "1.00")
    inf = _sub(raiz, ns, "infDPS")
    inf.set("Id", id_dps(filial, n.serie, n.numero_dps))
    for t, v in (("tpAmb", amb), ("dhEmi", _agora()), ("verAplic", "ERP1.0"), ("serie", int(n.serie)), ("nDPS", n.numero_dps),
                 ("dCompet", f"{n.competencia:%Y-%m-%d}"), ("tpEmit", 1), ("cLocEmi", filial.codigo_ibge)):
        _sub(inf, ns, t, v)
    prest = _sub(inf, ns, "prest")
    _sub(prest, ns, "CNPJ", filial.cnpj)
    if filial.inscricao_municipal:
        _sub(prest, ns, "IM", filial.inscricao_municipal)
    reg = _sub(prest, ns, "regTrib")
    _sub(reg, ns, "opSimpNac", 1 if filial.crt == 3 else 3)
    _sub(reg, ns, "regEspTrib", n.regime_especial)
    toma = _sub(inf, ns, "toma")
    _sub(toma, ns, "CPF" if tomador.tipo_pessoa == "F" else "CNPJ", tomador.cpf_cnpj)
    _sub(toma, ns, "xNome", tomador.nome)
    if tomador.codigo_ibge:
        end = _sub(toma, ns, "end")
        nac = _sub(end, ns, "endNac")
        _sub(nac, ns, "cMun", tomador.codigo_ibge)
        _sub(nac, ns, "CEP", tomador.cep or "00000000")
        _sub(end, ns, "xLgr", tomador.logradouro or "NAO INFORMADO")
        _sub(end, ns, "nro", tomador.numero or "S/N")
        _sub(end, ns, "xBairro", tomador.bairro or "NAO INFORMADO")
    if tomador.email:
        _sub(toma, ns, "email", tomador.email)
    serv = _sub(inf, ns, "serv")
    _sub(_sub(serv, ns, "locPrest"), ns, "cLocPrestacao", n.municipio_prestacao)
    cs = _sub(serv, ns, "cServ")
    _sub(cs, ns, "cTribNac", n.codigo_tributacao_nacional)
    if n.codigo_tributacao_municipal:
        _sub(cs, ns, "cTribMun", n.codigo_tributacao_municipal)
    _sub(cs, ns, "xDescServ", n.discriminacao[:2000])
    if n.codigo_nbs:
        _sub(cs, ns, "cNBS", n.codigo_nbs)
    val = _sub(inf, ns, "valores")
    _sub(_sub(val, ns, "vServPrest"), ns, "vServ", _v(n.valor_servico))
    if n.desconto_incondicionado or n.desconto_condicionado:
        d = _sub(val, ns, "vDescCondIncond")
        if n.desconto_incondicionado:
            _sub(d, ns, "vDescIncond", _v(n.desconto_incondicionado))
        if n.desconto_condicionado:
            _sub(d, ns, "vDescCond", _v(n.desconto_condicionado))
    if n.deducoes:
        _sub(_sub(val, ns, "vDedRed"), ns, "vDR", _v(n.deducoes))
    trib = _sub(val, ns, "trib")
    tm = _sub(trib, ns, "tribMun")
    _sub(tm, ns, "tribISSQN", 1)
    _sub(tm, ns, "tpRetISSQN", 2 if n.iss_retido else 1)
    if filial.crt == 3:
        _sub(tm, ns, "pAliq", _v(n.aliquota_iss))
    if n.retencao_inss or n.retencao_irrf or n.retencao_csll or n.retencao_pis or n.retencao_cofins:
        tf = _sub(trib, ns, "tribFed")
        if n.retencao_pis or n.retencao_cofins:
            pc = _sub(tf, ns, "piscofins")
            _sub(pc, ns, "CST", "01")
            _sub(pc, ns, "vPis", _v(n.retencao_pis))
            _sub(pc, ns, "vCofins", _v(n.retencao_cofins))
            _sub(pc, ns, "tpRetPisCofins", 1)
        for t, v in (("vRetCP", n.retencao_inss), ("vRetIRRF", n.retencao_irrf), ("vRetCSLL", n.retencao_csll)):
            if v:
                _sub(tf, ns, t, _v(v))
    _sub(_sub(trib, ns, "totTrib"), ns, "indTotTrib", 0)
    return '<?xml version="1.0" encoding="UTF-8"?>' + etree.tostring(raiz, encoding="unicode")


def chave_nfse(filial, numero_nfse: int, emissao: date) -> str:
    corpo = f"{filial.codigo_ibge}2{2 if len(filial.cnpj) == 14 else 1}{filial.cnpj:0>14}{numero_nfse:013d}{emissao:%y%m}{secrets.randbelow(10**9):09d}"
    return corpo + str(mod11_chave(corpo))


def _simular_nfse(n, filial, dps_assinada: str) -> dict:
    numero = n.numero_dps
    chave = chave_nfse(filial, numero, date.today())
    corpo = dps_assinada.split("?>", 1)[-1]
    nfse = (f'<?xml version="1.0" encoding="UTF-8"?><NFSe xmlns="{NS_NFSE}" versao="1.00"><infNFSe Id="NFS{chave}">'
            f'<xLocEmi>{filial.cidade}</xLocEmi><xLocPrestacao>{filial.cidade}</xLocPrestacao><nNFSe>{numero}</nNFSe>'
            f'<cLocIncid>{n.municipio_prestacao}</cLocIncid><verAplic>SIMULADO</verAplic><ambGer>2</ambGer><tpEmis>1</tpEmis>'
            f'<procEmi>1</procEmi><cStat>100</cStat><dhProc>{_agora()}</dhProc><nDFSe>{_protocolo()}</nDFSe>'
            f'<valores><vBC>{_v(n.base_iss)}</vBC><pAliqAplic>{_v(n.aliquota_iss)}</pAliqAplic><vISSQN>{_v(n.valor_iss)}</vISSQN>'
            f'<vLiq>{_v(n.valor_liquido)}</vLiq></valores>{corpo}</infNFSe></NFSe>')
    return {"chaveAcesso": chave, "nfseXmlGZipB64": _gzip_b64(nfse), "idDps": id_dps(filial, n.serie, n.numero_dps)}


def _rest_nfse(db: Session, filial_id: int, metodo: str, caminho: str, corpo: dict | None) -> dict:
    import httpx

    from app.modules.fiscal import certificados, sefaz
    pfx, senha = certificados.credencial_tls(db, filial_id)
    with httpx.Client(verify=sefaz._contexto_tls(pfx, senha), timeout=settings.fiscal_timeout) as c:
        r = c.request(metodo, f"{SEFIN_NACIONAL[_ambiente()]}{caminho}", json=corpo)
    try:
        dados = r.json()
    except ValueError:
        dados = {"erro": r.text[:500]}
    if r.status_code >= 400:
        erros = dados.get("erros") or dados.get("erro") or dados
        raise RegraNegocio(f"Sefin Nacional recusou ({r.status_code}): {json.dumps(erros, ensure_ascii=False)[:400]}")
    return dados


def transmitir_nfse(db: Session, n, filial, tomador) -> None:
    if n.estado not in ("RASCUNHO", "REJEITADO"):
        raise RegraNegocio(f"NFS-e {n.estado.lower()}")
    calcular_nfse(n)
    n.xml = gerar_dps(n, filial, tomador)
    ref = id_dps(filial, n.serie, n.numero_dps)
    assinado = _assinar(db, filial.id, n.xml, ref, "infDPS", "sha256")
    try:
        resp = _rest_nfse(db, filial.id, "POST", "/nfse", {"dpsXmlGZipB64": _gzip_b64(assinado)}) if _real() \
            else _simular_nfse(n, filial, assinado)
    except RegraNegocio as e:
        n.estado, n.motivo, n.cstat = "REJEITADO", str(e)[:255], "999"
        return
    n.chave = resp["chaveAcesso"]
    n.xml_autorizado = _desgzip(resp["nfseXmlGZipB64"])
    n.numero_nfse = _ler(n.xml_autorizado, "nNFSe")
    n.protocolo = _ler(n.xml_autorizado, "nDFSe") or n.chave
    n.estado, n.cstat, n.motivo, n.autorizado_em = "AUTORIZADO", "100", "NFS-e gerada", datetime.now()


def cancelar_nfse(db: Session, n, filial, justificativa: str, codigo_motivo: int = 1) -> tuple[str, str | None, str]:
    """Evento e101101 (cancelamento): 1 erro na emissão, 2 serviço não prestado, 9 outros."""
    if n.estado != "AUTORIZADO":
        raise RegraNegocio("Só NFS-e autorizada é cancelada")
    id_ev = f"PRE{n.chave}101101"
    xml = (f'<?xml version="1.0" encoding="UTF-8"?><pedRegEvento xmlns="{NS_NFSE}" versao="1.00"><infPedReg Id="{id_ev}">'
           f'<tpAmb>{_ambiente()}</tpAmb><verAplic>ERP1.0</verAplic><dhEvento>{_agora()}</dhEvento><CNPJAutor>{filial.cnpj}</CNPJAutor>'
           f'<chNFSe>{n.chave}</chNFSe><nPedRegEvento>1</nPedRegEvento><e101101><xDesc>Cancelamento de NFS-e</xDesc>'
           f'<cMotivo>{codigo_motivo}</cMotivo><xMotivo>{_escapar(justificativa)}</xMotivo></e101101></infPedReg></pedRegEvento>')
    assinado = _assinar(db, filial.id, xml, id_ev, "infPedReg", "sha256")
    if _real():
        _rest_nfse(db, filial.id, "POST", f"/nfse/{n.chave}/eventos", {"pedidoRegistroEventoXmlGZipB64": _gzip_b64(assinado)})
    n.estado = "CANCELADO"
    return "135", _protocolo(), assinado


# ---- NF-e complementar (finNFe = 2) -----------------------------------------------------------------

def gerar_complementar(c, filial, mov_origem) -> str:
    """NF-e complementar: um item que leva só o valor complementado (preço ou imposto), com NFref à original."""
    from xml.etree import ElementTree as ET

    from app.modules.fiscal import nfe as gerador
    ns, amb = NS_NFE, _ambiente()
    S = gerador._sub
    raiz = ET.Element(f"{{{ns}}}NFe")
    inf = S(raiz, "infNFe")
    inf.set("versao", "4.00")
    inf.set("Id", f"NFe{c.chave}")
    parceiro = mov_origem.parceiro
    ide = S(inf, "ide")
    for t, v in (("cUF", CODIGO_UF[filial.uf]), ("cNF", c.chave[35:43]), ("natOp", f"Complemento de {c.tipo.lower()}"),
                 ("mod", "55"), ("serie", int(c.serie)), ("nNF", c.numero), ("dhEmi", _agora().replace("-04:00", "-03:00")),
                 ("tpNF", 1 if mov_origem.tipo.efeito_fiscal == "SAIDA" else 0),
                 ("idDest", 2 if parceiro and parceiro.uf != filial.uf else 1), ("cMunFG", filial.codigo_ibge), ("tpImp", 1),
                 ("tpEmis", 1), ("cDV", c.chave[-1]), ("tpAmb", amb), ("finNFe", 2),
                 ("indFinal", 1 if parceiro and parceiro.consumidor_final else 0), ("indPres", 0), ("procEmi", 0),
                 ("verProc", "ERP 1.0")):
        S(ide, t, v)
    S(S(ide, "NFref"), "refNFe", c.chave_referenciada)
    emit = S(inf, "emit")
    S(emit, "CNPJ", filial.cnpj)
    S(emit, "xNome", filial.razao_social)
    ender = S(emit, "enderEmit")
    for t, v in (("xLgr", filial.logradouro or "NAO INFORMADO"), ("nro", filial.numero or "S/N"),
                 ("xBairro", filial.bairro or "NAO INFORMADO"), ("cMun", filial.codigo_ibge), ("xMun", filial.cidade),
                 ("UF", filial.uf), ("CEP", filial.cep or "00000000"), ("cPais", "1058"), ("xPais", "BRASIL")):
        S(ender, t, v)
    S(emit, "IE", filial.inscricao_estadual or "ISENTO")
    S(emit, "CRT", filial.crt)
    if parceiro:
        dest = S(inf, "dest")
        S(dest, "CPF" if parceiro.tipo_pessoa == "F" else "CNPJ", parceiro.cpf_cnpj)
        S(dest, "xNome", "NF-E EMITIDA EM AMBIENTE DE HOMOLOGACAO - SEM VALOR FISCAL" if amb == 2 else parceiro.nome)
        e = S(dest, "enderDest")
        for t, v in (("xLgr", parceiro.logradouro or "NAO INFORMADO"), ("nro", parceiro.numero or "S/N"),
                     ("xBairro", parceiro.bairro or "NAO INFORMADO"), ("cMun", parceiro.codigo_ibge or "9999999"),
                     ("xMun", parceiro.cidade or "NAO INFORMADO"), ("UF", parceiro.uf), ("CEP", parceiro.cep or "00000000"),
                     ("cPais", "1058"), ("xPais", "BRASIL")):
            S(e, t, v)
        S(dest, "indIEDest", parceiro.contribuinte_icms)
        if parceiro.contribuinte_icms == 1:
            S(dest, "IE", parceiro.inscricao_estadual)
    item = mov_origem.itens[0]
    det = S(inf, "det")
    det.set("nItem", "1")
    prod = S(det, "prod")
    preco = c.tipo == "PRECO"
    for t, v in (("cProd", item.produto.codigo), ("cEAN", "SEM GTIN"), ("xProd", c.descricao[:120]), ("NCM", item.produto.ncm),
                 ("CFOP", c.cfop), ("uCom", item.produto.unidade), ("qCom", "0.0000"), ("vUnCom", "0.0000"),
                 ("vProd", _v(c.valor_produtos if preco else 0)), ("cEANTrib", "SEM GTIN"), ("uTrib", item.produto.unidade),
                 ("qTrib", "0.0000"), ("vUnTrib", "0.0000"), ("indTot", 1)):
        S(prod, t, v)
    imposto = S(det, "imposto")
    icms = S(S(imposto, "ICMS"), "ICMS00" if filial.crt == 3 else "ICMSSN900")
    if filial.crt == 3:
        for t, v in (("orig", 0), ("CST", "00"), ("modBC", 3), ("vBC", _v(c.bc_icms)),
                     ("pICMS", _v(c.valor_icms * 100 / c.bc_icms if c.bc_icms else 0, 4)), ("vICMS", _v(c.valor_icms))):
            S(icms, t, v)
    else:
        S(icms, "orig", 0)
        S(icms, "CSOSN", "900")
    for nome in ("PIS", "COFINS"):
        g = S(S(imposto, nome), f"{nome}Outr")
        for t, v in (("CST", "49"), ("vBC", "0.00"), (f"p{nome}", "0.0000"), (f"v{nome}", "0.00")):
            S(g, t, v)
    tot = S(S(inf, "total"), "ICMSTot")
    for t, v in (("vBC", c.bc_icms), ("vICMS", c.valor_icms), ("vICMSDeson", 0), ("vFCP", 0), ("vBCST", 0),
                 ("vST", c.valor_icms_st), ("vFCPST", 0), ("vFCPSTRet", 0), ("vProd", c.valor_produtos if preco else 0),
                 ("vFrete", 0), ("vSeg", 0), ("vDesc", 0), ("vII", 0), ("vIPI", c.valor_ipi), ("vIPIDevol", 0), ("vPIS", 0),
                 ("vCOFINS", 0), ("vOutro", 0), ("vNF", c.valor_total)):
        S(tot, t, _v(v))
    S(S(inf, "transp"), "modFrete", 9)
    dp = S(S(inf, "pag"), "detPag")
    S(dp, "tPag", "90")
    S(dp, "vPag", "0.00")
    S(S(inf, "infAdic"), "infCpl", f"NF-e complementar de {c.tipo.lower()} ref. chave {c.chave_referenciada}. {c.justificativa}"[:5000])
    ET.register_namespace("", ns)
    return '<?xml version="1.0" encoding="UTF-8"?>' + ET.tostring(raiz, encoding="unicode")


def transmitir_complementar(db: Session, c, filial, mov_origem) -> None:
    from app.modules.fiscal import eventos, sefaz
    if c.estado not in ("RASCUNHO", "REJEITADO"):
        raise RegraNegocio(f"Complementar {c.estado.lower()}")
    c.xml = gerar_complementar(c, filial, mov_origem)
    assinado = _assinar(db, filial.id, c.xml, f"NFe{c.chave}", "infNFe")
    from app.modules.fiscal import certificados
    cred = certificados.credencial_tls(db, filial.id) if _real() else None
    ret = sefaz.autorizar(assinado, c.chave, filial.uf, _ambiente(), cred)
    c.cstat, c.motivo = ret.cstat, (ret.motivo or "")[:255]
    if ret.cstat in sefaz.AUTORIZADA:
        c.estado, c.protocolo, c.autorizado_em = "AUTORIZADO", ret.protocolo, datetime.now()
        c.xml_autorizado = eventos.montar_nfeproc(assinado, ret.xml_protocolo, _ambiente())
    else:
        c.estado = "REJEITADO"
