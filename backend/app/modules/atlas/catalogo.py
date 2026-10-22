"""Leitura do catálogo funcional (Atlas): 415 telas, 9.330 ocorrências de campo e as referências do briefing.

Os dados são de referência — ficam em JSON versionado em `dados/`, carregado uma vez por processo,
não no banco. `telas.json` é normalizado (vocabulários + índices) e aqui volta a ser texto.
"""
import json
from functools import lru_cache
from pathlib import Path

from app.modules.atlas import cobertura, cobertura_cadernos

DADOS = Path(__file__).resolve().parent / "dados"
# ordem das colunas de vocabulário dentro de cada campo (igual a tools/gerar_catalogo_atlas.py)
VOCAB = ["aba", "subformulario", "controle", "sql_sugerido", "obrigatoriedade", "condicao", "validacao",
         "entidade", "chave_relacao", "efeito", "nivel_evidencia", "fonte_contextual"]


def _json(nome: str) -> dict:
    return json.loads((DADOS / f"{nome}.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _bruto() -> dict:
    return _json("telas")


@lru_cache(maxsize=1)
def _expandido() -> dict:
    """{'telas': {id: tela com campos em texto}, 'dominios': [...]} — montado uma vez."""
    bruto = _bruto()
    vocab = bruto["vocabulario"]
    dominios = bruto["dominios"]
    telas: dict[str, dict] = {}
    for t in bruto["telas"]:
        campos = []
        for linha in t["campos"]:
            sufixo, campo, api, *ix = linha
            c = {"id": f"{t['id']}-{sufixo}", "tela_id": t["id"], "campo": campo, "campo_api_sugerido": api}
            for nome, i in zip(VOCAB, ix):
                c[nome] = vocab[nome][i]
            campos.append(c)
        telas[t["id"]] = {"id": t["id"], "dominio": dominios[t["dominio"]], "tela": t["nome"], "campos": campos}
    return {"telas": telas, "dominios": dominios}


def _contagem(campos: list[dict], coluna: str) -> dict[str, int]:
    out: dict[str, int] = {}
    for c in campos:
        if c[coluna]:
            out[c[coluna]] = out.get(c[coluna], 0) + 1
    return dict(sorted(out.items(), key=lambda kv: (-kv[1], kv[0])))


def _resumo_tela(tela: dict) -> dict:
    campos = tela["campos"]
    obrig = _contagem(campos, "obrigatoriedade")
    return {
        "id": tela["id"], "dominio": tela["dominio"], "tela": tela["tela"],
        "campos": len(campos),
        "abas": len({c["aba"] for c in campos}),
        "subformularios": len({c["subformulario"] for c in campos if c["subformulario"]}),
        "obrigatorios": obrig.get("Obrigatório", 0),
        "condicionais": obrig.get("Condicional", 0),
        "calculados": obrig.get("Calculado/automático", 0),
        "entidades": sorted({c["entidade"] for c in campos if c["entidade"] != "Atributo do documento"}),
        **cobertura.situacao(tela["id"]),
        "lane": cobertura.LANE_POR_DOMINIO.get(tela["dominio"], ""),
    }


def dominios() -> list[dict]:
    """Domínios com contagem de telas, campos e cobertura."""
    por_dominio: dict[str, dict] = {}
    for tela in _expandido()["telas"].values():
        d = por_dominio.setdefault(tela["dominio"], {"dominio": tela["dominio"], "telas": 0, "campos": 0,
                                                     "implementado": 0, "parcial": 0, "nao_iniciado": 0})
        d["telas"] += 1
        d["campos"] += len(tela["campos"])
        d[cobertura.situacao(tela["id"])["situacao"]] += 1
    return sorted(por_dominio.values(), key=lambda d: (-d["telas"], d["dominio"]))


def telas(dominio: str | None = None, situacao: str | None = None, q: str | None = None) -> list[dict]:
    termo = (q or "").strip().lower()
    out = []
    for tela in _expandido()["telas"].values():
        if dominio and tela["dominio"] != dominio:
            continue
        resumo = _resumo_tela(tela)
        if situacao and resumo["situacao"] != situacao:
            continue
        if termo and termo not in tela["tela"].lower() and termo not in tela["id"].lower() \
                and not any(termo in c["campo"].lower() for c in tela["campos"]):
            continue
        out.append(resumo)
    return out


def tela(tela_id: str) -> dict | None:
    """A tela com os campos agrupados por aba e subformulário, do jeito que a tela real seria montada."""
    t = _expandido()["telas"].get(tela_id)
    if not t:
        return None
    abas: list[dict] = []
    for c in t["campos"]:
        if not abas or abas[-1]["aba"] != c["aba"]:
            abas.append({"aba": c["aba"], "subformulario": c["subformulario"], "campos": []})
        abas[-1]["campos"].append(c)
    resumo = _resumo_tela(t)
    return {**resumo, "abas": abas,
            "distribuicao": {"obrigatoriedade": _contagem(t["campos"], "obrigatoriedade"),
                             "controle": _contagem(t["campos"], "controle"),
                             "entidade": _contagem(t["campos"], "entidade"),
                             "nivel_evidencia": _contagem(t["campos"], "nivel_evidencia")},
            "fontes": sorted({c["fonte_contextual"] for c in t["campos"] if c["fonte_contextual"]})}


def campos(q: str | None = None, dominio: str | None = None, obrigatoriedade: str | None = None,
           controle: str | None = None, entidade: str | None = None, limite: int = 200) -> dict:
    """Busca no contrato de campos. Devolve o total encontrado e a página pedida."""
    termo = (q or "").strip().lower()
    achados = []
    for tela_ in _expandido()["telas"].values():
        if dominio and tela_["dominio"] != dominio:
            continue
        for c in tela_["campos"]:
            if obrigatoriedade and c["obrigatoriedade"] != obrigatoriedade:
                continue
            if controle and c["controle"] != controle:
                continue
            if entidade and c["entidade"] != entidade:
                continue
            if termo and termo not in c["campo"].lower() and termo not in c["campo_api_sugerido"].lower():
                continue
            achados.append({**c, "dominio": tela_["dominio"], "tela": tela_["tela"]})
    return {"total": len(achados), "campos": achados[:max(1, min(limite, 20000))]}


def entidades() -> list[dict]:
    """Entidades referenciadas pelos campos: quantas ocorrências e em quantas telas aparecem."""
    por_entidade: dict[str, dict] = {}
    for tela_ in _expandido()["telas"].values():
        for c in tela_["campos"]:
            e = por_entidade.setdefault(c["entidade"], {"entidade": c["entidade"], "campos": 0, "telas": set(),
                                                        "chave_relacao": c["chave_relacao"]})
            e["campos"] += 1
            e["telas"].add(tela_["id"])
    return sorted(({**e, "telas": len(e["telas"])} for e in por_entidade.values()),
                  key=lambda e: (-e["campos"], e["entidade"]))


@lru_cache(maxsize=1)
def resumo() -> dict:
    todos = [c for t in _expandido()["telas"].values() for c in t["campos"]]
    situacoes = {s: 0 for s in cobertura.SITUACOES}
    for tela_id in _expandido()["telas"]:
        situacoes[cobertura.situacao(tela_id)["situacao"]] += 1
    return {
        "versao": _bruto()["versao"], "origem": _bruto()["origem"],
        "telas": len(_expandido()["telas"]), "campos": len(todos), "dominios": len(_expandido()["dominios"]),
        "subformularios": len({(c["tela_id"], c["subformulario"]) for c in todos if c["subformulario"]}),
        "abas": len({(c["tela_id"], c["aba"]) for c in todos}),
        "relacoes": sum(1 for c in todos if c["entidade"] != "Atributo do documento"),
        "cobertura": situacoes,
        "obrigatoriedade": _contagem(todos, "obrigatoriedade"),
        "controle": _contagem(todos, "controle"),
        "sql_sugerido": _contagem(todos, "sql_sugerido"),
        "nivel_evidencia": _contagem(todos, "nivel_evidencia"),
    }


REFERENCIAS = ("submodulos", "regras", "conexoes", "importacoes", "bancario", "integracoes", "telas_padrao")


@lru_cache(maxsize=1)
def referencias() -> dict:
    """Os cadernos de referência do briefing: submódulos, matriz de regras, conexões, importações, bancos, APIs e UI."""
    return {nome: _json(nome) for nome in REFERENCIAS}


def _totais(linhas: list[dict]) -> dict[str, int]:
    out = {"total": len(linhas), **{s: 0 for s in cobertura.SITUACOES}}
    for linha in linhas:
        out[linha["situacao"]] += 1
    return out


@lru_cache(maxsize=1)
def cobertura_referencias() -> dict:
    """Situação de cada item medido dos cadernos, com totais por caderno, por lista e por lane.

    `listas[caderno][lista][i]` corresponde ao item `i` da mesma lista em `referencias()[caderno]`.
    """
    listas: dict[str, dict[str, list[dict]]] = {}
    todas: list[dict] = []
    for caderno, por_lista in cobertura_cadernos.COBERTURA_CADERNOS.items():
        for lista, linhas in por_lista.items():
            itens = [{"chave": f"{caderno}.{lista}.{i}", "situacao": s, "lane": lane, "rota": rota,
                      "observacao": obs} for i, (s, lane, rota, obs) in enumerate(linhas, start=1)]
            listas.setdefault(caderno, {})[lista] = itens
            todas.extend(itens)
    por_lane: dict[str, list[dict]] = {}
    for item in todas:
        por_lane.setdefault(item["lane"], []).append(item)
    return {
        "totais": _totais(todas),
        "por_caderno": {c: _totais([i for ls in por_lista.values() for i in ls]) for c, por_lista in listas.items()},
        "por_lista": {c: {nome: _totais(ls) for nome, ls in por_lista.items()} for c, por_lista in listas.items()},
        "por_lane": {lane: _totais(itens) for lane, itens in sorted(por_lane.items())},
        "listas": listas,
    }
