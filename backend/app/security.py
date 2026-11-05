"""Autenticação: senhas, tokens e sessões (revogáveis, com expiração por inatividade)."""
import secrets
from datetime import date, datetime, timedelta

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import relogio
from app.config import settings
from app.database import get_db

oauth2 = OAuth2PasswordBearer(tokenUrl="/api/auth/login")
ERRO_SESSAO = HTTPException(401, "Sessão inválida ou expirada", headers={"WWW-Authenticate": "Bearer"})


def agora() -> datetime:
    """Data e hora local do fuso de operação (TZ), como o resto do sistema."""
    return relogio.agora()


def hash_password(senha: str) -> str:
    return bcrypt.hashpw(senha.encode(), bcrypt.gensalt()).decode()


def verify_password(senha: str, senha_hash: str) -> bool:
    try:
        return bcrypt.checkpw(senha.encode(), senha_hash.encode())
    except ValueError:
        return False


def criar_sessao(db: Session, usuario_id: int, escopo: str, ip: str | None, minutos: int) -> str:
    from app.modules.seguranca.models import Sessao

    jti = secrets.token_urlsafe(24)
    inicio = agora()
    expira = inicio + timedelta(minutes=minutos)
    db.add(Sessao(jti=jti, usuario_id=usuario_id, escopo=escopo, criada_em=inicio, expira_em=expira,
                  ultimo_uso=inicio, ip=ip))
    db.flush()
    return emitir_token(usuario_id, jti, escopo, expira)


# claude-1 — portais: o mesmo JWT serve às contas externas (portal do cliente e de fornecedores), com escopo próprio.
# A sessão externa fica em `ptl_sessoes`; as rotas internas recusam esses escopos antes de procurar a sessão.
ESCOPOS_EXTERNOS = ("PORTAL_CLIENTE", "PORTAL_FORNECEDOR")


def emitir_token(sub: int, jti: str, escopo: str, expira: datetime) -> str:
    # `expira` é hora local sem fuso; o `exp` do JWT é um instante (UTC)
    return jwt.encode({"sub": str(sub), "jti": jti, "esc": escopo, "exp": relogio.para_utc(expira)},
                      settings.secret_key, algorithm="HS256")


def ler_token(token: str) -> dict:
    """Decodifica e confere a assinatura e a validade; devolve as declarações (`sub`, `jti`, `esc`)."""
    try:
        dados = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
        int(dados["sub"]), dados["jti"]
    except (jwt.PyJWTError, KeyError, ValueError, TypeError):
        raise ERRO_SESSAO
    return dados


def _sessao(request: Request, token: str, db: Session):
    from app.modules.core.models import Usuario
    from app.modules.seguranca.models import PoliticaSenha, Sessao

    dados = ler_token(token)
    if dados.get("esc") in ESCOPOS_EXTERNOS:  # claude-1 — portais: credencial externa não entra na API interna
        raise HTTPException(403, "Credencial do portal externo não acessa as rotas internas")
    user_id, jti = int(dados["sub"]), dados["jti"]
    sessao = db.scalar(select(Sessao).where(Sessao.jti == jti))
    if sessao is None or sessao.revogada or sessao.usuario_id != user_id or sessao.expira_em < agora():
        raise ERRO_SESSAO
    politica = db.get(PoliticaSenha, 1)
    inatividade = politica.inatividade_minutos if politica else 60
    if inatividade and agora() - sessao.ultimo_uso > timedelta(minutes=inatividade):
        sessao.revogada = True
        db.commit()
        raise HTTPException(401, "Sessão encerrada por inatividade", headers={"WWW-Authenticate": "Bearer"})
    user = db.get(Usuario, user_id)
    hoje = date.today()
    if (user is None or not user.ativo or (user.acesso_fim and hoje > user.acesso_fim)
            or (user.acesso_inicio and hoje < user.acesso_inicio)):
        raise ERRO_SESSAO
    if agora() - sessao.ultimo_uso > timedelta(seconds=30):  # evita escrita a cada requisição
        sessao.ultimo_uso = agora()
        user.ultimo_acesso = sessao.ultimo_uso
        db.commit()
    request.state.usuario_id = user.id
    request.state.usuario_email = user.email
    db.info["usuario_id"] = user.id
    return user, sessao


def get_current_user(request: Request, token: str = Depends(oauth2), db: Session = Depends(get_db)):
    """Usuário com sessão completa (sessões restritas à troca de senha são recusadas)."""
    user, sessao = _sessao(request, token, db)
    if sessao.escopo == "MFA_PENDENTE":
        raise HTTPException(403, "Cadastre a autenticação em dois fatores (MFA) para continuar")
    if sessao.escopo != "COMPLETO":
        raise HTTPException(403, "Troque a senha para continuar")
    return user


def get_user_qualquer_escopo(request: Request, token: str = Depends(oauth2), db: Session = Depends(get_db)):
    return _sessao(request, token, db)


def require_admin(user=Depends(get_current_user)):
    if not user.admin:
        raise HTTPException(403, "Acesso restrito ao administrador do sistema")
    return user
