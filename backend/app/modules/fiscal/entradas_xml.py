"""Fila de XML de entrada: RECEBIDA → CLASSIFICADA → ESCRITURADA (ou REJEITADA).

- Entradas: upload de um XML, de um ZIP com vários, ou das NF-e já baixadas pela distribuição DF-e.
- Classificação: a regra de entrada do fornecedor (ou a geral) pelo CFOP do emitente dá o tipo de movimento, a
  condição, a natureza financeira e a natureza da base de crédito; a amarração código do fornecedor × produto
  resolve os itens. O que faltar vira pendência.
- Escrituração: grava e conclui o movimento de entrada pelo serviço de movimentos (estoque, financeiro, contábil,
  livro) e liga a NF-e recebida da DF-e ao movimento.
"""
import io
import json
import zipfile
from datetime import date

from defusedxml import ElementTree as ET
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio, chave_nfe_valida, q
from app.modules.fiscal import importacao
from app.modules.fiscal.apuracao_models import EntradaXml, RegraEntrada

NS = {"n": "http://www.portalfiscal.inf.br/nfe"}
MAX_XML = 5 * 1024 * 1024
MAX_ZIP_ARQUIVOS = 500
MAX_ZIP_DESCOMPACTADO = 100 * 1024 * 1024


def _cabecalho(conteudo: bytes) -> dict:
    try:
        raiz = ET.fromstring(conteudo)
    except Exception as exc:  # noqa: BLE001 - XML malformado ou com construções proibidas
        raise RegraNegocio(f"XML inválido: {exc}") from exc
    inf = raiz.find(".//n:infNFe", NS)
    if inf is None:
        raise RegraNegocio("Arquivo não é um XML de NF-e")
    chave = (inf.get("Id") or "").removeprefix("NFe")
    if not chave_nfe_valida(chave):
        raise RegraNegocio("Chave de acesso inválida")
    cstat = raiz.findtext(".//n:protNFe/n:infProt/n:cStat", None, NS)
    if cstat is not None and cstat not in ("100", "150"):
        raise RegraNegocio(f"NF-e não autorizada (cStat {cstat})")
    cfops = [d.findtext("n:prod/n:CFOP", "", NS) for d in inf.findall("n:det", NS)]
    return {
        "chave": chave, "emitente_cnpj": inf.findtext("n:emit/n:CNPJ", None, NS) or inf.findtext("n:emit/n:CPF", "", NS),
        "emitente_nome": (inf.findtext("n:emit/n:xNome", "", NS) or "")[:150],
        "destinatario": inf.findtext("n:dest/n:CNPJ", None, NS) or inf.findtext("n:dest/n:CPF", "", NS),
        "numero": int(inf.findtext("n:ide/n:nNF", "0", NS)), "serie": inf.findtext("n:ide/n:serie", "0", NS),
        "emissao": date.fromisoformat((inf.findtext("n:ide/n:dhEmi", "", NS) or "")[:10]),
        "valor": q(inf.findtext("n:total/n:ICMSTot/n:vNF", "0", NS)), "cfops": cfops,
        "tp_nf": inf.findtext("n:ide/n:tpNF", "1", NS),
    }


def receber(db: Session, filial, conteudo: bytes, origem: str = "UPLOAD") -> EntradaXml:
    if len(conteudo) > MAX_XML:
        raise RegraNegocio("XML maior que 5 MB")
    cab = _cabecalho(conteudo)
    if cab["destinatario"] != filial.cnpj:
        raise RegraNegocio(f"NF-e destinada a {cab['destinatario'] or 'outro destinatário'}, não à filial {filial.cnpj}")
    if cab["tp_nf"] != "1":
        raise RegraNegocio("NF-e de entrada do emitente (tpNF 0): não é compra da filial")
    if db.scalar(select(EntradaXml.id).where(EntradaXml.chave == cab["chave"])):
        raise RegraNegocio(f"Chave {cab['chave']} já está na fila")
    from app.modules.movimentos.models import Movimento
    if db.scalar(select(Movimento.id).where(Movimento.chave_acesso == cab["chave"], Movimento.status != "CANCELADO")):
        raise RegraNegocio(f"Chave {cab['chave']} já escriturada")
    from app.modules.cadastros.models import Parceiro
    parceiro = db.scalar(select(Parceiro).where(Parceiro.cpf_cnpj == cab["emitente_cnpj"]))
    e = EntradaXml(filial_id=filial.id, chave=cab["chave"], emitente_cnpj=cab["emitente_cnpj"],
                   emitente_nome=cab["emitente_nome"], parceiro_id=parceiro.id if parceiro else None,
                   numero=cab["numero"], serie=cab["serie"], emissao=cab["emissao"], valor=cab["valor"], origem=origem,
                   xml=conteudo.decode("utf-8", errors="replace"))
    db.add(e)
    db.flush()
    classificar(db, filial, e)
    return e


