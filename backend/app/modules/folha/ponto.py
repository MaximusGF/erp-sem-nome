"""Escalas, marcações, apuração de ponto e banco de horas.

Regras aplicadas na apuração (por dia):
- jornada prevista pela escala vigente (semanal pelo dia da semana; 12x36 pelo ciclo); feriado sem trabalho previsto
  vira descanso, exceto na 12x36 (feriado compensado — CLT art. 59-A parágrafo único);
- tolerância de 5 minutos por marcação, até 10 minutos no dia (CLT art. 58 §1º; Súmula 366 TST: excedida, conta tudo);
- horas extras: 50% em dia útil, 100% em domingo/feriado trabalhado; acima de 2h/dia gera ocorrência (art. 59);
- adicional noturno: minutos entre 22h e 5h convertidos em hora reduzida de 52'30" (art. 73 §1º);
- intervalo intrajornada mínimo (1h acima de 6h; 15 min entre 4h e 6h); a parte suprimida é paga com 50% (art. 71 §4º);
- interjornada de 11h (art. 66): o tempo faltante é pago como extra (OJ 355 SDI-1);
- falta injustificada na semana faz perder o DSR (Lei 605/1949 art. 6º);
- dias de férias e afastamento não geram falta; banco de horas troca extra/atraso por crédito/débito e paga como extra
  o saldo positivo vencido (art. 59 §§ 2º, 3º e 5º).
"""
from calendar import monthrange
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.folha.models import EventoFolha, Funcionario, LancamentoFolha
from app.modules.folha.rh_comum import ferias_no_periodo, folha_fechada, motivo_valido, somar_meses, sobrepoe
from app.modules.folha.rh_models import (
    Afastamento, ApuracaoPonto, BancoHoras, Escala, EscalaDia, EscalaFuncionario, MarcacaoAjuste, OcorrenciaPonto,
)
from app.modules.importacao.extra_models import MarcacaoPonto
from app.security import agora

# evento da folha por resultado da apuração: (código, descrição, tipo, forma, fator, inss, irrf, fgts, dsr)
EVENTOS_PONTO = {
    "HE50": ("002", "Hora extra 50%", "PROVENTO", "HORA", Decimal("1.5"), True, True, True, True),
    "HE100": ("003", "Hora extra 100%", "PROVENTO", "HORA", Decimal("2"), True, True, True, True),
    "NOTURNO": ("004", "Adicional noturno 20%", "PROVENTO", "HORA", Decimal("0.2"), True, True, True, True),
    "INTERVALO": ("013", "Intervalo intrajornada suprimido (art. 71 §4º)", "PROVENTO", "HORA", Decimal("1.5"),
                  False, True, False, False),
    "FALTAS": ("050", "Faltas", "DESCONTO", "DIA", Decimal(1), True, True, True, False),
    "DSR": ("051", "DSR sobre faltas", "DESCONTO", "DIA", Decimal(1), True, True, True, False),
    "ATRASOS": ("052", "Atrasos", "DESCONTO", "HORA", Decimal(1), True, True, True, False),
}
TIPOS_JORNADA = ("SEMANAL", "12X36", "PARCIAL")


def evento(db: Session, chave: str) -> EventoFolha:
    cod, desc, tipo, forma, fator, inss, irrf, fgts, dsr = EVENTOS_PONTO[chave]
    ev = db.scalar(select(EventoFolha).where(EventoFolha.codigo == cod))
    if ev is None:
        ev = EventoFolha(codigo=cod, descricao=desc, tipo=tipo, forma=forma, fator=fator, incide_inss=inss,
                         incide_irrf=irrf, incide_fgts=fgts, incide_dsr=dsr, sistema=False)
        db.add(ev)
        db.flush()
    return ev


def _min(t: time) -> int:
    return t.hour * 60 + t.minute


def duracao_turno(entrada: time, saida: time, intervalo: int) -> int:
    total = _min(saida) - _min(entrada)
    if total <= 0:
        total += 24 * 60  # vira a meia-noite
    return total - intervalo


# ---- escalas ---------------------------------------------------------------------------------

