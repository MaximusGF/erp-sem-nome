"""Assinatura do contrato pelo portal do cliente (claude-2 — 14/12/2026).

Reaproveita a assinatura eletrônica do módulo Documentos: a equipe monta o envelope (arquivo do contrato, signatários,
prazo, fluxo) como já faz e o liga à venda; o cliente logado no portal vê o contrato e assina. A assinatura passa
pelas mesmas regras do envelope (prazo, ordem dos signatários, conferência do SHA-256 do arquivo e manifesto ao
concluir) e fica registrada com o método PORTAL, o IP e o navegador. O signatário é o do envelope com o e-mail da
conta do portal; com CPF cadastrado no envelope, o cliente confirma o CPF.
"""
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio, so_digitos
from app.modules.rastreio.models import ContratoPortal


def vincular(db: Session, f, envelope_id: int, usuario_id: int) -> ContratoPortal:
    from app.modules.documentos.models import Envelope, Signatario
    env = db.get(Envelope, envelope_id)
    if env is None or env.coligada_id != f.coligada_id:
        raise RegraNegocio("Envelope de assinatura não encontrado nesta empresa")
    if env.estado not in ("RASCUNHO", "EM_ASSINATURA", "CONCLUIDO"):
        raise RegraNegocio(f"Envelope {env.estado.lower()} não pode ser ligado")
    sigs = list(db.scalars(select(Signatario).where(Signatario.envelope_id == env.id)))
    if not any(s.canal == "LINK" for s in sigs):
        raise RegraNegocio("O envelope precisa ter o cliente como signatário externo (com o e-mail da conta do portal)")
    x = db.scalar(select(ContratoPortal).where(ContratoPortal.formalizacao_id == f.id, ContratoPortal.envelope_id == env.id))
    if x is None:
        x = ContratoPortal(formalizacao_id=f.id, envelope_id=env.id, vinculado_por_id=usuario_id, vinculado_em=datetime.now())
        db.add(x)
        db.flush()
    return x


def _envelope(db: Session, f):
    from app.modules.documentos.models import Envelope
    x = db.scalar(select(ContratoPortal).where(ContratoPortal.formalizacao_id == f.id).order_by(ContratoPortal.id.desc()).limit(1))
    return (x, db.get(Envelope, x.envelope_id)) if x else (None, None)


def _signatario(db: Session, env, ctx):
    from app.modules.documentos.models import Signatario
    emails = {ctx.conta.email.lower()} | ({ctx.parceiro.email.lower()} if getattr(ctx.parceiro, "email", None) else set())
    return db.scalar(select(Signatario).where(Signatario.envelope_id == env.id, Signatario.canal == "LINK",
                                              Signatario.email.in_(emails)).order_by(Signatario.ordem).limit(1))


def visao(db: Session, ctx, f) -> dict | None:
    from app.modules.documentos import assinaturas
    _, env = _envelope(db, f)
    if env is None or env.estado == "RASCUNHO":
        return None
    sig = _signatario(db, env, ctx)
    todos = assinaturas.signatarios(db, env)
    pode = bool(sig and env.estado == "EM_ASSINATURA" and sig.estado == "PENDENTE" and assinaturas.liberado(db, env, sig))
    return {"titulo": env.titulo, "arquivo": env.nome_arquivo, "prazo": env.prazo, "estado": env.estado,
            "codigo_verificacao": env.codigo_verificacao if env.estado == "CONCLUIDO" else None,
            "sou_signatario": sig is not None, "minha_situacao": sig.estado if sig else None, "pede_cpf": bool(sig and sig.cpf),
            "pode_assinar": pode, "aguardando_outros": bool(sig and sig.estado == "PENDENTE" and not pode
                                                             and env.estado == "EM_ASSINATURA"),
            "signatarios": [{"nome": s.nome, "papel": s.papel, "estado": s.estado, "data": s.data} for s in todos]}


def documento(db: Session, ctx, f) -> tuple[str, bytes]:
    from app.modules.documentos import assinaturas
    _, env = _envelope(db, f)
    if env is None or env.estado == "RASCUNHO" or _signatario(db, env, ctx) is None:
        raise LookupError("Contrato não encontrado")
    return env.nome_arquivo, assinaturas._conferir_integridade(db, env)


def assinar(db: Session, ctx, f, *, nome: str, cpf: str | None, aceite: bool, ip: str | None, user_agent: str | None):
    from app.modules.documentos import assinaturas
    from app.modules.formalizacao.service import abrir_pendencia
    from app.modules.workflow.notificacoes import notificar
    x, env = _envelope(db, f)
    sig = _signatario(db, env, ctx) if env else None
    if sig is None:
        raise RegraNegocio("Não há contrato para você assinar neste pedido")
    if " ".join((nome or "").split()).lower() != " ".join(sig.nome.split()).lower():
        raise RegraNegocio("Digite o seu nome completo como está no contrato")
    if sig.cpf and so_digitos(cpf or "") != sig.cpf:
        raise RegraNegocio("O CPF não confere com o do contrato")
    if not aceite:
        raise RegraNegocio("Confirme que leu o contrato e concorda em assiná-lo eletronicamente")
    assinaturas._registrar(db, env, sig, "PORTAL", ip, user_agent)
    if env.estado == "CONCLUIDO" and not x.avisado_conclusao:
        x.avisado_conclusao = True
        abrir_pendencia(db, f, "COMERCIAL", "CONTRATO_ASSINADO_PORTAL",
                        f"Contrato assinado por todos pelo portal (envelope {env.id}, código {env.codigo_verificacao})",
                        "Registrar a assinatura na formalização", criticidade="ALTA")
    notificar(db, f.vendedor_id, "COMERCIAL", f"Cliente assinou o contrato da venda {f.numero}",
              f"{sig.nome} assinou pelo portal" + (" — todas as assinaturas concluídas" if env.estado == "CONCLUIDO" else ""),
              link=f"/comercial/formalizacoes/{f.id}", severidade="INFO", origem_tipo="FORMALIZACAO", origem_id=f.id)
    db.flush()
    return sig
