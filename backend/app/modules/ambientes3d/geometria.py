"""claude-2 — Matemática dos ambientes 3D (sem dependências: roda igual no servidor e nos testes).

Planta em metros, vista de cima: `vertices` = polígono do piso; a parede i vai do vértice i ao i+1 (fechando no 0).
Aberturas (portas/janelas) ficam numa parede, a `inicio` metros do vértice inicial dela, com `largura`, `altura` e
`peitoril` (altura do piso até a base; porta = 0).

Calibração: as medidas de trena entram como "comprimento real" de algumas paredes. Resolvemos as posições dos
vértices por mínimos quadrados (Levenberg-Marquardt) — cada parede informada puxa para o seu comprimento, a direção
de cada parede tende a ser mantida (cantos em esquadro, salvo quando o usuário diz que estão fora) e o primeiro
vértice fica fixo. Não é uma escala proporcional: portas e janelas mantêm o próprio tamanho; só a posição delas
acompanha a parede.
"""
from __future__ import annotations

import math

TOLERANCIA_FECHAMENTO = 0.01  # m: acima disso, as medidas informadas não fecham (parede fora de esquadro?)


# ---- polígono -----------------------------------------------------------------------------------------------------

def comprimentos(v: list[list[float]]) -> list[float]:
    n = len(v)
    return [math.dist(v[i], v[(i + 1) % n]) for i in range(n)]


def area_assinada(v: list[list[float]]) -> float:
    n = len(v)
    return sum(v[i][0] * v[(i + 1) % n][1] - v[(i + 1) % n][0] * v[i][1] for i in range(n)) / 2


def area(v: list[list[float]]) -> float:
    return abs(area_assinada(v))