def validar_escala(dados) -> None:
    if dados.tipo_jornada == "12X36":
        if not dados.data_base_ciclo:
            raise RegraNegocio("Escala 12x36: informe a data-base do ciclo")
        horas = duracao_turno(dados.turno_inicio, dados.turno_fim, dados.intervalo_minutos)
        if horas > 12 * 60:
            raise RegraNegocio("Escala 12x36: o turno não pode passar de 12 horas")
        return
    if not dados.dias:
        raise RegraNegocio("Informe os dias da jornada")
    vistos, total = set(), 0
    for d in dados.dias:
        if d.dia_semana in vistos:
            raise RegraNegocio("Dia da semana repetido na jornada")
        vistos.add(d.dia_semana)
        minutos = duracao_turno(d.entrada, d.saida, d.intervalo_minutos)
        if minutos <= 0:
            raise RegraNegocio("Jornada do dia com duração inválida")
        if minutos > 10 * 60:
            raise RegraNegocio("Jornada diária acima de 10 horas (8h + 2h extras — CLT art. 59)")
        if minutos > 6 * 60 and d.intervalo_minutos < 60:
            raise RegraNegocio("Jornada acima de 6 horas exige intervalo de 1 hora (CLT art. 71)")
        if 4 * 60 < minutos <= 6 * 60 and d.intervalo_minutos < 15:
            raise RegraNegocio("Jornada entre 4 e 6 horas exige intervalo de 15 minutos (CLT art. 71 §1º)")
        total += minutos
    if len(vistos) == 7:
        raise RegraNegocio("A escala precisa de ao menos um descanso semanal (CF art. 7º XV)")
    if total > 44 * 60:
        raise RegraNegocio(f"Carga semanal de {total / 60:.2f}h acima de 44 horas (CF art. 7º XIII)")
    if dados.tipo_jornada == "PARCIAL" and total > 30 * 60:
        raise RegraNegocio("Tempo parcial limitado a 30 horas semanais (CLT art. 58-A)")
    if abs(Decimal(total) / 60 - dados.carga_semanal) > Decimal("0.01"):
        raise RegraNegocio(f"Carga semanal informada ({dados.carga_semanal}h) difere da soma dos dias "
                           f"({total / 60:.2f}h)")
    if dados.banco_horas and not 1 <= dados.banco_validade_meses <= 12:
        raise RegraNegocio("Banco de horas: compensação em até 6 meses (acordo individual) ou 12 meses "
                           "(acordo coletivo) — CLT art. 59 §§ 2º e 5º")


def salvar_escala(db: Session, dados, e: Escala | None = None) -> Escala:
    validar_escala(dados)
    if db.scalar(select(Escala.id).where(Escala.codigo == dados.codigo, Escala.id != (e.id if e else 0))):
        raise RegraNegocio("Código de escala já utilizado")
    if e is None:
        e = Escala()
        db.add(e)
    for campo, valor in dados.model_dump(exclude={"dias"}).items():
        setattr(e, campo, valor)
    e.dias.clear()
    db.flush()
    for d in dados.dias:
        e.dias.append(EscalaDia(**d.model_dump()))
    db.flush()
    return e


def atribuir_escala(db: Session, f: Funcionario, escala: Escala, inicio: date) -> EscalaFuncionario:
    if not escala.ativa:
        raise RegraNegocio("Escala inativa")
    if inicio < f.data_admissao:
        raise RegraNegocio("Início anterior à admissão")
    apurada = db.scalar(select(ApuracaoPonto.id).where(
        ApuracaoPonto.funcionario_id == f.id, ApuracaoPonto.status != "CALCULADA",
        ApuracaoPonto.ano * 100 + ApuracaoPonto.mes >= inicio.year * 100 + inicio.month).limit(1))
    if apurada:
        raise RegraNegocio("Há apuração de ponto aprovada a partir desta data; reabra-a antes de trocar a escala")
    atual = db.scalars(select(EscalaFuncionario).where(EscalaFuncionario.funcionario_id == f.id,
                                                       EscalaFuncionario.fim.is_(None))).first()
    if atual:
        if inicio <= atual.inicio:
            raise RegraNegocio("Nova escala deve começar depois do início da escala atual")
        atual.fim = inicio - timedelta(days=1)
    v = EscalaFuncionario(funcionario_id=f.id, escala_id=escala.id, inicio=inicio)
    db.add(v)
    db.flush()
    return v


