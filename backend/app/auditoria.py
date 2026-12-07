"""Auditoria: log de requisições (middleware), erros inesperados, vigilância contra abuso e log de alterações de
dados (evento do SQLAlchemy)."""
import hashlib
import json
import logging
import secrets
import threading
import time
import traceback
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import event, inspect
from sqlalchemy.orm import Session
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app import vigilancia as vig
from app.config import settings
from app.database import SessionLocal
from app.limite_login import ip_cliente
from app.security import agora

log = logging.getLogger(__name__)
NAO_AUDITAR = {"auditoria", "auditoria_alteracoes", "sessoes", "senha_historico", "sequencias_documento",
               "kardex", "saldos_estoque", "integracao_execucoes",
               "seg_log_imutavel",  # o livro encadeado já é a trilha; auditá-lo só duplicaria cada evento
               "seg_erros"}  # o próprio registro de erro (claude-2 — 07/12/2026)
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


_FILA: list[dict] = []  # consultas (GET) gravadas em lote: uma inserção a cada DESCARGA_S ou DESCARGA_N linhas
_TRAVA = threading.Lock()
_ULTIMA_DESCARGA = [time.time()]
DESCARGA_S, DESCARGA_N = 3, 200
_AVISOS_ERRO: dict[str, float] = {}  # assinatura -> último aviso (um aviso por erro por hora em cada worker)


def descarregar() -> None:
    """Grava as consultas que estão na fila (também chamado pelos testes)."""
    from app.modules.seguranca.models import Auditoria
    with _TRAVA:
        linhas, _FILA[:] = list(_FILA), []
        _ULTIMA_DESCARGA[0] = time.time()
    if linhas:
        try:
            with SessionLocal() as db:
                db.execute(Auditoria.__table__.insert(), linhas)
                db.commit()
        except Exception:  # noqa: BLE001 — o log nunca derruba a requisição
            log.exception("Falha ao gravar %s linha(s) da auditoria de consultas", len(linhas))


def _linha(request, ip: str | None, status: int, inicio: float) -> dict:
    caminho = request.url.path
    return {"data_hora": agora(), "usuario_id": getattr(request.state, "usuario_id", None),
            "usuario_email": getattr(request.state, "usuario_email", None), "ip": ip, "metodo": request.method[:8],
            "rota": (caminho + (f"?{request.url.query}" if request.url.query else ""))[:250], "status": status,
            "duracao_ms": int((time.perf_counter() - inicio) * 1000),
            "detalhe": json.dumps({"filial": request.headers.get("x-filial-id"),
                                   "coligada": request.headers.get("x-coligada-id"),
                                   "agente": (request.headers.get("user-agent") or "")[:120]}, ensure_ascii=False)}


def _gravar(linha: dict, imediato: bool) -> None:
    if imediato:
        from app.modules.seguranca.models import Auditoria
        try:
            with SessionLocal() as db:
                db.execute(Auditoria.__table__.insert(), [linha])
                db.commit()
        except Exception:  # noqa: BLE001
            log.exception("Falha ao gravar a auditoria de %s", linha.get("rota"))
        return
    with _TRAVA:
        _FILA.append(linha)
        cheia = len(_FILA) >= DESCARGA_N or time.time() - _ULTIMA_DESCARGA[0] >= DESCARGA_S
    if cheia:
        descarregar()


