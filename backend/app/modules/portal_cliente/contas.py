"""Contas externas dos portais: convite, ativação, login, sessão, bloqueio e redefinição.

A sessão usa o JWT de `app.security` (`emitir_token`/`ler_token`) com escopo `PORTAL_CLIENTE` ou `PORTAL_FORNECEDOR`.
As rotas internas recusam esses escopos (`security._sessao`); as rotas de cada portal só aceitam o próprio escopo e
uma sessão viva em `ptl_sessoes`. Tudo o que o portal devolve é filtrado pelo parceiro da conta (`ContextoPortal`).
"""
import hashlib
import secrets
from dataclasses import dataclass
from datetime import timedelta

from fastapi import Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.cadastros.models import Parceiro
from app.modules.core.models import Coligada, Filial
from app.modules.portal_cliente.models import ContaPortal, SessaoPortal
from app.modules.seguranca import service as seg
from app.security import ERRO_SESSAO, agora, emitir_token, hash_password, ler_token, verify_password

ESCOPO = {"CLIENTE": "PORTAL_CLIENTE", "FORNECEDOR": "PORTAL_FORNECEDOR"}
CONVITE_DIAS = 7
MSG_LOGIN = "E-mail ou senha inválidos, ou acesso não liberado"

oauth2_portal = OAuth2PasswordBearer(tokenUrl="/api/portal-cliente/auth/login", scheme_name="PortalExterno")


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _novo_convite(conta: ContaPortal) -> str:
    token = secrets.token_urlsafe(32)
    conta.convite_hash, conta.convite_expira = _hash(token), agora() + timedelta(days=CONVITE_DIAS)
    return token


def link_convite(conta: ContaPortal, token: str) -> str:
    return f"/portal-{conta.tipo.lower()}/ativar?token={token}"


# ---- administração (rotas internas) ----------------------------------------------------------

def validar_parceiro(db: Session, tipo: str, parceiro_id: int, coligada_id: int) -> Parceiro:
    p = db.get(Parceiro, parceiro_id)
    if p is None or p.coligada_id not in (None, coligada_id):
        raise RegraNegocio("Parceiro não encontrado nesta coligada")
    if not p.ativo:
        raise RegraNegocio("Parceiro inativo não recebe acesso ao portal")
    if tipo == "CLIENTE" and not p.eh_cliente:
        raise RegraNegocio("O parceiro não é cliente")
    if tipo == "FORNECEDOR" and not p.eh_fornecedor:
        raise RegraNegocio("O parceiro não é fornecedor")
    return p


def validar_filial(db: Session, filial_id: int, coligada_id: int) -> Filial:
    f = db.get(Filial, filial_id)
    if f is None or f.coligada_id != coligada_id:
        raise RegraNegocio("Filial não pertence à coligada")
    return f


def criar_conta(db: Session, conta: ContaPortal, usuario_id: int | None) -> str:
    """Grava a conta como CONVIDADO e devolve o token do convite (mostrado uma vez; só o hash fica salvo)."""
    conta.email = conta.email.strip().lower()
    validar_parceiro(db, conta.tipo, conta.parceiro_id, conta.coligada_id)
    validar_filial(db, conta.filial_id, conta.coligada_id)
    if db.scalar(select(ContaPortal.id).where(ContaPortal.tipo == conta.tipo, ContaPortal.email == conta.email)):
        raise RegraNegocio(f"Já existe conta de {conta.tipo.lower()} com o e-mail {conta.email}")
    conta.status, conta.convidado_por = "CONVIDADO", usuario_id
    token = _novo_convite(conta)
    db.add(conta)
    db.flush()
    return token


def revogar_sessoes(db: Session, conta: ContaPortal) -> int:
    n = 0
    for s in db.scalars(select(SessaoPortal).where(SessaoPortal.conta_id == conta.id, SessaoPortal.revogada.is_(False))):
        s.revogada, n = True, n + 1
    return n


def bloquear(db: Session, conta: ContaPortal, motivo: str) -> ContaPortal:
    if conta.status == "BLOQUEADO":
        raise RegraNegocio("Conta já bloqueada")
    conta.status, conta.motivo_bloqueio = "BLOQUEADO", motivo
    revogar_sessoes(db, conta)
    db.flush()
    return conta


def desbloquear(db: Session, conta: ContaPortal) -> ContaPortal:
    if conta.status != "BLOQUEADO" and not conta.bloqueado_ate:
        raise RegraNegocio("Conta não está bloqueada")
    conta.status = "ATIVO" if conta.senha_hash else "CONVIDADO"
    conta.motivo_bloqueio, conta.bloqueado_ate, conta.tentativas_falhas = None, None, 0
    db.flush()
    return conta


def redefinir(db: Session, conta: ContaPortal) -> str:
    """Apaga a senha, derruba as sessões e emite novo convite (o parceiro define outra senha pelo link)."""
    if conta.status == "BLOQUEADO":
        raise RegraNegocio("Desbloqueie a conta antes de redefinir o acesso")
    conta.senha_hash, conta.status, conta.tentativas_falhas, conta.bloqueado_ate = None, "CONVIDADO", 0, None
    revogar_sessoes(db, conta)
    token = _novo_convite(conta)
    db.flush()
    return token


# ---- acesso externo ---------------------------------------------------------------------------

