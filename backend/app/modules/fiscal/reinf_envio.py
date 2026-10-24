"""EFD-Reinf ponta a ponta (ERP-0151): R-1000, R-2010, R-4020, R-2098/R-2099 e R-4098/R-4099 assinados em RSA-SHA256, lote
assíncrono, envio e consulta do protocolo.

- Cada evento é assinado no elemento `evt*` (atributo `id`), com a Signature irmã dele dentro de `<Reinf>`.
- O lote (`envioLoteEventosAssincrono`) reúne até 50 eventos.
- Modo REAL: POST /recepcao/lotes e GET /consulta/lotes/{protocolo} na API da Reinf, com TLS mútuo (certificado A1).
- Modo SIMULADO: protocolo e recibos gerados localmente; a assinatura é real.
"""
import secrets
from datetime import datetime
from xml.sax.saxutils import escape

from lxml import etree
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio, q
from app.config import settings
from app.modules.fiscal import reinf
from app.modules.fiscal.apuracao_models import EventoReinf, LoteReinf

NS_LOTE = "http://www.reinf.esocial.gov.br/schemas/envioLoteEventosAssincrono/v1_00_00"
NS_1000 = "http://www.reinf.esocial.gov.br/schemas/evtInfoContribuinte/v2_01_02"
NS_2099 = "http://www.reinf.esocial.gov.br/schemas/evtFechamento/v2_01_02"
NS_2098 = "http://www.reinf.esocial.gov.br/schemas/evtReabreEvPer/v2_01_02"
NS_4098 = "http://www.reinf.esocial.gov.br/schemas/evt4098Reabertura/v2_01_02"
NS_4099 = "http://www.reinf.esocial.gov.br/schemas/evt4099FechamentoDirf/v2_01_02"
API_REINF = {2: "https://pre-reinf.receita.economia.gov.br", 1: "https://reinf.receita.economia.gov.br"}
MAX_LOTE = 50


def _real() -> bool:
    return settings.fiscal_sefaz_modo == "REAL"


def _ide_contri(filial) -> str:
    return f"<ideContri><tpInsc>1</tpInsc><nrInsc>{filial.cnpj[:8]}</nrInsc></ideContri>"


def _resp(responsavel: dict | None) -> str:
    """ideRespInf (opcional nos fechamentos): só vai quando o responsável foi informado."""
    if not responsavel:
        return ""
    return (f"<ideRespInf><nmResp>{escape(responsavel['nome'][:70])}</nmResp><cpfResp>{responsavel['cpf']}</cpfResp>"
            + (f"<telefone>{responsavel['telefone']}</telefone>" if responsavel.get("telefone") else "")
            + (f"<email>{escape(responsavel['email'])}</email>" if responsavel.get("email") else "") + "</ideRespInf>")


def validar_responsavel(responsavel: dict | None, obrigatorio: bool) -> None:
    from app.common import cpf_valido
    if not responsavel:
        if obrigatorio:
            raise RegraNegocio("O R-1000 exige o contato responsável (nome e CPF)")
        return
    if not (responsavel.get("nome") or "").strip():
        raise RegraNegocio("Informe o nome do responsável")
    if not cpf_valido(responsavel.get("cpf") or ""):
        raise RegraNegocio("CPF do responsável inválido")


def evento_r1000(filial, competencia: str, ambiente: int, seq: int, responsavel: dict,
                 classificacao: str = "99") -> dict:
    """Informações do contribuinte (obrigatório antes dos periódicos; inclusão com início de validade)."""
    ident = reinf._id_evento(filial.cnpj, datetime.now(), seq)
    contato = (f"<contato><nmCtt>{escape(responsavel['nome'][:70])}</nmCtt><cpfCtt>{responsavel['cpf']}</cpfCtt>"
               + (f"<foneFixo>{responsavel['telefone']}</foneFixo>" if responsavel.get("telefone") else "")
               + (f"<email>{escape(responsavel['email'])}</email>" if responsavel.get("email") else "") + "</contato>")
    xml = (f'<Reinf xmlns="{NS_1000}"><evtInfoContri id="{ident}"><ideEvento><tpAmb>{ambiente}</tpAmb><procEmi>1</procEmi>'
           f"<verProc>ERP-1.0</verProc></ideEvento>{_ide_contri(filial)}<infoContri><inclusao><idePeriodo>"
           f"<iniValid>{competencia}</iniValid></idePeriodo><infoCadastro><classTrib>{classificacao}</classTrib>"
           f"<indEscrituracao>1</indEscrituracao><indDesoneracao>0</indDesoneracao><indAcordoIsenMulta>0</indAcordoIsenMulta>"
           f"<indSitPJ>0</indSitPJ>{contato}</infoCadastro></inclusao></infoContri></evtInfoContri></Reinf>")
    return {"evento": "R-1000", "id": ident, "beneficiario": None, "valor_retido": 0, "xml": xml}