def receber_zip(db: Session, filial, conteudo: bytes) -> dict:
    try:
        arq = zipfile.ZipFile(io.BytesIO(conteudo))
    except zipfile.BadZipFile as exc:
        raise RegraNegocio("Arquivo não é um ZIP válido") from exc
    nomes = [i for i in arq.infolist() if not i.is_dir() and i.filename.lower().endswith(".xml")]
    if len(nomes) > MAX_ZIP_ARQUIVOS:
        raise RegraNegocio(f"ZIP com {len(nomes)} XML: o limite é {MAX_ZIP_ARQUIVOS}")
    if sum(i.file_size for i in nomes) > MAX_ZIP_DESCOMPACTADO:
        raise RegraNegocio("ZIP descompactado passa de 100 MB")
    recebidas, ignoradas = [], []
    for info in nomes:
        if info.file_size > MAX_XML:
            ignoradas.append({"arquivo": info.filename, "motivo": "XML maior que 5 MB"})
            continue
        try:
            with db.begin_nested():
                e = receber(db, filial, arq.read(info), "ZIP")
            recebidas.append({"arquivo": info.filename, "id": e.id, "chave": e.chave, "estado": e.estado})
        except RegraNegocio as exc:
            ignoradas.append({"arquivo": info.filename, "motivo": str(exc)})
    return {"recebidas": recebidas, "ignoradas": ignoradas}


def importar_dfe(db: Session, filial) -> dict:
    """Traz para a fila as NF-e completas da distribuição DF-e ainda não escrituradas."""
    from app.modules.fiscal.models import DocumentoRecebido
    trazidas, ignoradas = [], []
    for d in db.scalars(select(DocumentoRecebido).where(
            DocumentoRecebido.filial_id == filial.id, DocumentoRecebido.movimento_id.is_(None),
            DocumentoRecebido.xml.is_not(None), DocumentoRecebido.situacao_sefaz == "AUTORIZADA",
            DocumentoRecebido.manifestacao.not_in(("DESCONHECIDA", "NAO_REALIZADA")))):
        if db.scalar(select(EntradaXml.id).where(EntradaXml.chave == d.chave)):
            continue
        try:
            with db.begin_nested():
                e = receber(db, filial, d.xml.encode(), "DFE")
            trazidas.append({"id": e.id, "chave": e.chave, "estado": e.estado})
        except RegraNegocio as exc:
            ignoradas.append({"chave": d.chave, "motivo": str(exc)})
    return {"trazidas": trazidas, "ignoradas": ignoradas}


def regra_para(db: Session, parceiro_id: int | None, cfops: list[str]) -> RegraEntrada | None:
    """Regra ativa de maior prioridade; no empate, a do fornecedor e com CFOP vence a geral."""
    melhor, chave_melhor = None, None
    for r in db.scalars(select(RegraEntrada).where(RegraEntrada.ativo.is_(True))):
        if r.parceiro_id is not None and r.parceiro_id != parceiro_id:
            continue
        if r.cfop_origem and r.cfop_origem not in cfops:
            continue
        chave = (r.prioridade, (r.parceiro_id is not None) * 2 + bool(r.cfop_origem), -r.id)
        if chave_melhor is None or chave > chave_melhor:
            melhor, chave_melhor = r, chave
    return melhor


