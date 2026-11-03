from typing import Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, Response, UploadFile
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.paginacao import Pagina, pagina
from app.modules.core.models import Usuario
from app.database import SessionLocal
from app.modules.documentos import pesquisa, service
from app.modules.documentos.models import Acesso, Documento, Evento, Versao
from app.modules.documentos.schemas import AcessoIn, DocumentoIn, MotivoIn, RetencaoIn
from app.modules.seguranca.models import UsuarioAcesso
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/documentos", tags=["Gestão documental"])
DOC = "DOC_DOCUMENTOS"


def _out(d):
    return {k: getattr(d, k) for k in (
        "id", "coligada_id", "filial_id", "proprietario_id", "titulo", "tipo", "area", "tags",
        "classificacao", "estado", "versao_atual", "versao_publicada", "validade", "reter_ate",
        "base_retencao", "legal_hold", "descarte_solicitado_por", "criado_em", "atualizado_em")}


def _versao(v):
    return {k: getattr(v, k) for k in ("id", "numero", "nome", "mime", "tamanho", "sha256", "motivo",
                                      "editor_id", "criado_em", "aprovado_por", "aprovado_em")}


def _ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def _obter_registrando(db, id, ctx, request, operacao, versao=None, download=False):
    """Obtém o documento; tentativa negada (fora do escopo ou sem papel) fica na trilha, em transação própria."""
    try:
        return service.obter(db, id, ctx)
    except HTTPException as exc:
        with SessionLocal() as outra:
            pesquisa.registrar(outra, coligada_id=ctx.coligada.id, usuario_id=ctx.usuario.id, recurso="DOCUMENTO",
                               operacao=operacao, documento_id=id, referencia=f"Documento {id}", versao=versao,
                               download=download, resultado="NEGADO", motivo=str(exc.detail), ip=_ip(request))
            outra.commit()
        raise


def _detalhe(db, d, ctx):
    return {**_out(d), "papel": service.papel(db, d, ctx),
            "versoes": [_versao(v) for v in db.scalars(select(Versao).where(Versao.documento_id == d.id)
                                                       .order_by(Versao.numero.desc()))],
            "acessos": [{"usuario_id": a.usuario_id, "papel": a.papel} for a in db.scalars(
                select(Acesso).where(Acesso.documento_id == d.id))],
            "eventos": [{"id": e.id, "usuario_id": e.usuario_id, "acao": e.acao, "versao": e.versao,
                         "mensagem": e.mensagem, "data": e.data} for e in db.scalars(
                select(Evento).where(Evento.documento_id == d.id).order_by(Evento.id.desc()).limit(200))]}


@router.get("")
def listar(q: str = "", estado: str | None = None, pag: Pagina = Depends(pagina),
           ctx: Contexto = Depends(perm(DOC, "consultar")), db: Session = Depends(get_db)):
    stmt = service.consulta(ctx)
    if q:
        stmt = stmt.where(or_(Documento.titulo.icontains(q, autoescape=True),
                              Documento.tags.icontains(q, autoescape=True),
                              Documento.tipo.icontains(q, autoescape=True)))
    if estado:
        stmt = stmt.where(Documento.estado == estado)
    return [_out(d) for d in pag.aplicar(db, stmt.order_by(Documento.id.desc()))]


@router.get("/usuarios-elegiveis")
def usuarios(ctx: Contexto = Depends(perm(DOC, "gerenciar")), db: Session = Depends(get_db)):
    stmt = select(Usuario).where(Usuario.ativo, or_(Usuario.admin, Usuario.id.in_(
        select(UsuarioAcesso.usuario_id).where(UsuarioAcesso.coligada_id == ctx.coligada.id))))
    return [{"id": u.id, "nome": u.nome} for u in db.scalars(stmt.order_by(Usuario.nome))]


@router.post("", status_code=201)
def criar(dados: DocumentoIn, ctx: Contexto = Depends(perm(DOC, "incluir")), db: Session = Depends(get_db)):
    doc = service.salvar(db, ctx, dados)
    db.commit()
    return _detalhe(db, doc, ctx)


@router.get("/{id}")
def obter(id: int, request: Request, ctx: Contexto = Depends(perm(DOC, "consultar")), db: Session = Depends(get_db)):
    doc = _obter_registrando(db, id, ctx, request, "CONSULTA")
    service.evento(db, doc, ctx.usuario.id, "CONSULTADO")
    pesquisa.registrar(db, coligada_id=ctx.coligada.id, usuario_id=ctx.usuario.id, recurso="DOCUMENTO",
                       operacao="CONSULTA", documento_id=doc.id, referencia=doc.titulo, versao=doc.versao_atual,
                       ip=_ip(request))
    db.commit()
    return _detalhe(db, doc, ctx)


