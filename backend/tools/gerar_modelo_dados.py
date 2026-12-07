"""Gera o modelo de entidades e relacionamentos (MER) do ERP inteiro a partir dos modelos SQLAlchemy.

Saída em docs/modelo-dados/:
- README.md ............ visão geral: números, módulos, diagrama de como os módulos se ligam, como regerar;
- <modulo>.md .......... diagrama ER do módulo (tabelas, chaves e relacionamentos) + dicionário de cada tabela
                          (todas as colunas: tipo, obrigatória, chave, padrão, descrição) e ligações com outros módulos;
- visualizador.html .... página interativa: escolher módulo, procurar tabela e ver a tabela com as vizinhas.

Uso (de backend/):  python tools/gerar_modelo_dados.py
É determinístico: rode de novo a cada mudança de modelo e faça commit junto.
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app.main  # noqa: E402,F401  carrega todos os modelos
from app.database import Base  # noqa: E402
from app.modules.consultas import dicionario as dic  # noqa: E402

SAIDA = Path(__file__).resolve().parents[2] / "docs" / "modelo-dados"

# pacotes que o dicionário ainda não classifica (caíam em "Análise")
PACOTES_EXTRA = {"ti_projetos": "TI", "entregas": "ENTREGAS", "ponto_facial": "RH", "modulos_empresa": "NUCLEO",
                 "fluxo_diario": "FINANCEIRO", "comunicacao": "WORKFLOW", "ambientes3d": "COMERCIAL",
                 "studio": "COMERCIAL", "dashboard": "NUCLEO", "movimentos": "MOVIMENTOS"}
NOMES = {k: v[0] for k, v in dic.MODULOS.items()}
NOMES.update({"TI": "Engenharia de Sistemas (TI)", "ENTREGAS": "Entregas por setor",
              "OUTROS": "Outras tabelas (apoio e infraestrutura)"})
NOMES.pop("VISOES", None)


def slug(texto: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", texto.lower()).strip("-")


def tipo_simples(c) -> tuple[str, str]:
    """(tipo para o diagrama, tipo completo)."""
    completo = dic._tipo(c)
    t = completo.upper()
    for chave, curto in (("VARCHAR", "varchar"), ("CHAR", "char"), ("TEXT", "text"), ("BIGINT", "bigint"),
                         ("SMALLINT", "smallint"), ("INTEGER", "int"), ("NUMERIC", "decimal"), ("DECIMAL", "decimal"),
                         ("FLOAT", "float"), ("DOUBLE", "float"), ("TIMESTAMP", "datetime"), ("DATETIME", "datetime"),
                         ("DATE", "date"), ("TIME", "time"), ("BOOLEAN", "bool"), ("JSON", "json"), ("BLOB", "blob"),
                         ("BYTEA", "blob"), ("LARGEBINARY", "blob"), ("UUID", "uuid"), ("INTERVAL", "interval")):
        if chave in t:
            return curto, completo
    return re.sub(r"[^a-z0-9]", "", t.lower()) or "valor", completo


def descricao_coluna(c, tabela: str, info: dict) -> str:
    curadas = dic.COLUNAS_DESC.get(tabela, {})
    if c.name in curadas:
        return curadas[c.name]
    if c.comment:
        return c.comment
    fk = next(iter(c.foreign_keys), None)
    alvo = f"{fk.column.table.name}.{fk.column.name}" if fk is not None else None
    base = dic.COLUNAS_GENERICAS.get(c.name) or (f"{dic.humanizar(c.name)} → {alvo}" if alvo else dic.humanizar(c.name))
    comentario = info.get("comentarios", {}).get(c.name)
    return f"{base}. {comentario}" if comentario else base


def padrao(c) -> str:
    d = c.default if c.default is not None else c.server_default
    if d is None:
        return ""
    arg = getattr(d, "arg", None)
    if callable(arg):
        return getattr(arg, "__name__", "função").replace("<lambda>", "calculado")
    if arg is not None and not hasattr(arg, "compile"):
        return str(arg)[:40]
    return "padrão do banco"


def montar() -> dict:
    info = dic._info_modelos()
    tabelas = {}
    for t in sorted(Base.metadata.tables.values(), key=lambda t: t.name):
        meta = info.get(t.name, {"pacote": None, "doc": "", "comentarios": {}})
        pacote = meta["pacote"]
        modulo = PACOTES_EXTRA.get(pacote) or (dic._modulo_da_tabela(t.name, pacote) if pacote or "_" in t.name else None)
        if modulo not in NOMES:
            modulo = "OUTROS"
        unicas = {c.name for c in t.columns if c.unique}
        for restr in t.constraints:
            if restr.__class__.__name__ == "UniqueConstraint" and len(restr.columns) == 1:
                unicas |= {c.name for c in restr.columns}
        compostas = [[c.name for c in r.columns] for r in t.constraints
                     if r.__class__.__name__ == "UniqueConstraint" and len(r.columns) > 1]
        colunas = []
        for c in sorted(t.columns, key=lambda c: 0 if c.primary_key else 1):
            curto, completo = tipo_simples(c)
            fk = next(iter(c.foreign_keys), None)
            chaves = (["PK"] if c.primary_key else []) + (["FK"] if fk is not None else []) + \
                (["UK"] if c.name in unicas and not c.primary_key else [])
            colunas.append({"nome": c.name, "tipo": curto, "tipo_completo": completo, "nulo": bool(c.nullable),
                            "chaves": chaves, "indice": bool(c.index), "padrao": padrao(c),
                            "fk": f"{fk.column.table.name}.{fk.column.name}" if fk is not None else None,
                            "ao_excluir": (fk.ondelete or "") if fk is not None else "",
                            "descricao": descricao_coluna(c, t.name, meta)})
        tabelas[t.name] = {
            "nome": t.name, "modulo": modulo, "pacote": pacote or "",
            "descricao": dic.TABELAS_DESC.get(t.name) or t.comment or dic._primeira_frase(meta["doc"]) or dic.humanizar(t.name),
            "colunas": colunas, "unicas_compostas": compostas,
            "relacoes": [{"coluna": fk.parent.name, "tabela": fk.column.table.name, "coluna_destino": fk.column.name,
                          "obrigatoria": not fk.parent.nullable} for fk in sorted(t.foreign_keys, key=lambda f: f.parent.name)],
        }
    return tabelas


# ---- Mermaid -------------------------------------------------------------------------------------------------------

def _m(nome: str) -> str:
    return nome if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", nome) else f'"{nome}"'


def _aspas(texto: str, n: int = 60) -> str:
    texto = re.sub(r'["\n\r]', "'", texto or "")
    return texto[:n] + ("…" if len(texto) > n else "")


UBIQUAS = {"usuarios", "coligadas", "filiais"}  # quase toda tabela liga nelas: ficam fora do desenho, ditas em texto
MAX_GRUPO = 8  # tabelas por diagrama, para caber legível numa página


def grupos_do_modulo(nomes: list[str], tabelas: dict) -> list[dict]:
    """Divide o módulo em grupos pequenos: uma tabela central e as que dependem dela (chave estrangeira para ela).
    A central se repete como contexto quando tem muitas dependentes; as tabelas soltas vão em blocos por nome."""
    dentro = set(nomes)
    filhos: dict[str, list[str]] = defaultdict(list)
    for o in nomes:
        for r in tabelas[o]["relacoes"]:
            if r["tabela"] in dentro and r["tabela"] != o and o not in filhos[r["tabela"]]:
                filhos[r["tabela"]].append(o)
    livres, grupos = set(nomes), []
    for hub in sorted(nomes, key=lambda n: (-len(filhos[n]), n)):
        dependentes = [f for f in sorted(filhos[hub], key=lambda f: (-len(filhos[f]), f)) if f in livres]
        if not dependentes:
            continue
        proprio = hub in livres
        livres.discard(hub)
        for i in range(0, len(dependentes), MAX_GRUPO - 1):
            fatia = dependentes[i:i + MAX_GRUPO - 1]
            livres -= set(fatia)
            grupos.append({"central": hub, "tabelas": [hub] + fatia,
                           "proprias": ([hub] if proprio and i == 0 else []) + fatia})
    soltas = sorted(livres)
    for i in range(0, len(soltas), MAX_GRUPO):
        fatia = soltas[i:i + MAX_GRUPO]
        grupos.append({"central": None, "tabelas": fatia, "proprias": fatia})
    for g in grupos:
        g["titulo"] = (f"{g['central']} e as tabelas que dependem dela" if g["central"]
                       else "Tabelas sem ligação direta entre si: " + ", ".join(g["tabelas"][:3]) + ("…" if len(g["tabelas"]) > 3 else ""))
    return grupos


def diagrama_er(tabelas: dict, nomes: list[str], todas_colunas: bool, ignorar: set | None = None,
                com_externas: bool = True) -> str:
    """erDiagram com as tabelas dadas; vizinhas de fora entram como caixas sem colunas (com o módulo delas)."""
    ignorar = UBIQUAS if ignorar is None else ignorar
    dentro = set(nomes)
    linhas = ["erDiagram"]
    externas = set()
    for nome in nomes:
        t = tabelas[nome]
        cols = t["colunas"] if todas_colunas else [c for c in t["colunas"] if c["chaves"]]
        linhas.append(f"    {_m(nome)} {{")
        for c in cols:
            chave = ",".join(k for k in c["chaves"] if k in ("PK", "FK", "UK"))
            comentario = ' "' + _aspas(c["descricao"], 50) + '"' if todas_colunas else ""
            linhas.append(f"        {c['tipo']} {c['nome']}{(' ' + chave) if chave else ''}{comentario}")
        linhas.append("    }")
        for r in t["relacoes"]:
            if r["tabela"] not in dentro and r["tabela"] not in ignorar and com_externas:
                externas.add(r["tabela"])
    for nome in sorted(externas):
        linhas.append(f"    {_m(nome)} {{\n        externa {_m(tabelas[nome]['modulo'].lower())}\n    }}")
    vistos = set()
    for nome in nomes:
        for r in tabelas[nome]["relacoes"]:
            chave = (r["tabela"], nome, r["coluna"])
            if chave in vistos or (r["tabela"] not in dentro and (r["tabela"] in ignorar or not com_externas)):
                continue
            vistos.add(chave)
            card = "||--o{" if r["obrigatoria"] else "|o--o{"
            linhas.append(f"    {_m(r['tabela'])} {card} {_m(nome)} : \"{r['coluna']}\"")
    return "\n".join(linhas)


FRACAS = ("NUCLEO", "SEGURANCA", "CADASTROS")


def diagrama_modulos(tabelas: dict, por_modulo: dict) -> str:
    pares = Counter()
    for t in tabelas.values():
        for r in t["relacoes"]:
            a, b = t["modulo"], tabelas[r["tabela"]]["modulo"]
            if a != b:
                pares[(a, b)] += 1
    fortes = [(a, b, n) for (a, b), n in pares.items() if n >= 5 and b not in FRACAS]
    usados = {x for a, b, _ in fortes for x in (a, b)}
    linhas = ["flowchart LR"]
    for mod in sorted(usados):
        linhas.append(f"    {mod}[\"{NOMES[mod]}\"]")
    for a, b, n in sorted(fortes, key=lambda x: -x[2]):
        linhas.append(f"    {a} -->|{n}| {b}")
    return "\n".join(linhas), pares


def ligacoes_fora(tabelas: dict, g: dict) -> list[tuple[str, str, str, str]]:
    """(tabela, coluna, destino, módulo do destino) das chaves que saem do grupo, sem as ubíquas."""
    dentro = set(g["tabelas"])
    return sorted({(n, r["coluna"], r["tabela"], NOMES[tabelas[r["tabela"]]["modulo"]]) for n in g["tabelas"]
                   for r in tabelas[n]["relacoes"] if r["tabela"] not in dentro and r["tabela"] not in UBIQUAS})


NOTA_UBIQUAS = ("As ligações com `usuarios` (quem criou, aprovou ou é responsável), `coligadas` (empresa) e `filiais` "
                "ficam fora dos desenhos, porque quase toda tabela tem; elas aparecem como FK na caixa e no dicionário.")


# ---- Markdown ------------------------------------------------------------------------------------------------------

def md_modulo(mod: str, nomes: list[str], tabelas: dict) -> str:
    total_cols = sum(len(tabelas[n]["colunas"]) for n in nomes)
    total_fks = sum(len(tabelas[n]["relacoes"]) for n in nomes)
    saem = sorted({(n, r["coluna"], r["tabela"]) for n in nomes for r in tabelas[n]["relacoes"]
                   if tabelas[r["tabela"]]["modulo"] != mod and r["tabela"] not in UBIQUAS})
    entram = sorted({(o, r["coluna"], r["tabela"]) for o, t in tabelas.items() if t["modulo"] != mod
                     for r in t["relacoes"] if r["tabela"] in nomes})
    grupos = grupos_do_modulo(nomes, tabelas)
    p = [f"# {NOMES[mod]}", "",
         f"{len(nomes)} tabelas, {total_cols} colunas, {total_fks} chaves estrangeiras, em {len(grupos)} diagramas. "
         "Gerado do código por `backend/tools/gerar_modelo_dados.py`; não edite à mão.", "",
         "[← Visão geral](README.md) · [Visualizador interativo](visualizador.html#" + mod + ")", "",
         "## Tabelas", "", "| Tabela | O que guarda | Colunas |", "|---|---|---|"]
    for n in nomes:
        t = tabelas[n]
        p.append(f"| [`{n}`](#{slug(n)}) | {t['descricao'].replace('|', '/')} | {len(t['colunas'])} |")
    p += ["", "## Diagramas de entidades e relacionamentos", "",
          "O módulo está dividido em grupos: uma tabela central e as que dependem dela. Cada caixa mostra as chaves "
          "(PK primária, FK estrangeira, UK única); as colunas completas estão no dicionário. As ligações com "
          "tabelas de fora do grupo vêm listadas abaixo de cada diagrama. Linha `||--o{`: ligação obrigatória; `|o--o{`: opcional. O rótulo é a "
          "coluna que liga.", "", NOTA_UBIQUAS, ""]
    for i, g in enumerate(grupos, start=1):
        p += [f"### {i}. {g['titulo']}", "", f"![{g['titulo']}](diagramas/{slug(mod)}-{i}.svg)", "",
              "<details><summary>Código do diagrama (Mermaid)</summary>", "",
              "```mermaid", diagrama_er(tabelas, g["tabelas"], todas_colunas=False, com_externas=False), "```", "",
              "</details>", ""]
        fora = ligacoes_fora(tabelas, g)
        if fora:
            p += ["Ligações deste grupo com tabelas de fora do desenho: " + "; ".join(
                f"`{a}.{c}` → `{d}` ({m})" for a, c, d, m in fora) + ".", ""]
    if saem or entram:
        p += ["## Ligações com outros módulos", "", "| De | Coluna | Para | Módulo |", "|---|---|---|---|"]
        for o, c, d in saem:
            p.append(f"| `{o}` | `{c}` | `{d}` | {NOMES[tabelas[d]['modulo']]} |")
        for o, c, d in entram:
            p.append(f"| `{o}` | `{c}` | `{d}` | {NOMES[tabelas[o]['modulo']]} (entra) |")
        p.append("")
    p += ["## Dicionário das tabelas", ""]
    for n in nomes:
        t = tabelas[n]
        p += [f"### {n}", "", t["descricao"], ""]
        if t["unicas_compostas"]:
            p += ["Únicas em conjunto: " + "; ".join("(" + ", ".join(u) + ")" for u in t["unicas_compostas"]), ""]
        p += ["| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |", "|---|---|---|---|---|---|"]
        for c in t["colunas"]:
            chave = " ".join(c["chaves"]) + (f" → `{c['fk']}`" if c["fk"] else "") + \
                (f" (ao excluir: {c['ao_excluir']})" if c["ao_excluir"] else "") + (" · índice" if c["indice"] else "")
            p.append(f"| `{c['nome']}` | {c['tipo_completo']} | {'não' if c['nulo'] else 'sim'} | {chave.strip()} | "
                     f"{c['padrao']} | {c['descricao'].replace('|', '/')} |")
        p.append("")
    return "\n".join(p)


def md_readme(tabelas: dict, por_modulo: dict, fluxo: str, pares: Counter) -> str:
    total_cols = sum(len(t["colunas"]) for t in tabelas.values())
    total_fks = sum(len(t["relacoes"]) for t in tabelas.values())
    mais_ligadas = Counter(r["tabela"] for t in tabelas.values() for r in t["relacoes"]).most_common(12)
    p = ["# Modelo de dados do ERP (entidades e relacionamentos)", "",
         f"{len(tabelas)} tabelas, {total_cols} colunas e {total_fks} chaves estrangeiras em {len(por_modulo)} grupos. "
         "Tudo é gerado do código (`backend/tools/gerar_modelo_dados.py`), então reflete exatamente o banco que o "
         "sistema cria. Para atualizar, rode o script de `backend/` e faça commit junto com a mudança de modelo.", "",
         "- **Por módulo:** um arquivo por grupo, com o diagrama ER (chaves e relacionamentos), as ligações com outros "
         "módulos e o dicionário de cada tabela (todas as colunas: tipo, obrigatória, chave, padrão e descrição).",
         "- **Visualizador:** [visualizador.html](visualizador.html) abre no navegador; procure qualquer tabela e veja "
         "ela com as vizinhas, ou o módulo inteiro com todas as colunas.", "",
         "## Módulos", "", "| Módulo | Tabelas | Colunas | Chaves estrangeiras |", "|---|---|---|---|"]
    for mod in sorted(por_modulo, key=lambda m: -len(por_modulo[m])):
        ns = por_modulo[mod]
        p.append(f"| [{NOMES[mod]}]({slug(mod)}.md) | {len(ns)} | {sum(len(tabelas[n]['colunas']) for n in ns)} | "
                 f"{sum(len(tabelas[n]['relacoes']) for n in ns)} |")
    p += ["", "## Como os módulos se ligam", "",
          "O desenho mostra só as ligações fortes (5 chaves estrangeiras ou mais, sem contar Núcleo, Segurança e "
          "Cadastros, que quase todo módulo usa). A lista completa está na tabela logo abaixo.", "", "![Como os módulos se ligam](diagramas/visao-geral.svg)", "",
          "<details><summary>Código do diagrama (Mermaid)</summary>", "", "```mermaid", fluxo, "```", "", "</details>", "",
          "O documento completo para ler ou imprimir está em [Modelo-de-dados-do-ERP.pdf](Modelo-de-dados-do-ERP.pdf) "
          "(visão geral, o diagrama de cada módulo e o dicionário de todas as tabelas).", "",
          "### Todas as ligações entre módulos", "", "| De | Para | Chaves estrangeiras |", "|---|---|---|",
          *[f"| {NOMES[a]} | {NOMES[b]} | {n} |" for (a, b), n in sorted(pares.items(), key=lambda x: (-x[1], x[0]))], "",
          "## Tabelas mais referenciadas", "", "| Tabela | Módulo | Chaves que apontam para ela |", "|---|---|---|"]
    for nome, n in mais_ligadas:
        p.append(f"| `{nome}` | {NOMES[tabelas[nome]['modulo']]} | {n} |")
    p += ["", "## Convenções do banco", "",
          "- Toda tabela de negócio tem `id` inteiro como chave primária; as de cadastro e movimento herdam "
          "`criado_em` e `atualizado_em` (`Timestamped`).",
          "- Dados por empresa: `coligada_id` (empresa) e, quando há, `filial_id`; o filtro central de isolamento "
          "usa essas colunas.",
          "- Toda alteração de dado é registrada em `auditoria_alteracoes` (quem, quando, valor anterior e novo), "
          "exceto nas tabelas da própria auditoria.",
          "- Nomes de tabela começam pelo prefixo do módulo (`fin_`, `cmp_`, `est_`, `ti_`, `ent_`…), com "
          "exceções históricas do núcleo (`coligadas`, `filiais`, `usuarios`, `parceiros`, `produtos`).", ""]
    return "\n".join(p)


def html(tabelas: dict, por_modulo: dict) -> str:
    dados = json.dumps({"tabelas": tabelas, "modulos": {m: {"nome": NOMES[m], "tabelas": ns} for m, ns in por_modulo.items()}},
                       ensure_ascii=False, separators=(",", ":"))
    return """<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><title>Modelo de dados do ERP</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
