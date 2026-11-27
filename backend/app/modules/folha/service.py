"""Processos da folha: mensal, adiantamento, 13º, férias e rescisão. Sem commit (a rota confirma)."""
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, feriados_nacionais, q, ultimo_dia_mes
from app.modules.contabil import service as contabil
from app.modules.contabil.service import PartidaDados
from app.modules.core.models import Filial
from app.modules.folha import calculo as calc
from app.modules.folha.models import (
    FaixaINSS, FaixaIRRF, Feriado, Ferias, Folha, Funcionario, Holerite, HoleriteItem, LancamentoFolha,
    ParametroFolha, Rescisao,
)

P, D, I = "PROVENTO", "DESCONTO", "INFORMATIVO"
TIPOS_FOLHA = ("MENSAL", "ADIANTAMENTO", "DECIMO_1", "DECIMO_2", "DECIMO_COMPL")
CODIGOS_FIXOS = {"001", "005", "006", "007", "060", "061", "062", "063"}


# ---- Parâmetros e tabelas ---------------------------------------------------

class Tabelas:
    def __init__(self, db: Session, referencia: date):
        self.par = db.scalar(select(ParametroFolha).where(ParametroFolha.vigencia <= referencia)
                             .order_by(ParametroFolha.vigencia.desc()).limit(1))
        vig_inss = db.scalar(select(func.max(FaixaINSS.vigencia)).where(FaixaINSS.vigencia <= referencia))
        vig_irrf = db.scalar(select(func.max(FaixaIRRF.vigencia)).where(FaixaIRRF.vigencia <= referencia))
        if self.par is None or vig_inss is None or vig_irrf is None:
            raise RegraNegocio(f"Parâmetros/tabelas de INSS e IRRF não cadastrados para {referencia:%m/%Y}")
        self.inss = [(f.ate, f.aliquota) for f in db.scalars(
            select(FaixaINSS).where(FaixaINSS.vigencia == vig_inss).order_by(FaixaINSS.ate))]
        faixas = list(db.scalars(select(FaixaIRRF).where(FaixaIRRF.vigencia == vig_irrf)))
        faixas.sort(key=lambda f: (f.ate is None, f.ate or 0))
        self.irrf = [calc.FaixaIRRF(f.ate, f.aliquota, f.deducao) for f in faixas]
        p = self.par
        self.ir = calc.ParametrosIR(p.deducao_dependente, p.desconto_simplificado, p.reducao_limite_isencao,
                                    p.reducao_limite_final, p.reducao_maxima, p.reducao_a, p.reducao_b,
                                    p.irrf_minimo_retencao)

    def inss_de(self, base: Decimal) -> Decimal:
        return calc.inss_progressivo(base, self.inss)

    def irrf_de(self, rendimento, inss, dependentes, simplificado=True) -> calc.ResultadoIR:
        return calc.irrf(rendimento, inss, dependentes, self.irrf, self.ir, permite_simplificado=simplificado)

    def fgts_aliquota(self, f: Funcionario) -> Decimal:
        return self.par.fgts_aprendiz if f.tipo_contrato == "APRENDIZ" else self.par.fgts_aliquota


class Recibo:
    def __init__(self):
        self.itens: list[HoleriteItem] = []
        self.base_inss = self.base_irrf = self.base_fgts = ZERO

    def add(self, codigo, descricao, tipo, referencia, valor, inss=False, irrf=False, fgts=False):
        valor = q(valor)
        if valor == 0:
            return valor
        self.itens.append(HoleriteItem(codigo=codigo, descricao=descricao, tipo=tipo,
                                       referencia=q(Decimal(referencia), 4), valor=valor))
        sinal = 1 if tipo == P else -1 if tipo == D else 0
        if inss:
            self.base_inss += sinal * valor
        if irrf:
            self.base_irrf += sinal * valor
        if fgts:
            self.base_fgts += sinal * valor
        return valor

    def holerite(self, funcionario: Funcionario, tipo: str, ano: int, mes: int, **extra) -> Holerite:
        prov = sum((i.valor for i in self.itens if i.tipo == P), ZERO)
        desc = sum((i.valor for i in self.itens if i.tipo == D), ZERO)
        return Holerite(funcionario_id=funcionario.id, tipo=tipo, ano=ano, mes=mes, proventos=q(prov),
                        descontos=q(desc), liquido=q(prov - desc), base_inss=q(max(self.base_inss, ZERO)),
                        base_irrf=q(max(self.base_irrf, ZERO)), base_fgts=q(max(self.base_fgts, ZERO)),
                        itens=self.itens, **extra)


def _feriados(db: Session, ano: int) -> set[date]:
    extras = set(db.scalars(select(Feriado.data).where(Feriado.data >= date(ano, 1, 1),
                                                       Feriado.data <= date(ano, 12, 31))))
    return feriados_nacionais(ano) | extras


def _valor_lancamento(f: Funcionario, l: LancamentoFolha) -> Decimal:
    ev = l.evento
    if ev.forma == "HORA":
        return l.referencia * f.valor_hora * ev.fator
    if ev.forma == "DIA":
        return l.referencia * f.salario_mensal / 30 * ev.fator
    if ev.forma == "PERCENTUAL":
        return f.salario_mensal * l.referencia / 100 * ev.fator
    return l.valor


def _ferias_no_mes(db: Session, f: Funcionario, ano: int, mes: int) -> list[Ferias]:
    return [fe for fe in db.scalars(select(Ferias).where(Ferias.funcionario_id == f.id, Ferias.status == "CALCULADA"))
            if calc.dias_ferias_no_mes(fe.inicio_gozo, fe.dias, ano, mes) > 0]


