"""Índice textual das versões, comparação entre versões e trilha de acesso (ERP-0402 e ERP-0404).

O texto é extraído no envio da versão (PDF com pypdf; texto, CSV e XML decodificados). Ele some junto com os
bytes quando o documento é descartado. A trilha guarda o IP mascarado: o suficiente para investigar, sem
guardar o endereço completo de quem consultou.
"""
import difflib
import io
import ipaddress
from datetime import date, datetime, time, timedelta

from sqlalchemy import delete, or_, select

from app.modules.documentos.models import Documento, TextoVersao, Trilha, Versao

LIMITE_TEXTO = 2_000_000
CATEGORIAS_MOTIVO = ("CORRECAO", "ATUALIZACAO_LEGAL", "REVISAO_PERIODICA", "MELHORIA", "RESTAURACAO", "OUTRO")


def agora():
    from app.modules.documentos.service import agora as _agora
    return _agora()


def extrair_texto(nome: str, conteudo: bytes) -> tuple[str, int | None]:
    ext = nome.rsplit(".", 1)[-1].lower() if "." in nome else ""
    if ext == "pdf":
        try:
            from pypdf import PdfReader
            leitor = PdfReader(io.BytesIO(conteudo))
            partes = [(p.extract_text() or "") for p in leitor.pages[:500]]
            return "\n".join(partes)[:LIMITE_TEXTO], len(leitor.pages)
        except Exception:  # noqa: BLE001 - PDF ilegível não impede o arquivo; só fica sem índice
            return "", None
    if ext in ("txt", "csv", "xml"):
        for codificacao in ("utf-8", "latin-1"):
            try:
                return conteudo.decode(codificacao)[:LIMITE_TEXTO], None
            except UnicodeDecodeError:
                continue
    return "", None


def indexar(db, doc, versao, conteudo: bytes, categoria: str = "OUTRO"):
    texto, paginas = extrair_texto(versao.nome, conteudo)
    db.add(TextoVersao(versao_id=versao.id, documento_id=doc.id, categoria_motivo=categoria,
                       texto=texto, paginas=paginas, extraido_em=agora()))


def apagar_textos(db, documento_id: int):
    db.execute(delete(TextoVersao).where(TextoVersao.documento_id == documento_id))


def mascarar_ip(ip: str | None) -> str:
    if not ip:
        return ""
    try:
        end = ipaddress.ip_address(ip)
    except ValueError:
        return "***"
    if end.version == 4:
        return ".".join(ip.split(".")[:3]) + ".***"
    grupos = end.exploded.split(":")
    return ":".join(grupos[:3]) + ":***"


def registrar(db, *, coligada_id: int, usuario_id: int | None, recurso: str, operacao: str,
              documento_id: int | None = None, referencia: str = "", versao: int | None = None,
              download: bool = False, resultado: str = "PERMITIDO", motivo: str = "", ip: str | None = None):
    db.add(Trilha(coligada_id=coligada_id, usuario_id=usuario_id, recurso=recurso, operacao=operacao,
                  documento_id=documento_id, referencia=referencia[:160], versao=versao, download=download,
                  resultado=resultado, motivo=motivo[:255], ip_mascarado=mascarar_ip(ip), data=agora()))


def _trecho(texto: str, termo: str) -> str:
    i = texto.lower().find(termo.lower())
    if i < 0:
        return ""
    ini = max(0, i - 80)
    return ("…" if ini else "") + " ".join(texto[ini:i + len(termo) + 80].split()) + "…"


