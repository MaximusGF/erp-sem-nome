"""Fórmulas de indicadores e expressões cron dos relatórios agendados — ambas validadas sem `eval`.

Fórmula: expressão aritmética sobre códigos de métricas do catálogo (`MARGEM_BRUTA / RECEITA_LIQUIDA * 100`),
com números, parênteses, `+ - * /` e as funções `abs`, `min` e `max`. A árvore é verificada nó a nó.

Cron: cinco campos (minuto hora dia-do-mês mês dia-da-semana), com `*`, listas `1,15`, intervalos `1-5` e
passos `*/15`. Dia da semana 0 (ou 7) = domingo. Com dia do mês e dia da semana restritos, vale qualquer um
dos dois (regra do cron).
"""
import ast
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation

from app.common import RegraNegocio

FUNCOES = {"abs": abs, "min": min, "max": max}
_OPERADORES = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b, ast.Mult: lambda a, b: a * b,
               ast.Div: lambda a, b: None if b == 0 else a / b}


def _arvore(formula: str) -> ast.Expression:
    texto = (formula or "").strip()
    if not texto:
        raise RegraNegocio("Informe a fórmula do indicador")
    if len(texto) > 500:
        raise RegraNegocio("Fórmula com mais de 500 caracteres")
    try:
        return ast.parse(texto, mode="eval")
    except SyntaxError:
        raise RegraNegocio(f"Fórmula inválida: {texto}") from None


def nomes_da_formula(formula: str, conhecidos: set[str]) -> list[str]:
    """Valida a fórmula e devolve os códigos de métrica usados (na ordem em que aparecem)."""
    usados: list[str] = []

    def visitar(no):
        if isinstance(no, ast.Expression):
            return visitar(no.body)
        if isinstance(no, ast.BinOp):
            if type(no.op) not in _OPERADORES:
                raise RegraNegocio("Fórmula inválida: só são aceitos os operadores + - * /")
            return visitar(no.left), visitar(no.right)
        if isinstance(no, ast.UnaryOp):
            if not isinstance(no.op, (ast.USub, ast.UAdd)):
                raise RegraNegocio("Fórmula inválida: operador unário não permitido")
            return visitar(no.operand)
        if isinstance(no, ast.Constant):
            if isinstance(no.value, bool) or not isinstance(no.value, (int, float)):
                raise RegraNegocio("Fórmula inválida: só números são aceitos como constantes")
            return None
        if isinstance(no, ast.Name):
            if no.id not in conhecidos:
                raise RegraNegocio(f"Métrica desconhecida na fórmula: {no.id}")
            if no.id not in usados:
                usados.append(no.id)
            return None
        if isinstance(no, ast.Call):
            if not isinstance(no.func, ast.Name) or no.func.id not in FUNCOES or no.keywords:
                raise RegraNegocio("Fórmula inválida: funções permitidas são abs, min e max")
            if not no.args or (no.func.id == "abs" and len(no.args) != 1):
                raise RegraNegocio(f"Fórmula inválida: argumentos de {no.func.id}")
            for a in no.args:
                visitar(a)
            return None
        raise RegraNegocio(f"Fórmula inválida: elemento não permitido ({type(no).__name__})")

    visitar(_arvore(formula))
    if not usados:
        raise RegraNegocio("A fórmula precisa usar ao menos uma métrica do catálogo")
    return usados


def avaliar(formula: str, valores: dict[str, Decimal | None]) -> Decimal | None:
    """Calcula a fórmula; devolve None se faltar valor (sem permissão) ou houver divisão por zero."""

    def calc(no):
        if isinstance(no, ast.Expression):
            return calc(no.body)
        if isinstance(no, ast.BinOp):
            a, b = calc(no.left), calc(no.right)
            return None if a is None or b is None else _OPERADORES[type(no.op)](a, b)
        if isinstance(no, ast.UnaryOp):
            v = calc(no.operand)
            return None if v is None else (-v if isinstance(no.op, ast.USub) else v)
        if isinstance(no, ast.Constant):
            return Decimal(str(no.value))
        if isinstance(no, ast.Name):
            return valores.get(no.id)
        if isinstance(no, ast.Call):
            args = [calc(a) for a in no.args]
            return None if any(a is None for a in args) else FUNCOES[no.func.id](*args)
        return None

    try:
        return calc(_arvore(formula))
    except (InvalidOperation, ArithmeticError):
        return None