def _media_variaveis(db: Session, f: Funcionario, ate_ano: int, ate_mes: int, meses: int) -> Decimal:
    """Média mensal das verbas variáveis (proventos de lançamento e DSR) dos últimos `meses` holerites mensais."""
    holerites = list(db.scalars(select(Holerite).where(
        Holerite.funcionario_id == f.id, Holerite.tipo == "MENSAL",
        (Holerite.ano * 100 + Holerite.mes) <= ate_ano * 100 + ate_mes)
        .order_by(Holerite.ano.desc(), Holerite.mes.desc()).limit(meses)))
    if not holerites:
        return ZERO
    total = sum((i.valor for h in holerites for i in h.itens
                 if i.tipo == P and i.codigo not in CODIGOS_FIXOS), ZERO)
    return q(total / meses)


# ---- Validações de cadastro -------------------------------------------------

def validar_funcionario(db: Session, f: Funcionario, referencia: date | None = None) -> None:
    """Idade na admissão e salário contra o mínimo/piso vigentes na data de referência (padrão: hoje ou a
    admissão futura) — o salário atual precisa respeitar o mínimo atual, não o da época da admissão."""
    referencia = referencia or max(f.data_admissao, date.today())
    tabelas = Tabelas(db, referencia.replace(day=1))
    idade = f.data_admissao.year - f.data_nascimento.year - (
        (f.data_admissao.month, f.data_admissao.day) < (f.data_nascimento.month, f.data_nascimento.day))
    if f.tipo_contrato == "APRENDIZ":
        if not 14 <= idade <= 24:
            raise RegraNegocio("Aprendiz deve ter entre 14 e 24 anos na admissão (CLT art. 428)")
    elif idade < 16:
        raise RegraNegocio("Proibido o trabalho de menores de 16 anos, salvo aprendiz (CF art. 7º XXXIII)")
    minimo = q(tabelas.par.salario_minimo * f.horas_mensais / 220)
    if f.salario_mensal < minimo:
        raise RegraNegocio(f"Salário abaixo do mínimo proporcional à jornada ({minimo})")
    if f.cargo and f.salario_mensal < f.cargo.piso_salarial:
        raise RegraNegocio(f"Salário abaixo do piso do cargo ({f.cargo.piso_salarial})")


# ---- Folha mensal e demais períodos -----------------------------------------

def _ativos(db: Session, filial_id: int, ano: int, mes: int) -> list[Funcionario]:
    from app.modules.folha.governanca import funcionario_na_competencia
    from app.modules.folha.models import MovimentacaoFuncionario
    fim = ultimo_dia_mes(ano, mes)
    ids_historicos = select(MovimentacaoFuncionario.funcionario_id).where(
        MovimentacaoFuncionario.filial_origem_id == filial_id, MovimentacaoFuncionario.status == "APLICADA")
    candidatos = db.scalars(select(Funcionario).where(
        (Funcionario.filial_id == filial_id) | Funcionario.id.in_(ids_historicos),
        Funcionario.data_admissao <= fim,
        (Funcionario.data_demissao.is_(None)) | (Funcionario.data_demissao > fim)).order_by(Funcionario.matricula))
    snapshots = [funcionario_na_competencia(db, f, date(ano, mes, 1)) for f in candidatos]
    return [f for f in snapshots if f.filial_id == filial_id]


