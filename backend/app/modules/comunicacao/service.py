"""Regras do chat interno: menções por e-mail, acesso restrito a quem foi mencionado e saída com motivo."""
import re
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.comunicacao.models import ENTRADA, MENSAGEM, SAIDA, Conversa, MensagemChat, ParticipanteChat
from app.modules.core.models import Usuario
from app.modules.seguranca.service import coligadas_permitidas, permissoes
from app.modules.workflow.notificacoes import notificar

RECURSO = "CHAT_INTERNO"
RECURSO_ENGENHARIA = "ENG_CONVERSAS"  # quem trabalha na engenharia conversa nos contratos
LIMITE_TEXTO = 2000
LIMITE_MENSAGENS = 200
# @ seguido de um e-mail completo: @maria.souza@empresa.com.br
MENCAO = re.compile(r"(?<![\w.@])@([\w.+-]+@[\w-]+(?:\.[\w-]+)+)")


def emails_mencionados(texto: str) -> list[str]:
    vistos: list[str] = []
    for email in MENCAO.findall(texto):
        email = email.rstrip(".").lower()
        if email not in vistos:
            vistos.append(email)
    return vistos


def _pode_usar_chat(db: Session, usuario: Usuario) -> bool:
    if usuario.admin:
        return True
    for c in coligadas_permitidas(db, usuario):
        perms = permissoes(db, usuario, c.id)[0]
        if "consultar" in perms.get(RECURSO, set()) or "consultar" in perms.get(RECURSO_ENGENHARIA, set()):
            return True
    return False


def _resolver(db: Session, emails: list[str], autor: Usuario) -> list[Usuario]:
    usuarios = []
    for email in emails:
        u = db.scalar(select(Usuario).where(func.lower(Usuario.email) == email))
        if u is None or not u.ativo:
            raise RegraNegocio(f"@{email} não é um usuário ativo do sistema")
        if not _pode_usar_chat(db, u):
            raise RegraNegocio(f"@{email} não tem acesso ao chat interno")
        if u.id != autor.id:
            usuarios.append(u)
    return usuarios


def participante(db: Session, conversa_id: int, usuario_id: int) -> ParticipanteChat | None:
    return db.scalar(select(ParticipanteChat).where(ParticipanteChat.conversa_id == conversa_id,
                                                    ParticipanteChat.usuario_id == usuario_id))


def exigir_participante(db: Session, conversa: Conversa, usuario: Usuario) -> ParticipanteChat:
    p = participante(db, conversa.id, usuario.id)
    if p is None or p.saiu_em is not None:
        raise PermissionError("Você não participa desta conversa: só quem foi mencionado tem acesso")
    return p


def _incluir(db: Session, conversa: Conversa, usuario: Usuario, autor: Usuario) -> bool:
    """Coloca o mencionado na conversa (ou de volta, se tinha saído). True se entrou agora."""
    p = participante(db, conversa.id, usuario.id)
    agora = datetime.now()
    if p is None:
        db.add(ParticipanteChat(conversa_id=conversa.id, usuario_id=usuario.id, entrou_em=agora,
                                adicionado_por_id=autor.id))
    elif p.saiu_em is not None:
        p.saiu_em, p.motivo_saida, p.entrou_em, p.adicionado_por_id = None, None, agora, autor.id
    else:
        return False
    db.add(MensagemChat(conversa_id=conversa.id, autor_id=autor.id, tipo=ENTRADA,
                        texto=f"{usuario.nome} foi mencionado e entrou na conversa", criada_em=agora))
    return True


def _publicar(db: Session, conversa: Conversa, autor: Usuario, texto: str) -> MensagemChat:
    if len(texto) > LIMITE_TEXTO:
        raise RegraNegocio(f"Mensagem acima de {LIMITE_TEXTO} caracteres")
    mencionados = _resolver(db, emails_mencionados(texto), autor)
    agora = datetime.now()
    for u in mencionados:
        _incluir(db, conversa, u, autor)
    m = MensagemChat(conversa_id=conversa.id, autor_id=autor.id, tipo=MENSAGEM, texto=texto,
                     mencoes=",".join(u.email.lower() for u in mencionados) or None, criada_em=agora)
    db.add(m)
    conversa.ultima_mensagem_em = agora
    db.flush()
    for u in mencionados:  # o aviso vai só para quem foi mencionado nesta mensagem
        notificar(db, u.id, "CHAT", f"{autor.nome} mencionou você: {conversa.titulo}",
                  texto[:500], link=f"/chat?conversa={conversa.id}")
    return m


def criar_conversa(db: Session, autor: Usuario, titulo: str, texto: str, dossie_id: int | None = None,
                   eng_contrato_id: int | None = None) -> Conversa:
    if not _resolver(db, emails_mencionados(texto), autor):
        raise RegraNegocio("Mencione ao menos um participante com @email (ex.: @maria@empresa.com.br)")
    agora = datetime.now()
    c = Conversa(titulo=titulo, dossie_id=dossie_id, eng_contrato_id=eng_contrato_id, criada_por_id=autor.id,
                 criada_em=agora,
                 ultima_mensagem_em=agora)
    db.add(c)
    db.flush()
    db.add(ParticipanteChat(conversa_id=c.id, usuario_id=autor.id, entrou_em=agora))
    db.flush()
    _publicar(db, c, autor, texto)
    return c


