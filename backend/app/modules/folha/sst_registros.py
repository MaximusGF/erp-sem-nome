"""CAT (S-2210) e exposição a agentes nocivos (S-2240) como registros próprios. Sem commit (a rota confirma).

Eventos do eSocial ficam pendentes no painel do eSocial (homologação); nada é transmitido daqui.
"""
import re
from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio, feriados_nacionais
from app.modules.folha import esocial
from app.modules.folha.models import Funcionario
from app.modules.folha.sst_models import ComunicacaoAcidente, ExposicaoAgente

TIPOS_CAT = ("INICIAL", "REABERTURA", "OBITO")
TIPOS_ACIDENTE = ("TIPICO", "DOENCA", "TRAJETO")
LOCAIS = ("ESTABELECIMENTO", "TERCEIRO", "VIA_PUBLICA", "AREA_RURAL")
LATERALIDADE = ("NAO_APLICA", "ESQUERDA", "DIREITA", "AMBAS")
CAMPOS_MEDICOS = ("atendimento_data", "atendimento_internacao", "medico_nome", "medico_crm", "cid", "natureza_lesao",
                  "diagnostico", "dias_afastamento")


def conferir_versao(obj, versao):
    from app.modules.desenvolvimento.service import conferir_versao as cv
    cv(obj, versao)


def proximo_dia_util(d: date) -> date:
    d += timedelta(days=1)
    while d.weekday() >= 5 or d in feriados_nacionais(d.year):
        d += timedelta(days=1)
    return d


def prazo_cat(c: ComunicacaoAcidente) -> date:
    """Lei 8.213/91, art. 22: até o primeiro dia útil seguinte ao acidente; óbito, de imediato."""
    if c.tipo_cat == "OBITO" or c.obito:
        return c.data_obito or c.data_acidente
    return proximo_dia_util(c.data_acidente)


def _numero(db: Session) -> str:
    base = f"CAT-{date.today().year}-"
    ultimo = db.scalar(select(func.max(ComunicacaoAcidente.numero)).where(ComunicacaoAcidente.numero.like(f"{base}%")))
    return f"{base}{(int(ultimo.rsplit('-', 1)[1]) + 1) if ultimo else 1:04d}"


def salvar_cat(db: Session, f: Funcionario, dados, c: ComunicacaoAcidente | None = None) -> ComunicacaoAcidente:
    if c is not None:
        conferir_versao(c, dados.versao)
        if c.status != "RASCUNHO":
            raise RegraNegocio("CAT emitida não é alterada: emita CAT de reabertura ou retifique pelo eSocial")
    if dados.tipo_cat not in TIPOS_CAT or dados.tipo_acidente not in TIPOS_ACIDENTE:
        raise RegraNegocio("Tipo de CAT ou de acidente inválido")
    if dados.local_tipo not in LOCAIS or dados.lateralidade not in LATERALIDADE:
        raise RegraNegocio("Local ou lateralidade inválidos")
    if dados.data_acidente > date.today():
        raise RegraNegocio("Data do acidente no futuro")
    if dados.data_acidente < f.data_admissao:
        raise RegraNegocio("Acidente anterior à admissão")
    if dados.tipo_cat in ("REABERTURA", "OBITO"):
        origem = db.get(ComunicacaoAcidente, dados.cat_origem_id) if dados.cat_origem_id else None
        if origem is None or origem.funcionario_id != f.id or origem.status != "EMITIDA":
            raise RegraNegocio("CAT de reabertura ou óbito exige a CAT inicial emitida do mesmo trabalhador")
    if dados.tipo_cat == "OBITO" or dados.obito:
        if not dados.data_obito or dados.data_obito < dados.data_acidente:
            raise RegraNegocio("Informe a data do óbito (não anterior ao acidente)")
    if dados.medico_crm and not re.fullmatch(r"\d{3,7}/[A-Z]{2}", dados.medico_crm.strip().upper()):
        raise RegraNegocio("CRM no formato número/UF (ex.: 123456/AM)")
    if dados.cid and not re.fullmatch(r"[A-Z]\d{2}(\.?\d)?", dados.cid.strip().upper()):
        raise RegraNegocio("CID no formato letra + 2 dígitos (ex.: S62.5)")
    if dados.horas_trabalhadas and not re.fullmatch(r"\d{2}:\d{2}", dados.horas_trabalhadas):
        raise RegraNegocio("Horas trabalhadas antes do acidente em HH:MM")
    if len(dados.descricao.strip()) < 20:
        raise RegraNegocio("Descreva o acidente (20+ caracteres)")
    if c is None:
        c = ComunicacaoAcidente(filial_id=f.filial_id, funcionario_id=f.id, numero=_numero(db), status="RASCUNHO")
        db.add(c)
    for campo, valor in dados.model_dump(exclude={"versao", "funcionario_id"}).items():
        setattr(c, campo, valor)
    c.medico_crm = dados.medico_crm.strip().upper() if dados.medico_crm else None
    c.cid = dados.cid.strip().upper() if dados.cid else None
    c.prazo_legal = prazo_cat(c)
    db.flush()
    return c