def _mensal(db: Session, folha: Folha, f: Funcionario, t: Tabelas) -> Holerite:
    ano, mes = folha.ano, folha.mes
    rec = Recibo()
    dias = calc.dias_comerciais_trabalhados(f.data_admissao, ano, mes)
    ferias = _ferias_no_mes(db, f, ano, mes)
    dias_ferias = sum(calc.dias_ferias_no_mes(fe.inicio_gozo, fe.dias, ano, mes) for fe in ferias)
    from app.modules.folha import dp
    afast = dp.dias_afastamento_no_mes(db, f, ano, mes)
    dias_trab = max(0, dias - dias_ferias - afast["NAO_PAGOS"] - afast["MATERNIDADE"])
    sal = f.salario_mensal
    rec.add("001", "Salário", P, dias_trab, sal / 30 * dias_trab, True, True, True)
    if afast["MATERNIDADE"]:  # pago pela empresa e compensado na guia do INSS (Lei 8.213 art. 72 §1º)
        rec.add("015", "Salário-maternidade", P, afast["MATERNIDADE"], sal / 30 * afast["MATERNIDADE"],
                True, True, True)
    if afast["FGTS_DEVIDO"]:  # acidente de trabalho e serviço militar: FGTS continua devido (Lei 8.036 art. 15 §5º)
        base = q(sal / 30 * afast["FGTS_DEVIDO"])
        rec.add("016", "Base FGTS no afastamento (informativo)", I, afast["FGTS_DEVIDO"], base)
        rec.base_fgts += base
    if f.insalubridade_grau:
        rec.add("006", f"Insalubridade {f.insalubridade_grau}%", P, f.insalubridade_grau,
                t.par.salario_minimo * f.insalubridade_grau / 100 * dias_trab / 30, True, True, True)
    if f.periculosidade:
        rec.add("007", "Periculosidade 30%", P, 30, sal * Decimal("0.30") * dias_trab / 30, True, True, True)
    variaveis_dsr = ZERO
    for l in db.scalars(select(LancamentoFolha).where(LancamentoFolha.funcionario_id == f.id,
                                                      LancamentoFolha.ano == ano, LancamentoFolha.mes == mes)):
        ev = l.evento
        valor = rec.add(ev.codigo, ev.descricao, ev.tipo, l.referencia, _valor_lancamento(f, l),
                        ev.incide_inss, ev.incide_irrf, ev.incide_fgts)
        if ev.incide_dsr and ev.tipo == P:
            variaveis_dsr += valor
    if variaveis_dsr:
        uteis, descanso = calc.dias_uteis_e_descanso(ano, mes, _feriados(db, ano))
        rec.add("005", "DSR sobre variáveis", P, descanso, variaveis_dsr / uteis * descanso, True, True, True)

    # INSS do mês considera a parte das férias gozadas na competência, abatendo o INSS já retido no recibo de férias
    base_ferias = inss_ferias = ZERO
    for fe in ferias:
        h = db.scalar(select(Holerite).where(Holerite.ferias_id == fe.id))
        if h:
            prop = Decimal(calc.dias_ferias_no_mes(fe.inicio_gozo, fe.dias, ano, mes)) / fe.dias
            base_ferias += h.base_inss * prop
            inss_ferias += h.inss * prop
    base_inss = max(rec.base_inss, ZERO)
    inss = max(ZERO, t.inss_de(base_inss + base_ferias) - q(inss_ferias))
    rec.add("062", "INSS", D, 0, inss)
    ir = t.irrf_de(max(rec.base_irrf, ZERO), inss, f.dependentes_irrf)
    rec.add("063", "IRRF" + (" (desc. simplificado)" if ir.simplificado else ""), D, 0, ir.irrf)
    beneficios = dp.beneficios_na_competencia(db, f, ano, mes)
    vt = next((b for b in beneficios if b.tipo == "VALE_TRANSPORTE"), None)
    custo_vt = vt.valor_empresa if vt else f.vale_transporte
    if custo_vt > 0:
        rec.add("061", "Vale-transporte (6%)", D, 6, min(q(sal * dias_trab / 30 * Decimal("0.06")), custo_vt))
    for b in beneficios:
        if b.tipo == "AUXILIO_CRECHE" and b.valor_empresa:  # reembolso-creche: indenizatório, sem incidências
            rec.add("071", "Reembolso-creche", P, 0, b.valor_empresa)
        elif b.tipo in dp.CODIGO_DESCONTO and dp.valor_desconto(b):
            codigo, descricao = dp.CODIGO_DESCONTO[b.tipo]
            rec.add(codigo, f"{descricao} — {b.plano}"[:80], D, 0, dp.valor_desconto(b))
    adiant = db.scalar(select(Holerite.liquido).where(Holerite.funcionario_id == f.id, Holerite.tipo == "ADIANTAMENTO",
                                                      Holerite.ano == ano, Holerite.mes == mes))
    if adiant:
        rec.add("060", "Adiantamento salarial", D, 0, adiant)
    h = rec.holerite(f, "MENSAL", ano, mes, folha_id=folha.id)
    h.inss, h.irrf = inss, ir.irrf
    h.fgts = q(h.base_fgts * t.fgts_aliquota(f) / 100)
    return h


def _adiantamento(folha: Folha, f: Funcionario) -> Holerite | None:
    if not f.percentual_adiantamento:
        return None
    rec = Recibo()
    dias = calc.dias_comerciais_trabalhados(f.data_admissao, folha.ano, folha.mes)
    rec.add("070", f"Adiantamento salarial {f.percentual_adiantamento}%", P, f.percentual_adiantamento,
            f.salario_mensal * f.percentual_adiantamento / 100 * dias / 30)
    return rec.holerite(f, "ADIANTAMENTO", folha.ano, folha.mes, folha_id=folha.id)


def primeira_parcela_paga(db: Session, funcionario_id: int, ano: int, exceto_folha: int | None = None) -> Decimal:
    """1ª parcela do 13º já paga no ano: na folha DECIMO_1 ou adiantada com as férias (item 080)."""
    stmt = select(HoleriteItem.valor).join(Holerite).where(
        Holerite.funcionario_id == funcionario_id, Holerite.ano == ano, HoleriteItem.codigo == "080",
        Holerite.tipo.in_(("DECIMO_1", "FERIAS")))
    if exceto_folha:
        stmt = stmt.where((Holerite.folha_id.is_(None)) | (Holerite.folha_id != exceto_folha))
    return q(sum(db.scalars(stmt), ZERO))


def _decimo_1(db: Session, folha: Folha, f: Funcionario, t: Tabelas) -> Holerite | None:
    avos = calc.avos_13(f.data_admissao, folha.ano, date(folha.ano, 12, 31))
    if not avos or primeira_parcela_paga(db, f.id, folha.ano, folha.id):
        return None  # já adiantada com as férias (Lei 4.749/65 art. 2º §2º)
    rec = Recibo()
    rec.add("080", "13º salário - 1ª parcela", P, avos, f.salario_mensal * avos / 12 / 2, fgts=True)
    h = rec.holerite(f, "DECIMO_1", folha.ano, folha.mes, folha_id=folha.id)
    h.fgts = q(h.base_fgts * t.fgts_aliquota(f) / 100)
    return h