def escala_vigente(db: Session, funcionario_id: int, dia: date) -> Escala | None:
    v = db.scalars(select(EscalaFuncionario).where(
        EscalaFuncionario.funcionario_id == funcionario_id, EscalaFuncionario.inicio <= dia,
        (EscalaFuncionario.fim.is_(None)) | (EscalaFuncionario.fim >= dia))
        .order_by(EscalaFuncionario.inicio.desc())).first()
    return db.get(Escala, v.escala_id) if v else None


def jornada_do_dia(escala: Escala, dia: date, feriados: set[date]) -> tuple[datetime, datetime, int] | None:
    """(entrada prevista, saída prevista, intervalo) ou None em dia de descanso."""
    if escala.tipo_jornada == "12X36":
        if (dia - escala.data_base_ciclo).days % 2:
            return None
        entrada, saida, intervalo = escala.turno_inicio, escala.turno_fim, escala.intervalo_minutos
    else:
        if dia in feriados and not escala.trabalha_feriados:
            return None
        d = next((x for x in escala.dias if x.dia_semana == dia.weekday()), None)
        if d is None:
            return None
        entrada, saida, intervalo = d.entrada, d.saida, d.intervalo_minutos
    ini = datetime.combine(dia, entrada)
    fim = datetime.combine(dia, saida)
    if fim <= ini:
        fim += timedelta(days=1)
    return ini, fim, intervalo


# ---- marcações -------------------------------------------------------------------------------

def marcacoes(db: Session, funcionario_id: int, inicio: date, fim: date) -> list[dict]:
    """Marcações efetivas no período: importadas do REP (menos as desconsideradas) + inclusões aprovadas."""
    de = datetime.combine(inicio, time.min)
    ate = datetime.combine(fim, time.max)
    ajustes = list(db.scalars(select(MarcacaoAjuste).where(
        MarcacaoAjuste.funcionario_id == funcionario_id, MarcacaoAjuste.data_hora >= de - timedelta(days=1),
        MarcacaoAjuste.data_hora <= ate + timedelta(days=1))))
    desconsideradas = {a.marcacao_importada_id for a in ajustes
                       if a.operacao == "DESCONSIDERACAO" and a.status == "APROVADA"}
    lista = [{"id": m.id, "data_hora": m.data_hora, "origem": m.origem, "coletor": m.rep, "nsr": m.nsr,
              "fonte": "REP", "desconsiderada": m.id in desconsideradas}
             for m in db.scalars(select(MarcacaoPonto).where(MarcacaoPonto.funcionario_id == funcionario_id,
                                                             MarcacaoPonto.data_hora >= de,
                                                             MarcacaoPonto.data_hora <= ate))]
    lista += [{"id": a.id, "data_hora": a.data_hora, "origem": a.origem, "coletor": a.coletor, "nsr": None,
               "fonte": "AJUSTE", "status": a.status, "tipo": a.tipo, "justificativa": a.justificativa,
               "desconsiderada": a.status != "APROVADA"}
              for a in ajustes if a.operacao == "INCLUSAO" and de <= a.data_hora <= ate]
    lista.sort(key=lambda m: m["data_hora"])
    tipo = defaultdict(int)
    for m in lista:
        if not m["desconsiderada"]:
            dia = m["data_hora"].date()
            m.setdefault("tipo", "ENTRADA" if tipo[dia] % 2 == 0 else "SAIDA")
            tipo[dia] += 1
    return lista


def _competencia_aberta(db: Session, f: Funcionario, dia: date) -> None:
    ap = db.scalar(select(ApuracaoPonto).where(ApuracaoPonto.funcionario_id == f.id, ApuracaoPonto.ano == dia.year,
                                               ApuracaoPonto.mes == dia.month))
    if ap and ap.status != "CALCULADA":
        raise RegraNegocio(f"Apuração de {dia:%m/%Y} já {ap.status.lower()}; reabra-a para ajustar marcações")
    if folha_fechada(db, f.filial_id, dia.year, dia.month):
        raise RegraNegocio(f"Folha de {dia:%m/%Y} fechada")


