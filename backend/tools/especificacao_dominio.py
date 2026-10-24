"""Imprime a especificação do que falta num domínio do Atlas: telas em aberto (abas e campos) e itens de caderno.

Uso: python tools/especificacao_dominio.py "Produção e MRP" [--todas]
     python tools/especificacao_dominio.py --cadernos C
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.modules.atlas import catalogo  # noqa: E402


def telas(dominio: str, todas: bool) -> None:
    lista = [t for t in catalogo.telas(dominio) if todas or t["situacao"] != "implementado"]
    print(f"# {dominio}: {len(lista)} tela(s)\n")
    for resumo in sorted(lista, key=lambda t: t["id"]):
        t = catalogo.tela(resumo["id"])
        print(f"## {t['id']} — {t['tela']}  [{resumo['situacao']}]{' · ' + resumo['observacao'] if resumo.get('observacao') else ''}")
        for aba in t["abas"]:
            sub = f" / {aba['subformulario']}" if aba.get("subformulario") else ""
            print(f"  ### {aba['aba']}{sub}")
            for c in aba["campos"]:
                regra = c["validacao"] if c["validacao"] not in ("não nulo quando aplicável",) else ""
                print(f"    - {c['campo']} ({c['campo_api_sugerido']}): {c['controle']}; {c['obrigatoriedade']}"
                      f"{'; ' + c['condicao'] if c['obrigatoriedade'] == 'Condicional' else ''}"
                      f"{'; valida: ' + regra if regra else ''}; entidade {c['entidade']}; efeito: {c['efeito']}")
        print()


def cadernos(lane: str) -> None:
    texto = (Path(__file__).resolve().parents[1] / "app/modules/atlas/cobertura_cadernos.py").read_text(encoding="utf-8")
    caderno = lista = secao = ""
    for n, linha in enumerate(texto.splitlines(), 1):
        if m := re.match(r'\s{4}"(\w+)": \{', linha):
            caderno = m.group(1)
        if m := re.match(r'\s+"(\w+)": \[', linha):
            lista = m.group(1)
        if m := re.match(r"\s+# (.+)", linha):
            secao = m.group(1)
        if m := re.match(r'\s+\((N|P), "' + lane + r'", "([^"]*)", "([^"]*)"\),', linha):
            print(f"linha {n} · {caderno}/{lista} · {secao} · {m.group(1)} · rota '{m.group(2)}' · {m.group(3)}")


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--cadernos":
        cadernos(sys.argv[2])
    else:
        telas(sys.argv[1], "--todas" in sys.argv)
