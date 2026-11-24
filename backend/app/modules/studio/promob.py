"""claude-2 — Studio: importação do pacote do Promob (.pct / .zip / .xml) para dentro do projeto.

O que o pacote traz (conferido em 3 projetos reais da suíte master, Promob 5.60, biblioteca do fabricante):
  - o XML "LISTING": o pedido ao fabricante — cada módulo (armário, balcão, gaveteiro, porta, tampo) com as peças
    que o compõem (costa, prateleira, frente, corpo de gaveta, dobradiça, corrediça, usinagem), referência do
    fabricante, medidas (largura × altura × profundidade, mm), cor, quantidade (un, m², m), preço de tabela, de
    pedido e de orçamento e as características (furação, ângulo de abertura, puxador, posição, fornecedor);
  - DXF: desenho cotado de cada peça personalizada (ex.: tampo modelado com chanfro);
  - o arquivo .promob vem só com uma chave cifrada e o contêiner da solução vazio: o 3D (onde cada módulo está na
    parede) NÃO vem no pacote. Por isso os módulos entram na cena alinhados, para o projetista posicionar.

Segurança: arquivo de terceiro — XML lido com defusedxml (sem entidades nem DOCTYPE), zip lido em memória com
limite de quantidade e tamanho (nada é extraído para o disco), DXF só vira números (linhas, polilinhas, textos
curtos), nunca HTML. Preços são do projeto: só quem enxerga o projeto vê.
"""
from __future__ import annotations

import hashlib
import io
import json
import re
import zipfile
from datetime import datetime

from defusedxml import ElementTree as DET
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import ForeignKey, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, Timestamped, get_db
from app.modules.seguranca.service import Contexto, perm

MAX_MB = 30
MAX_ENTRADAS = 400
MAX_DESCOMPACTADO = 120 * 1024 * 1024
OCULTAR_CARAC = {"DESCRIPTION", "COMPLETE", "PRICE", "IGNORA_FOCCOINTEGRADOR", "VALIDACAO_ESPECIAL", "CARAC_LARG", "CARAC_ALT", "CARAC_PROF", "ESPECIAL"}


class ListagemPromob(Timestamped, Base):
    __tablename__ = "stu_listagens_promob"

    projeto_id: Mapped[int] = mapped_column(ForeignKey("stu_projetos.id"), index=True)
    nome_arquivo: Mapped[str] = mapped_column(String(200))
    sha256: Mapped[str] = mapped_column(String(64))
    ambiente: Mapped[str | None] = mapped_column(String(200))
    versao_promob: Mapped[str | None] = mapped_column(String(40))
    numero_pedido: Mapped[str | None] = mapped_column(String(40))
    total_listagem: Mapped[float | None]
    total_tabela: Mapped[float | None]
    total_pedido: Mapped[float | None]
    total_orcamento: Mapped[float | None]
    dados: Mapped[str] = mapped_column(Text)          # JSON: grupos de itens (módulos com peças) e cabeçalho
    desenhos: Mapped[str] = mapped_column(Text)       # JSON: geometria das peças especiais (números)
    importado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


def numero_br(s) -> float | None:
    """'29.708,10' → 29708.1; '0.276' → 0.276; '' → None."""
    s = str(s or "").strip()
    if not s:
        return None
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def _item(e) -> dict:
    a = e.attrib
    carac = {}
    for rs in e.findall("REFERENCES"):
        for r in rs:
            v = (r.get("REFERENCE") or "").strip()
            if v and r.tag not in OCULTAR_CARAC and not v.startswith("$"):
                carac[r.tag] = v[:120]
    filhos = [_item(f) for f in e.findall("ITEMS/ITEM")]
    return {"descricao": (a.get("DESCRIPTION") or "").strip()[:200], "referencia": (a.get("REFERENCE") or "")[:60],
            "largura": numero_br(a.get("WIDTH")), "altura": numero_br(a.get("HEIGHT")), "profundidade": numero_br(a.get("DEPTH")),
            "quantidade": numero_br(a.get("QUANTITY")), "repeticao": numero_br(a.get("REPETITION")), "unidade": (a.get("UNIT") or "")[:8],
            "categoria": (a.get("CATEGORY") or "").strip()[:120], "ambiente": (a.get("AMBIENTE") or "").strip()[:200],
            "preco_tabela": numero_br(a.get("TABLEPRICE")), "preco_pedido": numero_br(a.get("ORDERPRICE")),
            "preco_orcamento": numero_br(a.get("BUDGETPRICE")), "guid": (a.get("GUID") or "")[:40], "posicao": (a.get("POSITION") or "")[:20],
            "fornecedor": (a.get("SUPPLIER") or "")[:60], "personalizado": (a.get("PERSONALIZED") or "").upper() == "TRUE",
            "cor": (a.get("CARAC_COR_PADRAO") or carac.get("CARAC_COR_PADRAO") or "")[:30], "caracteristicas": carac, "filhos": filhos}