def classificar(db: Session, filial, e: EntradaXml, tipo_id: int | None = None, condicao_id: int | None = None,
                natureza_id: int | None = None) -> EntradaXml:
    if e.estado in ("ESCRITURADA", "REJEITADA"):
        raise RegraNegocio(f"Entrada {e.estado.lower()}")
    from app.modules.cadastros.models import Parceiro
    from app.modules.movimentos.models import TipoMovimento
    if e.parceiro_id is None:
        parceiro = db.scalar(select(Parceiro).where(Parceiro.cpf_cnpj == e.emitente_cnpj))
        e.parceiro_id = parceiro.id if parceiro else None
    cab = _cabecalho(e.xml.encode())
    pendencias = []
    regra = regra_para(db, e.parceiro_id, cab["cfops"])
    anterior = json.loads(e.classificacao or "{}")
    tipo_id = tipo_id or anterior.get("tipo_id") or (regra.tipo_movimento_id if regra else None)
    condicao_id = condicao_id or anterior.get("condicao_id") or (regra.condicao_id if regra else None)
    natureza_id = natureza_id or anterior.get("natureza_id") or (regra.natureza_id if regra else None)
    e.regra_id = regra.id if regra else None
    classificacao = {"tipo_id": tipo_id, "condicao_id": condicao_id, "natureza_id": natureza_id,
                     "regra": regra.descricao if regra else None, "movimento": None}
    if e.parceiro_id is None:
        pendencias.append({"tipo": "FORNECEDOR", "mensagem": f"Emitente {e.emitente_nome} ({e.emitente_cnpj}) não "
                           "cadastrado"})
    if tipo_id is None:
        pendencias.append({"tipo": "REGRA", "mensagem": "Sem regra de entrada: informe o tipo de movimento"})
    else:
        tipo = db.get(TipoMovimento, tipo_id)
        if tipo is None or tipo.efeito_fiscal != "ENTRADA" or not tipo.documento_terceiro:
            pendencias.append({"tipo": "REGRA", "mensagem": "Tipo de movimento não é de entrada de terceiros"})
        elif tipo.efeito_financeiro != "NENHUM" and condicao_id is None:
            pendencias.append({"tipo": "CONDICAO", "mensagem": "Informe a condição de pagamento"})
        elif e.parceiro_id is not None:
            try:
                lido = importacao.ler_xml(db, e.xml.encode(), tipo_id, condicao_id)
            except RegraNegocio as exc:
                pendencias.append({"tipo": "XML", "mensagem": str(exc)})
            else:
                for p in lido["pendencias"]:
                    pendencias.append({"tipo": "PRODUTO", "item": p["item"], "codigo_fornecedor": p["codigo_fornecedor"],
                                       "descricao": p["descricao"], "ncm": p["ncm"],
                                       "mensagem": f"Item {p['item']} ({p['codigo_fornecedor']}) sem amarração"})
                movimento = lido["movimento"]
                movimento["natureza_id"] = natureza_id
                classificacao["movimento"] = movimento
                if lido.get("aviso"):
                    classificacao["aviso"] = lido["aviso"]
    e.classificacao = json.dumps(classificacao, default=str)
    e.pendencias = json.dumps(pendencias)
    e.estado = "CLASSIFICADA" if not pendencias else "RECEBIDA"
    db.flush()
    if e.estado == "CLASSIFICADA" and regra is not None and regra.escriturar_automatico:
        try:
            with db.begin_nested():
                escriturar(db, filial, e)
        except RegraNegocio as exc:  # fica classificada para escriturar à mão
            e.estado, e.motivo = "CLASSIFICADA", f"Escrituração automática falhou: {exc}"[:300]
    return e


def amarrar(db: Session, filial, e: EntradaXml, codigo_fornecedor: str, produto_id: int,
            fator: float = 1) -> EntradaXml:
    """Cria a amarração do código do fornecedor com o produto e reclassifica."""
    from app.modules.cadastros.models import Produto, ProdutoFornecedor
    if e.parceiro_id is None:
        raise RegraNegocio("Cadastre o fornecedor antes de amarrar os produtos")
    if db.get(Produto, produto_id) is None:
        raise RegraNegocio("Produto não encontrado")
    if fator <= 0:
        raise RegraNegocio("Fator de conversão deve ser positivo")
    existente = db.scalar(select(ProdutoFornecedor).where(ProdutoFornecedor.parceiro_id == e.parceiro_id,
                                                          ProdutoFornecedor.codigo_fornecedor == codigo_fornecedor))
    if existente:
        existente.produto_id, existente.fator_conversao = produto_id, fator
    else:
        db.add(ProdutoFornecedor(parceiro_id=e.parceiro_id, codigo_fornecedor=codigo_fornecedor,
                                 produto_id=produto_id, fator_conversao=fator))
    db.flush()
    return classificar(db, filial, e)


