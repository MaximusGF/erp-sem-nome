"""Fase 0 da V7 (somente leitura): inventário do ERP com evidência de arquivo.

Gera docs/v7/inventario/*.csv a partir do próprio código:
  telas.csv    — rota da interface, nome no menu, área, submódulo, recurso de permissão, componente React
  apis.csv     — método, caminho, função, arquivo:linha, recurso/ação exigidos (quando declarados)
  tabelas.csv  — tabela, classe do modelo, arquivo, colunas
  recursos.csv — recurso de permissão, sistema, descrição, ações
  rotinas.csv  — rotinas agendadas (jobs)
  testes.csv   — arquivo de teste e quantidade de testes
Não altera nada no banco nem no código.
"""
import ast
import csv
import inspect
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "backend"))
SAIDA = RAIZ / "docs" / "v7" / "inventario"
SAIDA.mkdir(parents=True, exist_ok=True)


def gravar(nome, cabecalho, linhas):
    with open(SAIDA / nome, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cabecalho)
        w.writerows(linhas)
    print(f"{nome}: {len(linhas)}")


def rel(p) -> str:
    try:
        return str(Path(p).resolve().relative_to(RAIZ)).replace("\\", "/")
    except ValueError:
        return str(p)


# ---- telas (navegacao.ts + App.tsx) ---------------------------------------------------------------
nav = (RAIZ / "frontend/src/navegacao.ts").read_text(encoding="utf-8")
app_tsx = (RAIZ / "frontend/src/App.tsx").read_text(encoding="utf-8")
componentes = {m.group(1): m.group(2) for m in re.finditer(r"\['(/[^']*)',\s*<([A-Za-z0-9_.]+)", app_tsx)}
telas, area, sub = [], None, None
padrao = re.compile(r"id: '([a-z]+)', nome: '([^']+)'|\{ nome: '([^']+)', telas: \[|\['(/[^']*)', '([^']+)', '([A-Z_]+)'\]")
for m in padrao.finditer(nav):
    if m.group(1):
        area = m.group(2)
    elif m.group(3):
        sub = m.group(3)
    else:
        telas.append([m.group(4), m.group(5), area, sub, m.group(6), componentes.get(m.group(4), "")])
gravar("telas.csv", ["rota", "nome", "area", "submodulo", "recurso", "componente"], telas)

# ---- APIs ------------------------------------------------------------------------------------------
from app.main import app  # noqa: E402
from fastapi.routing import APIRoute  # noqa: E402

apis = []


def _caminhar(rotas):
    for r in rotas:
        if isinstance(r, APIRoute):
            yield r
            continue
        sub = getattr(r, "routes", None) or getattr(getattr(r, "original_router", None), "routes", None)             or getattr(getattr(r, "router", None), "routes", None)
        if sub:
            yield from _caminhar(sub)


todas = list(_caminhar(app.routes))
por_nome: dict[str, list] = {}
for r in todas:
    por_nome.setdefault(r.name, []).append(r)


def _rota(op_id: str, caminho: str, metodo: str):
    for nome, rs in por_nome.items():
        if op_id.startswith(nome + "_"):
            for r in rs:
                if caminho.endswith(r.path) and metodo.upper() in (r.methods or ()):
                    return r
    return None


for caminho, ops in app.openapi()["paths"].items():
    for metodo, op in ops.items():
        r = _rota(op.get("operationId", ""), caminho, metodo)
        fn = r.endpoint if r else None
        arq, linha, perm = "", 0, ""
        if fn is not None:
            try:
                arq, linha = rel(inspect.getsourcefile(fn)), inspect.getsourcelines(fn)[1]
                fonte = inspect.getsource(fn)
                perm = ";".join(f"{a}:{b or 'inferida'}" for a, b in re.findall(
                    r"""perm\(\s*["']?([A-Z][A-Z0-9_]*)["']?\s*(?:,\s*["']([a-z_]+)["'])?""", fonte))[:120]
            except (TypeError, OSError):
                pass
        apis.append([metodo.upper(), caminho, fn.__name__ if fn else op.get("operationId", ""), f"{arq}:{linha}" if arq else "", perm])
gravar("apis.csv", ["metodo", "caminho", "funcao", "arquivo_linha", "permissao"], sorted(apis, key=lambda x: (x[1], x[0])))

# ---- tabelas ---------------------------------------------------------------------------------------
from app.database import Base  # noqa: E402

tabelas = []
for mapper in Base.registry.mappers:
    cls = mapper.class_
    try:
        arq = rel(inspect.getsourcefile(cls))
    except (TypeError, OSError):
        arq = ""
    t = mapper.local_table
    tabelas.append([t.name, cls.__name__, arq, len(t.columns), " ".join(c.name for c in t.columns)[:400]])
gravar("tabelas.csv", ["tabela", "classe", "arquivo", "n_colunas", "colunas"], sorted(tabelas))

# ---- recursos de permissão --------------------------------------------------------------------------
from app.modules.seguranca.recursos import RECURSOS  # noqa: E402

gravar("recursos.csv", ["recurso", "sistema", "descricao", "acoes"],
       [[k, v[0], v[1], ",".join(v[2])] for k, v in sorted(RECURSOS.items())])

# ---- rotinas agendadas -----------------------------------------------------------------------------
from app.agendador import ROTINAS  # noqa: E402

rotinas = []
for nome, (descricao, fn) in ROTINAS.items():
    try:
        rotinas.append([nome, descricao, f"{rel(inspect.getsourcefile(fn))}:{inspect.getsourcelines(fn)[1]}"])
    except (TypeError, OSError):
        rotinas.append([nome, descricao, ""])
gravar("rotinas.csv", ["rotina", "descricao", "arquivo_linha"], rotinas)

# ---- testes ----------------------------------------------------------------------------------------
testes = []
for arq in sorted((RAIZ / "backend/tests").glob("test_*.py")):
    arvore = ast.parse(arq.read_text(encoding="utf-8"))
    nomes = [n.name for n in arvore.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")]
    testes.append([rel(arq), len(nomes), " ".join(nomes)[:600]])
gravar("testes.csv", ["arquivo", "quantidade", "testes"], testes)