def evento_fechamento(filial, competencia: str, ambiente: int, seq: int, serie: str, ha_2010: bool,
                      responsavel: dict | None = None) -> dict:
    """R-2099 (fecha a série R-2000) ou R-4099 (fecha a série R-4000) da competência."""
    ident = reinf._id_evento(filial.cnpj, datetime.now(), seq)
    ide = (f"<ideEvento><perApur>{competencia}</perApur><tpAmb>{ambiente}</tpAmb><procEmi>1</procEmi>"
           f"<verProc>ERP-1.0</verProc></ideEvento>{_ide_contri(filial)}{_resp(responsavel)}")
    if serie == "2099":
        xml = (f'<Reinf xmlns="{NS_2099}"><evtFechaEvPer id="{ident}">{ide}<infoFech><evtServTm>{"S" if ha_2010 else "N"}</evtServTm>'
               f"<evtServPr>N</evtServPr><evtAssDespRec>N</evtAssDespRec><evtAssDespRep>N</evtAssDespRep>"
               f"<evtComProd>N</evtComProd><evtCPRB>N</evtCPRB><evtAquis>N</evtAquis></infoFech></evtFechaEvPer></Reinf>")
        return {"evento": "R-2099", "id": ident, "beneficiario": None, "valor_retido": 0, "xml": xml}
    xml = (f'<Reinf xmlns="{NS_4099}"><evtFech id="{ident}">{ide}<infoFech><fechRet>0</fechRet></infoFech></evtFech></Reinf>')
    return {"evento": "R-4099", "id": ident, "beneficiario": None, "valor_retido": 0, "xml": xml}


def evento_reabertura(filial, competencia: str, ambiente: int, seq: int, serie: str) -> dict:
    """R-2098 / R-4098: reabre a série fechada para enviar retificações."""
    ident = reinf._id_evento(filial.cnpj, datetime.now(), seq)
    ide = (f"<ideEvento><perApur>{competencia}</perApur><tpAmb>{ambiente}</tpAmb><procEmi>1</procEmi>"
           f"<verProc>ERP-1.0</verProc></ideEvento>{_ide_contri(filial)}")
    if serie == "2098":
        return {"evento": "R-2098", "id": ident, "beneficiario": None, "valor_retido": 0,
                "xml": f'<Reinf xmlns="{NS_2098}"><evtReabreEvPer id="{ident}">{ide}</evtReabreEvPer></Reinf>'}
    return {"evento": "R-4098", "id": ident, "beneficiario": None, "valor_retido": 0,
            "xml": f'<Reinf xmlns="{NS_4098}"><evtReab id="{ident}">{ide}</evtReab></Reinf>'}


def _tag_evento(xml: str) -> str:
    raiz = etree.fromstring(xml.encode())
    return etree.QName(raiz[0]).localname


def _assinador(db: Session, filial_id: int):
    from app.modules.fiscal import assinatura, certificados
    chave, cert, _ = certificados.carregar_para_assinatura(db, filial_id)
    return lambda ev: assinatura.assinar(ev["xml"], ev["id"], _tag_evento(ev["xml"]), chave, cert, "sha256")


def montar_lote(filial, assinados: list[tuple[str, str]]) -> str:
    eventos = "".join(f'<evento Id="{ident}">{xml.split("?>", 1)[-1]}</evento>' for ident, xml in assinados)
    return (f'<Reinf xmlns="{NS_LOTE}"><envioLoteEventos><ideContribuinte><tpInsc>1</tpInsc>'
            f"<nrInsc>{filial.cnpj[:8]}</nrInsc></ideContribuinte><eventos>{eventos}</eventos></envioLoteEventos></Reinf>")