def _decimo_2(db: Session, folha: Folha, f: Funcionario, t: Tabelas) -> Holerite | None:
    avos = calc.avos_13(f.data_admissao, folha.ano, date(folha.ano, 12, 31))
    if not avos:
        return None
    media = _media_variaveis(db, f, folha.ano, 11, 11)
    integral = q((f.salario_mensal + media) * avos / 12)
    primeira = primeira_parcela_paga(db, f.id, folha.ano)
    rec = Recibo()
    rec.add("081", "13º salário", P, avos, integral, True, True, True)
    rec.add("082", "Desconto 1ª parcela 13º", D, 0, primeira, fgts=True)
    inss = t.inss_de(integral)
    rec.add("083", "INSS sobre 13º", D, 0, inss)
    ir = t.irrf_de(integral, inss, f.dependentes_irrf, simplificado=False)
    rec.add("084", "IRRF sobre 13º", D, 0, ir.irrf)
    h = rec.holerite(f, "DECIMO_2", folha.ano, folha.mes, folha_id=folha.id)
    h.base_inss, h.base_irrf, h.inss, h.irrf = integral, integral, inss, ir.irrf
    h.fgts = q(h.base_fgts * t.fgts_aliquota(f) / 100)
    return h


def _decimo_complementar(db: Session, folha: Folha, f: Funcionario, t: Tabelas) -> Holerite | None:
    """Revisão do 13º do ano anterior com as variáveis de dezembro (Decreto 57.155/65 art. 2º parágrafo único):
    a diferença entre o integral recalculado (média de 12 meses) e o pago na 2ª parcela, com INSS e IRRF sobre o
    total, abatido o já retido."""
    ano_ref = folha.ano - 1
    pago = db.scalar(select(Holerite).where(Holerite.funcionario_id == f.id, Holerite.tipo == "DECIMO_2",
                                            Holerite.ano == ano_ref))
    if pago is None:
        return None
    itens = {i.codigo: i.valor for i in pago.itens}
    avos = calc.avos_13(f.data_admissao, ano_ref, date(ano_ref, 12, 31))
    media = _media_variaveis(db, f, ano_ref, 12, 12)
    integral = q((f.salario_mensal + media) * avos / 12)
    diferenca = q(integral - itens.get("081", ZERO))
    if diferenca <= 0:
        return None
    rec = Recibo()
    rec.add("085", f"Complemento 13º salário {ano_ref}", P, avos, diferenca, True, True, True)
    inss_total = t.inss_de(integral)
    inss = max(ZERO, inss_total - itens.get("083", ZERO))
    rec.add("086", "INSS sobre complemento do 13º", D, 0, inss)
    ir = t.irrf_de(integral, inss_total, f.dependentes_irrf, simplificado=False)
    irrf = max(ZERO, ir.irrf - itens.get("084", ZERO))
    rec.add("087", "IRRF sobre complemento do 13º", D, 0, irrf)
    h = rec.holerite(f, "DECIMO_COMPL", folha.ano, folha.mes, folha_id=folha.id)
    h.base_inss, h.base_irrf, h.inss, h.irrf = diferenca, diferenca, inss, irrf
    h.fgts = q(h.base_fgts * t.fgts_aliquota(f) / 100)
    return h


def calcular_folha(db: Session, filial: Filial, ano: int, mes: int, tipo: str, data_pagamento: date | None) -> Folha:
    if tipo not in TIPOS_FOLHA:
        raise RegraNegocio("Tipo de folha inválido")
    if tipo == "DECIMO_1" and not 2 <= mes <= 11:
        raise RegraNegocio("1ª parcela do 13º é paga entre fevereiro e novembro (Lei 4.749/65)")
    if tipo == "DECIMO_2" and mes != 12:
        raise RegraNegocio("2ª parcela do 13º é calculada na competência dezembro")
    folha = db.scalar(select(Folha).where(Folha.filial_id == filial.id, Folha.ano == ano, Folha.mes == mes,
                                          Folha.tipo == tipo))
    if folha and folha.status == "FECHADA":
        raise RegraNegocio("Folha fechada; reabra para recalcular")
    if tipo == "MENSAL":
        adiant = db.scalar(select(Folha).where(Folha.filial_id == filial.id, Folha.ano == ano, Folha.mes == mes,
                                               Folha.tipo == "ADIANTAMENTO"))
        if adiant and adiant.status != "FECHADA":
            raise RegraNegocio("Feche antes a folha de adiantamento da competência")
    if tipo == "DECIMO_2" and db.scalar(select(func.count()).select_from(Folha).where(
            Folha.filial_id == filial.id, Folha.ano == ano, Folha.tipo == "DECIMO_1", Folha.status != "FECHADA")):
        raise RegraNegocio("Feche antes a folha da 1ª parcela do 13º")
    if tipo == "DECIMO_COMPL":
        if mes != 1:
            raise RegraNegocio("O complemento do 13º é calculado na competência janeiro do ano seguinte")
        if not db.scalar(select(func.count()).select_from(Folha).where(
                Folha.filial_id == filial.id, Folha.ano == ano - 1, Folha.tipo == "DECIMO_2",
                Folha.status == "FECHADA")):
            raise RegraNegocio(f"Feche antes a 2ª parcela do 13º de {ano - 1}")
        if not db.scalar(select(func.count()).select_from(Folha).where(
                Folha.filial_id == filial.id, Folha.ano == ano - 1, Folha.mes == 12, Folha.tipo == "MENSAL",
                Folha.status == "FECHADA")):
            raise RegraNegocio(f"Feche antes a folha mensal de 12/{ano - 1} (base das variáveis de dezembro)")
    padrao = {"MENSAL": ultimo_dia_mes(ano, mes) + timedelta(days=5), "ADIANTAMENTO": date(ano, mes, 20),
              "DECIMO_1": date(ano, 11, 30), "DECIMO_2": date(ano, 12, 20),
              "DECIMO_COMPL": date(ano, 1, 10)}[tipo]
    data_pagamento = data_pagamento or padrao
    if tipo == "DECIMO_1" and data_pagamento > date(ano, 11, 30):
        raise RegraNegocio("1ª parcela do 13º deve ser paga até 30 de novembro")
    if tipo == "DECIMO_2" and data_pagamento > date(ano, 12, 20):
        raise RegraNegocio("2ª parcela do 13º deve ser paga até 20 de dezembro")
    if tipo == "DECIMO_COMPL" and data_pagamento > date(ano, 1, 10):
        raise RegraNegocio("Diferenças do 13º devem ser pagas até 10 de janeiro (Decreto 57.155/65)")
    if folha is None:
        folha = Folha(filial_id=filial.id, ano=ano, mes=mes, tipo=tipo, data_pagamento=data_pagamento)
        db.add(folha)
        db.flush()
    else:
        folha.data_pagamento = data_pagamento
        db.execute(Holerite.__table__.delete().where(Holerite.folha_id == folha.id))
    t = Tabelas(db, date(ano, mes, 1))
    for f in _ativos(db, filial.id, ano, mes):
        h = {"MENSAL": lambda: _mensal(db, folha, f, t), "ADIANTAMENTO": lambda: _adiantamento(folha, f),
             "DECIMO_1": lambda: _decimo_1(db, folha, f, t), "DECIMO_2": lambda: _decimo_2(db, folha, f, t),
             "DECIMO_COMPL": lambda: _decimo_complementar(db, folha, f, t)}[tipo]()
        if h is not None:
            db.add(h)
    db.flush()
    return folha