def _exigir_fora_do_compras(db: Session, e: EntradaXml, tipo_id: int) -> None:
    """A NF-e já registrada numa OC do Compras tem estoque (aceite do recebimento) e título (três vias) lançados lá:
    escriturá-la aqui com tipo que movimenta estoque ou financeiro lançaria tudo em dobro."""
    from app.modules.compras.models_p2p import NotaFornecedor
    from app.modules.movimentos.models import TipoMovimento
    nota = db.scalar(select(NotaFornecedor).where(NotaFornecedor.status != "CANCELADA",
                                                  (NotaFornecedor.entrada_xml_id == e.id) | (NotaFornecedor.chave == e.chave)))
    tipo = db.get(TipoMovimento, tipo_id)
    if nota is not None and tipo is not None and (tipo.efeito_estoque != "NENHUM" or tipo.efeito_financeiro != "NENHUM"):
        raise RegraNegocio(f"NF-e registrada na OC do Compras (nota {nota.numero}/{nota.serie}): estoque e título saem "
                           "pelo recebimento e pela conferência de três vias. Escriture com um tipo só fiscal ou "
                           "rejeite esta entrada")


def escriturar(db: Session, filial, e: EntradaXml):
    if e.estado != "CLASSIFICADA":
        raise RegraNegocio("Só se escritura entrada classificada e sem pendências")
    from app.modules.fiscal.models import DocumentoRecebido
    from app.modules.movimentos import service as movimentos
    from app.modules.movimentos.schemas import MovimentoIn
    dados = json.loads(e.classificacao)["movimento"]
    _exigir_fora_do_compras(db, e, dados["tipo_id"])
    mov = movimentos.salvar(db, filial, MovimentoIn(**dados))
    if mov.tipo.exige_aprovacao:
        movimentos.aprovar(db, mov)
    movimentos.concluir(db, filial, mov)
    if abs(mov.valor_total - e.valor) > q(0.05):
        raise RegraNegocio(f"Total escriturado ({mov.valor_total}) diferente do XML ({e.valor}): confira os itens "
                           "e os impostos informados")
    e.movimento_id, e.estado, e.motivo = mov.id, "ESCRITURADA", None
    recebido = db.scalar(select(DocumentoRecebido).where(DocumentoRecebido.filial_id == filial.id,
                                                         DocumentoRecebido.chave == e.chave))
    if recebido is not None:
        recebido.movimento_id = mov.id
    db.flush()
    return mov


def rejeitar(e: EntradaXml, motivo: str) -> EntradaXml:
    if e.estado == "ESCRITURADA":
        raise RegraNegocio("Entrada já escriturada: cancele o movimento")
    if not motivo or len(motivo.strip()) < 5:
        raise RegraNegocio("Informe o motivo da rejeição")
    e.estado, e.motivo = "REJEITADA", motivo.strip()[:300]
    return e


def reabrir(db: Session, filial, e: EntradaXml) -> EntradaXml:
    if e.estado != "REJEITADA":
        raise RegraNegocio("Só se reabre entrada rejeitada")
    e.estado, e.motivo = "RECEBIDA", None
    return classificar(db, filial, e)


def saida(e: EntradaXml) -> dict:
    return {"id": e.id, "chave": e.chave, "emitente_cnpj": e.emitente_cnpj, "emitente_nome": e.emitente_nome,
            "parceiro_id": e.parceiro_id, "numero": e.numero, "serie": e.serie, "emissao": e.emissao, "valor": e.valor,
            "origem": e.origem, "estado": e.estado, "classificacao": json.loads(e.classificacao or "{}"),
            "pendencias": json.loads(e.pendencias or "[]"), "regra_id": e.regra_id, "movimento_id": e.movimento_id,
            "motivo": e.motivo, "recebida_em": e.criado_em}
