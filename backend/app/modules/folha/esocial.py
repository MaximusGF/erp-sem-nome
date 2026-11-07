"""Eventos do eSocial (leiaute S-1.3): geração do XML a partir dos fatos do RH, lote, retorno, retificação
e exclusão. A ordem de envio é validada (não há desligamento sem admissão processada, nem remuneração em
período já fechado). O envio ao webservice do governo usa o lote gerado aqui; o retorno é registrado no evento."""
from datetime import date, datetime
from xml.etree import ElementTree as ET

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.core.models import Filial
from app.modules.core.service import proximo_numero_coligada
from app.modules.folha.rh_models import EventoESocial, RetornoESocial

VERSAO = "S-1.3"
NOMES = {
    "S-1200": ("evtRemun", "Remuneração do trabalhador"),
    "S-1298": ("evtReabreEvPer", "Reabertura dos eventos periódicos"),
    "S-1299": ("evtFechaEvPer", "Fechamento dos eventos periódicos"),
    "S-2200": ("evtAdmissao", "Admissão do trabalhador"),
    "S-2206": ("evtAltContratual", "Alteração contratual"),
    "S-2210": ("evtCAT", "Comunicação de acidente de trabalho"),
    "S-2220": ("evtMonit", "Monitoramento da saúde do trabalhador (ASO)"),
    "S-2230": ("evtAfastTemp", "Afastamento temporário"),
    "S-2240": ("evtExpRisco", "Condições ambientais do trabalho"),
    "S-2299": ("evtDeslig", "Desligamento"),
    "S-3000": ("evtExclusao", "Exclusão de evento"),
}
PERIODICOS = ("S-1200",)
NAO_RETIFICAVEIS = ("S-1298", "S-1299", "S-3000")
PENDENTES = ("PENDENTE", "REJEITADO")


def _identificador(db: Session, coligada_id: int, cnpj: str) -> str:
    seq = proximo_numero_coligada(db, coligada_id, "ESOCIAL_ID") % 100000
    return f"ID1{cnpj[:8]}000000{datetime.now():%Y%m%d%H%M%S}{seq:05d}"


def _xml(tipo: str, identificador: str, cnpj: str, campos: dict, ind_retif: int = 1,
         recibo_original: str | None = None) -> str:
    tag, _ = NOMES[tipo]
    raiz = ET.Element("eSocial", xmlns=f"http://www.esocial.gov.br/schema/evt/{tag}/v_S_01_03_00")
    evt = ET.SubElement(raiz, tag, Id=identificador)
    ide = ET.SubElement(evt, "ideEvento")
    if tipo not in ("S-1298", "S-1299", "S-3000"):
        ET.SubElement(ide, "indRetif").text = str(ind_retif)
        if recibo_original:
            ET.SubElement(ide, "nrRecibo").text = recibo_original
    if "perApur" in campos:
        ET.SubElement(ide, "perApur").text = campos["perApur"]
    ET.SubElement(ide, "tpAmb").text = "2"  # produção restrita até a homologação do certificado
    ET.SubElement(ide, "procEmi").text = "1"
    ET.SubElement(ide, "verProc").text = "ERP-RH-1.0"
    emp = ET.SubElement(evt, "ideEmpregador")
    ET.SubElement(emp, "tpInsc").text = "1"
    ET.SubElement(emp, "nrInsc").text = cnpj[:8]

    def montar(pai, dados):
        for chave, valor in dados.items():
            if chave == "perApur" or valor is None:
                continue
            if isinstance(valor, dict):
                montar(ET.SubElement(pai, chave), valor)
            elif isinstance(valor, list):
                for item in valor:
                    montar(ET.SubElement(pai, chave), item)
            else:
                ET.SubElement(pai, chave).text = str(valor)
    montar(evt, campos)
    return ET.tostring(raiz, encoding="unicode")