def resumo(db: Session, folha: Folha) -> dict:
    hs = list(db.scalars(select(Holerite).where(Holerite.folha_id == folha.id)))
    soma = lambda campo: q(sum((getattr(h, campo) for h in hs), ZERO))  # noqa: E731
    t = Tabelas(db, date(folha.ano, folha.mes, 1))
    filial = db.get(Filial, folha.filial_id)
    patronal = ZERO
    if filial.crt == 3 and folha.tipo in ("MENSAL", "DECIMO_2", "DECIMO_COMPL"):
        patronal = q(soma("base_inss") * (t.par.inss_patronal + t.par.rat + t.par.terceiros) / 100)
    return {"funcionarios": len(hs), "proventos": soma("proventos"), "descontos": soma("descontos"),
            "liquido": soma("liquido"), "inss": soma("inss"), "irrf": soma("irrf"), "fgts": soma("fgts"),
            "base_inss": soma("base_inss"), "inss_patronal": patronal}


def fechar_folha(db: Session, folha: Folha) -> Folha:
    if folha.status == "FECHADA":
        raise RegraNegocio("Folha já fechada")
    r = resumo(db, folha)
    if not r["funcionarios"]:
        raise RegraNegocio("Folha sem funcionários calculados")
    # adiantamento e 1ª parcela do 13º são antecipações: a despesa é reconhecida na mensal e na 2ª parcela
    coligada_id = db.get(Filial, folha.filial_id).coligada_id
    from app.modules.modulos_empresa import service as modulos  # claude-2 — contabilidade desligada: a folha fecha sem lançar
    if folha.tipo in ("MENSAL", "DECIMO_2", "DECIMO_COMPL") and contabil.conta_parametro(db, coligada_id, "DESPESA_SALARIOS") \
            and modulos.contabil_ativo(db, folha.filial_id):  # claude-2
        def p(chave):
            conta = contabil.conta_parametro(db, coligada_id, chave)
            if conta is None:
                raise RegraNegocio(f"Parâmetro contábil {chave} não configurado")
            return conta
        outros = r["descontos"] - r["inss"] - r["irrf"]
        partidas = [PartidaDados(p("DESPESA_SALARIOS"), "D", r["proventos"]),
                    PartidaDados(p("SALARIOS_A_PAGAR"), "C", r["liquido"])]
        if r["inss"]:
            partidas.append(PartidaDados(p("INSS_A_RECOLHER"), "C", r["inss"]))
        if r["irrf"]:
            partidas.append(PartidaDados(p("IRRF_A_RECOLHER"), "C", r["irrf"]))
        if outros:
            partidas.append(PartidaDados(p("OUTROS_DESCONTOS_FOLHA"), "C", outros))
        if r["fgts"]:
            partidas += [PartidaDados(p("DESPESA_FGTS"), "D", r["fgts"]),
                         PartidaDados(p("FGTS_A_RECOLHER"), "C", r["fgts"])]
        if r["inss_patronal"]:
            partidas += [PartidaDados(p("DESPESA_INSS_PATRONAL"), "D", r["inss_patronal"]),
                         PartidaDados(p("INSS_A_RECOLHER"), "C", r["inss_patronal"])]
        contabil.lancar(db, filial_id=folha.filial_id, data=ultimo_dia_mes(folha.ano, folha.mes),
                        historico=f"Folha {folha.tipo} {folha.mes:02d}/{folha.ano}", partidas=partidas,
                        origem="FOLHA", origem_id=folha.id)
    folha.status = "FECHADA"
    db.flush()
    return folha


