"""claude-2 — Studio: definição dos modelos genéricos (o que cada objeto sabe fazer).

A geometria é desenhada na tela (studio_cena.ts); aqui ficam as REGRAS que o servidor valida (aditivo §2, §5 e §6):
  - juntas: tipo (REVOLUTA em graus, PRISMATICA em mm ou %), limites, passo e intertravamentos declarativos
    (ex.: a gaveta da geladeira só abre com a porta a 90°); o valor salvo é o da junta, a pose é recalculada a
    partir da pose de repouso;
  - encaixes (sockets): tipo, componente dono (o conteúdo acompanha a porta/gaveta/prateleira), superfície no
    sistema do componente (mm), altura livre, categorias aceitas e alcance quando for o caso;
  - variantes: opções discretas e combinações permitidas (ex.: acabamento por estilo de banheira);
  - luzes: tipo, fluxo, temperatura de cor e regras (luz interna acende com a porta aberta);
  - política de dimensão: PARAMETRICO (regenera), UNIFORME (escala junto), FIXO (produto real).
As medidas que dependem do tamanho da instância são calculadas a partir das dimensões (w, d, h) em mm. Os números
das superfícies acompanham os construtores da tela: mudou lá, muda aqui (há teste para os casos de prova).
"""
from __future__ import annotations

import math

CATEGORIAS_APOIO = ["bebida", "alimento", "utensilio", "decoracao", "livro", "eletro", "planta", "vaso", "organizador"]


def _ret(cx, cy, hx, hy, z, altura_livre, aceita, tipo="APOIO", componente=None, **extra) -> dict:
    """Superfície retangular no sistema do componente: centro (cx, cy), meia-largura hx/hy, altura z."""
    return {"tipo": tipo, "componente": componente, "x": [round(cx - hx, 2), round(cx + hx, 2)],
            "y": [round(cy - hy, 2), round(cy + hy, 2)], "z": round(z, 2), "altura_livre": round(altura_livre, 2),
            "aceita": aceita, **extra}


def _rev(maximo=110.0, minimo=0.0, **extra) -> dict:
    return {"tipo": "REVOLUTA", "unidade": "graus", "min": minimo, "max": maximo, "padrao": 0, "abre": True, **extra}


def _pri(maximo, minimo=0.0, unidade="mm", passo=None, abre=True, **extra) -> dict:
    """Corrediça. Com passo, os limites caem em posições do passo (ex.: furação de 32 mm)."""
    if passo:
        maximo, minimo = math.floor(maximo / passo) * passo, math.ceil(minimo / passo) * passo
    j = {"tipo": "PRISMATICA", "unidade": unidade, "min": round(minimo, 2), "max": round(maximo, 2), "padrao": 0, "abre": abre, **extra}
    if passo:
        j["passo"] = passo
    return j


# ---- modelos ----------------------------------------------------------------------------------------------------

def _geladeira(w, d, h, v):
    frente, hf, p = -d / 2, h * 0.3, 40
    sec = (h - hf - p) / 4
    juntas = {
        "porta-geladeira": _rev(120),
        "porta-freezer": _rev(120),
        "gaveta-legumes": _pri(d - 220, requer={"porta-geladeira": 90}),
        "prateleira-2": _pri(sec / 2 - 30, -(sec / 2 - 30), passo=20, abre=False, rotulo="Altura da prateleira 2"),
    }
    alimentos = ["bebida", "alimento", "utensilio"]
    sockets = {f"prateleira-{i}": _ret(0, 30, (w - 2 * p - 10) / 2 - 10, (d - 200) / 2 - 10, p + i * sec + 6, sec - 16,
                                       alimentos, componente=f"prateleira-{i}") for i in (1, 2, 3)}
    sockets["garrafas-porta"] = _ret(-w / 2, 60, (w - 120) / 2 - 20, 39, 126, 450, ["bebida", "alimento"], componente="porta-geladeira")
    sockets["garrafas-freezer"] = _ret(-w / 2, 60, (w - 120) / 2 - 20, 39, 126, min(450, hf - 200), ["bebida", "alimento"],
                                       componente="porta-freezer")
    sockets["gaveta-legumes"] = _ret(0, d / 2 - 5, (w - 2 * p - 20) / 2 - 15, (d - 160) / 2 - 15, 18, 190, alimentos,
                                     tipo="CONTEUDO", componente="gaveta-legumes")
    luzes = {"luz-interna": {"tipo": "POINT", "fluxo_lm": 120, "temperatura_k": 5000, "regra": "PORTAS", "portas": ["porta-geladeira"]}}
    return {"categoria": "eletro", "juntas": juntas, "sockets": sockets, "luzes": luzes, "politica": "PARAMETRICO",
            "regras": ["Gaveta de legumes só abre com a porta da geladeira a 90° ou mais; a porta não fecha com a gaveta aberta."]}