def emitir_cat(db: Session, c: ComunicacaoAcidente, versao: int | None, justificativa_atraso: str | None) -> ComunicacaoAcidente:
    conferir_versao(c, versao)
    if c.status != "RASCUNHO":
        raise RegraNegocio("CAT já emitida ou cancelada")
    if c.houve_afastamento and not c.atendimento_data:
        raise RegraNegocio("Com afastamento, registre o atendimento médico (data, médico e CID)")
    if c.atendimento_data and not (c.medico_nome and c.medico_crm and c.cid):
        raise RegraNegocio("Atendimento médico exige médico, CRM e CID")
    hoje = date.today()
    c.prazo_legal = prazo_cat(c)
    c.emitida_no_prazo = hoje <= c.prazo_legal
    if not c.emitida_no_prazo:
        if len((justificativa_atraso or "").strip()) < 15:
            raise RegraNegocio(f"Prazo legal venceu em {c.prazo_legal:%d/%m/%Y}: justifique o atraso (15+ caracteres)")
        c.justificativa_atraso = justificativa_atraso.strip()
    f = db.get(Funcionario, c.funcionario_id)
    tipos = {"INICIAL": "1", "REABERTURA": "2", "OBITO": "3"}
    acid = {"TIPICO": "1", "DOENCA": "2", "TRAJETO": "3"}
    campos = {"ideVinculo": esocial.campos_trabalhador(f),
              "cat": {"dtAcid": c.data_acidente.isoformat(), "tpAcid": acid[c.tipo_acidente], "tpCat": tipos[c.tipo_cat],
                      "hrAcid": c.hora_acidente.strftime("%H%M") if c.hora_acidente else None,
                      "hrsTrabAntesAcid": (c.horas_trabalhadas or "").replace(":", "") or None,
                      "indCatObito": "S" if c.obito else "N", "dtObito": c.data_obito.isoformat() if c.data_obito else None,
                      "localAcidente": {"tpLocal": str(LOCAIS.index(c.local_tipo) + 1), "dscLocal": c.local_descricao},
                      "parteAtingida": {"dscParte": c.parte_corpo, "lateralidade": str(LATERALIDADE.index(c.lateralidade))},
                      "agenteCausador": {"dscAgente": c.agente_causador},
                      "atestado": ({"dtAtendimento": c.atendimento_data.isoformat(), "indInternacao": "S" if c.atendimento_internacao else "N",
                                    "codCID": c.cid, "durTrat": c.dias_afastamento,
                                    "emitente": {"nmEmit": c.medico_nome, "nrOC": c.medico_crm.split("/")[0],
                                                 "ufOC": c.medico_crm.split("/")[-1]}} if c.atendimento_data else None),
                      "catOrigem": {"nrRecCatOrig": db.get(ComunicacaoAcidente, c.cat_origem_id).numero} if c.cat_origem_id else None}}
    ev = esocial.gerar(db, tipo="S-2210", filial_id=c.filial_id, origem="CAT", origem_id=c.id, campos=campos,
                       funcionario=f, descricao=f"CAT {c.tipo_cat.lower()} {c.numero} {f.matricula}")
    c.status, c.emitida_em, c.evento_id = "EMITIDA", datetime.now(), ev.id
    db.flush()
    return c