body{margin:0;font:14px/1.45 system-ui,-apple-system,Segoe UI,sans-serif;color:#2b2a26;background:#f7f5f0;display:grid;grid-template-columns:320px 1fr;height:100vh}
aside{border-right:1px solid #ddd8cc;overflow:auto;padding:14px;background:#fff}
main{overflow:auto;padding:18px 24px}
h1{font-size:17px;margin:0 0 10px}h2{font-size:16px;margin:18px 0 8px}
input,select{width:100%;box-sizing:border-box;padding:7px 9px;border:1px solid #cfc8b8;border-radius:8px;margin-bottom:8px;font:inherit;background:#fff}
ul{list-style:none;padding:0;margin:0}li{padding:3px 6px;border-radius:6px;cursor:pointer}li:hover,li.on{background:#efe9dc}
li small{color:#857e6d}.muted{color:#857e6d}table{border-collapse:collapse;width:100%;background:#fff;margin:8px 0}
th,td{border:1px solid #e4dfd3;padding:5px 8px;text-align:left;vertical-align:top}th{background:#f3efe6;font-weight:600}
code{font-size:12.5px}.chips button{border:1px solid #cfc8b8;background:#fff;border-radius:14px;padding:4px 10px;margin:0 6px 6px 0;cursor:pointer}
.chips button.on{background:#7d7a5c;color:#fff;border-color:#7d7a5c}#diagrama{background:#fff;border:1px solid #e4dfd3;border-radius:10px;padding:10px;overflow:auto;min-height:120px;max-height:78vh}
#diagrama svg{max-width:none!important;height:auto}.zoom{float:right}.zoom button{border:1px solid #cfc8b8;background:#fff;border-radius:6px;padding:3px 9px;margin-left:4px;cursor:pointer}
a{color:#5e5b3f}
</style></head><body>
<aside><h1>Modelo de dados do ERP</h1>
<p class="muted" id="resumo"></p>
<select id="modulo"></select>
<input id="busca" placeholder="Procurar tabela ou coluna…">
<ul id="lista"></ul></aside>
<main><div class="zoom"><button id="menos" title="Diminuir">−</button><button id="cem">100%</button><button id="mais" title="Aumentar">+</button><button id="ajustar">Ajustar</button></div><div class="chips" id="modos"></div><h2 id="titulo"></h2><p class="muted" id="sub"></p>
<div id="diagrama"></div><div id="detalhe"></div></main>
<script type="module">
import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs';
mermaid.initialize({startOnLoad:false, maxTextSize:5000000, maxEdges:20000, securityLevel:'strict',
  theme:'base', themeVariables:{primaryColor:'#f3efe6', primaryBorderColor:'#7d7a5c', lineColor:'#7d7a5c', fontSize:'13px'},
  er:{useMaxWidth:false}, flowchart:{useMaxWidth:false}});
const D = __DADOS__;
const T = D.tabelas, M = D.modulos;
const $ = s => document.querySelector(s);
const nomeOk = n => /^[A-Za-z_][A-Za-z0-9_]*$/.test(n) ? n : `"${n}"`;
const aspas = (s, n=50) => (s||'').replace(/["\\n\\r]/g, "'").slice(0, n);
let modo = 'chaves', atual = null;
const totalCols = Object.values(T).reduce((a, t) => a + t.colunas.length, 0);
const totalFks = Object.values(T).reduce((a, t) => a + t.relacoes.length, 0);
$('#resumo').textContent = `${Object.keys(T).length} tabelas, ${totalCols} colunas, ${totalFks} chaves estrangeiras.`;
const mods = Object.entries(M).sort((a, b) => a[1].nome.localeCompare(b[1].nome));
$('#modulo').innerHTML = '<option value="">Todos os módulos</option>' + mods.map(([k, m]) => `<option value="${k}">${m.nome} (${m.tabelas.length})</option>`).join('');
function er(nomes, todas) {
  const UB = new Set(['usuarios', 'coligadas', 'filiais']);  // ligações que quase toda tabela tem: fora do desenho
  const dentro = new Set(nomes), ext = new Set(), L = ['erDiagram'];
  for (const n of nomes) {
    const t = T[n]; L.push(`  ${nomeOk(n)} {`);
    for (const c of (todas ? t.colunas : t.colunas.filter(c => c.chaves.length)))
      L.push(`    ${c.tipo} ${c.nome}${c.chaves.length ? ' ' + c.chaves.join(',') : ''}${todas ? ` "${aspas(c.descricao)}"` : ''}`);
    L.push('  }');
    t.relacoes.forEach(r => { if (!dentro.has(r.tabela) && !UB.has(r.tabela)) ext.add(r.tabela) });
  }
  for (const n of ext) L.push(`  ${nomeOk(n)} {\\n    externa ${T[n].modulo.toLowerCase()}\\n  }`);
  const vistos = new Set();
  for (const n of nomes) for (const r of T[n].relacoes) {
    const k = r.tabela + '>' + n + '>' + r.coluna; if (vistos.has(k) || (UB.has(r.tabela) && !dentro.has(r.tabela))) continue; vistos.add(k);
    L.push(`  ${nomeOk(r.tabela)} ${r.obrigatoria ? '||--o{' : '|o--o{'} ${nomeOk(n)} : "${r.coluna}"`);
  }
  return L.join('\\n');
}
let seq = 0, zoom = 1;
function aplicarZoom() {
  const s = $('#diagrama svg'); if (!s) return;
  const vb = (s.getAttribute('viewBox') || '').trim().split(' ').map(Number);
  const w = vb.length === 4 ? vb[2] : s.getBBox().width;
  if (zoom === 'ajustar') { s.style.width = '100%'; return }
  s.style.width = Math.round(w * zoom) + 'px';
}
$('#menos').onclick = () => { zoom = Math.max(0.2, (zoom === 'ajustar' ? 1 : zoom) / 1.25); aplicarZoom() };
$('#mais').onclick = () => { zoom = Math.min(4, (zoom === 'ajustar' ? 1 : zoom) * 1.25); aplicarZoom() };
$('#cem').onclick = () => { zoom = 1; aplicarZoom() };
$('#ajustar').onclick = () => { zoom = 'ajustar'; aplicarZoom() };
async function desenhar(codigo) {
  const el = $('#diagrama');
  el.innerHTML = '<p class="muted">Desenhando…</p>';
  try { const { svg } = await mermaid.render('d' + (++seq), codigo); el.innerHTML = svg; aplicarZoom(); }
  catch (e) { el.innerHTML = '<p class="muted">Não foi possível desenhar: ' + String(e.message || e).slice(0, 300) + '</p>'; }
}
function lista() {
  const q = $('#busca').value.trim().toLowerCase(), m = $('#modulo').value;
  const nomes = Object.keys(T).filter(n => (!m || T[n].modulo === m) &&
    (!q || n.includes(q) || T[n].descricao.toLowerCase().includes(q) || T[n].colunas.some(c => c.nome.includes(q))));
  $('#lista').innerHTML = nomes.slice(0, 1500).map(n => `<li data-n="${n}" class="${n === atual ? 'on' : ''}">${n}<br><small>${M[T[n].modulo].nome}</small></li>`).join('');
}
function modos(opcoes) {
  $('#modos').innerHTML = opcoes.map(([k, t]) => `<button data-m="${k}" class="${modo === k ? 'on' : ''}">${t}</button>`).join('');
}
function verModulo(m) {
  atual = null; const ns = M[m].tabelas;
  modos([['chaves', 'Só chaves'], ['todas', 'Todas as colunas']]);
  $('#titulo').textContent = M[m].nome;
  $('#sub').textContent = `${ns.length} tabelas. Clique numa tabela à esquerda para ver o detalhe.`;
  $('#detalhe').innerHTML = '';
  desenhar(er(ns, modo === 'todas'));
  location.hash = m;
}
function verTabela(n) {
  atual = n; const t = T[n];
  if ($('#modulo').value && $('#modulo').value !== t.modulo) $('#modulo').value = t.modulo;
  const vizinhas = new Set([n]);
  t.relacoes.forEach(r => vizinhas.add(r.tabela));
  const entram = Object.values(T).filter(o => o.relacoes.some(r => r.tabela === n));
  entram.forEach(o => vizinhas.add(o.nome));
  modos([['chaves', 'Vizinhas: só chaves'], ['todas', 'Vizinhas: todas as colunas']]);
  $('#titulo').textContent = n;
  $('#sub').innerHTML = `${t.descricao} · ${M[t.modulo].nome}`;
  const nomesDiag = [...vizinhas].slice(0, 60);
  desenhar(er(nomesDiag, modo === 'todas'));
  $('#detalhe').innerHTML = '<h2>Colunas</h2><table><tr><th>Coluna</th><th>Tipo</th><th>Obrigatória</th><th>Chave</th><th>Padrão</th><th>Descrição</th></tr>' +
    t.colunas.map(c => `<tr><td><code>${c.nome}</code></td><td>${c.tipo_completo}</td><td>${c.nulo ? 'não' : 'sim'}</td><td>${c.chaves.join(' ')}${c.fk ? ' → <a href="#t:' + c.fk.split('.')[0] + '">' + c.fk + '</a>' : ''}${c.ao_excluir ? ' (ao excluir: ' + c.ao_excluir + ')' : ''}${c.indice ? ' · índice' : ''}</td><td>${c.padrao}</td><td>${c.descricao}</td></tr>`).join('') + '</table>' +
    (t.unicas_compostas.length ? '<p class="muted">Únicas em conjunto: ' + t.unicas_compostas.map(u => '(' + u.join(', ') + ')').join('; ') + '</p>' : '') +
    '<h2>Quem aponta para ela (' + entram.length + ')</h2><table><tr><th>Tabela</th><th>Coluna</th><th>Módulo</th></tr>' +
    entram.flatMap(o => o.relacoes.filter(r => r.tabela === n).map(r => `<tr><td><a href="#t:${o.nome}">${o.nome}</a></td><td><code>${r.coluna}</code></td><td>${M[o.modulo].nome}</td></tr>`)).join('') + '</table>';
  location.hash = 't:' + n; lista();
}
$('#lista').addEventListener('click', e => { const li = e.target.closest('li'); if (li) verTabela(li.dataset.n) });
$('#modos').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; modo = b.dataset.m; atual ? verTabela(atual) : verModulo($('#modulo').value || mods[0][0]) });
$('#busca').addEventListener('input', lista);
$('#modulo').addEventListener('change', () => { lista(); if ($('#modulo').value) verModulo($('#modulo').value) });
window.addEventListener('hashchange', () => { const h = decodeURIComponent(location.hash.slice(1)); if (h.startsWith('t:') && T[h.slice(2)] && h.slice(2) !== atual) verTabela(h.slice(2)) });
const h = decodeURIComponent(location.hash.slice(1));
if (h.startsWith('t:') && T[h.slice(2)]) { lista(); verTabela(h.slice(2)) }
else { const m = M[h] ? h : 'TI'; $('#modulo').value = m; lista(); verModulo(m) }
// tabela aberta direto pelo link: o seletor mostra o módulo dela
if (atual) { $('#modulo').value = T[atual].modulo; lista() }
</script></body></html>""".replace("__DADOS__", dados)


def esc(s) -> str:
    return str(s if s is not None else "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def documento(tabelas: dict, por_modulo: dict, pares: Counter) -> str:
    """Versão para impressão (vira o PDF): capa, visão geral e, por módulo, cada grupo numa página com o diagrama e
    o dicionário das tabelas do grupo, em tamanho de leitura."""
    total_cols = sum(len(t["colunas"]) for t in tabelas.values())
    total_fks = sum(len(t["relacoes"]) for t in tabelas.values())
    ordem = sorted(por_modulo, key=lambda m: -len(por_modulo[m]))
    h = ["""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><title>Modelo de dados do ERP</title><style>
@page{size:A3 landscape;margin:14mm}body{font:11pt/1.45 system-ui,Segoe UI,sans-serif;color:#2b2a26}
h1{font-size:24pt;margin:0 0 5mm}h2{font-size:16pt;margin:6mm 0 3mm;color:#5e5b3f}h3{font-size:12.5pt;margin:5mm 0 1mm}
.capa{height:240mm;display:flex;flex-direction:column;justify-content:center}.capa h1{font-size:36pt}.capa p{font-size:15pt;color:#5e5b3f}
.pagina{page-break-before:always}
.diagrama{display:block;max-width:100%;max-height:235mm;margin:3mm auto 6mm;border:1px solid #e4dfd3;padding:3mm}
table{border-collapse:collapse;width:100%;margin:1mm 0 4mm}tr{page-break-inside:avoid}
th,td{border:1px solid #d9d3c4;padding:1.5mm 2.2mm;text-align:left;vertical-align:top;font-size:10pt}th{background:#efe9dc}
code{font-size:9.8pt}.muted{color:#6f6a5c}.cols{columns:2;column-gap:10mm}
</style></head><body>""",
         f"""<div class="capa"><h1>Modelo de dados do ERP do Grupo IJP</h1>
<p>Entidades e relacionamentos de todo o sistema</p>
<p>{len(tabelas)} tabelas · {total_cols} colunas · {total_fks} chaves estrangeiras · {len(por_modulo)} módulos</p>
<p class="muted">Gerado do código-fonte por backend/tools/gerar_modelo_dados.py</p></div>""",
         '<div class="pagina"><h1>Visão geral</h1><h2>Módulos</h2><table><tr><th>Módulo</th><th>Tabelas</th><th>Colunas</th>'
         '<th>Chaves estrangeiras</th><th>Diagramas</th></tr>']
    grupos_por = {m: grupos_do_modulo(por_modulo[m], tabelas) for m in ordem}
    for mod in ordem:
        ns = por_modulo[mod]
        h.append(f"<tr><td>{esc(NOMES[mod])}</td><td>{len(ns)}</td><td>{sum(len(tabelas[n]['colunas']) for n in ns)}</td>"
                 f"<td>{sum(len(tabelas[n]['relacoes']) for n in ns)}</td><td>{len(grupos_por[mod])}</td></tr>")
    h.append('</table><h2>Como ler os diagramas</h2><p>Cada módulo é dividido em grupos pequenos: uma tabela central e '
             'as que dependem dela. Cada caixa mostra as chaves: PK (chave primária), FK (aponta para outra tabela) e UK '
             '(valor único). As ligações com tabelas de fora do grupo vêm listadas abaixo de cada diagrama. Na linha, a ponta com '
             'dois traços indica ligação obrigatória e a com círculo, opcional; o rótulo é a coluna que liga.</p>'
             f'<p>{esc(NOTA_UBIQUAS.replace("`", ""))}</p></div>')
    h.append('<div class="pagina"><h1>Como os módulos se ligam</h1><p class="muted">Só as ligações fortes: 5 chaves '
             'estrangeiras ou mais, sem contar Núcleo, Segurança e Cadastros, que quase todo módulo usa. O número na seta '
             'é quantas chaves.</p><img class="diagrama" src="diagramas/visao-geral.svg"></div>')
    h.append('<div class="pagina"><h1>Todas as ligações entre módulos</h1><div class="cols"><table><tr><th>De</th>'
             '<th>Para</th><th>Chaves</th></tr>')
    for (a, b), n in sorted(pares.items(), key=lambda x: (-x[1], x[0])):
        h.append(f"<tr><td>{esc(NOMES[a])}</td><td>{esc(NOMES[b])}</td><td>{n}</td></tr>")
    h.append("</table></div></div>")

    def dicionario(n: str) -> str:
        t = tabelas[n]
        linhas = [f'<h3>{esc(n)}</h3><p class="muted">{esc(t["descricao"])}</p>'
                  "<table><tr><th>Coluna</th><th>Tipo</th><th>Obrigatória</th><th>Chave</th><th>Padrão</th>"
                  "<th>Descrição</th></tr>"]
        for c in t["colunas"]:
            chave = " ".join(c["chaves"]) + (f" → {c['fk']}" if c["fk"] else "") + \
                (f" (ao excluir: {c['ao_excluir']})" if c["ao_excluir"] else "") + (" · índice" if c["indice"] else "")
            linhas.append(f"<tr><td><code>{esc(c['nome'])}</code></td><td>{esc(c['tipo_completo'])}</td>"
                          f"<td>{'não' if c['nulo'] else 'sim'}</td><td>{esc(chave.strip())}</td>"
                          f"<td>{esc(c['padrao'])}</td><td>{esc(c['descricao'])}</td></tr>")
        if t["unicas_compostas"]:
            linhas.append("</table><p class='muted'>Únicas em conjunto: "
                          + esc("; ".join("(" + ", ".join(u) + ")" for u in t["unicas_compostas"])) + "</p>")
        else:
            linhas.append("</table>")
        return "".join(linhas)

    for mod in ordem:
        ns, grupos = por_modulo[mod], grupos_por[mod]
        h.append(f'<div class="pagina"><h1>{esc(NOMES[mod])}</h1><p class="muted">{len(ns)} tabelas, '
                 f'{sum(len(tabelas[n]["colunas"]) for n in ns)} colunas, {sum(len(tabelas[n]["relacoes"]) for n in ns)} '
                 f'chaves estrangeiras, em {len(grupos)} diagramas.</p><table><tr><th>Tabela</th><th>O que guarda</th>'
                 '<th>Colunas</th><th>Diagrama</th></tr>')
        onde = {n: i for i, g in enumerate(grupos, start=1) for n in g["proprias"]}
        for n in ns:
            h.append(f"<tr><td><code>{esc(n)}</code></td><td>{esc(tabelas[n]['descricao'])}</td>"
                     f"<td>{len(tabelas[n]['colunas'])}</td><td>{onde.get(n, '')}</td></tr>")
        h.append("</table></div>")
        for i, g in enumerate(grupos, start=1):
            h.append(f'<div class="pagina"><h2>{esc(NOMES[mod])} · diagrama {i} de {len(grupos)}</h2>'
                     f'<p class="muted">{esc(g["titulo"])}</p><img class="diagrama" src="diagramas/{slug(mod)}-{i}.svg">')
            fora = ligacoes_fora(tabelas, g)
            if fora:
                h.append('<p class="muted"><b>Ligações com tabelas de fora do desenho:</b> ' + esc("; ".join(
                    f"{a}.{c} → {d} ({m})" for a, c, d, m in fora)) + ".</p>")
            h.extend(dicionario(n) for n in g["proprias"])
            h.append("</div>")
    h.append("</body></html>")
    return "\n".join(h)


def main() -> None:
    tabelas = montar()
    por_modulo: dict[str, list[str]] = defaultdict(list)
    for nome, t in tabelas.items():
        por_modulo[t["modulo"]].append(nome)
    SAIDA.mkdir(parents=True, exist_ok=True)
    for antigo in SAIDA.glob("*.md"):
        antigo.unlink()
    fluxo, pares = diagrama_modulos(tabelas, por_modulo)
    (SAIDA / "README.md").write_text(md_readme(tabelas, por_modulo, fluxo, pares), encoding="utf-8", newline="\n")
    for mod, nomes in por_modulo.items():
        (SAIDA / f"{slug(mod)}.md").write_text(md_modulo(mod, nomes, tabelas), encoding="utf-8", newline="\n")
    (SAIDA / "visualizador.html").write_text(html(tabelas, dict(por_modulo)), encoding="utf-8", newline="\n")
    # diagramas a desenhar (tools/renderizar_modelo_dados.mjs gera os SVG e o PDF) e a versão para impressão
    (SAIDA / "diagramas").mkdir(exist_ok=True)
    for antigo in (SAIDA / "diagramas").glob("*.svg"):
        antigo.unlink()
    fontes = {"visao-geral": fluxo}
    for m, ns in por_modulo.items():
        for i, g in enumerate(grupos_do_modulo(ns, tabelas), start=1):
            fontes[f"{slug(m)}-{i}"] = diagrama_er(tabelas, g["tabelas"], todas_colunas=False, com_externas=False)
    (SAIDA / "diagramas" / "fontes.json").write_text(json.dumps(fontes, ensure_ascii=False, indent=1), encoding="utf-8",
                                                     newline="\n")
    (SAIDA / "documento.html").write_text(documento(tabelas, por_modulo, pares), encoding="utf-8", newline="\n")
    print(f"{len(tabelas)} tabelas em {len(por_modulo)} grupos em {SAIDA}")
    for mod in sorted(por_modulo, key=lambda m: -len(por_modulo[m])):
        print(f"  {mod:14} {len(por_modulo[mod]):4}")


if __name__ == "__main__":
    main()
