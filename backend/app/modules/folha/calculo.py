"""Cálculos trabalhistas e tributários da folha (funções puras).

- INSS empregado progressivo por faixas, limitado ao teto (EC 103/2019).
- IRRF mensal: deduções legais (INSS + dependentes) x desconto simplificado — o que der menos imposto;
  redução da Lei 15.270/2025 (zera até R$ 5.000; redução decrescente até R$ 7.350, sobre o rendimento bruto);
  retenção inferior a R$ 10,00 dispensada.
- 13º salário: tributação exclusiva na fonte, sem desconto simplificado.
- Avos de 13º e de férias: fração igual ou superior a 15 dias conta como mês (Lei 4.090/62; CLT art. 146).
- Dias de férias conforme faltas no período aquisitivo (CLT art. 130).
- Aviso prévio proporcional: 30 dias + 3 por ano completo, até 90 (Lei 12.506/2011).
"""
from calendar import monthrange
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from app.common import ZERO, feriados_nacionais, q


@dataclass
class FaixaIRRF:
    ate: Decimal | None
    aliquota: Decimal
    deducao: Decimal


@dataclass
class ParametrosIR:
    deducao_dependente: Decimal
    desconto_simplificado: Decimal
    reducao_limite_isencao: Decimal
    reducao_limite_final: Decimal
    reducao_maxima: Decimal
    reducao_a: Decimal
    reducao_b: Decimal
    minimo_retencao: Decimal


def inss_progressivo(base: Decimal, faixas: list[tuple[Decimal, Decimal]]) -> Decimal:
    """faixas = [(limite_superior, aliquota%)...] em ordem; a última é o teto."""
    total, anterior = ZERO, ZERO
    for limite, aliquota in faixas:
        if base <= anterior:
            break
        total += (min(base, limite) - anterior) * aliquota / 100
        anterior = limite
    return q(total)


def _tabela_ir(base: Decimal, faixas: list[FaixaIRRF]) -> Decimal:
    if base <= 0:
        return ZERO
    for f in faixas:
        if f.ate is None or base <= f.ate:
            return max(ZERO, q(base * f.aliquota / 100 - f.deducao))
    return ZERO


def reducao_lei_15270(rendimento: Decimal, imposto: Decimal, p: ParametrosIR) -> Decimal:
    if imposto <= 0:
        return ZERO
    if rendimento <= p.reducao_limite_isencao:
        reducao = p.reducao_maxima
    elif rendimento <= p.reducao_limite_final:
        reducao = q(p.reducao_a - p.reducao_b * rendimento)
    else:
        reducao = ZERO
    return max(ZERO, min(imposto, reducao))


@dataclass
class ResultadoIR:
    base: Decimal
    imposto_tabela: Decimal
    reducao: Decimal
    irrf: Decimal
    simplificado: bool


def irrf(rendimento: Decimal, inss: Decimal, dependentes: int, faixas: list[FaixaIRRF], p: ParametrosIR,
         permite_simplificado: bool = True, outras_deducoes: Decimal = ZERO) -> ResultadoIR:
    if rendimento <= 0:
        return ResultadoIR(ZERO, ZERO, ZERO, ZERO, False)
    base_legal = rendimento - inss - dependentes * p.deducao_dependente - outras_deducoes
    imposto, base, simplificado = _tabela_ir(base_legal, faixas), base_legal, False
    if permite_simplificado:
        base_simpl = rendimento - p.desconto_simplificado
        imposto_simpl = _tabela_ir(base_simpl, faixas)
        if imposto_simpl < imposto:
            imposto, base, simplificado = imposto_simpl, base_simpl, True
    reducao = reducao_lei_15270(rendimento, imposto, p)
    devido = imposto - reducao
    if devido < p.minimo_retencao:
        devido = ZERO
    return ResultadoIR(q(max(base, ZERO)), imposto, reducao, q(devido), simplificado)


def dias_ferias_direito(faltas: int) -> int:
    """CLT art. 130."""
    if faltas <= 5:
        return 30
    if faltas <= 14:
        return 24
    if faltas <= 23:
        return 18
    if faltas <= 32:
        return 12
    return 0


def aviso_previo_dias(admissao: date, desligamento: date) -> int:
    anos = desligamento.year - admissao.year - ((desligamento.month, desligamento.day) < (admissao.month, admissao.day))
    return min(90, 30 + 3 * max(0, anos))


def _dias_no_mes(inicio: date, fim: date, ano: int, mes: int) -> int:
    primeiro, ultimo = date(ano, mes, 1), date(ano, mes, monthrange(ano, mes)[1])
    a, b = max(inicio, primeiro), min(fim, ultimo)
    return (b - a).days + 1 if b >= a else 0


def avos_13(admissao: date, ano: int, ate: date) -> int:
    """Meses do ano com 15+ dias de trabalho até a data `ate` (inclusive)."""
    avos = 0
    for mes in range(1, 13):
        if date(ano, mes, 1) > ate:
            break
        if _dias_no_mes(admissao, ate, ano, mes) >= 15:
            avos += 1
    return avos


def avos_ferias(inicio_periodo: date, ate: date) -> int:
    """Avos do período aquisitivo em curso: cada mês completo conta 1; fração final de 15+ dias conta 1."""
    avos, cursor = 0, inicio_periodo
    while True:
        prox = _somar_meses(cursor, 1)
        if prox - timedelta(days=1) <= ate:
            avos += 1
            cursor = prox
        else:
            if (ate - cursor).days + 1 >= 15:
                avos += 1
            break
    return min(avos, 12)


def _somar_meses(d: date, meses: int) -> date:
    m = d.month - 1 + meses
    ano, mes = d.year + m // 12, m % 12 + 1
    return date(ano, mes, min(d.day, monthrange(ano, mes)[1]))


def somar_anos(d: date, anos: int) -> date:
    return _somar_meses(d, 12 * anos)


def dias_uteis_e_descanso(ano: int, mes: int, feriados_extras: set[date] = frozenset()) -> tuple[int, int]:
    """(dias úteis, domingos+feriados) do mês para cálculo do DSR (sábado é dia útil)."""
    feriados = feriados_nacionais(ano) | set(feriados_extras)
    uteis = descanso = 0
    for dia in range(1, monthrange(ano, mes)[1] + 1):
        d = date(ano, mes, dia)
        if d.weekday() == 6 or d in feriados:
            descanso += 1
        else:
            uteis += 1
    return uteis, descanso


def dias_comerciais_trabalhados(admissao: date, ano: int, mes: int, demissao: date | None = None) -> int:
    """Mês comercial de 30 dias, proporcional à admissão/demissão no mês."""
    inicio = max(admissao, date(ano, mes, 1))
    fim_real = date(ano, mes, monthrange(ano, mes)[1])
    fim = min(demissao, fim_real) if demissao else fim_real
    if fim < inicio:
        return 0
    if inicio.day == 1 and fim == fim_real:
        return 30
    dia_fim = 30 if fim == fim_real else min(fim.day, 30)
    return max(0, dia_fim - min(inicio.day, 30) + 1)


def dias_ferias_no_mes(inicio: date, dias: int, ano: int, mes: int) -> int:
    return min(30, _dias_no_mes(inicio, inicio + timedelta(days=dias - 1), ano, mes))
