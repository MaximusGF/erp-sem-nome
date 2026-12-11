"""Status do pedido vindo de fora e pedido à fábrica do Promob (claude-2 — 11/12/2026).

As marcas não têm API pública de pedido. O que existe hoje:
- Bontempo/planejados: o pedido sai do Promob (pacote .pct, biblioteca da fábrica) e a fábrica acompanha pelo
  Supplier Portal do Promob, que tem API com token — usada pela fábrica e pelo sistema de loja (Focco Lojas);
- Portobello: as lojas usam o Linx Microvix, que tem webservice de pedidos com chave liberada pelo consultor Linx;
- Artefacto: sem documentação pública.
Por isso o ERP recebe o status de um jeito só, que serve a qualquer marca: o integrador (Focco, Linx, a própria
fábrica) chama a API com o token da empresa, ou alguém importa uma planilha (pedido, situação, data, previsão). A
nota fiscal da fábrica não precisa de nada disso: chega pela distribuição DF-e e é achada pelo nº do pedido.

O pacote .pct do Promob é lido como no antigo Studio (defusedxml, zip em memória com limites): dá o número do pedido
à fábrica, o ambiente e os itens, e liga o pedido à venda para o rastreio achar as notas e os status desse pedido.
"""
import csv
import hashlib
import io
import re
import zipfile
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.rastreio import etapas as et
from app.modules.rastreio.models import ListagemPromob, StatusExterno

COLUNAS = {
    "pedido": ("pedido", "numero_pedido", "número do pedido", "numero do pedido", "nº pedido", "n pedido", "pedido fabrica",
               "pedido fábrica", "ordem", "oc", "ordem de compra", "order", "order_number"),
    "situacao": ("situacao", "situação", "status", "etapa", "fase", "posição", "posicao"),
    "data": ("data", "data_status", "data do status", "atualizado em", "data situação", "data situacao"),
    "previsao": ("previsao", "previsão", "previsao_chegada", "previsão de chegada", "eta", "data prevista", "previsao entrega",
                 "previsão de entrega"),
    "sistema": ("sistema", "origem", "fonte"),
}


def _data(v) -> date | None:
    if v in (None, ""):
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = str(v).strip()[:10]
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d.%m.%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    raise RegraNegocio(f"Data inválida: {v}")


def vendas_do_pedido(db: Session, coligada_id: int, pedido: str) -> list[int]:
    """Vendas que citam o pedido: documento de pedido de compra, pedido externo ou pacote do Promob."""
    from app.modules.formalizacao.models import DocumentoVinculado, Formalizacao
    ids = set(db.scalars(select(Formalizacao.id).join(DocumentoVinculado, DocumentoVinculado.formalizacao_id == Formalizacao.id)
                         .where(Formalizacao.coligada_id == coligada_id, DocumentoVinculado.tipo == "PEDIDO_COMPRA",
                                DocumentoVinculado.identificador == pedido)))
    ids |= set(db.scalars(select(Formalizacao.id).where(Formalizacao.coligada_id == coligada_id,
                                                        Formalizacao.pedido_compra_externo == pedido)))
    ids |= set(db.scalars(select(ListagemPromob.formalizacao_id).where(ListagemPromob.coligada_id == coligada_id,
                                                                       ListagemPromob.numero_pedido == pedido)))
    return sorted(ids)


def registrar(db: Session, coligada_id: int, dados: dict, fonte: str, usuario_id: int | None = None) -> dict:
    """Um status de um pedido. Repetido (mesmo pedido, etapa e dia) não duplica. Devolve o que foi feito."""
    pedido = str(dados.get("pedido") or "").strip()[:40]
    if not pedido:
        raise RegraNegocio("Informe o número do pedido")
    texto = str(dados.get("etapa") or dados.get("situacao") or "").strip()
    etapa = et.etapa_do_texto(texto)
    if etapa not in et.FABRICA:
        raise RegraNegocio(f"Situação '{texto[:60]}' não reconhecida: use pedido, em produção, faturado, embarcado ou chegou")
    quando = _data(dados.get("data")) or date.today()
    if quando > date.today():
        raise RegraNegocio("A data do status não pode ser futura (use a previsão)")
    previsao = _data(dados.get("previsao"))
    vendas = vendas_do_pedido(db, coligada_id, pedido)
    repetido = db.scalar(select(StatusExterno).where(StatusExterno.coligada_id == coligada_id, StatusExterno.pedido == pedido,
                                                     StatusExterno.etapa == etapa,
                                                     StatusExterno.data >= datetime.combine(quando, datetime.min.time()),
                                                     StatusExterno.data <= datetime.combine(quando, datetime.max.time())))
    if repetido:
        if previsao and repetido.previsao != previsao:
            repetido.previsao = previsao
        return {"pedido": pedido, "etapa": etapa, "vendas": vendas, "repetido": True}
    s = StatusExterno(coligada_id=coligada_id, pedido=pedido, etapa=etapa, data=datetime.combine(quando, datetime.now().time()),
                      previsao=previsao, situacao_original=texto[:120] or None, fonte=fonte,
                      sistema=(str(dados.get("sistema") or "").strip()[:40] or None),
                      formalizacao_id=vendas[0] if len(vendas) == 1 else None, recebido_em=datetime.now(),
                      usuario_id=usuario_id)
    db.add(s)
    db.flush()
    _sincronizar(db, vendas)
    return {"pedido": pedido, "etapa": etapa, "vendas": vendas, "repetido": False}