@router.put("/{id}")
def editar(id: int, dados: DocumentoIn, ctx: Contexto = Depends(perm(DOC, "alterar")),
           db: Session = Depends(get_db)):
    doc = service.obter(db, id, ctx, "editar", bloquear=True)
    service.salvar(db, ctx, dados, doc)
    db.commit()
    return _detalhe(db, doc, ctx)


@router.post("/{id}/versoes", status_code=201)
async def enviar_versao(id: int, arquivo: UploadFile = File(...), motivo: str = Form(...), categoria: str = Form("OUTRO"),
                       ctx: Contexto = Depends(perm(DOC, "alterar")), db: Session = Depends(get_db)):
    doc = service.obter(db, id, ctx, "editar", bloquear=True)
    try:
        conteudo = await arquivo.read(service.LIMITE_ARQUIVO + 1)
        service.adicionar_versao(db, doc, ctx.usuario.id, arquivo.filename, conteudo, motivo, categoria)
    finally:
        await arquivo.close()
    db.commit()
    return _detalhe(db, doc, ctx)


@router.get("/{id}/versoes/{numero}/arquivo")
def baixar(id: int, numero: int, request: Request, ctx: Contexto = Depends(perm(DOC, "baixar")),
           db: Session = Depends(get_db)):
    doc = _obter_registrando(db, id, ctx, request, "DOWNLOAD", numero, True)
    v = service.versao(db, doc, numero)
    conteudo = service.conteudo_integro(v)
    service.evento(db, doc, ctx.usuario.id, "DOWNLOAD", f"Versão {numero}; SHA-256 {v.sha256}")
    pesquisa.registrar(db, coligada_id=ctx.coligada.id, usuario_id=ctx.usuario.id, recurso="DOCUMENTO",
                       operacao="DOWNLOAD", documento_id=doc.id, referencia=doc.titulo, versao=numero,
                       download=True, ip=_ip(request))
    db.commit()
    return Response(conteudo, media_type="application/octet-stream", headers={
        "Content-Disposition": f'attachment; filename="{quote(v.nome, safe="")}"',
        "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store", "X-Content-SHA256": v.sha256})


@router.post("/{id}/revisar")
def revisar(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(DOC, "alterar")), db: Session = Depends(get_db)):
    doc = service.obter(db, id, ctx, "editar", bloquear=True)
    service.transicao(db, doc, ctx.usuario.id, "revisar", dados.motivo)
    db.commit()
    return _detalhe(db, doc, ctx)


@router.post("/{id}/decisao/{acao}")
def decidir(id: int, acao: Literal["publicar", "devolver", "descartar"], dados: MotivoIn,
            ctx: Contexto = Depends(perm(DOC, "aprovar")), db: Session = Depends(get_db)):
    doc = service.obter(db, id, ctx, "revisar", bloquear=True)
    service.transicao(db, doc, ctx.usuario.id, acao, dados.motivo)
    db.commit()
    return _detalhe(db, doc, ctx)


@router.post("/{id}/gestao/{acao}")
def gerir(id: int, acao: Literal["arquivar", "solicitar-descarte", "cancelar-descarte"], dados: MotivoIn,
          ctx: Contexto = Depends(perm(DOC, "gerenciar")), db: Session = Depends(get_db)):
    doc = service.obter(db, id, ctx, "gerir", bloquear=True)
    service.transicao(db, doc, ctx.usuario.id, acao, dados.motivo)
    db.commit()
    return _detalhe(db, doc, ctx)


@router.put("/{id}/retencao")
def reter(id: int, dados: RetencaoIn, ctx: Contexto = Depends(perm(DOC, "gerenciar")), db: Session = Depends(get_db)):
    doc = service.obter(db, id, ctx, "gerir", bloquear=True)
    service.reter(db, doc, ctx.usuario.id, dados)
    db.commit()
    return _detalhe(db, doc, ctx)


@router.put("/{id}/acessos")
def conceder(id: int, dados: AcessoIn, ctx: Contexto = Depends(perm(DOC, "gerenciar")), db: Session = Depends(get_db)):
    doc = service.obter(db, id, ctx, "gerir", bloquear=True)
    service.conceder(db, doc, ctx, dados)
    db.commit()
    return _detalhe(db, doc, ctx)


@router.delete("/{id}/acessos/{usuario_id}", status_code=204)
def revogar(id: int, usuario_id: int, ctx: Contexto = Depends(perm(DOC, "gerenciar")), db: Session = Depends(get_db)):
    doc = service.obter(db, id, ctx, "gerir", bloquear=True)
    a = db.scalar(select(Acesso).where(Acesso.documento_id == doc.id, Acesso.usuario_id == usuario_id))
    if a:
        db.delete(a)
        service.evento(db, doc, ctx.usuario.id, "ACESSO_REVOGADO", f"Usuário {usuario_id}")
    db.commit()
