"""Rotas do chat interno."""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.comunicacao import service
from app.modules.comunicacao.models import Conversa
from app.modules.core.models import Usuario
from app.modules.seguranca.service import Contexto, get_ctx

router = APIRouter(prefix="/chat", tags=["Chat interno"])
CHAT = service.RECURSO


def perm(_recurso: str, acao: str):
    """O chat atende o chat interno (CHAT_INTERNO) e as conversas por contrato da engenharia (ENG_CONVERSAS)."""
    def dep(ctx: Contexto = Depends(get_ctx)) -> Contexto:
        if not (ctx.pode(service.RECURSO, acao) or ctx.pode(service.RECURSO_ENGENHARIA, acao)):
            raise HTTPException(403, "Sem permissão para o chat")
        return ctx
    return dep


class ConversaIn(BaseModel):
    titulo: str = Field(min_length=3, max_length=120)
    mensagem: str = Field(min_length=1, max_length=2000)
    dossie_id: int | None = None
    eng_contrato_id: int | None = None


class MensagemIn(BaseModel):
    texto: str = Field(min_length=1, max_length=2000)


class SaidaIn(BaseModel):
    motivo: str = Field(min_length=5, max_length=255)


def _conversa(db: Session, id: int) -> Conversa:
    c = db.get(Conversa, id)
    if c is None:
        raise HTTPException(404, "Conversa não encontrada")
    return c


def _acesso(fn, *args):
    try:
        return fn(*args)
    except PermissionError as e:
        raise HTTPException(403, str(e)) from e


@router.get("/usuarios")
def usuarios(q: str | None = None, ctx: Contexto = Depends(perm(CHAT, "consultar")), db: Session = Depends(get_db)):
    """Para o autocompletar do @: e-mails dos usuários ativos."""
    stmt = select(Usuario).where(Usuario.ativo.is_(True)).order_by(Usuario.nome).limit(20)
    if q:
        termo = f"%{q.lower()}%"
        stmt = stmt.where(or_(func.lower(Usuario.email).like(termo), func.lower(Usuario.nome).like(termo)))
    return [{"id": u.id, "nome": u.nome, "email": u.email} for u in db.scalars(stmt)]


@router.get("/conversas")
def minhas(ctx: Contexto = Depends(perm(CHAT, "consultar")), db: Session = Depends(get_db)):
    return service.minhas(db, ctx.usuario)


@router.post("/conversas", status_code=201)
def criar(dados: ConversaIn, ctx: Contexto = Depends(perm(CHAT, "incluir")), db: Session = Depends(get_db)):
    if dados.eng_contrato_id:  # conversa do contrato: só quem enxerga o contrato a abre
        from app.modules.engenharia.regras import contrato_visivel
        contrato_visivel(db, ctx, dados.eng_contrato_id)
    c = service.criar_conversa(db, ctx.usuario, dados.titulo, dados.mensagem, dados.dossie_id, dados.eng_contrato_id)
    db.commit()
    return {"id": c.id, "titulo": c.titulo}


@router.get("/conversas/{id}/mensagens")
def mensagens(id: int, ctx: Contexto = Depends(perm(CHAT, "consultar")), db: Session = Depends(get_db)):
    lista = _acesso(service.mensagens, db, _conversa(db, id), ctx.usuario)
    db.commit()  # marca como lidas
    return lista


@router.post("/conversas/{id}/mensagens", status_code=201)
def enviar(id: int, dados: MensagemIn, ctx: Contexto = Depends(perm(CHAT, "incluir")), db: Session = Depends(get_db)):
    m = _acesso(service.enviar, db, _conversa(db, id), ctx.usuario, dados.texto)
    db.commit()
    return {"id": m.id}


@router.get("/conversas/{id}/participantes")
def participantes(id: int, ctx: Contexto = Depends(perm(CHAT, "consultar")), db: Session = Depends(get_db)):
    return _acesso(service.participantes, db, _conversa(db, id), ctx.usuario)


@router.post("/conversas/{id}/sair", status_code=204)
def sair(id: int, dados: SaidaIn, ctx: Contexto = Depends(perm(CHAT, "consultar")), db: Session = Depends(get_db)):
    _acesso(service.sair, db, _conversa(db, id), ctx.usuario, dados.motivo)
    db.commit()


class ParticipanteIn(BaseModel):
    email: str = Field(min_length=5, max_length=160)


@router.post("/conversas/{id}/participantes", status_code=201)
def incluir(id: int, dados: ParticipanteIn, ctx: Contexto = Depends(perm(CHAT, "incluir")),
            db: Session = Depends(get_db)):
    _acesso(service.incluir_participante, db, _conversa(db, id), ctx.usuario, dados.email)
    db.commit()
    return _acesso(service.participantes, db, _conversa(db, id), ctx.usuario)