def ler_listagem(xml: bytes) -> dict:
    if len(xml) > MAX_MB * 1024 * 1024:
        raise RegraNegocio("Listagem grande demais")
    if b"<!DOCTYPE" in xml[:4096] or b"<!ENTITY" in xml:
        raise RegraNegocio("Listagem com definições não permitidas (DOCTYPE/ENTITY)")
    try:
        raiz = DET.fromstring(xml)
    except Exception:
        raise RegraNegocio("XML da listagem ilegível")
    if raiz.tag != "LISTING":
        raise RegraNegocio("Este XML não é uma listagem do Promob (falta o bloco LISTING)")
    a = raiz.attrib
    grupos = [[_item(i) for i in g.findall("ITEM")] for g in raiz.findall("ITEMS")]
    todos = [i for g in grupos for i in g]
    if not todos:
        raise RegraNegocio("A listagem não tem itens")
    ambientes = sorted({i["ambiente"] for i in todos if i["ambiente"].startswith("Projeto")}) or sorted({i["ambiente"] for i in todos if i["ambiente"]})
    def tudo(i):
        yield i
        for f in i["filhos"]:
            yield from tudo(f)
    # o preço de cada linha já inclui a repetição; o total do Promob é a soma de todos os níveis (módulo + peças)
    linhas = [x for i in todos for x in tudo(i)]
    soma = lambda campo: round(sum((x.get(campo) or 0) for x in linhas), 2)  # noqa: E731
    return {"cabecalho": {"versao": a.get("VERSION"), "biblioteca": a.get("LIBRARYVERSION"), "revisao_biblioteca": a.get("LIBRARYREVISION"),
                          "data_sistema": a.get("SYSTEMREVISION"), "pedido": a.get("ORDERNUMBER"), "pagamento": a.get("PAYMENTTERMS"),
                          "total": numero_br(a.get("TOTALPRICE")), "observacao": (a.get("OBS_1") or "")[:300]},
            "grupos": grupos, "ambiente": (ambientes[0].replace("Projeto - ", "") if ambientes else None),
            "totais": {"tabela": soma("preco_tabela"), "pedido": soma("preco_pedido"), "orcamento": soma("preco_orcamento")},
            "contagem": {"itens": sum(1 + _conta(i) for i in todos), "modulos": len([i for i in todos if i["filhos"]]),
                         "complementos": len([i for i in todos if not i["filhos"]])}}


def _conta(i: dict) -> int:
    return sum(1 + _conta(f) for f in i["filhos"])


def ler_dxf(dados: bytes, nome: str) -> dict:
    """DXF R12 (AC1009) do Promob → linhas, polilinhas e textos (cotas). Só números e textos curtos."""
    linhas_txt = dados.decode("latin-1", errors="replace").splitlines()
    if len(linhas_txt) > 400_000:
        raise RegraNegocio(f"Desenho {nome} grande demais")
    pares = [(linhas_txt[i].strip(), linhas_txt[i + 1].strip()) for i in range(0, len(linhas_txt) - 1, 2)]
    linhas, polis, textos, atual, poli = [], [], [], None, None
    em_bloco = False

    def f(v):
        try:
            return round(float(v), 3)
        except ValueError:
            return 0.0
    for cod, val in pares + [("0", "EOF")]:
        if cod == "0":
            if atual:
                t, d = atual
                if t == "LINE":
                    linhas.append({"c": d.get("8", ""), "p": [f(d.get("10", 0)), f(d.get("20", 0)), f(d.get("11", 0)), f(d.get("21", 0))]})
                elif t == "TEXT" and d.get("1"):
                    textos.append({"c": d.get("8", ""), "x": f(d.get("10", 0)), "y": f(d.get("20", 0)), "h": f(d.get("40", 60)),
                                   "a": f(d.get("50", 0)), "t": re.sub(r"[^\w\s.,=/°+\-()]", "", d["1"])[:40]})
                elif t == "VERTEX" and poli is not None:
                    poli["p"].append([f(d.get("10", 0)), f(d.get("20", 0))])
            atual = None
            if val == "BLOCK":
                em_bloco = True
            elif val == "ENDBLK":
                em_bloco = False
            if val == "POLYLINE":
                poli = {"c": "", "p": []}
                atual = ("POLYLINE", {})
            elif val == "SEQEND":
                if poli and poli["p"]:
                    polis.append(poli)
                poli = None
            elif val in ("LINE", "TEXT", "VERTEX"):
                atual = (val, {"_bloco": em_bloco})
            continue
        if atual is not None:
            atual[1][cod] = val
            if atual[0] == "POLYLINE" and cod == "8" and poli is not None:
                poli["c"] = val
    pts = [(l["p"][0], l["p"][1]) for l in linhas] + [(l["p"][2], l["p"][3]) for l in linhas] + [tuple(p) for pl in polis for p in pl["p"]]
    pts += [(t["x"], t["y"]) for t in textos]
    if not pts:
        raise RegraNegocio(f"Desenho {nome} vazio")
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    medidas = sorted({t["t"] for t in textos if t["c"] == "Dimensions"}, key=lambda s: (len(s), s))
    return {"nome": nome[:120], "caixa": [min(xs), min(ys), max(xs), max(ys)], "linhas": linhas[:5000], "polilinhas": polis[:2000],
            "textos": textos[:2000], "cotas_principais": medidas[:12]}