def salvar_ajuste(db: Session, ctx, f: Funcionario, dados, aj: MarcacaoAjuste | None = None) -> MarcacaoAjuste:
    if aj is not None and aj.status != "PENDENTE":
        raise RegraNegocio("Somente ajuste pendente pode ser alterado")
    justificativa = motivo_valido(dados.justificativa)
    if dados.operacao == "INCLUSAO":
        if dados.data_hora is None:
            raise RegraNegocio("Informe data e hora da marcação")
        quando = dados.data_hora.replace(second=0, microsecond=0)
        if quando > datetime.now():
            raise RegraNegocio("Marcação no futuro")
        if quando.date() < f.data_admissao:
            raise RegraNegocio("Marcação anterior à admissão")
        existentes = marcacoes(db, f.id, quando.date(), quando.date())
        if any(m["data_hora"].replace(second=0) == quando and not m["desconsiderada"]
               and not (aj and m["fonte"] == "AJUSTE" and m["id"] == aj.id) for m in existentes):
            raise RegraNegocio("Já existe marcação neste horário")
        importada = None
    else:
        importada = db.get(MarcacaoPonto, dados.marcacao_importada_id or 0)
        if importada is None or importada.funcionario_id != f.id:
            raise RegraNegocio("Marcação importada não encontrada para o funcionário")
        if db.scalar(select(MarcacaoAjuste.id).where(MarcacaoAjuste.marcacao_importada_id == importada.id,
                                                     MarcacaoAjuste.status != "REJEITADA",
                                                     MarcacaoAjuste.id != (aj.id if aj else 0))):
            raise RegraNegocio("Marcação já tem desconsideração registrada")
        quando = importada.data_hora
    _competencia_aberta(db, f, quando.date())
    if aj is None:
        aj = MarcacaoAjuste(filial_id=f.filial_id, funcionario_id=f.id, solicitante_id=ctx.usuario.id,
                            status="PENDENTE")
        db.add(aj)
    aj.operacao, aj.data_hora, aj.tipo = dados.operacao, quando, dados.tipo
    aj.origem, aj.coletor, aj.justificativa = dados.origem, dados.coletor, justificativa
    aj.marcacao_importada_id = importada.id if importada else None
    db.flush()
    return aj


def decidir_ajuste(db: Session, ctx, aj: MarcacaoAjuste, aprovar: bool) -> MarcacaoAjuste:
    if aj.status != "PENDENTE":
        raise RegraNegocio("Ajuste já decidido")
    if aj.solicitante_id == ctx.usuario.id:
        raise RegraNegocio("Quem registrou o ajuste não pode aprová-lo (Portaria 671/2021: tratamento auditável)")
    f = db.get(Funcionario, aj.funcionario_id)
    _competencia_aberta(db, f, aj.data_hora.date())
    aj.status, aj.aprovador_id = ("APROVADA" if aprovar else "REJEITADA"), ctx.usuario.id
    db.flush()
    return aj


# ---- apuração --------------------------------------------------------------------------------