def _http(db: Session, filial_id: int, metodo: str, caminho: str, corpo: str | None = None) -> str:
    import httpx

    from app.modules.fiscal import certificados, sefaz
    pfx, senha = certificados.credencial_tls(db, filial_id)
    with httpx.Client(verify=sefaz._contexto_tls(pfx, senha), timeout=settings.fiscal_timeout) as c:
        r = c.request(metodo, f"{API_REINF[settings.fiscal_ambiente]}{caminho}", content=corpo.encode() if corpo else None,
                      headers={"Content-Type": "application/xml"})
    if r.status_code >= 400:
        raise RegraNegocio(f"Reinf respondeu {r.status_code}: {r.text[:300]}")
    return r.text


def _ids_unicos(db: Session, filial, eventos: list[dict]) -> None:
    """O Id do evento (ID + inscrição + data-hora + sequencial) não pode se repetir, nem entre lotes do mesmo segundo."""
    agora = datetime.now()
    prefixo = reinf._id_evento(filial.cnpj, agora, 0)[:-5]
    usados = set(db.scalars(select(EventoReinf.id_evento).where(EventoReinf.id_evento.like(f"{prefixo}%"))))
    seq = 1
    for ev in eventos:
        while f"{prefixo}{seq:05d}" in usados:
            seq += 1
        novo = f"{prefixo}{seq:05d}"
        usados.add(novo)
        ev["xml"] = ev["xml"].replace(f'id="{ev["id"]}"', f'id="{novo}"', 1)
        ev["id"] = novo


def _recibos_anteriores(db: Session, filial_id: int, competencia: str) -> dict[tuple, str]:
    """(evento, referência) → recibo dos eventos aceitos nos lotes já processados da competência."""
    linhas = db.execute(select(EventoReinf.evento, EventoReinf.referencia, EventoReinf.recibo)
                        .join(LoteReinf, LoteReinf.id == EventoReinf.lote_id)
                        .where(LoteReinf.filial_id == filial_id, LoteReinf.competencia == competencia,
                               EventoReinf.estado == "ACEITO").order_by(EventoReinf.id)).all()
    return {(e, r): rec for e, r, rec in linhas if rec}