def ler_pacote(dados: bytes, nome: str) -> dict:
    """.pct/.zip com XML + DXF, ou o XML sozinho."""
    if len(dados) > MAX_MB * 1024 * 1024:
        raise RegraNegocio(f"Arquivo maior que {MAX_MB} MB")
    if dados[:2] != b"PK":
        return {"listagem": ler_listagem(dados), "desenhos": [], "arquivos": [nome]}
    try:
        z = zipfile.ZipFile(io.BytesIO(dados))
    except zipfile.BadZipFile:
        raise RegraNegocio("Pacote do Promob corrompido")
    infos = z.infolist()
    if len(infos) > MAX_ENTRADAS or sum(i.file_size for i in infos) > MAX_DESCOMPACTADO:
        raise RegraNegocio("Pacote grande demais depois de descompactado")
    xmls = [i for i in infos if i.filename.lower().endswith(".xml") and not i.filename.endswith("/")]
    if not xmls:
        raise RegraNegocio("O pacote não tem a listagem (XML) do Promob")
    listagem = ler_listagem(z.read(max(xmls, key=lambda i: i.file_size)))
    desenhos = []
    for i in infos:
        if i.filename.lower().endswith(".dxf"):
            if i.file_size > 10 * 1024 * 1024:
                continue
            try:
                desenhos.append(ler_dxf(z.read(i), i.filename.split("/")[-1]))
            except RegraNegocio:
                continue
    return {"listagem": listagem, "desenhos": desenhos, "arquivos": [i.filename.split("/")[-1][:120] for i in infos][:200]}


# ---- API -----------------------------------------------------------------------------------------------------------

router = APIRouter(prefix="/studio", tags=["Studio: Promob"])
LER = perm("STU_PROJETOS", "consultar")
INCLUIR = perm("STU_ARQUIVOS", "incluir")


def _resumo(lst: ListagemPromob) -> dict:
    return {"id": lst.id, "nome_arquivo": lst.nome_arquivo, "ambiente": lst.ambiente, "versao_promob": lst.versao_promob,
            "numero_pedido": lst.numero_pedido, "total_listagem": lst.total_listagem, "total_tabela": lst.total_tabela,
            "total_pedido": lst.total_pedido, "total_orcamento": lst.total_orcamento, "importado_em": lst.criado_em}


@router.post("/projetos/{pid}/promob", status_code=201)
def importar(pid: int, arquivo: UploadFile = File(...), ctx: Contexto = Depends(INCLUIR), db: Session = Depends(get_db)):
    from app.modules.studio.service import _projeto, guardar_arquivo
    p = _projeto(db, ctx, pid, editar=True)
    dados = arquivo.file.read(MAX_MB * 1024 * 1024 + 1)
    nome = (arquivo.filename or "promob").replace("\\", "/").split("/")[-1][:200]
    try:
        pac = ler_pacote(dados, nome)
        guardar_arquivo(db, ctx, p, nome, dados, arquivo.content_type or "application/zip", "DOCUMENTO")
    except RegraNegocio as e:
        raise HTTPException(422, str(e))
    l = pac["listagem"]
    lst = ListagemPromob(projeto_id=p.id, nome_arquivo=nome, sha256=hashlib.sha256(dados).hexdigest(), ambiente=l["ambiente"],
                         versao_promob=l["cabecalho"]["versao"], numero_pedido=l["cabecalho"]["pedido"], total_listagem=l["cabecalho"]["total"],
                         total_tabela=l["totais"]["tabela"], total_pedido=l["totais"]["pedido"], total_orcamento=l["totais"]["orcamento"],
                         dados=json.dumps({**l, "arquivos": pac["arquivos"]}, ensure_ascii=False), desenhos=json.dumps(pac["desenhos"], ensure_ascii=False),
                         importado_por_id=ctx.usuario.id)
    db.add(lst)
    db.commit()
    return {**_resumo(lst), "dados": json.loads(lst.dados), "desenhos": pac["desenhos"]}


@router.get("/projetos/{pid}/promob")
def listar(pid: int, ctx: Contexto = Depends(LER), db: Session = Depends(get_db)):
    from app.modules.studio.service import _projeto
    p = _projeto(db, ctx, pid)
    return [_resumo(x) for x in db.scalars(select(ListagemPromob).where(ListagemPromob.projeto_id == p.id).order_by(ListagemPromob.id.desc()))]


@router.get("/promob/{lid}")
def ver(lid: int, ctx: Contexto = Depends(LER), db: Session = Depends(get_db)):
    from app.modules.studio.service import _projeto
    lst = db.get(ListagemPromob, lid)
    if lst is None:
        raise HTTPException(404, "Listagem não encontrada")
    _projeto(db, ctx, lst.projeto_id)  # 404 para quem não enxerga o projeto
    return {**_resumo(lst), "dados": json.loads(lst.dados), "desenhos": json.loads(lst.desenhos)}