def ativar(db: Session, tipo: str, token: str, senha: str, aceito_termos: bool) -> ContaPortal:
    conta = db.scalar(select(ContaPortal).where(ContaPortal.tipo == tipo, ContaPortal.convite_hash == _hash(token)))
    if conta is None or conta.status != "CONVIDADO" or not conta.convite_expira or conta.convite_expira < agora():
        raise RegraNegocio("Convite inválido ou expirado: peça um novo à empresa")
    if not aceito_termos:
        raise RegraNegocio("É preciso aceitar os termos de uso do portal")
    seg.validar_senha(db, None, senha, conta.nome, conta.email)
    conta.senha_hash, conta.status = hash_password(senha), "ATIVO"
    conta.convite_hash, conta.convite_expira, conta.termos_aceitos_em = None, None, agora()
    db.flush()
    return conta


def login(db: Session, tipo: str, email: str, senha: str, ip: str | None) -> dict:
    from app.limite_login import limitador  # claude-1 — produção: limite de falhas por IP
    limitador.verificar(ip)
    conta = db.scalar(select(ContaPortal).where(ContaPortal.tipo == tipo, ContaPortal.email == email.strip().lower()))
    if conta is None or conta.status != "ATIVO" or (conta.bloqueado_ate and conta.bloqueado_ate > agora()):
        limitador.registrar_falha(ip)
        raise HTTPException(401, MSG_LOGIN)
    if not verify_password(senha, conta.senha_hash or ""):
        p = seg.politica(db)
        conta.tentativas_falhas += 1
        if p.tentativas and conta.tentativas_falhas >= p.tentativas:
            conta.bloqueado_ate, conta.tentativas_falhas = agora() + timedelta(minutes=p.bloqueio_minutos), 0
        db.commit()
        limitador.registrar_falha(ip)
        raise HTTPException(401, MSG_LOGIN)
    parceiro = db.get(Parceiro, conta.parceiro_id)
    if parceiro is None or not parceiro.ativo:
        limitador.registrar_falha(ip)
        raise HTTPException(401, MSG_LOGIN)
    conta.tentativas_falhas, conta.bloqueado_ate, conta.ultimo_acesso = 0, None, agora()
    escopo, inicio = ESCOPO[tipo], agora()
    jti = secrets.token_urlsafe(24)
    expira = inicio + timedelta(minutes=seg.politica(db).sessao_minutos)
    db.add(SessaoPortal(jti=jti, conta_id=conta.id, escopo=escopo, criada_em=inicio, expira_em=expira,
                        ultimo_uso=inicio, ip=ip))
    db.flush()
    return {"access_token": emitir_token(conta.id, jti, escopo, expira), "token_type": "bearer",
            "conta": {"id": conta.id, "nome": conta.nome, "email": conta.email, "parceiro": parceiro.nome}}


@dataclass
class ContextoPortal:
    conta: ContaPortal
    sessao: SessaoPortal
    parceiro: Parceiro
    coligada: Coligada
    filial: Filial

    @property
    def filiais_ids(self) -> list[int]:
        """Filiais da empresa vendedora/contratante: o parceiro vê os documentos dele em qualquer uma delas."""
        from sqlalchemy.orm import object_session
        db = object_session(self.conta)
        return list(db.scalars(select(Filial.id).where(Filial.coligada_id == self.coligada.id)))


def exigir_portal(tipo: str):
    """Dependência das rotas do portal: só o escopo do próprio portal e uma sessão viva da conta ativa."""
    escopo = ESCOPO[tipo]

    def dep(request: Request, token: str = Depends(oauth2_portal), db: Session = Depends(get_db)) -> ContextoPortal:
        dados = ler_token(token)
        if dados.get("esc") != escopo:
            raise HTTPException(403, "Credencial sem acesso a este portal")
        sessao = db.scalar(select(SessaoPortal).where(SessaoPortal.jti == dados["jti"]))
        if (sessao is None or sessao.revogada or sessao.escopo != escopo or sessao.conta_id != int(dados["sub"])
                or sessao.expira_em < agora()):
            raise ERRO_SESSAO
        inatividade = seg.politica(db).inatividade_minutos
        if inatividade and agora() - sessao.ultimo_uso > timedelta(minutes=inatividade):
            sessao.revogada = True
            db.commit()
            raise HTTPException(401, "Sessão encerrada por inatividade", headers={"WWW-Authenticate": "Bearer"})
        conta = db.get(ContaPortal, sessao.conta_id)
        parceiro = db.get(Parceiro, conta.parceiro_id) if conta else None
        if conta is None or conta.status != "ATIVO" or conta.tipo != tipo or parceiro is None or not parceiro.ativo:
            raise ERRO_SESSAO
        if agora() - sessao.ultimo_uso > timedelta(seconds=30):
            sessao.ultimo_uso = conta.ultimo_acesso = agora()
            db.commit()
        request.state.usuario_email = f"portal-{tipo.lower()}:{conta.email}"  # trilha de auditoria
        db.info["usuario_id"] = None
        db.info["conta_portal_id"] = conta.id
        return ContextoPortal(conta, sessao, parceiro, db.get(Coligada, conta.coligada_id), db.get(Filial, conta.filial_id))
    return dep


def visao_conta(db: Session, c: ContaPortal) -> dict:
    p = db.get(Parceiro, c.parceiro_id)
    return {"id": c.id, "tipo": c.tipo, "parceiro_id": c.parceiro_id, "parceiro": p.nome if p else None,
            "cpf_cnpj": p.cpf_cnpj if p else None, "coligada_id": c.coligada_id, "filial_id": c.filial_id,
            "nome": c.nome, "email": c.email, "status": c.status, "motivo_bloqueio": c.motivo_bloqueio,
            "bloqueado_ate": c.bloqueado_ate, "ultimo_acesso": c.ultimo_acesso, "convite_expira": c.convite_expira,
            "termos_aceitos_em": c.termos_aceitos_em, "criado_em": c.criado_em}