def pesquisar(db, ctx, *, q: str = "", texto: str = "", tipo: str = "", area: str = "", classificacao: str = "",
              estado: str = "", proprietario_id: int | None = None, classe_id: int | None = None,
              de: date | None = None, ate: date | None = None, limit: int = 100):
    from app.modules.documentos import service
    from app.modules.documentos.models import ClassificacaoDocumento
    stmt = service.consulta(ctx)
    if q:
        stmt = stmt.where(or_(Documento.titulo.icontains(q, autoescape=True), Documento.tags.icontains(q, autoescape=True),
                              Documento.area.icontains(q, autoescape=True)))
    if tipo:
        stmt = stmt.where(Documento.tipo.icontains(tipo, autoescape=True))
    if area:
        stmt = stmt.where(Documento.area.icontains(area, autoescape=True))
    if classificacao:
        stmt = stmt.where(Documento.classificacao == classificacao)
    if estado:
        stmt = stmt.where(Documento.estado == estado)
    if proprietario_id:
        stmt = stmt.where(Documento.proprietario_id == proprietario_id)
    if classe_id:
        stmt = stmt.where(Documento.id.in_(select(ClassificacaoDocumento.documento_id)
                                           .where(ClassificacaoDocumento.classe_id == classe_id)))
    if de:
        stmt = stmt.where(Documento.criado_em >= datetime.combine(de, time.min))
    if ate:
        stmt = stmt.where(Documento.criado_em < datetime.combine(ate + timedelta(days=1), time.min))
    if texto:
        stmt = stmt.where(Documento.id.in_(select(TextoVersao.documento_id)
                                           .where(TextoVersao.texto.icontains(texto, autoescape=True))))
    resultado = []
    for d in db.scalars(stmt.order_by(Documento.id.desc()).limit(limit)):
        item = {k: getattr(d, k) for k in ("id", "titulo", "tipo", "area", "tags", "classificacao", "estado",
                                           "proprietario_id", "versao_atual", "versao_publicada", "reter_ate",
                                           "legal_hold", "criado_em")}
        item["trecho"] = ""
        if texto:
            for t in db.scalars(select(TextoVersao.texto).where(TextoVersao.documento_id == d.id)
                                .order_by(TextoVersao.id.desc())):
                item["trecho"] = _trecho(t, texto)
                if item["trecho"]:
                    break
        resultado.append(item)
    return resultado


def _texto_da_versao(db, v: Versao) -> str | None:
    t = db.scalar(select(TextoVersao.texto).where(TextoVersao.versao_id == v.id))
    if t:
        return t
    if v.conteudo is None:
        return None
    texto, _ = extrair_texto(v.nome, v.conteudo)
    return texto or None


def comparar(db, doc, de: int, para: int):
    from app.common import RegraNegocio
    from app.modules.documentos import service
    if de == para:
        raise RegraNegocio("Escolha duas versões diferentes para comparar")
    va, vb = service.versao(db, doc, de), service.versao(db, doc, para)
    categoria = db.scalar(select(TextoVersao.categoria_motivo).where(TextoVersao.versao_id == vb.id)) or "OUTRO"
    saida = {"documento_id": doc.id, "versao_anterior": va.numero, "nova_versao": vb.numero,
             "hash_antes": va.sha256, "hash_depois": vb.sha256, "editor": vb.editor_id,
             "aprovador": vb.aprovado_por, "motivo": vb.motivo, "categoria_motivo": categoria,
             "arquivo_antes": va.nome, "arquivo_depois": vb.nome, "tamanho_antes": va.tamanho,
             "tamanho_depois": vb.tamanho, "comparavel": False, "diferencas": []}
    ta, tb = _texto_da_versao(db, va), _texto_da_versao(db, vb)
    if ta is None or tb is None:
        saida["observacao"] = "Conteúdo sem texto extraível (imagem, planilha ou descartado): compare pelos hashes."
        return saida
    la, lb = ta.splitlines(), tb.splitlines()
    saida["comparavel"] = True
    for op, a1, a2, b1, b2 in difflib.SequenceMatcher(None, la, lb, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        secao = f"Linhas {a1 + 1}-{a2}" if a2 > a1 else f"Inserção após a linha {a1}"
        saida["diferencas"].append({"secao": secao, "tipo": op.upper(), "anterior": "\n".join(la[a1:a2])[:2000],
                                    "novo": "\n".join(lb[b1:b2])[:2000], "motivo": vb.motivo})
        if len(saida["diferencas"]) >= 200:
            break
    return saida
