"""Rotas públicas (sem login) da assinatura eletrônica: signatário externo por link secreto e verificação.

O link carrega um token aleatório de 192 bits; só o hash SHA-256 dele fica no banco. A verificação pública mostra
situação, hash e signatários (e-mail mascarado) a partir do código impresso no manifesto.
"""
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.documentos import assinaturas, pesquisa, service
from app.modules.documentos.models import Documento
from app.modules.documentos.schemas import AssinaturaExternaIn, RecusaIn

router = APIRouter(prefix="/publico", tags=["Assinatura eletrônica pública"])


def _ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def _visao(db, env, sig) -> dict:
    return {"envelope": env.titulo, "mensagem": env.mensagem, "estado": env.estado, "documento": env.nome_arquivo,
            "sha256": env.sha256, "prazo": env.prazo, "fluxo": env.fluxo, "signatario": sig.nome, "papel": sig.papel,
            "exige_cpf": bool(sig.cpf), "situacao": sig.estado, "assinado_em": sig.data,
            "sua_vez": env.estado == "EM_ASSINATURA" and sig.estado == "PENDENTE" and assinaturas.liberado(db, env, sig),
            "codigo_verificacao": env.codigo_verificacao}


@router.get("/assinaturas/{token}")
def ver(token: str, db: Session = Depends(get_db)):
    env, sig = assinaturas.por_token(db, token)
    return _visao(db, env, sig)


@router.get("/assinaturas/{token}/documento")
def documento(token: str, request: Request, db: Session = Depends(get_db)):
    env, sig = assinaturas.por_token(db, token)
    if env.estado not in ("EM_ASSINATURA", "CONCLUIDO"):
        raise HTTPException(404, "Documento indisponível")
    conteudo = assinaturas._conferir_integridade(db, env)
    doc = db.get(Documento, env.documento_id)
    pesquisa.registrar(db, coligada_id=env.coligada_id, usuario_id=None, recurso="ASSINATURA",
                       operacao="DOWNLOAD_SIGNATARIO", documento_id=env.documento_id,
                       referencia=f"{sig.nome} · envelope {env.id}", versao=env.versao, download=True, ip=_ip(request))
    service.evento(db, doc, env.criado_por, "LEITURA_SIGNATARIO", f"{sig.nome} baixou para leitura (link externo)")
    db.commit()
    return Response(conteudo, media_type="application/octet-stream", headers={
        "Content-Disposition": f'attachment; filename="{env.nome_arquivo}"', "X-Content-SHA256": env.sha256,
        "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"})


@router.post("/assinaturas/{token}/assinar")
def assinar(token: str, dados: AssinaturaExternaIn, request: Request, db: Session = Depends(get_db)):
    env, sig = assinaturas.assinar_externo(db, token, dados, _ip(request), request.headers.get("user-agent"))
    db.commit()
    return _visao(db, env, sig)


@router.post("/assinaturas/{token}/recusar")
def recusar(token: str, dados: RecusaIn, request: Request, db: Session = Depends(get_db)):
    env, sig = assinaturas.por_token(db, token)
    assinaturas.recusar(db, env, sig, dados.motivo, _ip(request))
    db.commit()
    return _visao(db, env, sig)


@router.get("/verificacao/{codigo}")
def verificar(codigo: str, request: Request, sha256: str | None = None, db: Session = Depends(get_db)):
    resultado = assinaturas.verificar(db, codigo, sha256, _ip(request))
    db.commit()
    return resultado