def gerar(db: Session, *, tipo: str, filial_id: int, origem: str, origem_id: int | None, campos: dict,
          funcionario=None, competencia: date | None = None, descricao: str | None = None,
          retificado: EventoESocial | None = None) -> EventoESocial:
    filial = db.get(Filial, filial_id)
    ident = _identificador(db, filial.coligada_id, filial.cnpj)
    ev = EventoESocial(
        coligada_id=filial.coligada_id, filial_id=filial_id, tipo=tipo,
        descricao=(descricao or NOMES[tipo][1])[:120], empregador=filial.cnpj[:8],
        trabalhador_cpf=funcionario.cpf if funcionario is not None else campos.get("cpfTrab"),
        funcionario_id=funcionario.id if funcionario is not None else None, versao_leiaute=VERSAO,
        identificador=ident, competencia=competencia, origem=origem, origem_id=origem_id,
        xml=_xml(tipo, ident, filial.cnpj, campos, 2 if retificado else 1,
                 retificado.recibo if retificado else None),
        status="PENDENTE", retificado_id=retificado.id if retificado else None)
    db.add(ev)
    db.flush()
    return ev


# ---- campos por evento ------------------------------------------------------------------

def campos_trabalhador(f) -> dict:
    return {"cpfTrab": f.cpf, "matricula": f.matricula}


def admissao(db: Session, f, origem: str, origem_id: int) -> EventoESocial:
    campos = {"trabalhador": {"cpfTrab": f.cpf, "nmTrab": f.nome, "sexo": f.sexo,
                              "nascimento": {"dtNascto": f.data_nascimento.isoformat()}},
              "vinculo": {"matricula": f.matricula, "tpRegTrab": "1", "tpRegPrev": "1",
                          "infoCeletista": {"dtAdm": f.data_admissao.isoformat(), "tpAdmissao": "1",
                                            "tpRegJor": "1", "natAtividade": "1"},
                          "infoContrato": {"nmCargo": f.cargo.descricao if f.cargo else "", "CBOCargo": f.cargo.cbo
                                           if f.cargo else "", "vrSalFx": f"{f.salario:.2f}",
                                           "undSalFixo": "5" if f.tipo_salario == "MENSALISTA" else "1",
                                           "tpContr": "2" if f.tipo_contrato == "EXPERIENCIA" else "1",
                                           "dtTerm": f.data_fim_experiencia.isoformat()
                                           if f.data_fim_experiencia else None}}}
    return gerar(db, tipo="S-2200", filial_id=f.filial_id, origem=origem, origem_id=origem_id, campos=campos,
                 funcionario=f, descricao=f"Admissão {f.matricula} - {f.nome}")


def alteracao_contratual(db: Session, f, vigencia: date, origem_id: int) -> EventoESocial:
    campos = {"ideVinculo": campos_trabalhador(f),
              "altContratual": {"dtAlteracao": vigencia.isoformat(),
                                "infoContrato": {"nmCargo": f.cargo.descricao if f.cargo else "",
                                                 "CBOCargo": f.cargo.cbo if f.cargo else "",
                                                 "vrSalFx": f"{f.salario:.2f}"}}}
    return gerar(db, tipo="S-2206", filial_id=f.filial_id, origem="MOVIMENTACAO", origem_id=origem_id,
                 campos=campos, funcionario=f, descricao=f"Alteração contratual {f.matricula} em {vigencia:%d/%m/%Y}")


def afastamento(db: Session, f, a, termino: bool = False) -> EventoESocial:
    info = ({"fimAfastamento": {"dtTermAfast": a.data_retorno.isoformat()}} if termino else
            {"iniAfastamento": {"dtIniAfast": a.data_inicio.isoformat(), "codMotAfast": a.codigo_esocial}})
    return gerar(db, tipo="S-2230", filial_id=f.filial_id, origem="AFASTAMENTO", origem_id=a.id,
                 campos={"ideVinculo": campos_trabalhador(f), "infoAfastamento": info}, funcionario=f,
                 descricao=f"{'Término' if termino else 'Início'} de afastamento {f.matricula} ({a.tipo.lower()})")