def reabrir_folha(db: Session, folha: Folha) -> Folha:
    if folha.status != "FECHADA":
        raise RegraNegocio("Folha não está fechada")
    if folha.tipo == "ADIANTAMENTO" and db.scalar(select(func.count()).select_from(Folha).where(
            Folha.filial_id == folha.filial_id, Folha.ano == folha.ano, Folha.mes == folha.mes,
            Folha.tipo == "MENSAL")):
        raise RegraNegocio("Já existe folha mensal da competência; exclua-a antes de reabrir o adiantamento")
    contabil.estornar_origem(db, "FOLHA", folha.id)
    folha.status = "ABERTA"
    db.flush()
    return folha


# ---- Férias -----------------------------------------------------------------

def periodos_aquisitivos(db: Session, f: Funcionario, ate: date) -> list[dict]:
    periodos, inicio = [], f.data_admissao
    while inicio <= ate:
        fim = calc.somar_anos(inicio, 1) - timedelta(days=1)
        gozos = list(db.scalars(select(Ferias).where(Ferias.funcionario_id == f.id, Ferias.status == "CALCULADA",
                                                     Ferias.aquisitivo_inicio == inicio)))
        faltas = max((g.faltas_periodo for g in gozos), default=0)
        direito = calc.dias_ferias_direito(faltas)
        usados = sum(g.dias + g.abono_dias for g in gozos)
        periodos.append({"inicio": inicio, "fim": fim, "concessivo_fim": calc.somar_anos(fim, 1),
                         "completo": fim < ate, "direito": direito, "usados": usados, "saldo": direito - usados,
                         "gozos": gozos})
        inicio = fim + timedelta(days=1)
    return periodos


def calcular_ferias(db: Session, f: Funcionario, inicio_gozo: date, dias: int, abono_dias: int, faltas: int,
                    data_pagamento: date | None, adiantar_13: bool = False) -> Ferias:
    if f.situacao != "ATIVO":
        raise RegraNegocio("Funcionário desligado")
    from app.modules.folha.ponto import sobreposicao_afastamento
    afast = sobreposicao_afastamento(db, f.id, inicio_gozo, inicio_gozo + timedelta(days=dias - 1))
    if afast:
        raise RegraNegocio(f"Férias coincidem com afastamento ({afast.tipo.lower()}) iniciado em "
                           f"{afast.data_inicio:%d/%m/%Y}")
    periodo = next((p for p in periodos_aquisitivos(db, f, inicio_gozo) if p["completo"] and p["saldo"] > 0), None)
    if periodo is None:
        raise RegraNegocio("Não há período aquisitivo completo com saldo de férias "
                           "(o direito surge após 12 meses de vigência do contrato — CLT art. 130)")
    direito = calc.dias_ferias_direito(faltas) if not periodo["gozos"] else periodo["direito"]
    if direito == 0:
        raise RegraNegocio("Mais de 32 faltas injustificadas no período: perde o direito às férias (CLT art. 130)")
    saldo = direito - periodo["usados"]
    if dias < 5:
        raise RegraNegocio("Nenhum período de férias pode ser inferior a 5 dias corridos (CLT art. 134 §1º)")
    if dias + abono_dias > saldo:
        raise RegraNegocio(f"Dias solicitados ({dias + abono_dias}) excedem o saldo do período ({saldo})")
    if abono_dias > direito // 3:
        raise RegraNegocio(f"Abono pecuniário limitado a 1/3 do direito ({direito // 3} dias — CLT art. 143)")
    if abono_dias and any(g.abono_dias for g in periodo["gozos"]):
        raise RegraNegocio("Abono pecuniário já concedido neste período aquisitivo")
    if len(periodo["gozos"]) >= 3:
        raise RegraNegocio("Férias podem ser fracionadas em no máximo 3 períodos (CLT art. 134 §1º)")
    restante = saldo - dias - abono_dias
    if not any(g.dias >= 14 for g in periodo["gozos"]) and dias < 14 and restante < 14:
        raise RegraNegocio("Um dos períodos de férias deve ter ao menos 14 dias corridos (CLT art. 134 §1º)")
    feriados = _feriados(db, inicio_gozo.year) | _feriados(db, inicio_gozo.year + 1)
    for k in (0, 1, 2):
        d = inicio_gozo + timedelta(days=k)
        if d.weekday() == 6 or d in feriados:
            raise RegraNegocio("Férias não podem começar em DSR/feriado nem nos 2 dias que os antecedem "
                               "(CLT art. 134 §3º)")
    limite_pagamento = inicio_gozo - timedelta(days=2)
    data_pagamento = data_pagamento or limite_pagamento
    if data_pagamento > limite_pagamento:
        raise RegraNegocio("Férias devem ser pagas até 2 dias antes do início do gozo (CLT art. 145)")
    fim_gozo = inicio_gozo + timedelta(days=dias - 1)
    em_dobro = fim_gozo > periodo["concessivo_fim"]
    t = Tabelas(db, data_pagamento.replace(day=1))

    base = f.salario_mensal + _media_variaveis(db, f, data_pagamento.year, data_pagamento.month, 12)
    rec = Recibo()
    valor = rec.add("090", "Férias", P, dias, base / 30 * dias, True, True, True)
    terco = rec.add("091", "1/3 constitucional de férias", P, 0, valor / 3, True, True, True)
    if em_dobro:  # dobra (CLT art. 137): sem INSS/FGTS (Lei 8.212 art. 28 §9º "d"), tributável no IR
        rec.add("096", "Dobra de férias (art. 137)", P, dias, valor + terco, irrf=True)
    if abono_dias:  # abono pecuniário e seu 1/3: sem incidências
        abono = rec.add("092", "Abono pecuniário", P, abono_dias, base / 30 * abono_dias)
        rec.add("093", "1/3 sobre abono pecuniário", P, 0, abono / 3)
    if adiantar_13:  # 1ª parcela do 13º com as férias, a pedido do empregado (Lei 4.749/65 art. 2º §2º)
        ano13 = data_pagamento.year
        if primeira_parcela_paga(db, f.id, ano13):
            raise RegraNegocio(f"1ª parcela do 13º de {ano13} já paga")
        if data_pagamento.month == 12:
            raise RegraNegocio("Em dezembro o 13º é pago na 2ª parcela, não como adiantamento")
        avos = calc.avos_13(f.data_admissao, ano13, date(ano13, 12, 31))
        rec.add("080", "13º salário - 1ª parcela (adiantamento nas férias)", P, avos,
                f.salario_mensal * avos / 12 / 2, fgts=True)
    inss = t.inss_de(rec.base_inss)
    rec.add("094", "INSS sobre férias", D, 0, inss)
    ir = t.irrf_de(rec.base_irrf, inss, f.dependentes_irrf)
    rec.add("095", "IRRF sobre férias", D, 0, ir.irrf)
    ferias = Ferias(funcionario_id=f.id, aquisitivo_inicio=periodo["inicio"], aquisitivo_fim=periodo["fim"],
                    inicio_gozo=inicio_gozo, dias=dias, abono_dias=abono_dias, faltas_periodo=faltas,
                    data_pagamento=data_pagamento, em_dobro=em_dobro, adiantamento_13=adiantar_13)
    db.add(ferias)
    db.flush()
    h = rec.holerite(f, "FERIAS", data_pagamento.year, data_pagamento.month, ferias_id=ferias.id)
    h.inss, h.irrf = inss, ir.irrf
    h.fgts = q(h.base_fgts * t.fgts_aliquota(f) / 100)
    db.add(h)
    db.flush()
    return ferias