def registrar_erro(request, exc: BaseException, ip: str | None) -> str:
    """Erro inesperado (500): grava o rastro em seg_erros e avisa os administradores (um aviso por erro por hora)."""
    from app.modules.seguranca.models import ErroSistema
    codigo = "E-" + secrets.token_hex(4).upper()
    rota_modelo = getattr(request.scope.get("route"), "path", None) or request.url.path
    quadros = traceback.extract_tb(exc.__traceback__)
    local = f"{quadros[-1].filename.rsplit('app', 1)[-1]}:{quadros[-1].lineno}" if quadros else ""
    tipo = f"{type(exc).__module__}.{type(exc).__name__}"[:120]
    assinatura = hashlib.sha256(f"{tipo}|{request.method}|{rota_modelo}|{local}".encode()).hexdigest()
    try:
        with SessionLocal() as db:
            db.add(ErroSistema(data_hora=agora(), codigo=codigo, assinatura=assinatura,
                               usuario_id=getattr(request.state, "usuario_id", None),
                               usuario_email=getattr(request.state, "usuario_email", None), ip=ip,
                               metodo=request.method[:8], rota=request.url.path[:250], tipo=tipo,
                               mensagem=str(exc)[:2000],
                               rastro="".join(traceback.format_exception(type(exc), exc, exc.__traceback__))[-12000:]))
            if time.time() - _AVISOS_ERRO.get(assinatura, 0) > 3600:
                _AVISOS_ERRO[assinatura] = time.time()
                from app.vigilancia import alertar_admins
                alertar_admins(db, f"Erro no sistema: {type(exc).__name__} em {request.method} {rota_modelo}",
                               f"Código {codigo}. {str(exc)[:200]} — veja o rastro em Segurança → Vigilância e logs.",
                               chave=f"ERRO:{assinatura[:40]}:{datetime.now():%Y%m%d%H}", severidade="AVISO")
            db.commit()
    except Exception:  # noqa: BLE001
        log.exception("Falha ao gravar o erro %s", codigo)
    return codigo


def _recusa(minutos: float) -> JSONResponse:
    m = max(1, round(minutos))
    return JSONResponse(status_code=429, headers={"Retry-After": str(int(m * 60))}, content={
        "detail": f"Muitas requisições deste endereço. Por segurança ele foi bloqueado; tente de novo em {m} min."})


class AuditoriaMiddleware(BaseHTTPMiddleware):
    """Registra TODA requisição à API (consultas, alterações, erros: quem, IP, rota, situação e tempo) e aplica a
    vigilância contra enxurrada e varredura (app/vigilancia.py). Alterações, consultas sensíveis e erros gravam na
    hora; as demais consultas em lote."""

    async def dispatch(self, request, call_next):
        caminho = request.url.path
        if not caminho.startswith("/api") or caminho in vig.IGNORAR:
            return await call_next(request)
        ip = ip_cliente(request)
        vigiar = settings.vigilancia_ativa and not vig.liberado(ip)
        inicio = time.perf_counter()
        if vigiar:
            vig.sincronizar()
            agora_ts = time.time()
            fim = vig.VIGIA.bloqueado(ip, agora_ts)
            if fim:
                return _recusa((fim - agora_ts) / 60)
            motivo = vig.VIGIA.registrar(ip, agora_ts)
            if vig.VIGIA.global_alto(agora_ts):
                vig.alerta_global(vig.VIGIA.no_segundo)
            if motivo:
                vig.registrar_bloqueio(ip, motivo, f"Mais de {settings.vigilancia_por_segundo} requisições por segundo ou "
                                                   f"{settings.vigilancia_por_minuto} por minuto")
                _gravar(_linha(request, ip, 429, inicio), imediato=True)
                return _recusa(settings.vigilancia_bloqueio_min)
        try:
            resposta = await call_next(request)
        except Exception as exc:
            request.state.erro_codigo = registrar_erro(request, exc, ip)
            _gravar(_linha(request, ip, 500, inicio), imediato=True)
            raise
        status = resposta.status_code
        if vigiar and status in (401, 403, 404) and vig.VIGIA.negada(ip, time.time()):
            vig.registrar_bloqueio(ip, "VARREDURA", f"Mais de {settings.vigilancia_varredura} respostas 401/403/404 "
                                                    "em 1 minuto (procura de rotas, registros ou senhas)")
        mutacao = request.method in ("POST", "PUT", "PATCH", "DELETE") and caminho != "/api/auth/login"
        sensivel = "/executar" in caminho or caminho.startswith("/api/cubos") or "/exportar" in caminho
        _gravar(_linha(request, ip, status, inicio), imediato=mutacao or sensivel or status >= 500)
        return resposta