def _armario(w, d, h, v):
    t, n = 18, (2 if w > 900 else 1)
    vao = (h - 80) / 4
    juntas = {(("porta-esquerda", "porta-direita") if n == 2 else ("porta",))[i]: _rev(110) for i in range(n)}
    juntas["prateleira-2"] = _pri(vao / 2 - 40, -(vao / 2 - 40), passo=32, abre=False, rotulo="Altura da prateleira 2")
    sockets = {f"prateleira-{i}": _ret(0, 15, (w - 2 * t) / 2 - 10, (d - 30) / 2 - 10, 80 + i * vao + t, vao - t - 5,
                                       CATEGORIAS_APOIO, componente=f"prateleira-{i}") for i in (1, 2, 3)}
    return {"categoria": "movel", "juntas": juntas, "sockets": sockets, "politica": "PARAMETRICO", "fabricavel": True}


def balcao_medidas(w, d, h) -> dict:
    """Medidas do balcão de cozinha (também usadas pela lista de corte)."""
    t, tampo, rodape = 18, 30, 100
    hc = h - tampo
    hg1, hg2 = 180, 280
    zf1 = hc - hg1
    zf2 = zf1 - hg2 - 3
    return {"t": t, "tampo": tampo, "rodape": rodape, "hc": hc, "gavetas": [(1, zf1, hg1), (2, zf2, hg2)],
            "porta": (rodape, zf2 - 3), "W": w - 2 * t - 26, "D": d - 80}


def _balcao(w, d, h, v):
    m = balcao_medidas(w, d, h)
    juntas = {f"gaveta-{i}": _pri(d - 100) for i, _, _ in m["gavetas"]}
    juntas["porta"] = _rev(110)
    sockets = {f"gaveta-{i}": _ret(0, 5 + m["D"] / 2, m["W"] / 2 - 14, m["D"] / 2 - 14, 32, 400,
                                   ["talher", "organizador", "utensilio", "alimento"], tipo="CONTEUDO", componente=f"gaveta-{i}")
               for i, _, _ in m["gavetas"]}
    sockets["tampo"] = _ret(0, 0, w / 2 - 20, d / 2 - 20, h, 1500, CATEGORIAS_APOIO, componente="tampo")
    return {"categoria": "movel", "juntas": juntas, "sockets": sockets, "politica": "PARAMETRICO", "fabricavel": True}


def _divisor(w, d, h, v):
    sockets = {f"compartimento-{i + 1}": _ret((i - 1) * w / 3, 0, w / 6 - 6, d / 2 - 8, 4, 100, ["talher"], tipo="CONTEUDO")
               for i in range(3)}
    return {"categoria": "organizador", "sockets": sockets, "politica": "UNIFORME"}


def _vaso(w, d, h, v):
    r = min(w, d) * 0.4
    sockets = {"solo": _ret(0, 0, r, r, h - 40, 3000, ["planta"], tipo="SOLO", diametro_util=round(2 * r, 2))}
    return {"categoria": "vaso", "sockets": sockets, "politica": "UNIFORME",
            "variantes": {"formato": ["cilindrico", "conico", "bojudo"], "cobertura": ["terra", "pedriscos", "musgo"]}}


ESPECIES = {
    "costela-de-adao": "Costela-de-adão (Monstera deliciosa)",
    "ficus-lira": "Ficus-lira (Ficus lyrata)",
    "palmeira-areca": "Palmeira-areca (Dypsis lutescens)",
    "espada-de-sao-jorge": "Espada-de-são-jorge (Dracaena trifasciata)",
    "zamioculca": "Zamioculca (Zamioculcas zamiifolia)",
}


def _planta(w, d, h, v):
    return {"categoria": "planta", "politica": "UNIFORME", "base_mm": round(min(w, d) * 0.3, 2),
            "variantes": {"especie": list(ESPECIES)}, "nomes_variantes": {"especie": ESPECIES}}


ESTILOS_BANHEIRA = {
    "minimalista": ["branco-brilhante", "branco-fosco", "solid-surface"],
    "classica": ["branco-brilhante", "cobre"],
    "contemporanea": ["branco-fosco", "pedra", "solid-surface"],
    "luxo": ["pedra", "cobre", "solid-surface"],
    "basica": ["branco-brilhante", "acrilico"],
}
BANHEIRA_COM_BORDA = ("minimalista", "contemporanea", "basica")


