"""Gera `app/modules/atlas/dados/telas.json` a partir das planilhas Atlas_ERP_Contrato_Campos_Part_*.xlsx.

Uso (da pasta backend):
    .venv/Scripts/python tools/gerar_catalogo_atlas.py ../Atlas_ERP_Contrato_Campos_Part_*.xlsx

O JSON é normalizado (vocabulários + índices) porque as 9.330 ocorrências de campo repetem
as mesmas condições, validações e efeitos — guardar o texto em cada linha multiplicaria o arquivo por seis.
"""
import json
import sys
from pathlib import Path

import openpyxl

COLUNAS = ["id", "tela_id", "dominio", "tela", "aba", "subformulario", "campo", "campo_api_sugerido", "controle",
           "sql_sugerido", "obrigatoriedade", "condicao", "validacao", "entidade", "chave_relacao", "efeito",
           "nivel_evidencia", "fonte_contextual"]
# colunas de texto repetitivo que viram vocabulário (na ordem em que o JSON guarda os índices)
VOCABULARIO = ["aba", "subformulario", "controle", "sql_sugerido", "obrigatoriedade", "condicao", "validacao",
               "entidade", "chave_relacao", "efeito", "nivel_evidencia", "fonte_contextual"]


def ler_planilhas(caminhos: list[Path]) -> list[dict]:
    linhas: list[dict] = []
    for caminho in caminhos:
        wb = openpyxl.load_workbook(caminho, read_only=True, data_only=True)
        ws = wb.worksheets[0]
        it = ws.iter_rows(values_only=True)
        cabecalho = [str(c) for c in next(it)]
        if cabecalho != COLUNAS:
            raise SystemExit(f"{caminho.name}: colunas inesperadas {cabecalho}")
        for linha in it:
            if linha is None or all(c is None for c in linha):
                continue
            linhas.append({k: ("" if v is None else str(v).strip()) for k, v in zip(COLUNAS, linha)})
        wb.close()
    return linhas


def ordem_aba(aba: str) -> tuple[int, str]:
    """Abas vêm rotuladas '00 · …' a '08 · Grade: …'; as da captura do RM ('RM referência · …') vão ao fim."""
    return (1, aba) if aba.startswith("RM") else (0, aba)


def gerar(linhas: list[dict]) -> dict:
    vocab: dict[str, list[str]] = {c: [] for c in VOCABULARIO}
    indice: dict[str, dict[str, int]] = {c: {} for c in VOCABULARIO}

    def ix(coluna: str, valor: str) -> int:
        if valor not in indice[coluna]:
            indice[coluna][valor] = len(vocab[coluna])
            vocab[coluna].append(valor)
        return indice[coluna][valor]

    dominios: list[str] = []
    telas: dict[str, dict] = {}
    for n, linha in enumerate(linhas):
        tela_id = linha["tela_id"]
        if tela_id not in telas:
            if linha["dominio"] not in dominios:
                dominios.append(linha["dominio"])
            telas[tela_id] = {"id": tela_id, "dominio": dominios.index(linha["dominio"]), "nome": linha["tela"],
                              "campos": []}
        sufixo = linha["id"].rsplit("-", 1)[-1]
        telas[tela_id]["campos"].append({
            "ordem": n, "sufixo": sufixo, "campo": linha["campo"], "api": linha["campo_api_sugerido"],
            "v": [ix(c, linha[c]) for c in VOCABULARIO],
        })

    for tela in telas.values():
        tela["campos"].sort(key=lambda c: (ordem_aba(vocab["aba"][c["v"][0]]), c["ordem"]))
        tela["campos"] = [[c["sufixo"], c["campo"], c["api"], *c["v"]] for c in tela["campos"]]

    return {
        "versao": "1.0",
        "origem": "Atlas_ERP_Contrato_Campos_Part_1..4.xlsx (contrato de campos, 18 colunas por ocorrência)",
        "colunas_campo": ["sufixo", "campo", "api", *VOCABULARIO],
        "dominios": dominios,
        "vocabulario": vocab,
        "telas": list(telas.values()),
    }


def main() -> None:
    caminhos = sorted(Path(p) for a in sys.argv[1:] for p in __import__("glob").glob(a))
    if not caminhos:
        raise SystemExit("informe as planilhas: tools/gerar_catalogo_atlas.py ../Atlas_ERP_Contrato_Campos_Part_*.xlsx")
    catalogo = gerar(ler_planilhas(caminhos))
    destino = Path(__file__).resolve().parent.parent / "app" / "modules" / "atlas" / "dados" / "telas.json"
    destino.write_text(json.dumps(catalogo, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    campos = sum(len(t["campos"]) for t in catalogo["telas"])
    print(f"{destino}: {len(catalogo['telas'])} telas, {campos} campos, {len(catalogo['dominios'])} domínios, "
          f"{destino.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
