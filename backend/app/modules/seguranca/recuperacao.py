"""Recuperação de senha esquecida (claude-2).

Antes não havia caminho: quem esquecia a senha dependia de um administrador trocá-la pela tela de usuários.

Fluxo:
1. POST /api/auth/senha/esqueci {email} — resposta sempre igual, exista ou não a conta (sem enumeração). Com SMTP e
   URL_PUBLICA configurados, envia um link de uso único (token de 256 bits, válido por 30 minutos; só o SHA-256 fica
   no banco; o token vai no fragmento `#`, que o navegador não manda a servidor nenhum nem em Referer). Sem e-mail
   configurado, o pedido vira aviso para os administradores, que trocam a senha pela tela de usuários.
   O envio acontece depois da resposta, para o tempo não denunciar se a conta existe.
2. POST /api/auth/senha/redefinir {token, nova_senha} — política de senha e histórico, todas as sessões derrubadas,
   conta desbloqueada, demais links invalidados, aviso por e-mail. O MFA continua exigido no próximo login.
Limites: 5 pedidos por IP a cada 15 minutos e 3 por conta por hora; tokens errados contam como falha por IP.
"""
from __future__ import annotations

import hashlib
import logging
import secrets
import threading
import time
from collections import deque
from datetime import datetime, timedelta

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import DateTime, ForeignKey, String, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.config import settings
from app.database import Base, SessionLocal, get_db
from app.limite_login import ip_cliente
from app.modules.core.models import Usuario
from app.security import agora

log = logging.getLogger(__name__)
router = APIRouter(prefix="/auth/senha", tags=["Recuperação de senha"])

VALIDADE_MIN = 30
POR_CONTA_HORA = 3
MENSAGEM = ("Se o e-mail estiver cadastrado e ativo, você vai receber as instruções em alguns minutos. "
            "Se não chegar, confira o lixo eletrônico ou fale com o administrador do sistema.")


class SenhaRedefinicao(Base):
    __tablename__ = "seg_senha_redefinicoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    canal: Mapped[str] = mapped_column(String(14))  # EMAIL | ADMINISTRADOR
    criada_em: Mapped[datetime] = mapped_column(DateTime)
    expira_em: Mapped[datetime] = mapped_column(DateTime)
    usada_em: Mapped[datetime | None] = mapped_column(DateTime)
    ip: Mapped[str | None] = mapped_column(String(64))


class _Janela:
    """Contador simples por chave numa janela de tempo (memória do processo)."""

    def __init__(self, limite: int, janela: int) -> None:
        self.limite, self.janela, self._d, self._t = limite, janela, {}, threading.Lock()

    def estourou(self, chave: str | None) -> bool:
        agora_ = time.monotonic()
        with self._t:
            fila = self._d.setdefault(chave or "?", deque())
            while fila and agora_ - fila[0] > self.janela:
                fila.popleft()
            if len(fila) >= self.limite:
                return True
            fila.append(agora_)
            return False

    def zerar(self) -> None:
        with self._t:
            self._d.clear()


pedidos_por_ip = _Janela(5, 900)
falhas_por_ip = _Janela(10, 900)


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class PedidoIn(BaseModel):
    email: str = Field(min_length=3, max_length=160)


