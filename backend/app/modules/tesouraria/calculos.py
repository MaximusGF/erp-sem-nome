"""Cálculos puros da tesouraria (sem banco de dados)."""
import json
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from app.common import RegraNegocio

# IOF regressivo sobre o rendimento de resgates com menos de 30 dias (Decreto 6.306/2007, anexo)
IOF_REGRESSIVO = [96, 93, 90, 86, 83, 80, 76, 73, 70, 66, 63, 60, 56, 53, 50, 46, 43, 40, 36, 33, 30, 26, 23, 20, 16,
                  13, 10, 6, 3]
# séries mensais do Banco Central (SGS) — % no mês
SERIES_BCB = {"CDI": 4391, "SELIC": 4390, "IPCA": 433, "IGPM": 189, "INPC": 188, "TR": 226, "POUPANCA": 196}


def q(v, casas=2) -> Decimal:
    return Decimal(v).quantize(Decimal(1).scaleb(-casas), rounding=ROUND_HALF_UP)


def aliquota_ir(dias: int) -> Decimal:
    """IR regressivo de renda fixa (Lei 11.033/2004)."""
    if dias <= 180:
        return Decimal("22.5")
    if dias <= 360:
        return Decimal(20)
    if dias <= 720:
        return Decimal("17.5")
    return Decimal(15)


def aliquota_iof(dias: int) -> Decimal:
    return Decimal(IOF_REGRESSIVO[dias - 1]) if 1 <= dias < 30 else Decimal(0)


def taxa_mensal_de_anual(anual: Decimal) -> Decimal:
    return Decimal(str((1 + float(anual) / 100) ** (1 / 12) - 1)) * 100


def taxa_aplicacao_mes(indexador: str, percentual_indexador: Decimal, taxa_pre_anual: Decimal,
                       indice_mes: Decimal | None) -> Decimal:
    """Taxa do mês (em %) de uma aplicação. CDI/SELIC: índice × percentual; IPCA: índice composto com o spread;
    PRE: taxa anual convertida para o mês."""
    if indexador == "PRE":
        return taxa_mensal_de_anual(taxa_pre_anual)
    if indice_mes is None:
        raise RegraNegocio(f"Sem o índice {indexador} do mês: cadastre em Tesouraria → Índices")
    if indexador in ("CDI", "SELIC", "POUPANCA", "TR"):
        return indice_mes * percentual_indexador / 100
    spread = taxa_mensal_de_anual(taxa_pre_anual) / 100
    return ((1 + indice_mes / 100) * (1 + spread) - 1) * 100


def acumular(percentuais: list[Decimal]) -> Decimal:
    """Variação acumulada (em %) de uma série de variações mensais."""
    fator = Decimal(1)
    for p in percentuais:
        fator *= 1 + p / 100
    return (fator - 1) * 100


def desagio(face: Decimal, taxa_mensal: Decimal, dias: int) -> Decimal:
    """Deságio composto: face × ((1 + taxa)^(dias/30) − 1)."""
    if dias <= 0:
        return Decimal(0)
    return q(face * Decimal(str((1 + float(taxa_mensal) / 100) ** (dias / 30) - 1)))


def resgate(saldo_bruto: Decimal, principal: Decimal, valor: Decimal, dias: int, isento_ir: bool) -> dict:
    """Resgate de `valor` bruto: separa principal e rendimento proporcionais, IOF (antes) e IR (depois)."""
    if valor <= 0 or valor > saldo_bruto:
        raise RegraNegocio(f"Resgate entre 0 e o saldo bruto ({saldo_bruto})")
    proporcao = valor / saldo_bruto
    principal_resgatado = q(principal * proporcao)
    rendimento = q(valor - principal_resgatado)
    iof = q(max(rendimento, Decimal(0)) * aliquota_iof(dias) / 100)
    base_ir = max(rendimento - iof, Decimal(0))
    ir = Decimal(0) if isento_ir else q(base_ir * aliquota_ir(dias) / 100)
    return {"valor_bruto": q(valor), "principal": principal_resgatado, "rendimento": rendimento, "iof": iof,
            "aliquota_iof": aliquota_iof(dias), "ir": ir, "aliquota_ir": Decimal(0) if isento_ir else aliquota_ir(dias),
            "valor_liquido": q(valor - iof - ir), "dias": dias}


def ler_sgs(texto: str) -> list[tuple[str, Decimal]]:
    """JSON da API SGS do Bacen: [{"data": "01/03/2026", "valor": "0.85"}] → [("2026-03", 0.85)]."""
    saida = []
    for item in json.loads(texto):
        d, m, a = item["data"].split("/")
        saida.append((f"{a}-{m}", Decimal(str(item["valor"]).replace(",", "."))))
    return saida


def competencias(inicio: str, fim: str) -> list[str]:
    a, m = (int(x) for x in inicio.split("-"))
    af, mf = (int(x) for x in fim.split("-"))
    saida = []
    while (a, m) <= (af, mf):
        saida.append(f"{a}-{m:02d}")
        a, m = (a, m + 1) if m < 12 else (a + 1, 1)
    return saida


def competencia_anterior(c: str, meses: int = 1) -> str:
    a, m = (int(x) for x in c.split("-"))
    total = a * 12 + (m - 1) - meses
    return f"{total // 12}-{total % 12 + 1:02d}"


def dias_entre(a: date, b: date) -> int:
    return (b - a).days
