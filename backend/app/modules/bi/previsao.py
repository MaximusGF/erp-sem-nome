"""Métodos de previsão mensal — simples, sem biblioteca de ML, e explicáveis linha a linha.

- **MEDIA_MOVEL** — média dos últimos k meses (k = 3, ou menos se houver menos histórico); a previsão é a
  mesma para todo o horizonte. Exige 3 meses.
- **TENDENCIA_LINEAR** — reta de mínimos quadrados y = a + b·t sobre o histórico; projeta a reta. Exige 4 meses.
- **SAZONAL** — a mesma reta mais um efeito aditivo por mês do calendário: a média de (y − reta) dos meses de
  mesmo número, centrada em zero. Exige 13 meses (um ano inteiro e mais um mês para a tendência).

Intervalo: valor ± z · σ, com σ = desvio-padrão dos resíduos do ajuste (raiz do erro quadrático com n − 2 graus
de liberdade nos métodos com reta) e z da confiança escolhida (80% → 1,2816; 90% → 1,6449; 95% → 1,96). Na reta, σ
é ampliado pelo fator de previsão √(1 + 1/n + (t − t̄)²/Sxx); na média móvel, por √h no passo h.

Validação: MAPE (erro percentual absoluto médio) num teste fora da amostra — para cada um dos últimos meses
(até 3, sem descer do mínimo do método), o modelo é ajustado só com os meses anteriores e prevê um passo à frente.
Sem histórico para isso, o MAPE é o do próprio ajuste (dentro da amostra), e a validação diz isso.

Quando todo o histórico é não negativo (vendas, recebimentos), previsões e limites inferiores não descem de zero.
"""
from math import sqrt

from app.common import RegraNegocio

METODOS = {"MEDIA_MOVEL": 3, "TENDENCIA_LINEAR": 4, "SAZONAL": 13}
Z = {80: 1.2816, 90: 1.6449, 95: 1.96}
K_MEDIA = 3


def _reta(y: list[float]) -> tuple[float, float, float, float]:
    """(a, b, t̄, Sxx) da reta de mínimos quadrados com t = 1..n."""
    n = len(y)
    t = list(range(1, n + 1))
    tm, ym = sum(t) / n, sum(y) / n
    sxx = sum((ti - tm) ** 2 for ti in t)
    b = sum((ti - tm) * (yi - ym) for ti, yi in zip(t, y)) / sxx if sxx else 0.0
    return ym - b * tm, b, tm, sxx


def _ajustar(metodo: str, y: list[float], meses: list[int]) -> dict:
    """Ajusta o método ao histórico. `meses` = mês do calendário (1-12) de cada ponto."""
    n = len(y)
    if metodo == "MEDIA_MOVEL":
        k = min(K_MEDIA, n)
        ajustados = [None] * k + [sum(y[i - k:i]) / k for i in range(k, n)]
        residuos = [y[i] - ajustados[i] for i in range(k, n)]
        nivel = sum(y[-k:]) / k
        sigma = sqrt(sum(r * r for r in residuos) / len(residuos)) if residuos else _desvio(y)
        return {"ajustados": ajustados, "sigma": sigma, "nivel": nivel, "k": k,
                "prever": lambda h, mes: (nivel, sqrt(h))}
    a, b, tm, sxx = _reta(y)
    efeito = {m: 0.0 for m in range(1, 13)}
    if metodo == "SAZONAL":
        soma: dict[int, list[float]] = {}
        for i, (yi, m) in enumerate(zip(y, meses)):
            soma.setdefault(m, []).append(yi - (a + b * (i + 1)))
        medias = {m: sum(v) / len(v) for m, v in soma.items()}
        centro = sum(medias.values()) / len(medias)
        efeito.update({m: v - centro for m, v in medias.items()})
    ajustados = [a + b * (i + 1) + efeito[m] for i, m in enumerate(meses)]
    gl = max(n - 2, 1)
    sigma = sqrt(sum((yi - fi) ** 2 for yi, fi in zip(y, ajustados)) / gl)

    def prever(h: int, mes: int):
        t0 = n + h
        fator = sqrt(1 + 1 / n + ((t0 - tm) ** 2 / sxx if sxx else 0))
        return a + b * t0 + efeito[mes], fator
    return {"ajustados": ajustados, "sigma": sigma, "a": a, "b": b,
            "efeito_mensal": {m: round(v, 2) for m, v in efeito.items()} if metodo == "SAZONAL" else None,
            "prever": prever}


def _desvio(y: list[float]) -> float:
    if len(y) < 2:
        return 0.0
    m = sum(y) / len(y)
    return sqrt(sum((v - m) ** 2 for v in y) / (len(y) - 1))


def _mes_seguinte(mes: int, h: int) -> int:
    return (mes - 1 + h) % 12 + 1


def periodos_validos(valores: list[float]) -> int:
    """Meses do histórico contados a partir do primeiro mês com movimento."""
    for i, v in enumerate(valores):
        if v != 0:
            return len(valores) - i
    return 0


def prever(metodo: str, historico: list[tuple[int, float]], horizonte: int, confianca: int) -> dict:
    """historico = [(mês do calendário, valor)] em ordem cronológica; devolve ajuste, previsões e validação."""
    if metodo not in METODOS:
        raise RegraNegocio(f"Método inválido: {metodo}")
    if confianca not in Z:
        raise RegraNegocio("Confiança deve ser 80, 90 ou 95%")
    valores = [v for _, v in historico]
    n = periodos_validos(valores)
    minimo = METODOS[metodo]
    if n < minimo:
        raise RegraNegocio(f"Histórico insuficiente: o método {metodo} exige ao menos {minimo} meses com dados "
                           f"a partir do primeiro movimento; há {n}")
    y = valores[-n:]
    meses = [m for m, _ in historico][-n:]
    modelo = _ajustar(metodo, y, meses)
    z = Z[confianca]
    nao_negativo = all(v >= 0 for v in y)
    piso = (lambda v: max(v, 0.0)) if nao_negativo else (lambda v: v)
    previsoes = []
    for h in range(1, horizonte + 1):
        mes = _mes_seguinte(meses[-1], h)
        centro, fator = modelo["prever"](h, mes)
        margem = z * modelo["sigma"] * fator
        previsoes.append({"valor": piso(centro), "inferior": piso(centro - margem), "superior": piso(centro + margem)})

    # validação fora da amostra, um passo à frente
    testes = min(3, n - minimo)
    erros = []
    for i in range(n - testes, n):
        if y[i] == 0:
            continue
        parcial = _ajustar(metodo, y[:i], meses[:i])
        p, _ = parcial["prever"](1, meses[i])
        erros.append(abs(y[i] - piso(p)) / abs(y[i]))
    if erros:
        validacao = f"MAPE fora da amostra: {len(erros)} mês(es) previsto(s) um passo à frente"
    else:
        erros = [abs(yi - fi) / abs(yi) for yi, fi in zip(y, modelo["ajustados"]) if fi is not None and yi != 0]
        validacao = "MAPE dentro da amostra (histórico curto para teste fora da amostra)"
    mape = round(sum(erros) / len(erros) * 100, 2) if erros else None
    parametros = {k: (round(v, 4) if isinstance(v, float) else v) for k, v in modelo.items()
                  if k in ("a", "b", "k", "nivel", "sigma", "efeito_mensal")}
    return {"periodos": n, "ajustados": [None] * (len(valores) - n) + modelo["ajustados"], "previsoes": previsoes,
            "mape": mape, "validacao": validacao, "parametros": parametros, "z": z}
