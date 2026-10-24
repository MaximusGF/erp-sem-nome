"""Gera a documentação de referência a partir do código: rotas da API, modelo de dados, permissões e telas.

Uso: python tools/gerar_referencia.py   (grava em docs/referencia/)
"""
import os
import sys
from collections import defaultdict
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("AGENDADOR_ATIVO", "false")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.routing import APIRoute  # noqa: E402

from app.database import Base  # noqa: E402
from app.main import app  # noqa: E402
from app.modules.atlas import catalogo  # noqa: E402
from app.modules.seguranca.recursos import RECURSOS  # noqa: E402

DESTINO = Path(__file__).resolve().parents[2] / "docs" / "referencia"


def _rotas():
    """Rotas efetivas (o FastAPI recente embrulha os routers incluídos)."""
    for r in app.routes:
        if isinstance(r, APIRoute):
            yield r.path, r.methods, r.endpoint, r.dependant
        contextos = getattr(r, "effective_route_contexts", None)
        if contextos is not None:
            for c in (contextos() if callable(contextos) else contextos):
                yield c.path, c.methods, c.endpoint, c.dependant


def _permissao(dependant) -> str:
    achadas = []

    def andar(d):
        chamada = d.call
        if chamada is not None and "perm" in getattr(chamada, "__qualname__", "") and getattr(chamada, "__closure__", None):
            livres = dict(zip(chamada.__code__.co_freevars, (c.cell_contents for c in chamada.__closure__)))
            if isinstance(livres.get("recurso"), str):
                achadas.append(livres["recurso"] + (f":{livres['acao']}" if livres.get("acao") else ""))
        for filho in d.dependencies:
            andar(filho)
    andar(dependant)
    return ", ".join(dict.fromkeys(achadas)) or "autenticado"


def api() -> str:
    por_modulo = defaultdict(list)
    vistos = set()
    for caminho, metodos, endpoint, dependant in _rotas():
        modulo = endpoint.__module__.replace("app.modules.", "").split(".")[0]
        doc = (endpoint.__doc__ or "").strip().splitlines()[0] if endpoint.__doc__ else ""
        for m in sorted(set(metodos) - {"HEAD", "OPTIONS"}):
            if (caminho, m) in vistos:
                continue
            vistos.add((caminho, m))
            por_modulo[modulo].append((caminho, m, _permissao(dependant), doc))
    linhas = ["# Referência da API", "", f"{sum(len(v) for v in por_modulo.values())} rotas em {len(por_modulo)} módulos. "
              "Gerado por `backend/tools/gerar_referencia.py` a partir do código.", "",
              "A API pública para sistemas externos fica em `/api/v1` e autentica por `X-API-Key`. As demais rotas "
              "autenticam por `Authorization: Bearer <token>` (obtido em `POST /api/auth/login`) e aceitam `X-Coligada-Id` "
              "e `X-Filial-Id`. A coluna Permissão mostra `RECURSO:ação` (sem ação = inferida pelo método: GET consultar, "
              "POST incluir, PUT alterar, DELETE excluir).", ""]
    for modulo in sorted(por_modulo):
        linhas += [f"## {modulo}", "", "| Método | Rota | Permissão | Descrição |", "|---|---|---|---|"]
        for caminho, metodo, permissao, doc in sorted(por_modulo[modulo]):
            linhas.append(f"| {metodo} | `{caminho}` | {permissao} | {doc.replace('|', '/')} |")
        linhas.append("")
    return "\n".join(linhas)


def dados() -> str:
    tabelas = sorted(Base.metadata.tables.values(), key=lambda t: t.name)
    linhas = ["# Modelo de dados", "", f"{len(tabelas)} tabelas. Gerado por `backend/tools/gerar_referencia.py` a partir "
              "dos modelos SQLAlchemy.", ""]
    for t in tabelas:
        linhas += [f"## {t.name}", "", "| Coluna | Tipo | Nulo | Chave / referência |", "|---|---|---|---|"]
        for c in t.columns:
            ref = ", ".join(f"→ {fk.target_fullname}" for fk in c.foreign_keys)
            chave = "PK" if c.primary_key else ("único" if c.unique else "")
            linhas.append(f"| {c.name} | {c.type} | {'sim' if c.nullable else 'não'} | {' '.join(x for x in (chave, ref) if x)} |")
        unicas = [", ".join(col.name for col in u.columns) for u in t.constraints if u.__class__.__name__ == "UniqueConstraint"]
        if unicas:
            linhas.append("")
            linhas.append("Únicos compostos: " + "; ".join(f"({u})" for u in unicas))
        linhas.append("")
    return "\n".join(linhas)


def permissoes() -> str:
    por_grupo = defaultdict(list)
    for chave, (grupo, descricao, acoes) in RECURSOS.items():
        por_grupo[grupo].append((chave, descricao, acoes))
    linhas = ["# Matriz de permissões", "", f"{len(RECURSOS)} recursos. Cada perfil recebe, por recurso, as ações abaixo. "
              "O administrador tem todas.", ""]
    for grupo in sorted(por_grupo):
        linhas += [f"## {grupo}", "", "| Recurso | Descrição | Ações |", "|---|---|---|"]
        for chave, descricao, acoes in sorted(por_grupo[grupo]):
            linhas.append(f"| `{chave}` | {descricao} | {', '.join(acoes)} |")
        linhas.append("")
    return "\n".join(linhas)


def telas() -> str:
    linhas = ["# Telas do Atlas e onde estão no sistema", "", "Situação de cada tela do catálogo funcional e a rota da "
              "interface que a implementa.", ""]
    por_dominio = defaultdict(list)
    for t in catalogo.telas():
        por_dominio[t["dominio"]].append(t)
    total = defaultdict(int)
    for dominio in sorted(por_dominio):
        linhas += [f"## {dominio}", "", "| Tela | Nome | Situação | Rota | Observação |", "|---|---|---|---|---|"]
        for t in sorted(por_dominio[dominio], key=lambda x: x["id"]):
            total[t["situacao"]] += 1
            linhas.append(f"| {t['id']} | {t['tela']} | {t['situacao']} | `{t.get('rota') or ''}` | {t.get('observacao') or ''} |")
        linhas.append("")
    linhas.insert(4, "Totais: " + ", ".join(f"{k} {v}" for k, v in sorted(total.items())) + "\n")
    return "\n".join(linhas)


if __name__ == "__main__":
    DESTINO.mkdir(parents=True, exist_ok=True)
    for nome, gerar in (("api.md", api), ("modelo-dados.md", dados), ("permissoes.md", permissoes), ("telas.md", telas)):
        (DESTINO / nome).write_text(gerar() + "\n", encoding="utf-8", newline="\n")
        print("gerado", DESTINO / nome)