def _sincronizar(db: Session, vendas: list[int]) -> None:
    from app.modules.formalizacao.models import Formalizacao
    from app.modules.rastreio import service as sv
    for fid in vendas:
        f = db.get(Formalizacao, fid)
        if f is not None:
            sv.sincronizar(db, f)


def _linhas_csv(conteudo: bytes) -> list[dict]:
    texto = conteudo.decode("utf-8-sig", errors="replace")
    try:
        dialeto = csv.Sniffer().sniff(texto[:4096], delimiters=";,\t")
    except csv.Error:
        dialeto = csv.excel
        dialeto.delimiter = ";"
    leitor = csv.reader(io.StringIO(texto), dialeto)
    bruto = [tuple(c.strip() for c in linha) for linha in leitor]
    if not bruto:
        return []
    cab = [c.strip().lower() for c in bruto[0]]
    return [dict(zip(cab, l)) for l in bruto[1:] if any(l)]


def importar_planilha(db: Session, coligada_id: int, nome: str, conteudo: bytes, usuario_id: int) -> dict:
    from app.modules.importacao import planilhas
    if len(conteudo) > 10 * 1024 * 1024:
        raise RegraNegocio("Planilha maior que 10 MB")
    fmt = planilhas.tipo(nome, conteudo)
    linhas = planilhas.montar(planilhas.linhas(fmt, conteudo)) if fmt else _linhas_csv(conteudo)
    if not linhas:
        raise RegraNegocio("A planilha está vazia")
    mapa = {}
    for campo, nomes in COLUNAS.items():
        mapa[campo] = next((c for c in linhas[0] if c in nomes), None)
    if not mapa["pedido"] or not mapa["situacao"]:
        raise RegraNegocio("A planilha precisa das colunas 'pedido' e 'situação'")
    feitos, ignorados = [], []
    for n, linha in enumerate(linhas, start=2):
        dados = {campo: linha.get(col) for campo, col in mapa.items() if col}
        if isinstance(dados.get("pedido"), float) and dados["pedido"].is_integer():
            dados["pedido"] = int(dados["pedido"])
        try:
            with db.begin_nested():
                feitos.append(registrar(db, coligada_id, dados, "PLANILHA", usuario_id))
        except RegraNegocio as e:
            ignorados.append({"linha": n, "motivo": str(e)})
    return {"colunas": mapa, "importados": sum(1 for x in feitos if not x["repetido"]),
            "repetidos": sum(1 for x in feitos if x["repetido"]),
            "sem_venda": sorted({x["pedido"] for x in feitos if not x["vendas"]}), "ignorados": ignorados[:200]}


# ---- pacote do Promob -----------------------------------------------------------------------------------------------

MAX_MB, MAX_ENTRADAS, MAX_DESCOMPACTADO = 30, 400, 120 * 1024 * 1024