def desligamento(db: Session, f, resc) -> EventoESocial:
    motivos = {"SEM_JUSTA_CAUSA": "02", "JUSTA_CAUSA": "01", "PEDIDO_DEMISSAO": "07", "ACORDO": "33",
               "TERMINO_EXPERIENCIA": "06", "ANTECIPADA_EXPERIENCIA": "03"}
    campos = {"ideVinculo": campos_trabalhador(f),
              "infoDeslig": {"mtvDeslig": motivos.get(resc.tipo, "02"), "dtDeslig": resc.data_desligamento.isoformat(),
                             "indPagtoAPI": "S" if resc.dias_aviso else "N",
                             "dtProjFimAPI": resc.data_projetada.isoformat() if resc.dias_aviso else None}}
    return gerar(db, tipo="S-2299", filial_id=f.filial_id, origem="RESCISAO", origem_id=resc.id, campos=campos,
                 funcionario=f, descricao=f"Desligamento {f.matricula} em {resc.data_desligamento:%d/%m/%Y}")


def monitoramento(db: Session, f, exame) -> EventoESocial:
    tipos = {"ADMISSIONAL": "0", "PERIODICO": "1", "RETORNO_TRABALHO": "2", "MUDANCA_RISCO": "3",
             "MONITORACAO": "4", "DEMISSIONAL": "9"}
    campos = {"ideVinculo": campos_trabalhador(f),
              "exMedOcup": {"tpExameOcup": tipos.get(exame.tipo_exame, "1"),
                            "aso": {"dtAso": exame.data_exame.isoformat(),
                                    "resAso": "1" if exame.resultado.startswith("APTO") else "2",
                                    "medico": {"nmMed": exame.medico_nome, "nrCRM": exame.medico_crm.split("/")[0],
                                               "ufCRM": exame.medico_crm.split("/")[-1]}}}}
    return gerar(db, tipo="S-2220", filial_id=f.filial_id, origem="EXAME", origem_id=exame.id, campos=campos,
                 funcionario=f, descricao=f"ASO {exame.tipo_exame.lower()} {f.matricula}")


def condicoes_ambientais(db: Session, f, exame) -> EventoESocial:
    campos = {"ideVinculo": campos_trabalhador(f),
              "infoExpRisco": {"dtIniCondicao": exame.data_exame.isoformat(),
                               "agNoc": [{"dscAgNoc": r.agente, "tpAval": "2", "dscExposicao": r.exposicao,
                                          "epcEpi": {"dscEpi": r.epi, "medControle": r.medida_controle}}
                                         for r in exame.riscos]}}
    return gerar(db, tipo="S-2240", filial_id=f.filial_id, origem="EXAME", origem_id=exame.id, campos=campos,
                 funcionario=f, descricao=f"Exposição a riscos {f.matricula}")


def remuneracao(db: Session, folha, holerite, f) -> EventoESocial:
    per = f"{folha.ano}-{folha.mes:02d}" if folha.tipo != "DECIMO_2" else str(folha.ano)
    itens = [{"codRubr": i.codigo, "ideTabRubr": "RH", "qtdRubr": f"{i.referencia:.2f}", "vrRubr": f"{i.valor:.2f}"}
             for i in holerite.itens]
    campos = {"perApur": per, "ideTrabalhador": {"cpfTrab": f.cpf},
              "dmDev": {"ideDmDev": f"{folha.tipo}-{holerite.id}", "codCateg": "101",
                        "infoPerApur": {"ideEstabLot": {"tpInsc": "1", "nrInsc": db.get(Filial, folha.filial_id).cnpj,
                                                        "codLotacao": "LOT01",
                                                        "remunPerApur": {"matricula": f.matricula,
                                                                         "itensRemun": itens}}}}}
    return gerar(db, tipo="S-1200", filial_id=folha.filial_id, origem="FOLHA", origem_id=folha.id, campos=campos,
                 funcionario=f, competencia=date(folha.ano, folha.mes, 1),
                 descricao=f"Remuneração {per} {f.matricula} ({folha.tipo.lower()})")


