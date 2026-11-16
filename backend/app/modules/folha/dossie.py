"""V10 MEU-T10 — dossiê do funcionário: documentos do colaborador guardados no DMS (doc_documentos).

O DP (RH_FUNCIONARIOS) anexa e vê os documentos de qualquer funcionário da sua filial; o colaborador vê somente os
próprios, pelo Meu espaço (RH_PORTAL). O arquivo vive no DMS (versão imutável, hash, retenção); esta tabela só liga
o documento ao funcionário e guarda a categoria."""
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from sqlalchemy import ForeignKey, String, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, Timestamped, get_db
from app.modules.documentos import service as dms
from app.modules.documentos.models import Acesso, Documento, Versao
from app.modules.folha.models import Funcionario, IdentidadeFuncionario
from app.modules.folha.portal import meu_funcionario
from app.modules.folha.rh_comum import funcionario_do_escopo
from app.modules.seguranca.service import Contexto, get_ctx, perm

CATEGORIAS = ("CONTRATO", "ASO", "DOCUMENTO_PESSOAL", "ATESTADO", "TERMO", "CERTIFICADO", "INFORME_RENDIMENTOS", "OUTRO")
router = APIRouter(prefix="/folha", tags=["RH / Dossiê do funcionário"])


class DossieDocumento(Timestamped, Base):
    __tablename__ = "rh_dossie_documentos"

    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    documento_id: Mapped[int] = mapped_column(ForeignKey("doc_documentos.id"), unique=True)
    categoria: Mapped[str] = mapped_column(String(20))
    enviado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))


def _usuario_do(db: Session, funcionario_id: int) -> int | None:
    return db.scalar(select(IdentidadeFuncionario.usuario_id).where(
        IdentidadeFuncionario.funcionario_id == funcionario_id, IdentidadeFuncionario.status == "VINCULADA"))


def anexar(db: Session, ctx, f: Funcionario, categoria: str, descricao: str, nome: str, conteudo: bytes) -> DossieDocumento:
    if categoria not in CATEGORIAS:
        raise RegraNegocio(f"Categoria inválida: use {', '.join(CATEGORIAS)}")
    if len((descricao or "").strip()) < 3:
        raise RegraNegocio("Informe a descrição do documento")
    dono = _usuario_do(db, f.id) or ctx.usuario.id
    doc = dms.registrar_do_sistema(
        db, coligada_id=ctx.coligada.id, filial_id=f.filial_id, proprietario_id=dono, ator_id=ctx.usuario.id,
        titulo=f"{categoria.replace('_', ' ').title()} - {f.nome}: {descricao.strip()}", tipo="DOSSIE_FUNCIONARIO",
        area="Departamento pessoal", nome_arquivo=nome, conteudo=conteudo, motivo="Documento do dossiê do funcionário",
        reter_anos=20, base_retencao="Guarda do dossiê do empregado (prazos trabalhistas e previdenciários)",
        tags=f"dossie,{categoria.lower()},{f.matricula}")
    if dono != ctx.usuario.id and not db.scalar(select(Acesso.id).where(Acesso.documento_id == doc.id,
                                                                       Acesso.usuario_id == ctx.usuario.id)):
        db.add(Acesso(documento_id=doc.id, usuario_id=ctx.usuario.id, papel="LEITOR"))
    d = DossieDocumento(funcionario_id=f.id, documento_id=doc.id, categoria=categoria, enviado_por_id=ctx.usuario.id)
    db.add(d)
    db.flush()
    return d


def _out(db: Session, d: DossieDocumento) -> dict:
    doc = db.get(Documento, d.documento_id)
    v = db.scalar(select(Versao).where(Versao.documento_id == doc.id, Versao.numero == doc.versao_atual))
    return {"id": d.id, "funcionario_id": d.funcionario_id, "categoria": d.categoria, "titulo": doc.titulo,
            "documento_id": doc.id, "arquivo": v.nome, "tamanho": v.tamanho, "sha256": v.sha256,
            "enviado_em": d.criado_em, "estado": doc.estado}


def listar(db: Session, funcionario_id: int) -> list[dict]:
    return [_out(db, d) for d in db.scalars(select(DossieDocumento).where(
        DossieDocumento.funcionario_id == funcionario_id).order_by(DossieDocumento.id.desc()))]


@router.get("/dossie/{funcionario_id}")
def dossie_do_dp(funcionario_id: int, ctx: Contexto = Depends(perm("RH_FUNCIONARIOS", "consultar")),
                 db: Session = Depends(get_db)):
    f = funcionario_do_escopo(db, funcionario_id, ctx)
    return {"funcionario": {"id": f.id, "nome": f.nome, "matricula": f.matricula}, "categorias": CATEGORIAS,
            "documentos": listar(db, f.id)}


@router.post("/dossie/{funcionario_id}/documentos", status_code=201)
async def dossie_anexar(funcionario_id: int, arquivo: UploadFile = File(...), categoria: str = Form(...),
                        descricao: str = Form(...), ctx: Contexto = Depends(perm("RH_FUNCIONARIOS", "incluir")),
                        db: Session = Depends(get_db)):
    f = funcionario_do_escopo(db, funcionario_id, ctx)
    try:
        conteudo = await arquivo.read(dms.LIMITE_ARQUIVO + 1)
        d = anexar(db, ctx, f, categoria.upper(), descricao, arquivo.filename or "arquivo", conteudo)
    finally:
        await arquivo.close()
    db.commit()
    return _out(db, d)


@router.get("/portal/dossie")
def meu_dossie(ctx: Contexto = Depends(perm("RH_PORTAL", "consultar")), db: Session = Depends(get_db)):
    """Meu espaço: somente os documentos do próprio colaborador."""
    f = meu_funcionario(db, ctx)
    return {"documentos": listar(db, f.id)}


@router.get("/dossie-documentos/{id}/arquivo")
def baixar(id: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    d = db.get(DossieDocumento, id)
    f = db.get(Funcionario, d.funcionario_id) if d else None
    if f is None:
        raise HTTPException(404, "Documento não encontrado")
    dp = ctx.pode("RH_FUNCIONARIOS", "consultar") and f.filial_id in ctx.filiais_ids
    if not dp and _usuario_do(db, f.id) != ctx.usuario.id:  # sigilo: só o próprio e o DP
        raise HTTPException(404, "Documento não encontrado")
    doc = db.get(Documento, d.documento_id)
    v = dms.conteudo_integro(dms.versao(db, doc, doc.versao_atual)), dms.versao(db, doc, doc.versao_atual)
    dms.evento(db, doc, ctx.usuario.id, "DOWNLOAD", "Dossiê do funcionário")
    db.commit()
    return Response(v[0], media_type=v[1].mime, headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(v[1].nome)}", "X-Content-Type-Options": "nosniff"})
