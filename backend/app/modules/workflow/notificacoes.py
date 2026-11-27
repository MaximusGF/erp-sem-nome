"""Notificações ao usuário (ERP-0349): tarefa pendente, prazo vencido e documento decidido.

O aviso sempre fica no ERP (sino no topo da tela). E-mail só quando o SMTP estiver configurado
(SMTP_HOST etc.); falha de e-mail não derruba a operação de negócio.
"""
import logging
import smtplib
from datetime import datetime
from email.message import EmailMessage

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.config import settings
from app.modules.core.models import Usuario
from app.modules.seguranca.models import Perfil, UsuarioAcesso
from app.modules.workflow.models import Notificacao, PreferenciaNotificacao, TarefaWorkflow

log = logging.getLogger(__name__)


def _email(usuario: Usuario, titulo: str, mensagem: str) -> bool:
    if not settings.smtp_host:
        return False
    try:
        msg = EmailMessage()
        msg["Subject"], msg["From"], msg["To"] = f"[ERP] {titulo}", settings.smtp_remetente, usuario.email
        msg.set_content(mensagem)
        with smtplib.SMTP(settings.smtp_host, settings.smtp_porta, timeout=10) as smtp:
            if settings.smtp_tls:
                smtp.starttls()
            if settings.smtp_usuario:
                smtp.login(settings.smtp_usuario, settings.smtp_senha)
            smtp.send_message(msg)
        return True
    except (OSError, smtplib.SMTPException) as exc:
        log.warning("Falha ao enviar e-mail de notificação para %s: %s", usuario.email, exc)
        return False


def notificar(db: Session, usuario_id: int, tipo: str, titulo: str, mensagem: str, link: str | None = None,
              chave: str | None = None, severidade: str = "INFO", origem_tipo: str | None = None,
              origem_id: int | None = None) -> Notificacao | None:
    """Cria o aviso; com `chave`, não repete o mesmo aviso não lido para o mesmo usuário."""
    if chave and db.scalar(select(Notificacao.id).where(Notificacao.usuario_id == usuario_id,
                                                        Notificacao.chave == chave, Notificacao.lida_em.is_(None),
                                                        Notificacao.resolvida_em.is_(None))):
        return None
    usuario = db.get(Usuario, usuario_id)
    if usuario is None or not usuario.ativo:
        return None
    tipo = tipo.upper()
    severidade = {"CRITICO": "CRITICA", "ATENCAO": "AVISO"}.get(severidade, severidade)
    from app.modules.workflow.caixa import tipo_silenciado
    if severidade != "CRITICA" and tipo_silenciado(db, usuario_id, tipo, "SISTEMA"):
        return None
    resumo = bool(db.scalar(select(PreferenciaNotificacao.id).where(
        PreferenciaNotificacao.usuario_id == usuario_id, PreferenciaNotificacao.tipo == tipo,
        PreferenciaNotificacao.canal.in_(("EMAIL", "TODOS")), PreferenciaNotificacao.resumo.is_(True)).limit(1)))
    n = Notificacao(usuario_id=usuario_id, tipo=tipo, titulo=titulo[:150], mensagem=mensagem[:500], link=link,
                    criada_em=datetime.now(), chave=chave,
                    severidade=severidade, origem_tipo=origem_tipo, origem_id=origem_id)
    db.add(n)
    n.email_enviado = (not resumo and not tipo_silenciado(db, usuario_id, tipo, "EMAIL")) and _email(usuario, titulo, mensagem)
    db.flush()
    return n


def resolver_origem(db: Session, origem_tipo: str, origem_id: int, usuario_id: int | None = None) -> int:
    """V10 MEU-T11: encerra (resolvida_em) os avisos cuja origem foi resolvida; opcionalmente só os de um usuário."""
    st = select(Notificacao).where(Notificacao.origem_tipo == origem_tipo, Notificacao.origem_id == origem_id,
                                   Notificacao.resolvida_em.is_(None))
    if usuario_id:
        st = st.where(Notificacao.usuario_id == usuario_id)
    n = 0
    for x in db.scalars(st):
        x.resolvida_em = datetime.now()
        n += 1
    return n


def destinatarios_da_tarefa(db: Session, tarefa: TarefaWorkflow, coligada_id: int) -> list[int]:
    if tarefa.aprovador_id:
        return [tarefa.aprovador_id]
    if not tarefa.perfil_id:
        return []
    perfil = db.get(Perfil, tarefa.perfil_id)
    if perfil is None:
        return []
    ids = db.scalars(select(UsuarioAcesso.usuario_id).where(
        UsuarioAcesso.coligada_id == coligada_id,
        or_(UsuarioAcesso.perfil_id == perfil.id,
            and_(UsuarioAcesso.supervisor, UsuarioAcesso.sistema == perfil.sistema)))).all()
    return sorted(set(ids))


def avisar_tarefa(db: Session, tarefa: TarefaWorkflow, coligada_id: int, descricao: str, motivo: str = "") -> int:
    enviados = 0
    for uid in destinatarios_da_tarefa(db, tarefa, coligada_id):
        if notificar(db, uid, "TAREFA", f"Aprovação pendente: {descricao}"[:150],
                     f"Etapa {tarefa.sequencia} — {tarefa.descricao}. {motivo}".strip(), "/workflow/tarefas",
                     f"tarefa:{tarefa.id}", "AVISO", "TAREFA", tarefa.id):
            enviados += 1
    return enviados


def minhas(db: Session, usuario_id: int, somente_nao_lidas: bool = False, limite: int = 50) -> list[Notificacao]:
    st = select(Notificacao).where(Notificacao.usuario_id == usuario_id)
    if somente_nao_lidas:
        st = st.where(Notificacao.lida_em.is_(None))
    return list(db.scalars(st.order_by(Notificacao.id.desc()).limit(limite)))
