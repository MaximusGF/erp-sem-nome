"""Auditoria: log de requisições (middleware) e log de alterações de dados (evento do SQLAlchemy)."""
import json
import time
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import event, inspect
from sqlalchemy.orm import Session
from starlette.middleware.base import BaseHTTPMiddleware

from app.database import SessionLocal
from app.limite_login import ip_cliente
from app.security import agora

NAO_AUDITAR = {"auditoria", "auditoria_alteracoes", "sessoes", "senha_historico", "sequencias_documento",
               "kardex", "saldos_estoque", "integracao_execucoes",
               "seg_log_imutavel"}  # o livro encadeado já é a trilha; auditá-lo só duplicaria cada evento
CAMPOS_SENSIVEIS = {"senha_hash", "pfx_criptografado", "senha_criptografada", "chave_hash", "xml_nfe"}


def _valor(v) -> str | None:
    if v is None:
        return None
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    if isinstance(v, Decimal):
        return str(v)
    return str(v)[:1000]


def instalar_log_alteracoes() -> None:
    @event.listens_for(Session, "before_flush")
    def _antes(session: Session, _ctx, _instances):
        usuario_id = session.info.get("usuario_id")
        registros = []
        for obj, operacao in [(o, "INSERT") for o in session.new] + [(o, "UPDATE") for o in session.dirty] + \
                [(o, "DELETE") for o in session.deleted]:
            tabela = getattr(obj, "__tablename__", None)
            if not tabela or tabela in NAO_AUDITAR:
                continue
            estado = inspect(obj)
            if operacao == "UPDATE":
                for attr in estado.mapper.column_attrs:
                    hist = estado.attrs[attr.key].history
                    if hist.has_changes() and attr.key not in ("atualizado_em",):
                        antes = hist.deleted[0] if hist.deleted else None
                        depois = hist.added[0] if hist.added else None
                        if attr.key in CAMPOS_SENSIVEIS:
                            antes, depois = ("***" if antes else None), "***"
                        if _valor(antes) != _valor(depois):
                            registros.append((obj, tabela, operacao, attr.key, _valor(antes), _valor(depois)))
            else:
                registros.append((obj, tabela, operacao, None, None, None))
        if registros:
            session.info.setdefault("_auditoria_pendente", []).extend((r, usuario_id) for r in registros)

    @event.listens_for(Session, "after_flush")
    def _depois(session: Session, _ctx):
        from app.modules.seguranca.models import AuditoriaAlteracao
        pendentes = session.info.pop("_auditoria_pendente", [])
        if not pendentes:
            return
        momento = agora()
        linhas = []
        for (obj, tabela, operacao, campo, antes, depois), usuario_id in pendentes:
            ident = inspect(obj).identity
            linhas.append({"data_hora": momento, "usuario_id": usuario_id, "tabela": tabela,
                           "registro_id": ",".join(str(i) for i in ident) if ident else None,
                           "operacao": operacao, "campo": campo, "valor_anterior": antes, "valor_novo": depois})
        session.execute(AuditoriaAlteracao.__table__.insert(), linhas)


class AuditoriaMiddleware(BaseHTTPMiddleware):
    """Registra toda requisição que altera dados ou executa consultas/integrações."""

    async def dispatch(self, request, call_next):
        inicio = time.perf_counter()
        resposta = await call_next(request)
        caminho = request.url.path
        mutacao = request.method in ("POST", "PUT", "PATCH", "DELETE") and caminho != "/api/auth/login"
        sensivel = "/executar" in caminho or caminho.startswith("/api/cubos") or "/exportar" in caminho
        if caminho.startswith("/api") and (mutacao or sensivel):
            from app.modules.seguranca.models import Auditoria
            usuario_id = getattr(request.state, "usuario_id", None)
            with SessionLocal() as db:
                db.add(Auditoria(
                    data_hora=agora(), usuario_id=usuario_id, usuario_email=getattr(request.state, "usuario_email", None),
                    ip=ip_cliente(request), metodo=request.method,
                    rota=(caminho + (f"?{request.url.query}" if request.url.query else ""))[:250],
                    status=resposta.status_code, duracao_ms=int((time.perf_counter() - inicio) * 1000),
                    detalhe=json.dumps({"filial": request.headers.get("x-filial-id"),
                                        "coligada": request.headers.get("x-coligada-id")})))
                db.commit()
        return resposta