def enviar(db: Session, filial, competencia: str, incluir_r1000: bool = False, fechar: bool = True,
           retificar: bool = False, usuario_id: int | None = None, responsavel: dict | None = None,
           classificacao_tributaria: str = "99") -> LoteReinf:
    """Gera os eventos da competência (R-2010/R-4020 das retenções), os de fechamento e envia num lote assinado.

    Com `retificar`, reabre as séries fechadas (R-2098/R-4098) e reenvia os periódicos com indRetif 2 e o recibo
    do evento original; os que não tinham recibo entram como originais."""
    enviado = db.scalar(select(LoteReinf).where(LoteReinf.filial_id == filial.id, LoteReinf.competencia == competencia,
                                                LoteReinf.estado.in_(("ENVIADO", "PROCESSADO")))
                        .order_by(LoteReinf.id.desc()).limit(1))
    if enviado is not None and not retificar:
        raise RegraNegocio(f"Competência {competencia} já enviada: para corrigir, envie uma retificação")
    if retificar and (enviado is None or enviado.estado != "PROCESSADO"):
        raise RegraNegocio("Só se retifica competência com lote processado (consulte o protocolo antes)")
    validar_responsavel(responsavel, incluir_r1000)
    ambiente = settings.fiscal_ambiente
    eventos = []
    if incluir_r1000:
        eventos.append(evento_r1000(filial, competencia, ambiente, 90000, responsavel, classificacao_tributaria))
    try:
        periodicos = reinf.gerar(db, filial, competencia, ambiente)
    except RegraNegocio:
        periodicos = []
    tem_2010 = any(e["evento"] == "R-2010" for e in periodicos)
    tem_4020 = any(e["evento"] == "R-4020" for e in periodicos)
    if retificar:
        recibos = _recibos_anteriores(db, filial.id, competencia)
        if any(e == "R-2099" for e, _ in recibos):
            eventos.append(evento_reabertura(filial, competencia, ambiente, 90003, "2098"))
        if any(e == "R-4099" for e, _ in recibos):
            eventos.append(evento_reabertura(filial, competencia, ambiente, 90004, "4098"))
        for ev in periodicos:
            recibo = recibos.get((ev["evento"], ev.get("beneficiario")))
            if recibo:
                ev["xml"] = ev["xml"].replace("<indRetif>1</indRetif>",
                                              f"<indRetif>2</indRetif><nrRecibo>{escape(recibo)}</nrRecibo>", 1)
                ev["retifica"] = recibo
    eventos += periodicos
    if fechar:
        if tem_2010 or not periodicos:
            eventos.append(evento_fechamento(filial, competencia, ambiente, 90001, "2099", tem_2010, responsavel))
        if tem_4020 or not periodicos:
            eventos.append(evento_fechamento(filial, competencia, ambiente, 90002, "4099", False, responsavel))
    if len(eventos) > MAX_LOTE:
        raise RegraNegocio(f"{len(eventos)} eventos: o lote aceita até {MAX_LOTE}; envie em partes")
    _ids_unicos(db, filial, eventos)
    assinar = _assinador(db, filial.id)
    assinados = [(ev, assinar(ev)) for ev in eventos]
    lote = LoteReinf(filial_id=filial.id, competencia=competencia, usuario_id=usuario_id, retificacao=retificar,
                     xml_lote=montar_lote(filial, [(ev["id"], xml) for ev, xml in assinados]))
    db.add(lote)
    db.flush()
    for ev, xml in assinados:
        db.add(EventoReinf(lote_id=lote.id, evento=ev["evento"], id_evento=ev["id"], referencia=ev.get("beneficiario"),
                           valor_retido=q(ev.get("valor_retido") or 0), xml_assinado=xml,
                           recibo_retificado=ev.get("retifica")))
    if _real():
        resposta = _http(db, filial.id, "POST", "/recepcao/lotes", lote.xml_lote)
        raiz = etree.fromstring(resposta.encode())
        lote.protocolo = next((el.text for el in raiz.iter() if etree.QName(el).localname == "protocoloEnvio"), None)
        lote.retorno = resposta
        if not lote.protocolo:
            raise RegraNegocio(f"Reinf não devolveu protocolo: {resposta[:300]}")
    else:
        lote.protocolo = f"1.{datetime.now():%Y%m}.{secrets.randbelow(10**12):012d}"
        lote.retorno = "SIMULADO"
    lote.estado, lote.enviado_em = "ENVIADO", datetime.now()
    db.flush()
    return lote


def consultar(db: Session, lote: LoteReinf) -> LoteReinf:
    """Busca o resultado do lote: recibo de cada evento aceito, ocorrências dos rejeitados."""
    if lote.estado != "ENVIADO":
        raise RegraNegocio("Lote não está aguardando processamento")
    eventos = {e.id_evento: e for e in db.scalars(select(EventoReinf).where(EventoReinf.lote_id == lote.id))}
    if _real():
        resposta = _http(db, lote.filial_id, "GET", f"/consulta/lotes/{lote.protocolo}")
        raiz = etree.fromstring(resposta.encode())
        for ret in (el for el in raiz.iter() if etree.QName(el).localname == "evento"):
            ident = ret.get("Id") or ret.get("id")
            ev = eventos.get(ident)
            if ev is None:
                continue
            recibo = next((el.text for el in ret.iter() if etree.QName(el).localname in ("nrRecArqBase", "nrRecibo")), None)
            cd = next((el.text for el in ret.iter() if etree.QName(el).localname == "cdRetorno"), "0")
            ev.estado = "ACEITO" if cd == "0" and recibo else "REJEITADO"
            ev.recibo = recibo
            ev.ocorrencias = " | ".join(el.text or "" for el in ret.iter() if etree.QName(el).localname == "dscResp")[:2000] or None
        lote.retorno = resposta
    else:
        for ev in eventos.values():
            ev.estado, ev.recibo = "ACEITO", ev.recibo or f"{secrets.randbelow(10**6):06d}-{datetime.now():%Y}-{secrets.randbelow(10**10):010d}"
    if any(e.estado == "REJEITADO" for e in eventos.values()):
        lote.estado = "REJEITADO"
    elif all(e.estado == "ACEITO" for e in eventos.values()):
        lote.estado = "PROCESSADO"
    db.flush()
    return lote