def _numero_br(s) -> float | None:
    s = str(s or "").strip()
    if not s:
        return None
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def ler_listagem(xml: bytes) -> dict:
    from defusedxml import ElementTree as DET
    if len(xml) > MAX_MB * 1024 * 1024:
        raise RegraNegocio("Listagem grande demais")
    if b"<!DOCTYPE" in xml[:4096] or b"<!ENTITY" in xml:
        raise RegraNegocio("Listagem com definições não permitidas (DOCTYPE/ENTITY)")
    try:
        raiz = DET.fromstring(xml)
    except Exception:  # noqa: BLE001
        raise RegraNegocio("XML da listagem ilegível") from None
    if raiz.tag != "LISTING":
        raise RegraNegocio("Este XML não é uma listagem do Promob (falta o bloco LISTING)")
    a = raiz.attrib

    def item(e) -> dict:
        x = e.attrib
        return {"descricao": (x.get("DESCRIPTION") or "").strip()[:200], "referencia": (x.get("REFERENCE") or "")[:60],
                "quantidade": _numero_br(x.get("QUANTITY")), "unidade": (x.get("UNIT") or "")[:8],
                "largura": _numero_br(x.get("WIDTH")), "altura": _numero_br(x.get("HEIGHT")),
                "profundidade": _numero_br(x.get("DEPTH")), "ambiente": (x.get("AMBIENTE") or "").strip()[:200],
                "preco_pedido": _numero_br(x.get("ORDERPRICE")), "preco_orcamento": _numero_br(x.get("BUDGETPRICE")),
                "pecas": len(e.findall("ITEMS/ITEM"))}

    modulos = [item(i) for g in raiz.findall("ITEMS") for i in g.findall("ITEM")]
    if not modulos:
        raise RegraNegocio("A listagem não tem itens")

    def todos(e):
        yield e
        for f in e.findall("ITEMS/ITEM"):
            yield from todos(f)
    linhas = [x for g in raiz.findall("ITEMS") for i in g.findall("ITEM") for x in todos(i)]
    soma = lambda campo: round(sum((_numero_br(x.attrib.get(campo)) or 0) for x in linhas), 2)  # noqa: E731
    ambientes = sorted({m["ambiente"] for m in modulos if m["ambiente"]})
    return {"pedido": (a.get("ORDERNUMBER") or "").strip()[:40] or None, "versao": a.get("VERSION"),
            "total": _numero_br(a.get("TOTALPRICE")), "total_pedido": soma("ORDERPRICE"), "total_orcamento": soma("BUDGETPRICE"),
            "ambiente": ambientes[0].replace("Projeto - ", "") if ambientes else None, "modulos": modulos[:500]}


def ler_pacote(dados: bytes) -> dict:
    """.pct/.zip com a listagem XML (e DXF, ignorados aqui), ou o XML sozinho."""
    if len(dados) > MAX_MB * 1024 * 1024:
        raise RegraNegocio(f"Arquivo maior que {MAX_MB} MB")
    if dados[:2] != b"PK":
        return ler_listagem(dados)
    try:
        z = zipfile.ZipFile(io.BytesIO(dados))
    except zipfile.BadZipFile:
        raise RegraNegocio("Pacote do Promob corrompido") from None
    infos = z.infolist()
    if len(infos) > MAX_ENTRADAS or sum(i.file_size for i in infos) > MAX_DESCOMPACTADO:
        raise RegraNegocio("Pacote grande demais depois de descompactado")
    xmls = [i for i in infos if i.filename.lower().endswith(".xml") and not i.filename.endswith("/")]
    if not xmls:
        raise RegraNegocio("O pacote não tem a listagem (XML) do Promob")
    return ler_listagem(z.read(max(xmls, key=lambda i: i.file_size)))


def importar_promob(db: Session, f, nome: str, dados: bytes, usuario_id: int) -> ListagemPromob:
    """Liga o pedido à fábrica (nº do Promob) à venda; o rastreio passa a achar notas e status desse pedido."""
    from app.modules.formalizacao.service import vincular_documento
    lst = ler_pacote(dados)
    sha = hashlib.sha256(dados).hexdigest()
    if db.scalar(select(ListagemPromob.id).where(ListagemPromob.formalizacao_id == f.id, ListagemPromob.sha256 == sha)):
        raise RegraNegocio("Este pacote já foi importado nesta venda")
    nome = re.sub(r"[\\/]", "_", nome or "promob.pct")[:200]
    x = ListagemPromob(coligada_id=f.coligada_id, formalizacao_id=f.id, nome_arquivo=nome, sha256=sha,
                       numero_pedido=lst["pedido"], ambiente=lst["ambiente"], versao_promob=(lst["versao"] or "")[:40] or None,
                       total_pedido=lst["total_pedido"], total_orcamento=lst["total_orcamento"], total_listagem=lst["total"],
                       dados={"modulos": lst["modulos"]}, importado_em=datetime.now(), importado_por_id=usuario_id)
    db.add(x)
    if lst["pedido"] and not any(d.tipo == "PEDIDO_COMPRA" and d.identificador == lst["pedido"] for d in f.documentos):
        vincular_documento(db, f, "PEDIDO_COMPRA", lst["pedido"], "PROMOB", data=date.today(), situacao="EMITIDO",
                           observacao=f"Pacote do Promob {nome}"[:255])
    db.flush()
    db.expire(f, ["documentos"])
    from app.modules.rastreio import service as sv
    sv.sincronizar(db, f)
    return x