def _banheira(w, d, h, v):
    estilo = v.get("estilo", "minimalista")
    sockets = {}
    if estilo in BANHEIRA_COM_BORDA:
        sockets["borda"] = _ret(0, d / 2 - 55, 40, 20, h, 400, ["torneira:BORDA"], tipo="MONTAGEM")
    else:
        sockets["piso-lateral"] = _ret(w / 2 + 220, 0, 30, 30, 0, 1500, ["torneira:PISO"], tipo="MONTAGEM", alcance_necessario_mm=280)
    return {"categoria": "banheira", "politica": "PARAMETRICO", "sockets": sockets,
            "juntas": {"agua": _pri(h - 120, abre=False, rotulo="Nível da água")},
            "variantes": {"estilo": list(ESTILOS_BANHEIRA), "acabamento": sorted({a for x in ESTILOS_BANHEIRA.values() for a in x})},
            "compatibilidade": {"acabamento": {"por": "estilo", "permitidos": ESTILOS_BANHEIRA}}}


ALCANCE_TORNEIRA = {"PISO": 350, "BORDA": 200, "PAREDE": 250}


def _torneira(w, d, h, v):
    m = v.get("montagem", "PISO")
    return {"categoria": "torneira", "subcategoria": m, "alcance_mm": ALCANCE_TORNEIRA.get(m, 0), "politica": "FIXO",
            "variantes": {"montagem": list(ALCANCE_TORNEIRA), "acabamento": ["cromado", "inox-escovado", "preto-fosco", "dourado", "cobre", "bronze"]}}


def _cortina(w, d, h, v):
    return {"categoria": "cortina", "politica": "PARAMETRICO", "juntas": {"abertura": _pri(100, unidade="%", rotulo="Abertura")}}


def _luminaria(tipo, fluxo, k, angulo=None):
    def f(w, d, h, v):
        luz = {"tipo": tipo, "fluxo_lm": fluxo, "temperatura_k": k}
        if angulo:
            luz["angulo_feixe"] = angulo
        return {"categoria": "luminaria", "politica": "UNIFORME", "luzes": {"lampada": luz}}
    return f


def _pessoa(w, d, h, v):
    return {"categoria": "pessoa", "politica": "UNIFORME",
            "juntas": {"braco-esquerdo": _rev(30, -170, abre=False, rotulo="Braço esquerdo"), "braco-direito": _rev(30, -170, abre=False, rotulo="Braço direito")}}


def _simples(categoria, politica="PARAMETRICO", variantes=None):
    def f(w, d, h, v):
        out = {"categoria": categoria, "politica": politica}
        if variantes:
            out["variantes"] = variantes
        return out
    return f


MODELOS = {
    "GELADEIRA": ("Geladeira", [900, 700, 1800], _geladeira),
    "ARMARIO": ("Armário", [1200, 550, 2100], _armario),
    "APARADOR": ("Aparador", [1600, 420, 780], _armario),
    "BALCAO": ("Balcão de cozinha com gavetas", [800, 560, 900], _balcao),
    "DIVISOR_TALHERES": ("Divisor de talheres", [300, 420, 50], _divisor),
    "TALHER": ("Talher", [25, 200, 15], _simples("talher", "FIXO", {"tipo": ["garfo", "faca", "colher"]})),
    "GARRAFA": ("Garrafa", [75, 75, 300], _simples("bebida", "FIXO")),
    "CAIXA_LEITE": ("Caixa de leite", [95, 63, 195], _simples("alimento", "FIXO")),
    "VASO": ("Vaso", [400, 400, 450], _vaso),
    "PLANTA": ("Planta", [700, 700, 1400], _planta),
    "BANHEIRA": ("Banheira", [1700, 750, 580], _banheira),
    "TORNEIRA": ("Torneira", [60, 250, 1000], _torneira),
    "CORTINA": ("Cortina", [2000, 120, 2600], _cortina),
    "LUMINARIA": ("Luminária de piso", [400, 400, 1650], _luminaria("POINT", 800, 2700)),
    "PENDENTE": ("Pendente", [400, 400, 500], _luminaria("POINT", 1000, 3000)),
    "SPOT": ("Spot de embutir", [90, 90, 60], _luminaria("SPOT", 600, 3000, 36)),
    "PESSOA": ("Pessoa (escala)", [500, 300, 1750], _pessoa),
    "SOFA": ("Sofá", [2200, 950, 820], _simples("movel")),
    "POLTRONA": ("Poltrona", [800, 820, 900], _simples("movel")),
    "MESA": ("Mesa", [1600, 900, 750], _simples("movel")),
    "CADEIRA": ("Cadeira", [480, 520, 850], _simples("movel")),
    "CAMA": ("Cama", [1580, 1980, 1000], _simples("movel")),
    "TAPETE": ("Tapete", [2500, 2000, 12], _simples("decoracao")),
    "CAIXA": ("Caixa", [500, 500, 500], _simples("decoracao")),
}