def cancelar_ferias(db: Session, ferias: Ferias) -> None:
    f = db.get(Funcionario, ferias.funcionario_id)
    for ano, mes in {(ferias.inicio_gozo.year, ferias.inicio_gozo.month),
                     ((ferias.inicio_gozo + timedelta(days=ferias.dias - 1)).year,
                      (ferias.inicio_gozo + timedelta(days=ferias.dias - 1)).month)}:
        if db.scalar(select(func.count()).select_from(Folha).where(
                Folha.filial_id == f.filial_id, Folha.ano == ano, Folha.mes == mes, Folha.tipo == "MENSAL",
                Folha.status == "FECHADA")):
            raise RegraNegocio(f"Folha de {mes:02d}/{ano} já fechada com estas férias")
    db.execute(Holerite.__table__.delete().where(Holerite.ferias_id == ferias.id))
    ferias.status = "CANCELADA"
    db.flush()


# ---- Rescisão ---------------------------------------------------------------

TIPOS_RESCISAO = ("SEM_JUSTA_CAUSA", "PEDIDO_DEMISSAO", "JUSTA_CAUSA", "ACORDO", "TERMINO_EXPERIENCIA",
                  "ANTECIPADA_EXPERIENCIA")
MULTA_FGTS = {"SEM_JUSTA_CAUSA": Decimal(40), "ACORDO": Decimal(20), "ANTECIPADA_EXPERIENCIA": Decimal(40)}


