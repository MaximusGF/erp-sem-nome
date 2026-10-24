"""Inventário reproduzível dos requisitos locais; não altera as fontes."""
import argparse
import csv
import hashlib
import io
import json
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile


def planilha(conteudo):
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with ZipFile(io.BytesIO(conteudo)) as z:
        nomes = [s.attrib["name"] for s in ET.fromstring(z.read("xl/workbook.xml")).findall("m:sheets/m:sheet", ns)]
        folhas = sorted(n for n in z.namelist() if n.startswith("xl/worksheets/sheet") and n.endswith(".xml"))
        dados = []
        for nome, folha in zip(nomes, folhas):
            arvore = ET.fromstring(z.read(folha))
            linhas = arvore.findall("m:sheetData/m:row", ns)
            dados.append({"aba": nome, "linhas_com_cabecalho": len(linhas), "celulas": sum(len(r) for r in linhas)})
        return dados


def resumir(caminho, conteudo):
    item = {"arquivo": caminho, "bytes": len(conteudo), "sha256": hashlib.sha256(conteudo).hexdigest()}
    ext = Path(caminho).suffix.lower()
    if ext == ".xlsx":
        item["abas"] = planilha(conteudo)
    elif ext in {".csv", ".json", ".md", ".txt", ".html"}:
        texto = conteudo.decode("utf-8-sig", errors="replace")
        item["linhas"] = len(texto.splitlines())
        if ext == ".csv":
            # A amostra pode terminar dentro de um campo multilinha entre aspas.
            cabecalho = texto.splitlines()[0]
            separador = max(",;\t", key=cabecalho.count)
            linhas = list(csv.DictReader(io.StringIO(texto), delimiter=separador))
            item.update(registros=len(linhas), colunas=list(linhas[0]) if linhas else [])
        elif ext == ".json":
            valor = json.loads(texto)
            item["estrutura"] = list(valor) if isinstance(valor, dict) else {"itens": len(valor)}
        elif ext == ".md":
            item["secoes"] = [s.strip() for s in texto.splitlines() if s.startswith(("# ", "## "))]
    return item


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--raiz", type=Path, required=True)
    p.add_argument("--anexo", type=Path)
    p.add_argument("--saida", type=Path, required=True)
    args = p.parse_args()
    raiz = args.raiz.resolve()
    fontes = []
    caminhos = [f for f in raiz.iterdir() if f.is_file() and f.suffix.lower() in {".xlsx", ".csv", ".json", ".md", ".txt", ".html", ".zip"}]
    caminhos += list((raiz / "docs").glob("*.md"))
    caminhos += [f for f in (raiz / "Atlas_ERP_360_Pacote_Completo").glob("*") if f.is_file()]
    for caminho in sorted(caminhos):
        conteudo = caminho.read_bytes()
        nome = caminho.relative_to(raiz).as_posix()
        if caminho.suffix.lower() == ".zip":
            with ZipFile(io.BytesIO(conteudo)) as z:
                membros = [resumir(n, z.read(n)) for n in z.namelist() if not n.endswith("/")]
            fontes.append({**resumir(nome, conteudo), "membros": membros})
        else:
            fontes.append(resumir(nome, conteudo))
    if args.anexo:
        fontes.append(resumir("anexo/Pasted text.txt", args.anexo.read_bytes()))
    duplicados = {}
    for fonte in fontes:
        duplicados.setdefault(fonte["sha256"], []).append(fonte["arquivo"])
    catalogo = json.loads((raiz / "backend/app/modules/atlas/dados/telas.json").read_text(encoding="utf-8"))
    dominios = catalogo["dominios"]
    resumo = Counter(dominios[t["dominio"]] for t in catalogo["telas"])
    resultado = {"fontes": fontes, "duplicados_identicos": [v for v in duplicados.values() if len(v) > 1],
                 "atlas": {"telas": len(catalogo["telas"]), "campos": sum(len(t["campos"]) for t in catalogo["telas"]), "dominios": dict(resumo)},
                 "criterio": "Leitura estrutural e integral dos bytes; não comprova implementação nem homologação das regras. Revisão semântica por domínio nos levantamentos das lanes."}
    args.saida.mkdir(parents=True, exist_ok=True)
    (args.saida / "inventario-fontes.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
    linhas = ["# Inventário das fontes locais", "", resultado["criterio"], "", "| Fonte | Tamanho | Conteúdo |", "|---|---:|---|"]
    for f in fontes:
        conteudo = f'{f["registros"]} registros' if "registros" in f else f'{len(f["abas"])} abas' if "abas" in f else f'{len(f["membros"])} arquivos internos' if "membros" in f else f'{f.get("linhas", 0)} linhas'
        linhas.append(f'| {f["arquivo"]} | {f["bytes"]} bytes | {conteudo} |')
    linhas += ["", "## Duplicatas idênticas", ""] + ["- " + ", ".join(v) for v in resultado["duplicados_identicos"]]
    linhas += ["", "## Catálogo Atlas", "", f'{resultado["atlas"]["telas"]} telas, {resultado["atlas"]["campos"]} ocorrências de campos, {len(resumo)} domínios.', "", "A cobertura funcional exige API, permissão, interface, teste de sucesso e erro, transições e efeitos entre módulos. Arquivos IJP One complementam o Atlas; não substituem nem comprovam a implementação."]
    (args.saida / "inventario-fontes.md").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    print(json.dumps({"fontes": len(fontes), "atlas": resultado["atlas"], "saida": str(args.saida)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