# medidas que acompanham uma variante (trocar a instalação da torneira troca o tamanho dela)
DIMENSOES_POR_VARIANTE = {"TORNEIRA": {"montagem": {"PISO": [60, 250, 1000], "BORDA": [60, 200, 300], "PAREDE": [60, 250, 200]}}}

VARIANTE_PADRAO = {"TALHER": {"tipo": "garfo"}, "VASO": {"formato": "cilindrico", "cobertura": "terra"},
                   "PLANTA": {"especie": "costela-de-adao"}, "BANHEIRA": {"estilo": "minimalista", "acabamento": "branco-brilhante"},
                   "TORNEIRA": {"montagem": "PISO", "acabamento": "cromado"}}


def chave_modelo(modelo: str | None) -> str | None:
    """'generico:GELADEIRA' ou 'movel:GELADEIRA' -> 'GELADEIRA' (outros modelos: None)."""
    if not modelo or ":" not in modelo:
        return None
    tipo, nome = modelo.split(":", 1)
    nome = nome.upper()
    return nome if tipo in ("generico", "movel") and nome in MODELOS else None


def _abertura(tipo: str, dims, props) -> dict:
    largura = dims[0] if dims else 800
    if tipo == "PORTA":
        folhas = ["folha-esquerda", "folha-direita"] if int(props.get("folhas", 1)) == 2 else ["folha"]
        return {"categoria": "abertura", "juntas": {f: _rev(95) for f in folhas}, "politica": "PARAMETRICO"}
    if tipo == "JANELA":
        return {"categoria": "abertura", "juntas": {"folha-movel": _pri(largura / 2 - 60)}, "politica": "PARAMETRICO"}
    return {"categoria": "abertura", "politica": "PARAMETRICO"}


def definicao(tipo_no: str, modelo: str | None, dims, props: dict) -> dict:
    """Tudo o que a instância sabe fazer, calculado para as suas medidas e variantes."""
    props = props or {}
    if tipo_no == "ABERTURA":
        d = _abertura(props.get("tipo_abertura", "PORTA"), dims, props)
    else:
        k = chave_modelo(modelo)
        if k is None:  # modelo do fabricante (GLB) ou caixa: estático até ser preparado (aditivo §7.1)
            return {"categoria": "produto" if (modelo or "").startswith("produto:") else "decoracao", "juntas": {}, "sockets": {},
                    "luzes": {}, "variantes": {}, "politica": "FIXO" if (modelo or "").startswith("produto:") else "PARAMETRICO",
                    "comportamentos": ["ESTATICO"]}
        w, dd, h = dims or MODELOS[k][1]
        variantes = {**VARIANTE_PADRAO.get(k, {}), **(props.get("variantes") or {})}
        d = MODELOS[k][2](w, dd, h, variantes)
        d["variantes_atuais"] = variantes
    d.setdefault("juntas", {})
    d.setdefault("sockets", {})
    d.setdefault("luzes", {})
    d.setdefault("variantes", {})
    comp = []
    if d["variantes"]:
        comp.append("CONFIGURAVEL")
    if d.get("politica") == "PARAMETRICO":
        comp.append("PARAMETRICO")
    if d["juntas"]:
        comp.append("ARTICULADO")
    if d["sockets"]:
        comp.append("CONTEINER")
    if d["luzes"]:
        comp.append("EMISSOR")
    d["comportamentos"] = comp or ["ESTATICO"]
    return d


def categorias_do_filho(defn: dict) -> set[str]:
    c = {defn.get("categoria", "")}
    if defn.get("subcategoria"):
        c.add(f"{defn['categoria']}:{defn['subcategoria']}")
    return c


# ---- luz ---------------------------------------------------------------------------------------------------------

PRESETS_K = {2200: "Âmbar", 2700: "Quente", 3000: "Quente suave", 4000: "Neutra", 5000: "Fria", 6500: "Branca muito fria"}


def candela(fluxo_lm: float, tipo: str, angulo_feixe: float | None = None) -> float:
    """Fonte pontual isotrópica ideal: cd = lm / 4π; spot uniforme ideal: lm / (2π(1 − cos(meio ângulo)))."""
    if tipo == "SPOT" and angulo_feixe:
        return fluxo_lm / (2 * math.pi * (1 - math.cos(math.radians(angulo_feixe) / 2)))
    return fluxo_lm / (4 * math.pi)