def dentro(p: tuple[float, float], v: list[list[float]]) -> bool:
    """Ponto dentro do polígono (raio horizontal)."""
    x, y, ok, n = p[0], p[1], False, len(v)
    for i in range(n):
        x1, y1 = v[i]
        x2, y2 = v[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            ok = not ok
    return ok


def normal_interna(v: list[list[float]], i: int) -> tuple[float, float]:
    """Vetor unitário da parede i para dentro do ambiente."""
    n = len(v)
    dx, dy = v[(i + 1) % n][0] - v[i][0], v[(i + 1) % n][1] - v[i][1]
    L = math.hypot(dx, dy) or 1.0
    sinal = 1 if area_assinada(v) > 0 else -1  # anti-horário: dentro fica à esquerda
    return (-dy / L * sinal, dx / L * sinal)


def _intersecta(a, b, c, d) -> bool:
    def orient(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    o1, o2, o3, o4 = orient(a, b, c), orient(a, b, d), orient(c, d, a), orient(c, d, b)
    return (o1 * o2 < -1e-12) and (o3 * o4 < -1e-12)


def retangulo(cx: float, cy: float, largura: float, profundidade: float, rotacao_graus: float) -> list[tuple[float, float]]:
    """Cantos do retângulo (pegada do móvel) girado em torno do centro."""
    t = math.radians(rotacao_graus)
    c, s = math.cos(t), math.sin(t)
    out = []
    for dx, dy in ((-largura / 2, -profundidade / 2), (largura / 2, -profundidade / 2),
                   (largura / 2, profundidade / 2), (-largura / 2, profundidade / 2)):
        out.append((cx + dx * c - dy * s, cy + dx * s + dy * c))
    return out


def sobrepoe(r1: list[tuple[float, float]], r2: list[tuple[float, float]], folga: float = 0.005) -> bool:
    """Teorema do eixo separador para dois retângulos (convexos)."""
    for poly in (r1, r2):
        for i in range(4):
            x1, y1 = poly[i]
            x2, y2 = poly[(i + 1) % 4]
            ax, ay = -(y2 - y1), x2 - x1
            L = math.hypot(ax, ay) or 1.0
            ax, ay = ax / L, ay / L
            p1 = [px * ax + py * ay for px, py in r1]
            p2 = [px * ax + py * ay for px, py in r2]
            if max(p1) <= min(p2) + folga or max(p2) <= min(p1) + folga:
                return False
    return True


def _encolher(r: list[tuple[float, float]], folga: float) -> list[tuple[float, float]]:
    cx, cy = sum(p[0] for p in r) / 4, sum(p[1] for p in r) / 4
    out = []
    for x, y in r:
        dx, dy = x - cx, y - cy
        d = math.hypot(dx, dy) or 1.0
        out.append((x - dx / d * folga, y - dy / d * folga))
    return out


def fora_do_ambiente(r: list[tuple[float, float]], v: list[list[float]]) -> bool:
    """Móvel encostado na parede é válido (folga de 5 mm); atravessar ou sair do polígono não."""
    r = _encolher(r, 0.005)
    n = len(v)
    if not all(dentro(p, v) for p in r):
        return True
    return any(_intersecta(r[i], r[(i + 1) % 4], v[j], v[(j + 1) % n]) for i in range(4) for j in range(n))


def faixa_da_abertura(v: list[list[float]], ab: dict, profundidade: float) -> list[tuple[float, float]]:
    """Retângulo no piso, encostado na parede, na frente da abertura e para dentro do ambiente."""
    i = ab["parede"]
    n = len(v)
    (x1, y1), (x2, y2) = v[i], v[(i + 1) % n]
    L = math.hypot(x2 - x1, y2 - y1) or 1.0
    ux, uy = (x2 - x1) / L, (y2 - y1) / L
    nx, ny = normal_interna(v, i)
    a = (x1 + ux * ab["inicio"], y1 + uy * ab["inicio"])
    b = (a[0] + ux * ab["largura"], a[1] + uy * ab["largura"])
    return [a, b, (b[0] + nx * profundidade, b[1] + ny * profundidade), (a[0] + nx * profundidade, a[1] + ny * profundidade)]


# ---- conferências do ambiente -------------------------------------------------------------------------------------

def conferir(planta: dict, itens: list[dict]) -> list[dict]:
    """Alertas: móvel fora do ambiente/atravessando parede, móveis sobrepostos, porta bloqueada, janela encoberta.
    `itens`: {id, nome, x, y, rotacao, largura, profundidade, altura, forma}."""
    v = planta["vertices"]
    alertas = []
    pegadas = {it["id"]: retangulo(it["x"], it["y"], it["largura"], it["profundidade"], it.get("rotacao", 0)) for it in itens}
    for it in itens:
        if fora_do_ambiente(pegadas[it["id"]], v):
            alertas.append({"tipo": "FORA", "itens": [it["id"]], "mensagem": f"{it['nome']} atravessa uma parede ou está fora do ambiente"})
    solidos = [it for it in itens if it.get("forma") != "TAPETE"]  # tapete fica embaixo dos outros
    for a in range(len(solidos)):
        for b in range(a + 1, len(solidos)):
            p, q = solidos[a], solidos[b]
            if sobrepoe(pegadas[p["id"]], pegadas[q["id"]]):
                alertas.append({"tipo": "SOBREPOSTO", "itens": [p["id"], q["id"]],
                                "mensagem": f"{p['nome']} e {q['nome']} ocupam o mesmo lugar"})
    for ab in planta.get("aberturas", []):
        if ab["tipo"] == "PORTA":
            zona = faixa_da_abertura(v, ab, ab["largura"])  # giro da folha
            for it in solidos:
                if sobrepoe(pegadas[it["id"]], zona):
                    alertas.append({"tipo": "PORTA", "itens": [it["id"]], "abertura": ab["id"],
                                    "mensagem": f"{it['nome']} bloqueia a abertura da porta"})
        elif ab["tipo"] == "JANELA":
            zona = faixa_da_abertura(v, ab, 0.30)
            for it in solidos:
                if it["altura"] > ab.get("peitoril", 0) + 0.02 and sobrepoe(pegadas[it["id"]], zona):
                    alertas.append({"tipo": "JANELA", "itens": [it["id"]], "abertura": ab["id"],
                                    "mensagem": f"{it['nome']} é mais alto que o peitoril e encobre a janela"})
    return alertas


# ---- calibração ---------------------------------------------------------------------------------------------------

def _resolver(A: list[list[float]], b: list[float]) -> list[float]:
    """Eliminação de Gauss com pivotamento parcial."""
    n = len(b)
    M = [A[i][:] + [b[i]] for i in range(n)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(M[r][col]))
        if abs(M[piv][col]) < 1e-15:
            continue
        M[col], M[piv] = M[piv], M[col]
        for r in range(col + 1, n):
            f = M[r][col] / M[col][col]
            if f:
                for k in range(col, n + 1):
                    M[r][k] -= f * M[col][k]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        if abs(M[i][i]) < 1e-15:
            continue
        x[i] = (M[i][n] - sum(M[i][k] * x[k] for k in range(i + 1, n))) / M[i][i]
    return x


def _residuos(x: list[float], n: int, v0: list[float], dirs: list[tuple[float, float]], alvo: list[float],
              informada: list[bool], peso_dir: float) -> list[float]:
    r = [100 * (x[0] - v0[0]), 100 * (x[1] - v0[1])]  # primeiro canto fixo
    for i in range(n):
        j = (i + 1) % n
        ex, ey = x[2 * j] - x[2 * i], x[2 * j + 1] - x[2 * i + 1]
        L = math.hypot(ex, ey)
        r.append((10.0 if informada[i] else 0.3) * (L - alvo[i]))  # medida de trena manda; as outras só se acomodam
        r.append(peso_dir * (dirs[i][0] * ey - dirs[i][1] * ex))   # direção mantida (cantos em esquadro)
    return r


def calibrar(planta: dict, paredes: dict[int, float], esquadro: bool = True) -> tuple[dict, list[dict]]:
    """Ajusta os vértices às medidas informadas. Devolve (planta nova, relatório por parede)."""
    v = [list(map(float, p)) for p in planta["vertices"]]
    n = len(v)
    det = comprimentos(v)
    dirs = [((v[(i + 1) % n][0] - v[i][0]) / det[i], (v[(i + 1) % n][1] - v[i][1]) / det[i]) for i in range(n)]
    informada = [i in paredes for i in range(n)]
    alvo = [float(paredes.get(i, det[i])) for i in range(n)]
    peso_dir = 10.0 if esquadro else 0.5
    x = [c for p in v for c in p]
    lam = 1e-3
    custo = sum(e * e for e in _residuos(x, n, v[0], dirs, alvo, informada, peso_dir))
    for _ in range(100):
        r = _residuos(x, n, v[0], dirs, alvo, informada, peso_dir)
        h = 1e-7
        J = []
        for k in range(len(x)):
            xk = x[:]
            xk[k] += h
            rk = _residuos(xk, n, v[0], dirs, alvo, informada, peso_dir)
            J.append([(rk[m] - r[m]) / h for m in range(len(r))])  # J transposta: J[k][m] = dr_m/dx_k
        JtJ = [[sum(J[a][m] * J[b][m] for m in range(len(r))) for b in range(len(x))] for a in range(len(x))]
        Jtr = [sum(J[a][m] * r[m] for m in range(len(r))) for a in range(len(x))]
        for a in range(len(x)):
            JtJ[a][a] *= (1 + lam)
        delta = _resolver(JtJ, [-g for g in Jtr])
        xn = [x[k] + delta[k] for k in range(len(x))]
        novo = sum(e * e for e in _residuos(xn, n, v[0], dirs, alvo, informada, peso_dir))
        if novo < custo:
            x, custo, lam = xn, novo, max(lam / 10, 1e-9)
            if max(abs(d) for d in delta) < 1e-10:
                break
        else:
            lam *= 10
            if lam > 1e8:
                break
    nv = [[round(x[2 * i], 4) + 0.0, round(x[2 * i + 1], 4) + 0.0] for i in range(n)]  # + 0.0: sem "-0.0"
    res = comprimentos(nv)
    nova = dict(planta, vertices=nv)
    # aberturas: tamanho próprio preservado; a posição acompanha a parede (proporcional ao comprimento)
    aberturas = []
    for ab in planta.get("aberturas", []):
        i = ab["parede"]
        f = res[i] / det[i] if det[i] else 1.0
        inicio = round(ab["inicio"] * f, 4)
        inicio = max(0.0, min(inicio, res[i] - ab["largura"]))
        aberturas.append(dict(ab, inicio=round(inicio, 4)))
    nova["aberturas"] = aberturas
    relatorio = [{"parede": i, "detectado": round(det[i], 4), "informado": paredes.get(i),
                  "resultado": round(res[i], 4),
                  "desvio_mm": round((res[i] - paredes[i]) * 1000, 1) if i in paredes else None,
                  # muito longe do detectado: provavelmente a medida foi anotada na parede errada
                  "conferir": bool(i in paredes and abs(paredes[i] - det[i]) > 0.10 * det[i])} for i in range(n)]
    return nova, relatorio


def alertas_calibracao(relatorio: list[dict]) -> list[str]:
    out = []
    for r in relatorio:
        if r["conferir"]:
            out.append(f"Parede {r['parede'] + 1}: informado {r['informado']:.2f} m, detectado {r['detectado']:.2f} m — "
                       "confira se a medida é desta parede")
    fora = [r for r in relatorio if r["desvio_mm"] is not None and abs(r["desvio_mm"]) > TOLERANCIA_FECHAMENTO * 1000]
    if fora:
        out.append("As medidas informadas não fecham: diferença de até "
                   f"{max(abs(r['desvio_mm']) for r in fora):.0f} mm. Confira as medidas ou marque que há paredes "
                   "fora de esquadro")
    return out


def aplicar_aberturas(planta: dict, medidas: dict[str, dict]) -> dict:
    """Medidas de trena das portas e janelas (largura, altura, peitoril, inicio), validando que cabem na parede."""
    comp = comprimentos(planta["vertices"])
    out = []
    for ab in planta.get("aberturas", []):
        m = medidas.get(ab["id"], {})
        novo = dict(ab, **{k: float(m[k]) for k in ("largura", "altura", "peitoril", "inicio") if m.get(k) is not None})
        if novo["inicio"] < 0 or novo["inicio"] + novo["largura"] > comp[novo["parede"]] + 1e-6:
            raise ValueError(f"{ab['id']}: a abertura não cabe na parede {novo['parede'] + 1} "
                             f"({comp[novo['parede']]:.2f} m)")
        out.append(novo)
    return dict(planta, aberturas=out)