def enviar(db: Session, conversa: Conversa, autor: Usuario, texto: str) -> MensagemChat:
    exigir_participante(db, conversa, autor)
    return _publicar(db, conversa, autor, texto)


def sair(db: Session, conversa: Conversa, usuario: Usuario, motivo: str) -> None:
    p = exigir_participante(db, conversa, usuario)
    motivo = motivo.strip()
    if len(motivo) < 5:
        raise RegraNegocio("Informe o motivo da saída (mínimo 5 caracteres)")
    agora = datetime.now()
    p.saiu_em, p.motivo_saida = agora, motivo
    db.add(MensagemChat(conversa_id=conversa.id, autor_id=usuario.id, tipo=SAIDA,
                        texto=f"{usuario.nome} saiu da conversa. Motivo: {motivo}", criada_em=agora))
    conversa.ultima_mensagem_em = agora
    db.flush()


def minhas(db: Session, usuario: Usuario) -> list[dict]:
    saida = []
    stmt = (select(Conversa, ParticipanteChat).join(ParticipanteChat, ParticipanteChat.conversa_id == Conversa.id)
            .where(ParticipanteChat.usuario_id == usuario.id, ParticipanteChat.saiu_em.is_(None))
            .order_by(Conversa.ultima_mensagem_em.desc()))
    for c, p in db.execute(stmt):
        ultima = db.scalar(select(MensagemChat).where(MensagemChat.conversa_id == c.id)
                           .order_by(MensagemChat.id.desc()).limit(1))
        nao_lidas = db.scalar(select(func.count(MensagemChat.id)).where(
            MensagemChat.conversa_id == c.id, MensagemChat.id > (p.lido_ate_id or 0),
            MensagemChat.autor_id != usuario.id))
        ativos = db.scalar(select(func.count(ParticipanteChat.id)).where(
            ParticipanteChat.conversa_id == c.id, ParticipanteChat.saiu_em.is_(None)))
        saida.append({"id": c.id, "titulo": c.titulo, "dossie_id": c.dossie_id, "eng_contrato_id": c.eng_contrato_id,
                      "ultima_mensagem_em": c.ultima_mensagem_em, "participantes": ativos,
                      "ultima": ultima.texto[:120] if ultima else None, "nao_lidas": nao_lidas})
    return saida


def mensagens(db: Session, conversa: Conversa, usuario: Usuario) -> list[dict]:
    p = exigir_participante(db, conversa, usuario)
    lista = list(reversed(list(db.scalars(select(MensagemChat).where(MensagemChat.conversa_id == conversa.id)
                                          .order_by(MensagemChat.id.desc()).limit(LIMITE_MENSAGENS)))))
    if lista:
        p.lido_ate_id = lista[-1].id
    nomes = {u.id: u.nome for u in db.scalars(select(Usuario).where(
        Usuario.id.in_({m.autor_id for m in lista})))} if lista else {}
    return [{"id": m.id, "tipo": m.tipo, "autor_id": m.autor_id, "autor": nomes.get(m.autor_id),
             "texto": m.texto, "mencoes": m.mencoes.split(",") if m.mencoes else [],
             "criada_em": m.criada_em} for m in lista]


def participantes(db: Session, conversa: Conversa, usuario: Usuario) -> list[dict]:
    exigir_participante(db, conversa, usuario)
    saida = []
    for p in db.scalars(select(ParticipanteChat).where(ParticipanteChat.conversa_id == conversa.id)
                        .order_by(ParticipanteChat.entrou_em)):
        u = db.get(Usuario, p.usuario_id)
        saida.append({"usuario_id": p.usuario_id, "nome": u.nome, "email": u.email, "entrou_em": p.entrou_em,
                      "ativo": p.saiu_em is None, "saiu_em": p.saiu_em, "motivo_saida": p.motivo_saida})
    return saida


def incluir_participante(db: Session, conversa: Conversa, autor: Usuario, email: str) -> None:
    """Inclusão explícita (além da menção): o incluído recebe aviso e passa a ver a conversa."""
    exigir_participante(db, conversa, autor)
    alvo = _resolver(db, [email.strip().lower()], autor)
    if not alvo:
        raise RegraNegocio("Você já participa desta conversa")
    if _incluir(db, conversa, alvo[0], autor):
        conversa.ultima_mensagem_em = datetime.now()
        db.flush()
        notificar(db, alvo[0].id, "CHAT", f"{autor.nome} incluiu você: {conversa.titulo}",
                  f"Você foi incluído na conversa {conversa.titulo}", link=f"/chat?conversa={conversa.id}")