class RedefinirIn(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    nova_senha: str = Field(min_length=1, max_length=200)


def email_disponivel() -> bool:
    return bool(settings.smtp_host and settings.url_publica)


def _enviar_link(usuario_id: int, token: str) -> None:
    from app.modules.workflow.notificacoes import _email
    with SessionLocal() as db:
        u = db.get(Usuario, usuario_id)
        if u is None:
            return
        link = f"{settings.url_publica}/redefinir-senha#t={token}"
        _email(u, "Redefinição de senha",
               f"Olá, {u.nome.split(' ')[0]}.\n\nRecebemos um pedido para redefinir a sua senha do ERP. "
               f"Para criar uma senha nova, abra o link abaixo em até {VALIDADE_MIN} minutos:\n\n{link}\n\n"
               "O link vale uma única vez. Se não foi você quem pediu, ignore este e-mail: a sua senha continua a "
               "mesma. Por segurança, nunca repasse este link.")


def _avisar_administradores(usuario_id: int) -> None:
    from app.modules.workflow.notificacoes import notificar
    with SessionLocal() as db:
        u = db.get(Usuario, usuario_id)
        if u is None:
            return
        admins = db.scalars(select(Usuario.id).where(Usuario.admin, Usuario.ativo, Usuario.id != u.id))
        for aid in admins:
            notificar(db, aid, "SEGURANCA", f"Pedido de redefinição de senha: {u.nome}"[:150],
                      f"{u.nome} ({u.email}) informou que esqueceu a senha. Confirme a identidade da pessoa antes de "
                      "definir uma senha provisória em Usuários e acessos (ela será obrigada a trocá-la no login).",
                      "/seguranca/usuarios", chave=f"senha-esquecida-{u.id}", severidade="ALTA")
        db.commit()


def _confirmar_troca(usuario_id: int) -> None:
    from app.modules.workflow.notificacoes import _email
    with SessionLocal() as db:
        u = db.get(Usuario, usuario_id)
        if u is not None:
            _email(u, "Sua senha foi alterada",
                   f"Olá, {u.nome.split(' ')[0]}.\n\nA senha da sua conta no ERP acabou de ser redefinida pelo link "
                   "enviado a este e-mail. Se não foi você, fale imediatamente com o administrador do sistema.")


@router.post("/esqueci", status_code=202)
def esqueci(dados: PedidoIn, request: Request, tarefas: BackgroundTasks, db: Session = Depends(get_db)):
    ip = ip_cliente(request)
    if pedidos_por_ip.estourou(ip):
        raise HTTPException(429, "Muitos pedidos deste endereço. Tente de novo em alguns minutos.")
    email = dados.email.strip().lower()
    u = db.scalar(select(Usuario).where(Usuario.email == email))
    if u is not None and u.ativo:
        recentes = db.scalar(select(func.count()).select_from(SenhaRedefinicao).where(
            SenhaRedefinicao.usuario_id == u.id, SenhaRedefinicao.criada_em >= agora() - timedelta(hours=1))) or 0
        if recentes < POR_CONTA_HORA:
            for antigo in db.scalars(select(SenhaRedefinicao).where(SenhaRedefinicao.usuario_id == u.id,
                                                                    SenhaRedefinicao.usada_em.is_(None))):
                antigo.expira_em = min(antigo.expira_em, agora())  # só o link mais novo vale
            token = secrets.token_urlsafe(32)
            canal = "EMAIL" if email_disponivel() else "ADMINISTRADOR"
            db.add(SenhaRedefinicao(usuario_id=u.id, token_hash=_hash(token), canal=canal, criada_em=agora(),
                                    expira_em=agora() + timedelta(minutes=VALIDADE_MIN), ip=ip))
            db.commit()
            tarefas.add_task(_enviar_link if canal == "EMAIL" else _avisar_administradores,
                             *((u.id, token) if canal == "EMAIL" else (u.id,)))
    return {"mensagem": MENSAGEM, "por_email": email_disponivel()}


@router.post("/redefinir")
def redefinir(dados: RedefinirIn, request: Request, tarefas: BackgroundTasks, db: Session = Depends(get_db)):
    from app.modules.seguranca.models import Sessao
    from app.modules.seguranca import service as seg
    ip = ip_cliente(request)
    r = db.scalar(select(SenhaRedefinicao).where(SenhaRedefinicao.token_hash == _hash(dados.token.strip())))
    u = db.get(Usuario, r.usuario_id) if r else None
    if r is None or r.canal != "EMAIL" or r.usada_em is not None or r.expira_em <= agora() or u is None or not u.ativo:
        if falhas_por_ip.estourou(ip):
            raise HTTPException(429, "Muitas tentativas deste endereço. Tente de novo em alguns minutos.")
        raise HTTPException(400, "Este link é inválido, já foi usado ou expirou. Peça um novo em “Esqueci minha senha”.")
    seg.definir_senha(db, u, dados.nova_senha)  # política e histórico; erro vira 422 com a regra que faltou
    r.usada_em = agora()
    for outro in db.scalars(select(SenhaRedefinicao).where(SenhaRedefinicao.usuario_id == u.id,
                                                           SenhaRedefinicao.usada_em.is_(None))):
        outro.expira_em = min(outro.expira_em, agora())
    for s in db.scalars(select(Sessao).where(Sessao.usuario_id == u.id, Sessao.revogada.is_(False))):
        s.revogada = True
    u.tentativas_falhas, u.bloqueado_ate = 0, None
    db.commit()
    log.info("senha redefinida pelo link de recuperação: usuario=%s ip=%s", u.id, ip)
    tarefas.add_task(_confirmar_troca, u.id)
    return {"ok": True, "mensagem": "Senha alterada. Entre com a nova senha."}