# ---- Cron -----------------------------------------------------------------------------------------------------

_CAMPOS = (("minuto", 0, 59), ("hora", 0, 23), ("dia do mês", 1, 31), ("mês", 1, 12), ("dia da semana", 0, 7))


def _campo(texto: str, nome: str, minimo: int, maximo: int) -> set[int]:
    valores: set[int] = set()
    for parte in texto.split(","):
        passo = 1
        if "/" in parte:
            parte, p = parte.split("/", 1)
            if not p.isdigit() or int(p) < 1:
                raise RegraNegocio(f"Expressão cron inválida: passo do {nome}")
            passo = int(p)
        if parte == "*":
            ini, fim = minimo, maximo
        elif "-" in parte:
            a, b = parte.split("-", 1)
            if not (a.isdigit() and b.isdigit()):
                raise RegraNegocio(f"Expressão cron inválida: intervalo do {nome}")
            ini, fim = int(a), int(b)
        elif parte.isdigit():
            ini = fim = int(parte)
        else:
            raise RegraNegocio(f"Expressão cron inválida: {nome} '{parte}'")
        if ini < minimo or fim > maximo or ini > fim:
            raise RegraNegocio(f"Expressão cron inválida: {nome} fora de {minimo}-{maximo}")
        valores.update(range(ini, fim + 1, passo))
    return valores


def interpretar_cron(expressao: str) -> tuple[set[int], set[int], set[int], set[int], set[int], bool, bool]:
    partes = (expressao or "").split()
    if len(partes) != 5:
        raise RegraNegocio("Expressão cron inválida: informe 5 campos (minuto hora dia mês dia-da-semana)")
    minutos, horas, dias, meses, semana = (_campo(p, *c) for p, c in zip(partes, _CAMPOS))
    semana = {0 if d == 7 else d for d in semana}
    return minutos, horas, dias, meses, semana, partes[2] != "*", partes[4] != "*"


def proxima_execucao(expressao: str, depois_de: datetime) -> datetime:
    """Próximo minuto (estritamente depois de `depois_de`) que satisfaz o cron, no mesmo relógio da entrada."""
    minutos, horas, dias, meses, semana, dia_restrito, semana_restrita = interpretar_cron(expressao)
    inicio = depois_de.replace(second=0, microsecond=0) + timedelta(minutes=1)
    dia = inicio.date()
    for _ in range(366 * 5):
        if dia.month in meses:
            casa_dia = dia.day in dias
            casa_semana = (dia.isoweekday() % 7) in semana
            ok = (casa_dia or casa_semana) if (dia_restrito and semana_restrita) else (casa_dia and casa_semana)
            if ok:
                for h in sorted(horas):
                    for mi in sorted(minutos):
                        momento = datetime(dia.year, dia.month, dia.day, h, mi)
                        if momento >= inicio:
                            return momento
        dia += timedelta(days=1)
    raise RegraNegocio("Expressão cron inválida: nenhuma data de execução nos próximos 5 anos")


def montar_cron(periodicidade: str, horario: str, dia_semana: int | None, dia_mes: int | None,
                cron: str | None) -> str:
    if periodicidade == "CRON":
        if not cron:
            raise RegraNegocio("Informe a expressão cron")
        interpretar_cron(cron)
        return " ".join(cron.split())
    try:
        h, m = (int(x) for x in (horario or "").split(":"))
        if not (0 <= h <= 23 and 0 <= m <= 59):
            raise ValueError
    except ValueError:
        raise RegraNegocio("Horário inválido: use HH:MM") from None
    if periodicidade == "DIARIA":
        return f"{m} {h} * * *"
    if periodicidade == "SEMANAL":
        if dia_semana is None or not 0 <= dia_semana <= 6:
            raise RegraNegocio("Agendamento semanal exige o dia da semana (0 = domingo a 6 = sábado)")
        return f"{m} {h} * * {dia_semana}"
    if periodicidade == "MENSAL":
        if dia_mes is None or not 1 <= dia_mes <= 28:
            raise RegraNegocio("Agendamento mensal exige o dia do mês entre 1 e 28")
        return f"{m} {h} {dia_mes} * *"
    raise RegraNegocio(f"Periodicidade inválida: {periodicidade}")