def cancelar_cat(db: Session, c: ComunicacaoAcidente, versao: int | None, motivo: str) -> ComunicacaoAcidente:
    conferir_versao(c, versao)
    if c.status == "CANCELADA":
        raise RegraNegocio("CAT já cancelada")
    if c.status == "EMITIDA":
        from app.modules.folha.rh_models import EventoESocial
        ev = db.get(EventoESocial, c.evento_id) if c.evento_id else None
        if ev is not None and ev.status not in esocial.PENDENTES:
            raise RegraNegocio("CAT já processada no eSocial: cancele por evento de exclusão (S-3000) no painel do eSocial")
        esocial.cancelar_pendentes_da_origem(db, "CAT", c.id)
    if len((motivo or "").strip()) < 15:
        raise RegraNegocio("Motivo do cancelamento: 15+ caracteres")
    c.status, c.motivo_cancelamento, c.evento_id = "CANCELADA", motivo.strip(), None
    db.flush()
    return c


def visao_cat(c: ComunicacaoAcidente, f: Funcionario, ve_medico: bool) -> dict:
    d = {k: getattr(c, k) for k in ("id", "numero", "tipo_cat", "cat_origem_id", "tipo_acidente", "data_acidente",
                                    "hora_acidente", "horas_trabalhadas", "houve_afastamento", "obito", "data_obito",
                                    "local_tipo", "local_descricao", "parte_corpo", "lateralidade", "agente_causador",
                                    "situacao_geradora", "descricao", "testemunhas", "emitida_em", "prazo_legal",
                                    "emitida_no_prazo", "justificativa_atraso", "status", "motivo_cancelamento",
                                    "evento_id", "versao", "funcionario_id")}
    d["funcionario"] = f.nome
    d["dados_medicos_visiveis"] = ve_medico
    for k in CAMPOS_MEDICOS:
        d[k] = getattr(c, k) if ve_medico else None
    return d


# ---- exposição a agentes nocivos (S-2240) ------------------------------------------------------

def _validar_agentes(agentes: list) -> None:
    if not agentes:
        raise RegraNegocio("Informe ao menos um agente (ou o código 09.01.001 — ausência de agente nocivo)")
    for a in agentes:
        if not re.fullmatch(r"\d{2}\.\d{2}\.\d{3}", a.codigo):
            raise RegraNegocio(f"Código do agente '{a.codigo}' no formato da tabela 24 (ex.: 02.01.001)")
        if a.avaliacao not in ("QUALITATIVA", "QUANTITATIVA"):
            raise RegraNegocio("Avaliação qualitativa ou quantitativa")
        if a.avaliacao == "QUANTITATIVA" and (a.intensidade is None or a.limite is None or not a.unidade):
            raise RegraNegocio(f"{a.descricao}: avaliação quantitativa exige intensidade, limite de tolerância e unidade")
        if a.epi and not (a.ca_epi or "").strip():
            raise RegraNegocio(f"{a.descricao}: EPI informado exige o número do CA")


def salvar_exposicao(db: Session, f: Funcionario, dados, e: ExposicaoAgente | None = None) -> ExposicaoAgente:
    if e is not None:
        conferir_versao(e, dados.versao)
        if e.status != "RASCUNHO":
            raise RegraNegocio("Exposição vigente não é editada: encerre ou retifique")
    if dados.inicio < f.data_admissao:
        raise RegraNegocio("Início da exposição anterior à admissão")
    if dados.inicio > date.today():
        raise RegraNegocio("Início no futuro")
    if dados.responsavel_conselho not in ("CREA", "CRM", "OUTRO"):
        raise RegraNegocio("Conselho do responsável pelos registros ambientais inválido")
    _validar_agentes(dados.agentes)
    if e is None:
        sobrepoe = db.scalar(select(ExposicaoAgente.id).where(
            ExposicaoAgente.funcionario_id == f.id, ExposicaoAgente.status == "VIGENTE",
            ExposicaoAgente.setor == dados.setor.strip()))
        if sobrepoe:
            raise RegraNegocio("Já há exposição vigente neste setor: encerre-a ou retifique")
        e = ExposicaoAgente(filial_id=f.filial_id, funcionario_id=f.id, status="RASCUNHO")
        db.add(e)
    e.inicio, e.setor, e.atividade = dados.inicio, dados.setor.strip(), dados.atividade.strip()
    e.agentes = [a.model_dump() for a in dados.agentes]
    e.responsavel_nome, e.responsavel_conselho, e.responsavel_registro = (dados.responsavel_nome, dados.responsavel_conselho,
                                                                           dados.responsavel_registro)
    db.flush()
    return e