def calcular_rescisao(db: Session, f: Funcionario, data: date, tipo: str, aviso: str, data_pagamento: date,
                      saldo_fgts: Decimal | None, faltas_periodo: int) -> Rescisao:
    if tipo not in TIPOS_RESCISAO:
        raise RegraNegocio("Tipo de rescisão inválido")
    if f.situacao != "ATIVO":
        raise RegraNegocio("Funcionário já desligado")
    if data < f.data_admissao:
        raise RegraNegocio("Desligamento anterior à admissão")
    if tipo in ("TERMINO_EXPERIENCIA", "ANTECIPADA_EXPERIENCIA") and f.tipo_contrato != "EXPERIENCIA":
        raise RegraNegocio("Funcionário não está em contrato de experiência")
    if tipo == "TERMINO_EXPERIENCIA" and data != f.data_fim_experiencia:
        raise RegraNegocio("Término de experiência deve ocorrer na data final do contrato")
    if tipo in ("SEM_JUSTA_CAUSA", "ANTECIPADA_EXPERIENCIA"):
        from app.modules.folha import dp
        motivo = dp.estabilidade(db, f, data)
        if motivo:
            raise RegraNegocio(f"Dispensa sem justa causa vedada: {motivo}")
    if db.scalar(select(func.count()).select_from(Holerite).where(
            Holerite.funcionario_id == f.id, Holerite.tipo == "MENSAL", Holerite.ano == data.year,
            Holerite.mes == data.month)):
        raise RegraNegocio(f"Funcionário já calculado na folha de {data:%m/%Y}; recalcule a folha após a rescisão")
    t = Tabelas(db, data.replace(day=1))
    sal = f.salario_mensal
    rec = Recibo()

    # aviso prévio
    dias_aviso = 0
    if aviso == "INDENIZADO" and tipo in ("SEM_JUSTA_CAUSA", "ACORDO"):
        dias_aviso = calc.aviso_previo_dias(f.data_admissao, data)
        if tipo == "ACORDO":
            dias_aviso //= 2  # CLT art. 484-A, I, "a"
    data_projetada = data + timedelta(days=dias_aviso)

    # saldo de salário e variáveis do mês
    dias = min(30, calc.dias_comerciais_trabalhados(f.data_admissao, data.year, data.month, data))
    rec.add("100", "Saldo de salário", P, dias, sal / 30 * dias, True, True, True)
    for l in db.scalars(select(LancamentoFolha).where(LancamentoFolha.funcionario_id == f.id,
                                                      LancamentoFolha.ano == data.year,
                                                      LancamentoFolha.mes == data.month)):
        ev = l.evento
        rec.add(ev.codigo, ev.descricao, ev.tipo, l.referencia, _valor_lancamento(f, l),
                ev.incide_inss, ev.incide_irrf, ev.incide_fgts)
    if dias_aviso:  # indenizatório: FGTS sim (Súmula 305 TST); INSS e IRRF não
        rec.add("101", "Aviso prévio indenizado", P, dias_aviso, sal / 30 * dias_aviso, fgts=True)
    if tipo == "PEDIDO_DEMISSAO" and aviso == "NAO_CUMPRIDO":
        rec.add("106", "Desconto aviso prévio não cumprido (art. 487 §2º)", D, 30, sal)
    if tipo == "ANTECIPADA_EXPERIENCIA" and f.data_fim_experiencia and f.data_fim_experiencia > data:
        restantes = (f.data_fim_experiencia - data).days
        rec.add("112", "Indenização art. 479 CLT", P, restantes, sal / 30 * restantes / 2)

    base_inss_salario, base_irrf_salario = max(rec.base_inss, ZERO), max(rec.base_irrf, ZERO)
    inss = t.inss_de(base_inss_salario)
    rec.add("107", "INSS", D, 0, inss)
    ir = t.irrf_de(base_irrf_salario, inss, f.dependentes_irrf)
    rec.add("108", "IRRF", D, 0, ir.irrf)

    # 13º proporcional (não devido na justa causa)
    if tipo != "JUSTA_CAUSA":
        avos = calc.avos_13(f.data_admissao, data.year, min(data_projetada, date(data.year, 12, 31)))
        decimo = q(sal * avos / 12)
        if decimo:
            rec_13 = rec.add("102", "13º salário proporcional", P, avos, decimo, fgts=True)
            primeira = primeira_parcela_paga(db, f.id, data.year)
            rec.add("082", "Desconto 1ª parcela 13º", D, 0, min(primeira, rec_13), fgts=True)
            inss13 = t.inss_de(decimo)
            rec.add("109", "INSS sobre 13º", D, 0, inss13)
            ir13 = t.irrf_de(decimo, inss13, f.dependentes_irrf, simplificado=False)
            rec.add("110", "IRRF sobre 13º", D, 0, ir13.irrf)
            inss += inss13

    # férias vencidas (sempre devidas) e proporcionais (exceto justa causa) + 1/3 — indenizadas, sem encargos
    total_ferias = ZERO
    for p in periodos_aquisitivos(db, f, data_projetada):
        if p["completo"] and p["saldo"] > 0:
            valor = sal / 30 * p["saldo"]
            if p["concessivo_fim"] < data:
                valor *= 2  # vencidas fora do período concessivo: em dobro (art. 137)
            total_ferias += rec.add("103", f"Férias vencidas {p['inicio']:%d/%m/%Y}", P, p["saldo"], valor)
        elif not p["completo"] and tipo != "JUSTA_CAUSA":
            avos = calc.avos_ferias(p["inicio"], data_projetada)
            dias_prop = Decimal(calc.dias_ferias_direito(faltas_periodo)) * avos / 12
            total_ferias += rec.add("104", f"Férias proporcionais {avos}/12", P, avos, sal / 30 * dias_prop)
    rec.add("105", "1/3 sobre férias indenizadas", P, 0, total_ferias / 3)

    limite = data + timedelta(days=10)  # CLT art. 477 §6º
    if data_pagamento > limite:
        rec.add("111", "Multa art. 477 §8º CLT", P, 0, sal)

    fgts_rescisao = q(max(rec.base_fgts, ZERO) * t.fgts_aliquota(f) / 100)
    if saldo_fgts is None:
        depositado = db.scalar(select(func.coalesce(func.sum(Holerite.fgts), 0)).where(
            Holerite.funcionario_id == f.id)) or 0
        saldo_fgts = q(f.saldo_fgts_anterior + Decimal(depositado))
    saldo_fgts = q(saldo_fgts + fgts_rescisao)
    multa = q(saldo_fgts * MULTA_FGTS.get(tipo, ZERO) / 100)

    resc = Rescisao(funcionario_id=f.id, data_desligamento=data, tipo=tipo, aviso=aviso, dias_aviso=dias_aviso,
                    data_projetada=data_projetada, data_pagamento=data_pagamento, data_limite_pagamento=limite,
                    saldo_fgts=saldo_fgts, multa_fgts=multa)
    db.add(resc)
    db.flush()
    h = rec.holerite(f, "RESCISAO", data.year, data.month, rescisao_id=resc.id)
    h.inss, h.irrf, h.fgts = inss, ir.irrf + sum((i.valor for i in rec.itens if i.codigo == "110"), ZERO), fgts_rescisao
    db.add(h)
    f.situacao, f.data_demissao = "DEMITIDO", data
    db.flush()
    return resc


def estornar_rescisao(db: Session, resc: Rescisao) -> None:
    f = db.get(Funcionario, resc.funcionario_id)
    db.execute(Holerite.__table__.delete().where(Holerite.rescisao_id == resc.id))
    db.delete(resc)
    f.situacao, f.data_demissao = "ATIVO", None
    db.flush()