def fechamento(db: Session, folha, reabertura: bool = False) -> EventoESocial:
    per = f"{folha.ano}-{folha.mes:02d}" if folha.tipo != "DECIMO_2" else str(folha.ano)
    campos = {"perApur": per}
    if not reabertura:
        campos["infoFech"] = {"evtRemun": "S", "evtComProd": "N", "evtContratAvNP": "N", "evtInfoComplPer": "N"}
    return gerar(db, tipo="S-1298" if reabertura else "S-1299", filial_id=folha.filial_id, origem="FOLHA",
                 origem_id=folha.id, campos=campos, competencia=date(folha.ano, folha.mes, 1),
                 descricao=f"{'Reabertura' if reabertura else 'Fechamento'} dos periódicos {per}")


# ---- ciclo do evento -----------------------------------------------------------------------

def _processado(db: Session, tipo: str, cpf: str, coligada_id: int) -> bool:
    return bool(db.scalar(select(EventoESocial.id).where(
        EventoESocial.tipo == tipo, EventoESocial.trabalhador_cpf == cpf, EventoESocial.coligada_id == coligada_id,
        EventoESocial.status == "PROCESSADO").limit(1)))


def transmitir(db: Session, eventos: list[EventoESocial], certificado: str | None = None) -> str:
    if not eventos:
        raise RegraNegocio("Selecione ao menos um evento")
    if len(eventos) > 50:
        raise RegraNegocio("O lote do eSocial aceita no máximo 50 eventos")
    ids_lote = {e.id for e in eventos}
    for e in eventos:
        if e.status not in PENDENTES:
            raise RegraNegocio(f"Evento {e.tipo} {e.identificador} não está pendente ({e.status})")
        if e.tipo in ("S-2206", "S-2210", "S-2230", "S-2299", "S-2220", "S-2240") and e.trabalhador_cpf:
            admissao_no_lote = any(x.tipo == "S-2200" and x.trabalhador_cpf == e.trabalhador_cpf and x.id < e.id
                                   for x in eventos)
            if not admissao_no_lote and not _processado(db, "S-2200", e.trabalhador_cpf, e.coligada_id):
                raise RegraNegocio(f"{e.tipo} de {e.trabalhador_cpf}: o evento de admissão (S-2200) ainda não "
                                   "foi processado pelo eSocial")
        if e.tipo in PERIODICOS:
            fechado = db.scalars(select(EventoESocial).where(
                EventoESocial.coligada_id == e.coligada_id, EventoESocial.competencia == e.competencia,
                EventoESocial.tipo.in_(("S-1299", "S-1298")), EventoESocial.status == "PROCESSADO")
                .order_by(EventoESocial.id.desc())).first()
            if fechado and fechado.tipo == "S-1299":
                raise RegraNegocio(f"Período {e.competencia:%m/%Y} fechado no eSocial; envie a reabertura (S-1298)")
        if e.tipo == "S-1299":
            pendentes = db.scalar(select(EventoESocial.id).where(
                EventoESocial.coligada_id == e.coligada_id, EventoESocial.competencia == e.competencia,
                EventoESocial.tipo == "S-1200", EventoESocial.status.in_(PENDENTES),
                EventoESocial.id.not_in(ids_lote)).limit(1))
            if pendentes:
                raise RegraNegocio("Há remunerações (S-1200) da competência ainda não enviadas; envie-as antes do "
                                   "fechamento (S-1299)")
    lote = f"L{proximo_numero_coligada(db, eventos[0].coligada_id, 'ESOCIAL_LOTE'):08d}"
    agora = datetime.now()
    for e in eventos:
        e.status, e.lote, e.enviado_em, e.certificado = "ENVIADO", lote, agora, certificado
    db.flush()
    return lote