def _noturno(ini: datetime, fim: datetime) -> int:
    """Minutos reais entre 22h e 5h."""
    total, cursor = 0, ini
    while cursor < fim:
        prox = min(fim, cursor + timedelta(minutes=1))
        h = cursor.hour
        if h >= 22 or h < 5:
            total += int((prox - cursor).total_seconds() // 60)
        cursor = prox
    return total


def _h(minutos) -> Decimal:
    return q(Decimal(minutos) / 60)


def _afastado(afastamentos: list[Afastamento], dia: date) -> bool:
    return any(a.data_inicio <= dia <= (a.data_retorno - timedelta(days=1) if a.data_retorno
                                       else (a.previsao_retorno or date.max)) for a in afastamentos)


def apurar_dia(dia: date, previsto, batidas: list[datetime], escala: Escala, feriados: set[date],
               saida_anterior: datetime | None) -> dict:
    """Resultado em minutos de um dia de trabalho."""
    r = {"trabalhado": 0, "previsto": 0, "atraso": 0, "he50": 0, "he100": 0, "noturno": 0, "intervalo_suprimido": 0,
         "interjornada": 0, "falta": False, "impar": False, "descanso": previsto is None, "credito": 0, "debito": 0,
         "he_acima_limite": 0}
    if previsto:
        p_ini, p_fim, p_int = previsto
        r["previsto"] = int((p_fim - p_ini).total_seconds() // 60) - p_int
    if not batidas:
        r["falta"] = bool(previsto)
        return r
    if len(batidas) % 2:
        r["impar"] = True
    pares = [(batidas[i], batidas[i + 1]) for i in range(0, len(batidas) - 1, 2)]
    r["trabalhado"] = sum(int((s - e).total_seconds() // 60) for e, s in pares)
    r["noturno"] = sum(_noturno(e, s) for e, s in pares)
    pausas = sum(int((pares[i + 1][0] - pares[i][1]).total_seconds() // 60) for i in range(len(pares) - 1))
    exigido = 60 if r["trabalhado"] > 360 else 15 if r["trabalhado"] > 240 else 0
    if pausas < exigido:
        r["intervalo_suprimido"] = exigido - pausas
    if saida_anterior is not None:
        descanso = int((batidas[0] - saida_anterior).total_seconds() // 60)
        if descanso < 11 * 60:
            r["interjornada"] = 11 * 60 - descanso
    if previsto:
        diff = r["trabalhado"] - r["previsto"]
        var_ent = abs(int((batidas[0] - p_ini).total_seconds() // 60))
        var_sai = abs(int((batidas[-1] - p_fim).total_seconds() // 60)) if not r["impar"] else 0
        if var_ent <= escala.tolerancia_minutos and var_sai <= escala.tolerancia_minutos \
                and abs(diff) <= escala.tolerancia_diaria:
            diff = 0
        if diff < 0:
            if escala.banco_horas:
                r["debito"] = -diff
            else:
                r["atraso"] = -diff
        elif diff > 0:
            if escala.banco_horas:
                r["credito"] = diff
            else:
                r["he50"] = diff
            if diff > 120:
                r["he_acima_limite"] = diff - 120
    else:
        if dia.weekday() == 6 or dia in feriados:
            r["he100"] = r["trabalhado"]
        elif escala.banco_horas:
            r["credito"] = r["trabalhado"]
        else:
            r["he50"] = r["trabalhado"]
        if r["trabalhado"] > 120 and not (dia.weekday() == 6 or dia in feriados):
            r["he_acima_limite"] = r["trabalhado"] - 120
    return r


def _feriados(db: Session, ano: int) -> set[date]:
    from app.modules.folha.service import _feriados as fer
    return fer(db, ano)


def _batidas_por_dia(lista: list[dict], escalas: dict[date, Escala]) -> dict[date, list[datetime]]:
    """Agrupa as marcações no dia de referência: batida antes das 5h é do turno noturno do dia anterior."""
    dias: dict[date, list[datetime]] = defaultdict(list)
    for m in lista:
        if m["desconsiderada"]:
            continue
        dh = m["data_hora"]
        dia = dh.date()
        anterior = escalas.get(dia - timedelta(days=1))
        if dh.hour < 5 and anterior is not None and (
                (anterior.tipo_jornada == "12X36" and anterior.turno_fim <= anterior.turno_inicio)
                or any(x.saida <= x.entrada for x in anterior.dias if x.dia_semana == (dia - timedelta(days=1)).weekday())):
            dia -= timedelta(days=1)
        dias[dia].append(dh)
    return dias


def calcular_apuracao(db: Session, f: Funcionario, ano: int, mes: int) -> ApuracaoPonto:
    ini, fim = date(ano, mes, 1), date(ano, mes, monthrange(ano, mes)[1])
    if fim < f.data_admissao or (f.data_demissao and f.data_demissao < ini):
        raise RegraNegocio("Funcionário fora do contrato na competência")
    if folha_fechada(db, f.filial_id, ano, mes):
        raise RegraNegocio(f"Folha de {mes:02d}/{ano} fechada; reabra-a antes de recalcular o ponto")
    ap = db.scalar(select(ApuracaoPonto).where(ApuracaoPonto.funcionario_id == f.id, ApuracaoPonto.ano == ano,
                                               ApuracaoPonto.mes == mes))
    if ap and ap.status != "CALCULADA":
        raise RegraNegocio(f"Apuração {ap.status.lower()}; reabra-a para recalcular")
    escalas = {}
    d = ini - timedelta(days=1)
    while d <= fim + timedelta(days=1):
        e = escala_vigente(db, f.id, d)
        if e:
            escalas[d] = e
        d += timedelta(days=1)
    if not any(ini <= k <= fim for k in escalas):
        raise RegraNegocio("Funcionário sem escala vigente na competência")
    feriados = _feriados(db, ano) | _feriados(db, ano + 1 if mes == 12 else ano)
    lista = marcacoes(db, f.id, ini - timedelta(days=1), fim + timedelta(days=1))
    batidas = _batidas_por_dia(lista, escalas)
    afast = list(db.scalars(select(Afastamento).where(Afastamento.funcionario_id == f.id,
                                                      Afastamento.status != "CANCELADO")))
    ferias = ferias_no_periodo(db, f.id, ini, fim)
    if ap is None:
        ap = ApuracaoPonto(filial_id=f.filial_id, funcionario_id=f.id, ano=ano, mes=mes)
        db.add(ap)
    else:
        db.execute(BancoHoras.__table__.delete().where(BancoHoras.apuracao_id == ap.id))
        ap.ocorrencias.clear()
    ap.status = "CALCULADA"
    db.flush()

    oc = []
    tot = defaultdict(int)
    semanas_falta = set()
    saida_anterior = None
    escala_ref = None
    d = ini
    while d <= fim:
        e = escalas.get(d)
        if e is None or d < f.data_admissao or (f.data_demissao and d > f.data_demissao):
            d += timedelta(days=1)
            continue
        escala_ref = e
        bs = sorted(batidas.get(d, []))
        em_ferias = any(fe.inicio_gozo <= d <= fe.inicio_gozo + timedelta(days=fe.dias - 1) for fe in ferias)
        if em_ferias or _afastado(afast, d):
            if bs:
                saida_anterior = bs[-1]
            d += timedelta(days=1)
            continue
        r = apurar_dia(d, jornada_do_dia(e, d, feriados), bs, e, feriados, saida_anterior)
        if bs and not r["impar"]:
            saida_anterior = bs[-1]
        tot["previsto"] += r["previsto"]
        tot["trabalhado"] += r["trabalhado"]
        tot["noturno"] += r["noturno"]
        if r["falta"]:
            oc.append(OcorrenciaPonto(data=d, tipo="FALTA", horas=_h(r["previsto"])))
            semanas_falta.add(d.isocalendar()[:2])
        if r["impar"]:
            oc.append(OcorrenciaPonto(data=d, tipo="MARCACAO_IMPAR", horas=ZERO))
        for chave, tipo in (("atraso", "ATRASO"), ("he50", "HORA_EXTRA_50"), ("he100", "HORA_EXTRA_100"),
                            ("intervalo_suprimido", "INTERVALO_SUPRIMIDO"), ("interjornada", "INTERJORNADA"),
                            ("credito", "BANCO_CREDITO"), ("debito", "BANCO_DEBITO"),
                            ("he_acima_limite", "HE_ACIMA_LIMITE")):
            if r[chave]:
                oc.append(OcorrenciaPonto(data=d, tipo=tipo, horas=_h(r[chave])))
        if r["noturno"]:
            oc.append(OcorrenciaPonto(data=d, tipo="ADICIONAL_NOTURNO", horas=q(Decimal(r["noturno"]) / Decimal("52.5"))))
        d += timedelta(days=1)
    ap.escala_id = escala_ref.id if escala_ref else None
    ap.jornada_esperada = _h(tot["previsto"])
    ap.horas_trabalhadas = _h(tot["trabalhado"])
    for o in oc:
        ap.ocorrencias.append(o)
    db.flush()
    _totalizar(db, ap)
    _banco(db, f, ap, escala_ref, fim)
    db.flush()
    return ap


def _totalizar(db: Session, ap: ApuracaoPonto) -> None:
    def soma(*tipos):
        return q(sum((o.horas for o in ap.ocorrencias if o.tipo in tipos and not o.abonada), ZERO))
    faltas = [o for o in ap.ocorrencias if o.tipo == "FALTA" and not o.abonada]
    ap.faltas = len(faltas)
    ap.dsr_perdidos = len({o.data.isocalendar()[:2] for o in faltas})
    ap.atrasos = soma("ATRASO")
    ap.horas_extras_50 = soma("HORA_EXTRA_50", "INTERJORNADA")
    ap.horas_extras_100 = soma("HORA_EXTRA_100")
    ap.adicional_noturno = soma("ADICIONAL_NOTURNO")
    ap.intervalo_suprimido = soma("INTERVALO_SUPRIMIDO")
    ap.banco_credito = soma("BANCO_CREDITO")
    ap.banco_debito = soma("BANCO_DEBITO")


def saldo_banco(db: Session, funcionario_id: int, ate: date | None = None) -> Decimal:
    stmt = select(BancoHoras.horas).where(BancoHoras.funcionario_id == funcionario_id)
    if ate:
        stmt = stmt.where(BancoHoras.data <= ate)
    return q(sum(db.scalars(stmt), ZERO))


def _banco(db: Session, f: Funcionario, ap: ApuracaoPonto, escala: Escala | None, fim: date) -> None:
    ap.banco_pago = ZERO
    if escala is None or not escala.banco_horas:
        return
    validade = somar_meses(fim, escala.banco_validade_meses)
    if ap.banco_credito:
        db.add(BancoHoras(funcionario_id=f.id, data=fim, horas=ap.banco_credito, origem="APURACAO", apuracao_id=ap.id,
                          validade=validade, descricao=f"Crédito {ap.mes:02d}/{ap.ano}"))
    if ap.banco_debito:
        db.add(BancoHoras(funcionario_id=f.id, data=fim, horas=-ap.banco_debito, origem="COMPENSACAO",
                          apuracao_id=ap.id, descricao=f"Débito {ap.mes:02d}/{ap.ano}"))
    db.flush()
    # saldo positivo de créditos vencidos até o fim da competência é pago como extra (art. 59 §3º)
    lancs = list(db.scalars(select(BancoHoras).where(BancoHoras.funcionario_id == f.id, BancoHoras.data <= fim)))
    vencidos = sum((x.horas for x in lancs if x.horas > 0 and x.validade and x.validade <= fim), ZERO)
    abatimentos = -sum((x.horas for x in lancs if x.horas < 0), ZERO)
    pagar = q(max(ZERO, vencidos - abatimentos))
    if pagar:
        ap.banco_pago = pagar
        db.add(BancoHoras(funcionario_id=f.id, data=fim, horas=-pagar, origem="PAGAMENTO", apuracao_id=ap.id,
                          descricao=f"Saldo vencido pago como extra em {ap.mes:02d}/{ap.ano}"))


def justificar(db: Session, ap: ApuracaoPonto, ocorrencia_id: int, justificativa: str, abonar: bool) -> ApuracaoPonto:
    if ap.status != "CALCULADA":
        raise RegraNegocio("Apuração já aprovada; reabra-a para tratar ocorrências")
    o = next((x for x in ap.ocorrencias if x.id == ocorrencia_id), None)
    if o is None:
        raise HTTPException(404, "Ocorrência não encontrada")
    if abonar and o.tipo not in ("FALTA", "ATRASO", "MARCACAO_IMPAR", "BANCO_DEBITO"):
        raise RegraNegocio("Só se abona falta, atraso, débito de banco ou marcação ímpar")
    o.justificativa = motivo_valido(justificativa)
    o.abonada = abonar
    _totalizar(db, ap)
    if ap.escala_id:
        f = db.get(Funcionario, ap.funcionario_id)
        db.execute(BancoHoras.__table__.delete().where(BancoHoras.apuracao_id == ap.id))
        _banco(db, f, ap, db.get(Escala, ap.escala_id), date(ap.ano, ap.mes, monthrange(ap.ano, ap.mes)[1]))
    db.flush()
    return ap


def aprovar(db: Session, ctx, ap: ApuracaoPonto) -> ApuracaoPonto:
    from app.modules.folha.models import IdentidadeFuncionario
    if ap.status != "CALCULADA":
        raise RegraNegocio("Apuração não está calculada")
    if any(o.tipo == "MARCACAO_IMPAR" and not o.abonada for o in ap.ocorrencias):
        raise RegraNegocio("Há marcações ímpares sem tratamento: inclua a marcação faltante ou justifique")
    proprio = db.scalar(select(IdentidadeFuncionario.id).where(
        IdentidadeFuncionario.funcionario_id == ap.funcionario_id, IdentidadeFuncionario.usuario_id == ctx.usuario.id,
        IdentidadeFuncionario.status == "VINCULADA"))
    if proprio:
        raise RegraNegocio("O colaborador não aprova o próprio ponto")
    ap.status, ap.aprovador_id, ap.aprovado_em = "APROVADA", ctx.usuario.id, agora()
    db.flush()
    return ap


def integrar(db: Session, ap: ApuracaoPonto) -> ApuracaoPonto:
    if ap.status != "APROVADA":
        raise RegraNegocio("Somente apuração aprovada é integrada à folha")
    if folha_fechada(db, ap.filial_id, ap.ano, ap.mes):
        raise RegraNegocio("Folha da competência fechada")
    valores = {"HE50": ap.horas_extras_50 + ap.banco_pago, "HE100": ap.horas_extras_100,
               "NOTURNO": ap.adicional_noturno, "INTERVALO": ap.intervalo_suprimido,
               "FALTAS": Decimal(ap.faltas), "DSR": Decimal(ap.dsr_perdidos), "ATRASOS": ap.atrasos}
    for chave, ref in valores.items():
        ev = evento(db, chave)
        existente = db.scalar(select(LancamentoFolha).where(
            LancamentoFolha.funcionario_id == ap.funcionario_id, LancamentoFolha.ano == ap.ano,
            LancamentoFolha.mes == ap.mes, LancamentoFolha.evento_id == ev.id))
        if existente and existente.origem != "PONTO":
            raise RegraNegocio(f"Já existe lançamento manual de {ev.descricao} na competência; exclua-o ou "
                               "trate pelo ponto")
        if existente:
            db.delete(existente)
            db.flush()
        if ref > 0:
            db.add(LancamentoFolha(funcionario_id=ap.funcionario_id, ano=ap.ano, mes=ap.mes, evento_id=ev.id,
                                   referencia=q(ref, 4), valor=ZERO, origem="PONTO", apuracao_id=ap.id))
    ap.status, ap.integrado_em = "INTEGRADA", agora()
    db.flush()
    return ap


def reabrir(db: Session, ap: ApuracaoPonto) -> ApuracaoPonto:
    if ap.status == "CALCULADA":
        raise RegraNegocio("Apuração já está aberta")
    if folha_fechada(db, ap.filial_id, ap.ano, ap.mes):
        raise RegraNegocio("Folha da competência fechada; reabra a folha antes")
    db.execute(LancamentoFolha.__table__.delete().where(LancamentoFolha.apuracao_id == ap.id))
    ap.status, ap.aprovador_id, ap.aprovado_em, ap.integrado_em = "CALCULADA", None, None, None
    db.flush()
    return ap


def espelho(db: Session, f: Funcionario, inicio: date, fim: date) -> list[dict]:
    feriados = _feriados(db, inicio.year) | _feriados(db, fim.year)
    lista = marcacoes(db, f.id, inicio, fim)
    escalas = {}
    d = inicio - timedelta(days=1)
    while d <= fim:
        e = escala_vigente(db, f.id, d)
        if e:
            escalas[d] = e
        d += timedelta(days=1)
    por_dia = _batidas_por_dia(lista, escalas)
    dias, d, saida_anterior = [], inicio, None
    while d <= fim:
        e = escalas.get(d)
        bs = sorted(por_dia.get(d, []))
        r = apurar_dia(d, jornada_do_dia(e, d, feriados), bs, e, feriados, saida_anterior) if e else None
        if bs:
            saida_anterior = bs[-1]
        dias.append({"data": d, "escala": e.codigo if e else None, "feriado": d in feriados,
                     "marcacoes": [m for m in lista if m["data_hora"].date() == d],
                     "resultado": {k: v for k, v in r.items()} if r else None})
        d += timedelta(days=1)
    return dias


def sobreposicao_afastamento(db: Session, funcionario_id: int, inicio: date, fim: date,
                             ignorar: int | None = None) -> Afastamento | None:
    for a in db.scalars(select(Afastamento).where(Afastamento.funcionario_id == funcionario_id,
                                                  Afastamento.status != "CANCELADO",
                                                  Afastamento.id != (ignorar or 0))):
        if sobrepoe(a.data_inicio, a.data_retorno - timedelta(days=1) if a.data_retorno else a.previsao_retorno,
                    inicio, fim):
            return a
    return None