def _campos_exposicao(f: Funcionario, e: ExposicaoAgente, fim: date | None = None) -> dict:
    return {"ideVinculo": esocial.campos_trabalhador(f),
            "infoExpRisco": {"dtIniCondicao": e.inicio.isoformat(), "dtFimCondicao": fim.isoformat() if fim else None,
                             "infoAmb": {"dscSetor": e.setor}, "infoAtiv": {"dscAtivDes": e.atividade},
                             "agNoc": [{"codAgNoc": a["codigo"], "dscAgNoc": a["descricao"],
                                        "tpAval": "1" if a["avaliacao"] == "QUANTITATIVA" else "2",
                                        "intConc": a.get("intensidade"), "limTol": a.get("limite"), "unMed": a.get("unidade"),
                                        "epcEpi": {"dscEpc": a.get("epc"), "dscEpi": a.get("epi"), "docAval": a.get("ca_epi"),
                                                   "eficEpi": "S" if a.get("eficaz") else "N"}} for a in e.agentes],
                             "respReg": {"nmResp": e.responsavel_nome, "ideOC": e.responsavel_conselho,
                                         "nrOC": e.responsavel_registro}}}


def ativar_exposicao(db: Session, e: ExposicaoAgente, versao: int | None) -> ExposicaoAgente:
    conferir_versao(e, versao)
    if e.status != "RASCUNHO":
        raise RegraNegocio("Só se ativa exposição em rascunho")
    f = db.get(Funcionario, e.funcionario_id)
    ev = esocial.gerar(db, tipo="S-2240", filial_id=e.filial_id, origem="EXPOSICAO", origem_id=e.id,
                       campos=_campos_exposicao(f, e), funcionario=f, descricao=f"Condição ambiental {e.setor} {f.matricula}")
    e.status, e.evento_id = "VIGENTE", ev.id
    db.flush()
    return e


def encerrar_exposicao(db: Session, e: ExposicaoAgente, versao: int | None, fim: date) -> ExposicaoAgente:
    conferir_versao(e, versao)
    if e.status != "VIGENTE":
        raise RegraNegocio("Só se encerra exposição vigente")
    if fim < e.inicio or fim > date.today():
        raise RegraNegocio("Fim da exposição entre o início e hoje")
    f = db.get(Funcionario, e.funcionario_id)
    ev = esocial.gerar(db, tipo="S-2240", filial_id=e.filial_id, origem="EXPOSICAO", origem_id=e.id,
                       campos=_campos_exposicao(f, e, fim), funcionario=f, descricao=f"Fim da condição {e.setor} {f.matricula}")
    e.fim, e.status, e.evento_fim_id = fim, "ENCERRADA", ev.id
    db.flush()
    return e


def retificar_exposicao(db: Session, f: Funcionario, e: ExposicaoAgente, dados) -> ExposicaoAgente:
    """Nova exposição (rascunho) substitui a vigente; a antiga fica RETIFICADA com o vínculo."""
    conferir_versao(e, dados.versao)
    if e.status != "VIGENTE":
        raise RegraNegocio("Só se retifica exposição vigente")
    _validar_agentes(dados.agentes)
    n = ExposicaoAgente(filial_id=e.filial_id, funcionario_id=e.funcionario_id, status="RASCUNHO", inicio=dados.inicio,
                        setor=dados.setor.strip(), atividade=dados.atividade.strip(), agentes=[a.model_dump() for a in dados.agentes],
                        responsavel_nome=dados.responsavel_nome, responsavel_conselho=dados.responsavel_conselho,
                        responsavel_registro=dados.responsavel_registro)
    db.add(n)
    db.flush()
    e.status, e.substituida_por_id = "RETIFICADA", n.id
    db.flush()
    return n