def registrar_retorno(db: Session, e: EventoESocial, codigo: str, mensagem: str, recibo: str | None) -> EventoESocial:
    if e.status != "ENVIADO":
        raise RegraNegocio("Somente evento enviado recebe retorno")
    sucesso = codigo in ("201", "202")
    if sucesso and not recibo:
        raise RegraNegocio("Retorno de sucesso exige o número do recibo")
    db.add(RetornoESocial(evento_id=e.id, codigo=codigo, mensagem=mensagem, recibo=recibo, data=datetime.now()))
    e.status = "PROCESSADO" if sucesso else "REJEITADO"
    if sucesso:
        e.recibo = recibo
        if e.tipo == "S-3000" and e.origem_id:
            original = db.get(EventoESocial, e.origem_id)
            if original:
                original.status = "EXCLUIDO"
        if e.retificado_id:
            original = db.get(EventoESocial, e.retificado_id)
            if original:
                original.status = "RETIFICADO"
    db.flush()
    return e


def _campos_do_xml(e: EventoESocial) -> dict:
    tag = NOMES[e.tipo][0]
    raiz = ET.fromstring(e.xml)
    evt = next(iter(raiz))

    def ler(no):
        filhos = list(no)
        if not filhos:
            return no.text
        d: dict = {}
        for f in filhos:
            nome = f.tag.split("}")[-1]
            valor = ler(f)
            if nome in d:
                d[nome] = d[nome] if isinstance(d[nome], list) else [d[nome]]
                d[nome].append(valor)
            else:
                d[nome] = valor
        return d
    campos = {k: v for k, v in ler(evt).items() if k not in ("ideEvento", "ideEmpregador")}
    per = evt.find(f"{{http://www.esocial.gov.br/schema/evt/{tag}/v_S_01_03_00}}ideEvento/"
                   f"{{http://www.esocial.gov.br/schema/evt/{tag}/v_S_01_03_00}}perApur")
    if per is not None:
        campos["perApur"] = per.text
    return campos


def retificar(db: Session, e: EventoESocial, ajustes: dict | None = None) -> EventoESocial:
    if e.tipo in NAO_RETIFICAVEIS:
        raise RegraNegocio(f"{e.tipo} não admite retificação")
    if e.status != "PROCESSADO" or not e.recibo:
        raise RegraNegocio("Só se retifica evento processado, com recibo")
    if db.scalar(select(EventoESocial.id).where(EventoESocial.retificado_id == e.id,
                                                EventoESocial.status.in_(("PENDENTE", "ENVIADO", "REJEITADO")))):
        raise RegraNegocio("Já existe retificação em andamento para este evento")
    campos = _campos_do_xml(e)
    campos.update(ajustes or {})
    from app.modules.folha.models import Funcionario
    f = db.get(Funcionario, e.funcionario_id) if e.funcionario_id else None
    return gerar(db, tipo=e.tipo, filial_id=e.filial_id, origem=e.origem, origem_id=e.origem_id, campos=campos,
                 funcionario=f, competencia=e.competencia, descricao=f"Retificação: {e.descricao}"[:120],
                 retificado=e)


def excluir(db: Session, e: EventoESocial) -> EventoESocial:
    if e.status != "PROCESSADO" or not e.recibo:
        raise RegraNegocio("Só se exclui (S-3000) evento processado, com recibo")
    if e.tipo in ("S-1298", "S-1299", "S-3000"):
        raise RegraNegocio(f"{e.tipo} não é excluído por S-3000")
    campos = {"infoExclusao": {"tpEvento": e.tipo, "nrRecEvt": e.recibo,
                               "ideTrabalhador": {"cpfTrab": e.trabalhador_cpf} if e.trabalhador_cpf else None}}
    return gerar(db, tipo="S-3000", filial_id=e.filial_id, origem="ESOCIAL", origem_id=e.id, campos=campos,
                 competencia=e.competencia, descricao=f"Exclusão de {e.tipo} recibo {e.recibo}")


def cancelar_pendentes_da_origem(db: Session, origem: str, origem_id: int) -> int:
    """Evento ainda não enviado de um fato desfeito (estorno) simplesmente deixa de existir."""
    n = 0
    for e in db.scalars(select(EventoESocial).where(EventoESocial.origem == origem, EventoESocial.origem_id == origem_id,
                                                    EventoESocial.status.in_(PENDENTES))):
        db.delete(e)
        n += 1
    db.flush()
    return n
