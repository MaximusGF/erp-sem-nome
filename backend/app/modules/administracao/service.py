"""Regras da administração técnica. Levantam RegraNegocio (422), dão flush e nunca fazem commit."""
import hashlib
import json
import logging
import os
import platform
import random
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import time
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from sqlalchemy import func, inspect, select, text
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.config import settings
from app.database import Base, engine
from app.modules.administracao.models import (
    AlvoFeature, Configuracao, ExecucaoBackup, Extensao, FeatureFlag, Fila, IncidenteTI, LimiteAlerta, Manutencao,
    MetricaBanco, PlanoBackup, Restauracao, TarefaAgendada, ValorConfiguracao, VersaoConfiguracao,
)

log = logging.getLogger(__name__)
INICIO_PROCESSO = datetime.now()
TIPOS_CONFIG = ("TEXTO", "INTEIRO", "DECIMAL", "BOOLEANO", "LISTA", "JSON")


def versao_aplicacao() -> str:
    from app.main import app
    return app.version


def manutencao_ativa(db: Session) -> Manutencao | None:
    m = db.get(Manutencao, 1)
    if m is None or not m.ativo:
        return None
    if m.fim_previsto and m.fim_previsto < datetime.now() - timedelta(hours=12):
        return m  # janela estourada continua valendo até alguém desligar; o painel alerta
    return m


# ---- cron (5 campos: minuto hora dia mês dia-da-semana) ---------------------------------------------------

LIMITES_CRON = ((0, 59), (0, 23), (1, 31), (1, 12), (0, 6))


def _campo_cron(parte: str, minimo: int, maximo: int) -> set[int]:
    valores: set[int] = set()
    for item in parte.split(","):
        passo = 1
        if "/" in item:
            item, p = item.split("/", 1)
            if not p.isdigit() or int(p) < 1:
                raise RegraNegocio(f"Cron: passo inválido em '{parte}'")
            passo = int(p)
        if item == "*":
            ini, fim = minimo, maximo
        elif "-" in item:
            a, b = item.split("-", 1)
            if not (a.isdigit() and b.isdigit()):
                raise RegraNegocio(f"Cron: intervalo inválido em '{parte}'")
            ini, fim = int(a), int(b)
        elif item.isdigit():
            ini = fim = int(item)
            if passo > 1:
                fim = maximo
        else:
            raise RegraNegocio(f"Cron: valor inválido '{item}'")
        if ini < minimo or fim > maximo or ini > fim:
            raise RegraNegocio(f"Cron: '{parte}' fora do intervalo {minimo}-{maximo}")
        valores.update(range(ini, fim + 1, passo))
    return valores


def interpretar_cron(expr: str) -> list[set[int]]:
    partes = (expr or "").split()
    if len(partes) != 5:
        raise RegraNegocio("Cron deve ter 5 campos: minuto hora dia mês dia-da-semana (ex.: */15 * * * *)")
    campos = [_campo_cron(p, *(LIMITES_CRON[i] if i < 4 else (0, 7))) for i, p in enumerate(partes)]
    if 7 in campos[4]:  # 7 também é domingo
        campos[4] = (campos[4] - {7}) | {0}
    return campos


def proxima_execucao(expr: str, depois: datetime | None = None) -> datetime | None:
    minutos, horas, dias, meses, semana = interpretar_cron(expr)
    partes = expr.split()
    dom_restrito, dow_restrito = partes[2] != "*", partes[4] != "*"
    base = (depois or datetime.now()).replace(second=0, microsecond=0) + timedelta(minutes=1)
    for d in range(0, 400):
        dia = (base + timedelta(days=d)).date()
        if dia.month not in meses:
            continue
        dow = (dia.weekday() + 1) % 7  # cron: 0 = domingo
        ok_dom, ok_dow = dia.day in dias, dow in semana
        if dom_restrito and dow_restrito:
            if not (ok_dom or ok_dow):
                continue
        elif not (ok_dom and ok_dow):
            continue
        for h in sorted(horas):
            for m in sorted(minutos):
                momento = datetime(dia.year, dia.month, dia.day, h, m)
                if momento >= base:
                    return momento
    return None


# ---- execuções de rotinas ------------------------------------------------------------------------------

_SENSIVEL = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "<email>"),
    (re.compile(r"(?i)(senha|password|token|secret|segredo|api[_-]?key)\s*[=:]\s*\S+"), r"\1=<oculto>"),
    (re.compile(r"(?i)bearer\s+[\w.\-]+"), "Bearer <oculto>"),
    (re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b"), "<cpf>"),
    (re.compile(r"postgres(?:ql)?(?:\+\w+)?://[^@\s]+@"), "postgresql://<credenciais>@"),
]


def sanitizar(texto: str | None) -> str | None:
    if texto is None:
        return None
    for padrao, troca in _SENSIVEL:
        texto = padrao.sub(troca, texto)
    return texto


def itens_da_execucao(resultado: str | None) -> tuple[int, int]:
    """Itens processados e rejeitados a partir do texto devolvido pela rotina ("3 etapa(s)", "2 erro(s)")."""
    if not resultado:
        return 0, 0
    numeros = [int(n) for n in re.findall(r"(\d+)\s+(?!erro)", resultado)]
    erros = sum(int(n) for n in re.findall(r"(\d+)\s+(?:erro|falha)", resultado, re.I))
    erros += sum(int(n) for n in re.findall(r"'falhas':\s*(\d+)", resultado))
    return (sum(numeros), erros)


def execucao_em_andamento(db: Session, rotina: str, tempo_maximo: int) -> bool:
    from app.modules.workflow.models import ExecucaoRotina
    limite = datetime.now() - timedelta(seconds=tempo_maximo)
    return bool(db.scalar(select(ExecucaoRotina.id).where(ExecucaoRotina.rotina == rotina, ExecucaoRotina.fim.is_(None),
                                                          ExecucaoRotina.inicio >= limite)))


def tarefa_da_rotina(db: Session, nome: str) -> TarefaAgendada:
    from app import agendador
    if nome not in agendador.ROTINAS:
        raise RegraNegocio(f"Rotina {nome} não existe no agendador")
    t = db.scalars(select(TarefaAgendada).where(TarefaAgendada.nome_job == nome)).first()
    if t is None:
        t = TarefaAgendada(nome_job=nome)
        db.add(t)
        db.flush()
    return t


# ---- saúde e banco ------------------------------------------------------------------------------------------

def _percentil(valores: list[int], p: float) -> int:
    if not valores:
        return 0
    valores = sorted(valores)
    return valores[min(len(valores) - 1, int(round(p * (len(valores) - 1))))]


def estatisticas_requisicoes(db: Session, horas: int = 24) -> dict:
    from app.modules.seguranca.models import Auditoria
    from app.security import agora
    desde = agora() - timedelta(hours=horas)
    linhas = db.execute(select(Auditoria.duracao_ms, Auditoria.status).where(
        Auditoria.data_hora >= desde, Auditoria.metodo != "LOGIN")).all()
    total = len(linhas)
    erros = sum(1 for _, s in linhas if s >= 500)
    return {"requisicoes": total, "erros_5xx": erros, "taxa_erro": round(100 * erros / total, 2) if total else 0.0,
            "latencia_p95": _percentil([d for d, _ in linhas], 0.95),
            "latencia_media": round(sum(d for d, _ in linhas) / total, 1) if total else 0.0}


def tamanho_banco(db: Session) -> int:
    dialeto = db.bind.dialect.name
    if dialeto == "postgresql":
        return int(db.scalar(text("SELECT pg_database_size(current_database())")) or 0)
    if dialeto == "sqlite":
        return int(db.scalar(text("PRAGMA page_count")) or 0) * int(db.scalar(text("PRAGMA page_size")) or 0)
    return 0


def conexoes_ativas(db: Session) -> int:
    if db.bind.dialect.name == "postgresql":
        return int(db.scalar(text("SELECT count(*) FROM pg_stat_activity WHERE datname = current_database()")) or 0)
    return int(getattr(engine.pool, "checkedout", lambda: 1)())


def somente_leitura(db: Session) -> bool:
    if db.bind.dialect.name == "postgresql":
        return db.scalar(text("SHOW transaction_read_only")) == "on"
    return False


def contagem_tabelas(db: Session, limite: int = 30) -> list[dict]:
    existentes = set(inspect(db.bind).get_table_names())
    saida = []
    for nome, tabela in Base.metadata.tables.items():
        if nome in existentes:
            saida.append({"tabela": nome, "registros": db.scalar(select(func.count()).select_from(tabela))})
    return sorted(saida, key=lambda t: -t["registros"])[:limite]


def requisicoes_lentas(db: Session, limite_ms: int, quantidade: int = 50) -> list[dict]:
    from app.modules.seguranca.models import Auditoria
    return [{"data_hora": a.data_hora, "metodo": a.metodo, "rota": a.rota, "status": a.status,
             "duracao_ms": a.duracao_ms, "usuario": a.usuario_email}
            for a in db.scalars(select(Auditoria).where(Auditoria.duracao_ms >= limite_ms)
                                .order_by(Auditoria.duracao_ms.desc()).limit(quantidade))]


def coletar_metricas(db: Session) -> list[MetricaBanco]:
    agora_ = datetime.now()
    inicio = time.perf_counter()
    db.execute(text("SELECT 1"))
    latencia = (time.perf_counter() - inicio) * 1000
    req = estatisticas_requisicoes(db)
    valores = [("tamanho_banco_mb", Decimal(tamanho_banco(db)) / Decimal(1024 * 1024), "MB"),
               ("conexoes_ativas", Decimal(conexoes_ativas(db)), ""),
               ("latencia_select1_ms", Decimal(str(round(latencia, 3))), "ms"),
               ("tempo_consulta_p95_ms", Decimal(req["latencia_p95"]), "ms"),
               ("taxa_erro_pct", Decimal(str(req["taxa_erro"])), "%")]
    metricas = [MetricaBanco(data=agora_, metrica=m, valor=round(v, 4), unidade=u) for m, v, u in valores]
    db.add_all(metricas)
    db.flush()
    return metricas


def backup_mais_recente(db: Session) -> ExecucaoBackup | None:
    return db.scalars(select(ExecucaoBackup).where(ExecucaoBackup.status == "SUCESSO")
                      .order_by(ExecucaoBackup.inicio.desc())).first()


def _limites(db: Session) -> dict[tuple[str, str], LimiteAlerta]:
    return {(l.servico, l.metrica): l for l in db.scalars(select(LimiteAlerta).where(LimiteAlerta.ativo))}


PADROES = {("api", "taxa_erro"): 5, ("api", "latencia_p95"): 2000, ("filas", "fila_pendente"): 100,
           ("agendador", "rotina_falha"): 1, ("backup", "backup_atraso_horas"): 26, ("banco", "tamanho_banco_mb"): 20480}
METRICAS = {m for _, m in PADROES}


def painel_saude(db: Session) -> dict:
    from app.modules.integracoes.models import EventoSaida
    from app.modules.workflow.models import ExecucaoRotina
    limites = _limites(db)

    def limite(servico, metrica):
        l = limites.get((servico, metrica))
        return (float(l.limite), l.severidade) if l else (PADROES[(servico, metrica)], "ALTA")

    inicio = time.perf_counter()
    try:
        db.execute(text("SELECT 1"))
        banco_ok, lat_banco = True, round((time.perf_counter() - inicio) * 1000, 2)
    except Exception:  # noqa: BLE001 — o painel mostra o banco fora do ar em vez de falhar
        banco_ok, lat_banco = False, None
    req = estatisticas_requisicoes(db)
    pendentes = db.scalar(select(func.count()).select_from(EventoSaida).where(EventoSaida.estado == "PENDENTE")) or 0
    erros_fila = db.scalar(select(func.count()).select_from(EventoSaida).where(
        EventoSaida.estado.in_(("FALHA", "DESCARTADO")))) or 0
    ultimas = {}
    for e in db.scalars(select(ExecucaoRotina).order_by(ExecucaoRotina.id.desc()).limit(200)):
        ultimas.setdefault(e.rotina, e)
    falhas = [r for r, e in ultimas.items() if e.fim and not e.sucesso]
    bkp = backup_mais_recente(db)
    atraso_bkp = round((datetime.now() - bkp.inicio).total_seconds() / 3600, 1) if bkp else None
    tamanho_mb = round(tamanho_banco(db) / 1024 / 1024, 2)
    from app.modules.administracao.models import Release
    implantacao = db.scalars(select(Release).where(Release.status == "IMPLANTADA")
                             .order_by(Release.implantado_em.desc())).first()
    alertas = []

    def avaliar(servico, metrica, valor, descricao):
        lim, sev = limite(servico, metrica)
        if valor is not None and valor >= lim:
            alertas.append({"servico": servico, "metrica": metrica, "valor": valor, "limite": lim, "severidade": sev,
                            "descricao": descricao})

    avaliar("api", "taxa_erro", req["taxa_erro"], "taxa de erro 5xx nas últimas 24h")
    avaliar("api", "latencia_p95", req["latencia_p95"], "latência p95 das requisições (ms)")
    avaliar("filas", "fila_pendente", pendentes, "eventos aguardando entrega no outbox")
    avaliar("agendador", "rotina_falha", len(falhas), f"rotinas com última execução em erro: {', '.join(falhas)}")
    avaliar("banco", "tamanho_banco_mb", tamanho_mb, "tamanho do banco (MB)")
    if bkp is None:
        alertas.append({"servico": "backup", "metrica": "backup_atraso_horas", "valor": None, "limite": None,
                        "severidade": "ALTA", "descricao": "nenhum backup com sucesso registrado"})
    else:
        avaliar("backup", "backup_atraso_horas", atraso_bkp, "horas desde o último backup com sucesso")
    manut = manutencao_ativa(db)
    servicos = [
        {"servico": "API", "disponibilidade": "OK", "latencia_p95": req["latencia_p95"], "taxa_erro": req["taxa_erro"],
         "fila_pendente": None, "detalhe": f"{req['requisicoes']} requisição(ões) auditadas em 24h"},
        {"servico": "Banco de dados", "disponibilidade": "OK" if banco_ok else "FORA", "latencia_p95": lat_banco,
         "taxa_erro": None, "fila_pendente": None, "detalhe": f"{db.bind.dialect.name}, {tamanho_mb} MB"},
        {"servico": "Agendador", "disponibilidade": "OK" if settings.agendador_ativo else "DESLIGADO",
         "latencia_p95": None, "taxa_erro": None, "fila_pendente": None,
         "detalhe": f"intervalo {settings.agendador_intervalo}s; {len(falhas)} rotina(s) com falha"},
        {"servico": "Outbox de integrações", "disponibilidade": "OK" if not erros_fila else "DEGRADADO",
         "latencia_p95": None, "taxa_erro": None, "fila_pendente": pendentes, "detalhe": f"{erros_fila} em erro/DLQ"},
        {"servico": "Backup", "disponibilidade": "OK" if bkp else "SEM_BACKUP", "latencia_p95": None,
         "taxa_erro": None, "fila_pendente": None,
         "detalhe": f"último sucesso há {atraso_bkp} h" if bkp else "nenhum backup"},
    ]
    criticos = sum(1 for a in alertas if a["severidade"] == "CRITICA")
    status = "CRITICO" if criticos or not banco_ok else "ALERTA" if alertas else "OK"
    return {"ambiente": ambiente_atual(), "versao_aplicacao": versao_aplicacao(), "data_execucao": datetime.now(),
            "status_operacional": status, "manutencao": bool(manut), "servicos": servicos, "alertas": alertas,
            "taxa_erro": req["taxa_erro"], "latencia_p95": req["latencia_p95"], "fila_pendente": pendentes,
            "ultima_implantacao": implantacao.implantado_em if implantacao else None,
            "ultima_implantacao_release": implantacao.release if implantacao else None,
            "instancias": [{"no": socket.gethostname(), "pid": os.getpid(), "versao": versao_aplicacao(),
                            "saude": "OK" if banco_ok else "DEGRADADO",
                            "no_ar_desde": INICIO_PROCESSO}]}


def ambiente_atual() -> str:
    if os.getenv("ERP_AMBIENTE"):
        return os.getenv("ERP_AMBIENTE")
    return "PRODUCAO" if settings.producao or settings.database_url.startswith("postgres") else "DESENVOLVIMENTO"


def _url_sem_senha(url: str) -> str:
    return re.sub(r"://([^:/@]+):[^@]*@", r"://\1:***@", url)


def info_ambiente() -> dict:
    from importlib import metadata
    pacotes = {}
    for p in ("fastapi", "sqlalchemy", "pydantic", "uvicorn", "httpx", "cryptography", "PyJWT", "bcrypt"):
        try:
            pacotes[p] = metadata.version(p)
        except metadata.PackageNotFoundError:
            pacotes[p] = None
    return {"ambiente": ambiente_atual(), "versao_aplicacao": versao_aplicacao(), "python": sys.version.split()[0],
            "sistema": f"{platform.system()} {platform.release()}", "host": socket.gethostname(), "pid": os.getpid(),
            "no_ar_desde": INICIO_PROCESSO, "banco": _url_sem_senha(settings.database_url),
            "agendador_ativo": settings.agendador_ativo, "agendador_intervalo": settings.agendador_intervalo,
            "documentacao_api": settings.habilitar_docs, "sefaz_modo": settings.fiscal_sefaz_modo,
            "fiscal_ambiente": settings.fiscal_ambiente, "smtp_configurado": bool(settings.smtp_host),
            "chave_cripto_configurada": bool(settings.chave_cripto), "cors": settings.cors_origins,
            "pacotes": pacotes}


def dicionario_dados(filtro: str | None = None) -> list[dict]:
    saida = []
    for nome, tabela in sorted(Base.metadata.tables.items()):
        if filtro and filtro.lower() not in nome.lower():
            continue
        saida.append({"tabela": nome, "comentario": None, "colunas": [{
            "coluna": c.name, "tipo": str(c.type), "nulo": c.nullable, "chave_primaria": c.primary_key,
            "chave_estrangeira": ", ".join(f"{fk.column.table.name}.{fk.column.name}" for fk in c.foreign_keys) or None,
            "indice": bool(c.index) or bool(c.unique), "padrao": str(c.default.arg) if c.default is not None
            and not callable(c.default.arg) else None} for c in tabela.columns]})
    return saida


# ---- configurações (ERP-0370/0371) --------------------------------------------------------------------

def validar_valor(cfg_tipo: str, opcoes: str | None, valor: str | None) -> str | None:
    if valor is None or valor == "":
        return None
    try:
        if cfg_tipo == "INTEIRO":
            return str(int(valor))
        if cfg_tipo == "DECIMAL":
            return str(Decimal(str(valor).replace(",", ".")))
        if cfg_tipo == "BOOLEANO":
            v = str(valor).strip().lower()
            if v not in ("true", "false", "1", "0", "sim", "nao", "não"):
                raise ValueError
            return "true" if v in ("true", "1", "sim") else "false"
        if cfg_tipo == "JSON":
            return json.dumps(json.loads(valor), ensure_ascii=False)
    except (ValueError, ArithmeticError, json.JSONDecodeError):
        raise RegraNegocio(f"Valor '{valor}' inválido para o tipo {cfg_tipo}")
    if cfg_tipo == "LISTA":
        permitidos = [o.strip() for o in (opcoes or "").split(",") if o.strip()]
        if str(valor) not in permitidos:
            raise RegraNegocio(f"Valor '{valor}' fora da lista permitida: {', '.join(permitidos)}")
    return str(valor)


def alterar_configuracao(db: Session, cfg: Configuracao, valor: str | None, motivo: str, usuario) -> Configuracao:
    if cfg.alcada_alteracao == "ADMIN" and not usuario.admin:
        raise RegraNegocio("Esta configuração só pode ser alterada pelo administrador")
    if cfg.alcada_alteracao == "RESPONSAVEL" and not usuario.admin and usuario.id != cfg.responsavel_id:
        raise RegraNegocio("Esta configuração só pode ser alterada pelo responsável técnico")
    novo = validar_valor(cfg.tipo, cfg.opcoes, valor)
    if novo == cfg.valor_atual:
        raise RegraNegocio("O valor informado é igual ao atual")
    cfg.versao += 1
    cfg.versoes.append(VersaoConfiguracao(numero=cfg.versao, valor_anterior=cfg.valor_atual, valor_novo=novo,
                                          autor_id=usuario.id, data=datetime.now(), motivo=motivo))
    cfg.valor_atual = novo
    db.flush()
    return cfg


def valor_efetivo(db: Session, cfg: Configuracao, coligada_id: int | None, filial_id: int | None,
                  dia: date | None = None) -> tuple[str | None, str]:
    """Filial > empresa > grupo (valor atual) > padrão; devolve (valor, origem)."""
    dia = dia or date.today()
    if cfg.permite_sobrescrever and coligada_id:
        def vigente(filial):
            return db.scalars(select(ValorConfiguracao).where(
                ValorConfiguracao.configuracao_id == cfg.id, ValorConfiguracao.coligada_id == coligada_id,
                ValorConfiguracao.ativo,
                ValorConfiguracao.filial_id.is_(None) if filial is None else ValorConfiguracao.filial_id == filial,
                ValorConfiguracao.vigencia_inicio <= dia,
                (ValorConfiguracao.vigencia_fim.is_(None)) | (ValorConfiguracao.vigencia_fim >= dia))
                .order_by(ValorConfiguracao.vigencia_inicio.desc())).first()
        if filial_id and cfg.escopo == "FILIAL" and (v := vigente(filial_id)):
            return v.valor, "FILIAL"
        if cfg.escopo in ("COLIGADA", "FILIAL") and (v := vigente(None)):
            return v.valor, "EMPRESA"
    if cfg.valor_atual is not None:
        return cfg.valor_atual, "GRUPO"
    return cfg.valor_padrao, "PADRAO"


def ler_configuracao(db: Session, chave: str, coligada_id: int | None = None, filial_id: int | None = None):
    """API para os outros módulos: valor efetivo convertido para o tipo da configuração (ou None)."""
    cfg = db.scalars(select(Configuracao).where(Configuracao.chave == chave)).first()
    if cfg is None:
        return None
    valor, _ = valor_efetivo(db, cfg, coligada_id, filial_id)
    if valor is None:
        return None
    return {"INTEIRO": int, "DECIMAL": Decimal, "BOOLEANO": lambda v: v == "true",
            "JSON": json.loads}.get(cfg.tipo, str)(valor)


# ---- feature flags (ERP-0378) ---------------------------------------------------------------------------

def avaliar_flag(db: Session, f: FeatureFlag, usuario, coligada_id: int | None, perfis: set[str],
                 dia: date | None = None) -> tuple[bool, str]:
    dia = dia or date.today()
    if f.status != "ATIVA":
        return False, "flag não ativa"
    if f.data_vigencia_inicio and dia < f.data_vigencia_inicio or f.data_vigencia_fim and dia > f.data_vigencia_fim:
        return False, "fora da vigência"
    for alvo in f.alvos:  # o alvo mais específico decide
        if alvo.coligada_id not in (None, coligada_id):
            continue
        if alvo.grupo == "*" or (alvo.grupo == "ADMIN" and usuario.admin) or alvo.grupo in perfis:
            if alvo.coligada_id is not None or alvo.grupo != "*":
                return alvo.habilitado, f"alvo {alvo.grupo}{'/' + str(alvo.coligada_id) if alvo.coligada_id else ''}"
    if not f.valor_habilitada:
        return False, "desligada"
    if f.percentual_rollout >= 100:
        return True, "100% do rollout"
    balde = int(hashlib.sha256(f"{f.chave_feature}:{usuario.id}".encode()).hexdigest(), 16) % 100
    return balde < f.percentual_rollout, f"rollout {f.percentual_rollout}% (balde {balde})"


def flag_ligada(db: Session, chave: str, usuario, coligada_id: int | None) -> bool:
    """API para os outros módulos."""
    f = db.scalars(select(FeatureFlag).where(FeatureFlag.chave_feature == chave)).first()
    if f is None:
        return False
    return avaliar_flag(db, f, usuario, coligada_id, perfis_do_usuario(db, usuario.id, coligada_id))[0]


def perfis_do_usuario(db: Session, usuario_id: int, coligada_id: int | None) -> set[str]:
    from app.modules.seguranca.models import Perfil, UsuarioAcesso
    return set(db.scalars(select(Perfil.codigo).join(UsuarioAcesso, UsuarioAcesso.perfil_id == Perfil.id).where(
        UsuarioAcesso.usuario_id == usuario_id, UsuarioAcesso.coligada_id == coligada_id)))


# ---- filas (ERP-0372) ----------------------------------------------------------------------------------

def mensagens_da_fila(db: Session, fila: Fila, limite: int = 100) -> tuple[dict, list[dict]]:
    """Contadores e mensagens da origem (somente leitura sobre as tabelas do módulo dono)."""
    from app.modules.integracoes.models import EventoSaida, OperacaoIntegracao, WebhookRecebido
    if fila.origem == "OUTBOX":
        modelo, estado, ident, tipo, idem, criado = (EventoSaida, EventoSaida.estado, EventoSaida.id, EventoSaida.tipo,
                                                     EventoSaida.chave_agregado, EventoSaida.criado_em)
        aguardando, erro = ("PENDENTE",), ("FALHA", "DESCARTADO")
    elif fila.origem == "WEBHOOK_RECEBIDO":
        modelo, estado, ident, tipo, idem, criado = (WebhookRecebido, WebhookRecebido.estado, WebhookRecebido.id,
                                                     WebhookRecebido.tipo, WebhookRecebido.evento_externo_id,
                                                     WebhookRecebido.recebido_em)
        aguardando, erro = ("RECEBIDO", "RECEBIDA"), ("ERRO", "REJEITADO", "REJEITADA")
    elif fila.origem == "OPERACAO_API":
        modelo, estado, ident, tipo, idem, criado = (OperacaoIntegracao, OperacaoIntegracao.estado,
                                                     OperacaoIntegracao.id, OperacaoIntegracao.tipo,
                                                     OperacaoIntegracao.idempotency_key, OperacaoIntegracao.recebida_em)
        aguardando, erro = ("RECEBIDA", "PENDENTE"), ("REJEITADA", "ERRO")
    else:
        from app.modules.workflow.models import Notificacao
        modelo, estado, ident, tipo, idem, criado = (Notificacao, Notificacao.email_enviado, Notificacao.id,
                                                     Notificacao.tipo, Notificacao.chave, Notificacao.criada_em)
        aguardando, erro = (False,), ()
    contagem = {"mensagens_aguardando": db.scalar(select(func.count()).select_from(modelo).where(
        estado.in_(aguardando))) or 0,
        "mensagens_em_erro": db.scalar(select(func.count()).select_from(modelo).where(estado.in_(erro))) or 0
        if erro else 0, "total": db.scalar(select(func.count()).select_from(modelo)) or 0,
        "mais_antiga_aguardando": db.scalar(select(func.min(criado)).where(estado.in_(aguardando)))}
    msgs = [{"id": i, "tipo": t, "idempotencia": k, "estado": str(e), "criado_em": c} for i, t, k, e, c in db.execute(
        select(ident, tipo, idem, estado, criado).order_by(ident.desc()).limit(limite))]
    return contagem, msgs


# ---- backup (ERP-0376) -----------------------------------------------------------------------------------

def validar_local(local: str) -> Path:
    if ".." in Path(local).parts:
        raise RegraNegocio("Local do backup não pode conter '..'")
    p = Path(local)
    if not p.is_absolute():
        raise RegraNegocio("Informe um caminho absoluto para o local do backup")
    raiz_app = Path(__file__).resolve().parents[2]
    if raiz_app in p.resolve().parents or p.resolve() == raiz_app:
        raise RegraNegocio("O backup não pode ficar dentro da pasta da aplicação")
    return p


def _sha256_arquivo(caminho: Path) -> str:
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1024 * 1024), b""):
            h.update(bloco)
    return h.hexdigest()


def _cifrar_arquivo(caminho: Path) -> Path:
    from app.modules.seguranca.totp import _fernet
    destino = caminho.with_suffix(caminho.suffix + ".enc")
    destino.write_bytes(_fernet().encrypt(caminho.read_bytes()))
    caminho.unlink()
    return destino


def _dialeto() -> str:
    return engine.dialect.name


def _conexao_pg() -> tuple[list[str], dict]:
    """Parâmetros de conexão do pg_dump/pg_restore (a senha vai por PGPASSWORD, nunca na linha de comando)."""
    u = engine.url
    return (["-h", u.host or "localhost", "-p", str(u.port or 5432), "-U", u.username or ""],
            {**os.environ, "PGPASSWORD": u.password or ""})


def executar_backup(db: Session, plano: PlanoBackup, origem: str = "MANUAL") -> ExecucaoBackup:
    if not plano.ativo:
        raise RegraNegocio("Plano de backup inativo")
    pasta = validar_local(plano.local_backup)
    pasta.mkdir(parents=True, exist_ok=True)
    inicio = datetime.now()
    nome = f"{re.sub(r'[^a-z0-9]+', '_', plano.nome.lower())}_{inicio:%Y%m%d_%H%M%S}"
    ex = ExecucaoBackup(plano_id=plano.id, inicio=inicio, status="FALHA", origem=origem)
    url = settings.database_url
    try:
        if _dialeto() == "sqlite":
            destino = pasta / f"{nome}.sqlite3"
            alvo = sqlite3.connect(destino)
            conexao = engine.raw_connection()
            try:
                conexao.driver_connection.backup(alvo)
            finally:
                conexao.close()
                alvo.close()
            ex.comando = "sqlite3 backup API (cópia consistente on-line)"
        else:
            destino = pasta / f"{nome}.dump"
            conexao_pg, ambiente_pg = _conexao_pg()
            comando = ["pg_dump", "-Fc", *conexao_pg, "-f", str(destino), engine.url.database or ""]
            ex.comando = " ".join(comando) + "  (PGPASSWORD=***)"
            if shutil.which("pg_dump") is None:
                ex.status, ex.fim = "COMANDO_GERADO", datetime.now()
                ex.mensagem = "pg_dump não está instalado neste contêiner; execute o comando no host do banco"
                db.add(ex)
                db.flush()
                return ex
            r = subprocess.run(comando, env=ambiente_pg, capture_output=True, text=True, timeout=3600)
            if r.returncode != 0:
                raise RuntimeError(sanitizar(r.stderr[-1500:]))
            if not destino.exists() or destino.stat().st_size == 0:
                raise RuntimeError("pg_dump terminou sem gerar o arquivo")
        if plano.criptografia:
            destino = _cifrar_arquivo(destino)
        ex.arquivo, ex.tamanho, ex.sha256 = str(destino), destino.stat().st_size, _sha256_arquivo(destino)
        ex.status, ex.mensagem = "SUCESSO", f"backup de {_url_sem_senha(url)}"
    except RegraNegocio:
        raise
    except Exception as exc:  # noqa: BLE001 — falha do backup fica registrada para o operador
        ex.status, ex.mensagem = "FALHA", sanitizar(f"{type(exc).__name__}: {exc}")[:2000]
        try:  # claude-2: arquivo vazio de backup que falhou parecia backup válido no disco (pg_dump 16 x servidor 18)
            vazio = locals().get("destino")
            if vazio is not None and Path(vazio).exists() and Path(vazio).stat().st_size == 0:
                Path(vazio).unlink()
        except OSError:
            pass
    ex.fim = datetime.now()
    db.add(ex)
    db.flush()
    expurgar(db, plano)
    return ex


def expurgar(db: Session, plano: PlanoBackup) -> int:
    """Remove arquivos de backups do plano além da retenção (mantém sempre o último com sucesso)."""
    limite = datetime.now() - timedelta(days=plano.retencao)
    ultimo = db.scalars(select(ExecucaoBackup).where(ExecucaoBackup.plano_id == plano.id,
                                                     ExecucaoBackup.status == "SUCESSO")
                        .order_by(ExecucaoBackup.inicio.desc())).first()
    n = 0
    for ex in db.scalars(select(ExecucaoBackup).where(ExecucaoBackup.plano_id == plano.id,
                                                      ExecucaoBackup.status == "SUCESSO",
                                                      ExecucaoBackup.inicio < limite)):
        if ultimo and ex.id == ultimo.id:
            continue
        if ex.arquivo and Path(ex.arquivo).exists():
            Path(ex.arquivo).unlink()
        ex.status = "EXPURGADO"
        n += 1
    db.flush()
    return n


def testar_restauracao(db: Session, plano: PlanoBackup, ex: ExecucaoBackup, ambiente_isolado: bool,
                       usuario_id: int | None) -> Restauracao:
    if not ambiente_isolado:
        raise RegraNegocio("Restauração pela aplicação só em ambiente isolado; restaurar a produção é feito pelo DBA "
                           "com o plano de rollback aprovado")
    if ex.plano_id != plano.id or ex.status != "SUCESSO" or not ex.arquivo:
        raise RegraNegocio("Escolha um backup com sucesso deste plano")
    caminho = Path(ex.arquivo)
    inicio = time.perf_counter()
    if not caminho.exists():
        raise RegraNegocio("Arquivo do backup não encontrado no local configurado")
    if _sha256_arquivo(caminho) != ex.sha256:
        r = Restauracao(execucao_id=ex.id, data=datetime.now(), ambiente_isolado=True, resultado="FALHA",
                        detalhe="hash SHA-256 do arquivo não confere: backup corrompido ou adulterado",
                        responsavel_id=usuario_id)
    else:
        detalhe, resultado = "", "OK"
        if caminho.suffix == ".enc":
            from app.modules.seguranca.totp import _fernet
            dados = _fernet().decrypt(caminho.read_bytes())
            temporario = caminho.with_suffix(".restore")
            temporario.write_bytes(dados)
        else:
            temporario = caminho
        try:
            if ".sqlite3" in caminho.name:
                con = sqlite3.connect(temporario)
                try:
                    integridade = con.execute("PRAGMA integrity_check").fetchone()[0]
                    tabelas = con.execute("SELECT count(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
                    usuarios = con.execute("SELECT count(*) FROM usuarios").fetchone()[0]
                finally:
                    con.close()
                resultado = "OK" if integridade == "ok" else "FALHA"
                detalhe = f"integridade {integridade}; {tabelas} tabela(s); {usuarios} usuário(s) restaurado(s)"
            else:
                if shutil.which("pg_restore") is None:
                    detalhe = "pg_restore indisponível: conferido apenas o hash do arquivo"
                else:
                    r = subprocess.run(["pg_restore", "--list", str(temporario)], capture_output=True, text=True,
                                       timeout=600)
                    resultado = "OK" if r.returncode == 0 else "FALHA"
                    detalhe = f"catálogo do dump com {len(r.stdout.splitlines())} entrada(s)"
                    if resultado == "OK" and _dialeto() == "postgresql":
                        resultado, extra = restaurar_em_banco_temporario(temporario)
                        detalhe = f"{detalhe}; {extra}"
        finally:
            if temporario != caminho and temporario.exists():
                temporario.unlink()
        r = Restauracao(execucao_id=ex.id, data=datetime.now(), ambiente_isolado=True, resultado=resultado,
                        detalhe=detalhe, responsavel_id=usuario_id)
    r.duracao_segundos = int(time.perf_counter() - inicio)
    plano.restauracoes.append(r)
    if r.resultado == "OK":
        plano.teste_restore_ultimo = r.data
    db.flush()
    return r


def _sql_admin(sql: str) -> None:
    """Executa CREATE/DROP DATABASE no banco de manutenção `postgres` (fora de transação)."""
    from sqlalchemy import create_engine
    from sqlalchemy.pool import NullPool
    admin = create_engine(engine.url.set(database="postgres"), isolation_level="AUTOCOMMIT", poolclass=NullPool)
    try:
        with admin.connect() as c:
            c.execute(text(sql))
    finally:
        admin.dispose()


def _contar_objetos_pg(banco: str) -> dict:
    from sqlalchemy import create_engine
    from sqlalchemy.pool import NullPool
    alvo = create_engine(engine.url.set(database=banco), poolclass=NullPool)
    try:
        with alvo.connect() as c:
            contagem = dict(c.execute(text(
                "SELECT CASE relkind WHEN 'r' THEN 'tabelas' WHEN 'i' THEN 'indices' WHEN 'S' THEN 'sequencias' "
                "WHEN 'v' THEN 'visoes' ELSE 'outros' END, count(*) FROM pg_class c "
                "JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'public' GROUP BY 1")).all())
            try:
                contagem["usuarios"] = c.execute(text("SELECT count(*) FROM usuarios")).scalar()
            except Exception:  # noqa: BLE001 — dump sem a tabela de usuários: só a contagem de objetos
                contagem["usuarios"] = None
        return contagem
    finally:
        alvo.dispose()


def restaurar_em_banco_temporario(arquivo: Path) -> tuple[str, str]:
    """Restaura o dump num banco temporário, lista os objetos restaurados e exclui o banco (prova de restauração
    sem tocar na produção). Devolve (OK|FALHA, detalhe)."""
    banco = f"erp_teste_restauracao_{datetime.now():%Y%m%d%H%M%S}_{os.getpid()}"
    conexao_pg, ambiente_pg = _conexao_pg()
    criado = False
    try:
        _sql_admin(f'CREATE DATABASE "{banco}"')
        criado = True
        r = subprocess.run(["pg_restore", "--no-owner", "--no-privileges", *conexao_pg, "-d", banco, str(arquivo)],
                           env=ambiente_pg, capture_output=True, text=True, timeout=7200)
        if r.returncode != 0:
            return "FALHA", f"pg_restore no banco temporário falhou: {sanitizar(r.stderr[-800:])}"
        n = _contar_objetos_pg(banco)
        usuarios = n.get("usuarios")
        resultado = "OK" if n.get("tabelas") else "FALHA"
        return resultado, (f"restaurado no banco temporário {banco}: {n.get('tabelas', 0)} tabela(s), "
                           f"{n.get('indices', 0)} índice(s), {n.get('sequencias', 0)} sequência(s), "
                           f"{n.get('visoes', 0)} visão(ões)"
                           + (f", {usuarios} usuário(s)" if usuarios is not None else "") + "; banco temporário excluído")
    except Exception as exc:  # noqa: BLE001 — o teste de restauração registra a falha
        return "FALHA", sanitizar(f"restauração no banco temporário falhou: {type(exc).__name__}: {exc}")[:1500]
    finally:
        if criado:
            try:
                _sql_admin(f'DROP DATABASE IF EXISTS "{banco}" WITH (FORCE)')
            except Exception:  # noqa: BLE001 — o nome fica no log para exclusão manual
                log.exception("Não foi possível excluir o banco temporário %s", banco)


FREQUENCIAS = {"HORARIO": timedelta(hours=1), "DIARIO": timedelta(days=1), "SEMANAL": timedelta(days=7)}
NOME_PLANO_PADRAO = "Backup diário automático"


def plano_vencido(plano: PlanoBackup, ultimo_sucesso: datetime | None, ultima_tentativa: datetime | None,
                  agora: datetime) -> bool:
    """O plano deve rodar agora? Considera o último sucesso; depois de uma falha, tenta de novo após 1 hora.
    DIARIO/SEMANAL com `hora_inicio` só rodam a partir daquela hora local (ex.: 2 = madrugada)."""
    if ultima_tentativa and ultima_tentativa != ultimo_sucesso and agora - ultima_tentativa < timedelta(hours=1):
        return False
    if ultimo_sucesso is None:
        return plano.hora_inicio is None or plano.frequencia == "HORARIO" or agora.hour >= plano.hora_inicio
    intervalo = FREQUENCIAS.get(plano.frequencia, timedelta(days=1))
    if plano.frequencia == "HORARIO" or plano.hora_inicio is None:
        return agora - ultimo_sucesso >= intervalo
    marco = agora.replace(hour=plano.hora_inicio, minute=0, second=0, microsecond=0)
    if agora < marco:
        marco -= timedelta(days=1)
    return ultimo_sucesso < marco - (intervalo - timedelta(days=1))


def backups_vencidos(db: Session) -> int:
    n = 0
    agora = datetime.now()
    for plano in db.scalars(select(PlanoBackup).where(PlanoBackup.ativo)):
        ultimo_sucesso = db.scalar(select(func.max(ExecucaoBackup.inicio)).where(
            ExecucaoBackup.plano_id == plano.id, ExecucaoBackup.status.in_(("SUCESSO", "EXPURGADO"))))
        ultima = db.scalar(select(func.max(ExecucaoBackup.inicio)).where(ExecucaoBackup.plano_id == plano.id))
        if plano_vencido(plano, ultimo_sucesso, ultima, agora):
            if _dialeto() == "sqlite":
                # a API de backup do SQLite não copia uma conexão com escrita pendente (fica esperando o lock):
                # no SQLite (desenvolvimento/testes) a rodada confirma antes; no PostgreSQL o pg_dump é outro processo
                db.commit()
            ex = executar_backup(db, plano, "AGENDA")
            n += 1
            dias = settings.backup_teste_restauracao_dias
            if (ex.status == "SUCESSO" and dias > 0 and
                    (plano.teste_restore_ultimo is None or agora - plano.teste_restore_ultimo >= timedelta(days=dias))):
                testar_restauracao(db, plano, ex, True, None)  # prova periódica de que o backup restaura
    return n


def garantir_plano_padrao(db: Session) -> PlanoBackup | None:
    """Cria uma vez o plano diário automático (BACKUP_AUTOMATICO=true) no volume de backups. Se o administrador
    inativar ou alterar o plano, ele é respeitado: só se cria quando não existe plano com esse nome."""
    if not settings.backup_automatico:
        return None
    existente = db.scalar(select(PlanoBackup).where(PlanoBackup.nome == NOME_PLANO_PADRAO))
    if existente:
        return existente
    ambiente = "PRODUCAO" if ambiente_atual() == "PRODUCAO" else "HOMOLOGACAO"
    plano = PlanoBackup(nome=NOME_PLANO_PADRAO, ambiente=ambiente, fonte_dados=_url_sem_senha(
        settings.database_url)[:200], frequencia="DIARIO", criptografia=bool(settings.chave_cripto),
        local_backup=settings.backup_dir, retencao=settings.backup_retencao_dias, rpo_horas=24, rto_horas=4,
        responsavel_tecnico="Configuração da instalação (BACKUP_*)", hora_inicio=settings.backup_hora, ativo=True)
    validar_local(plano.local_backup)
    db.add(plano)
    db.flush()
    return plano


# ---- extensões -------------------------------------------------------------------------------------------

def _semver(v: str) -> tuple[int, ...]:
    if not re.fullmatch(r"\d+(\.\d+){0,2}", v or ""):
        raise RegraNegocio(f"Versão '{v}' inválida (use MAIOR.MENOR.CORRECAO)")
    partes = [int(x) for x in v.split(".")]
    return tuple(partes + [0] * (3 - len(partes)))


def ativar_extensao(db: Session, e: Extensao) -> Extensao:
    from app.modules.core.models import Usuario
    if e.status == "ATIVA":
        raise RegraNegocio("Extensão já está ativa")
    if _semver(versao_aplicacao()) < _semver(e.versao_minima_erp):
        raise RegraNegocio(f"Extensão exige ERP {e.versao_minima_erp} ou superior (atual {versao_aplicacao()})")
    if e.licenca_tipo != "GRATUITA":
        if not e.licenca_chave_hash:
            raise RegraNegocio("Informe a chave de licença antes de ativar")
        if e.licenca_tipo == "SUBSCRICAO" and (not e.licenca_validade or e.licenca_validade < date.today()):
            raise RegraNegocio("Licença vencida ou sem validade")
    if e.usuarios_max:
        ativos = db.scalar(select(func.count()).select_from(Usuario).where(Usuario.ativo))
        if ativos > e.usuarios_max:
            raise RegraNegocio(f"Licença cobre {e.usuarios_max} usuário(s); há {ativos} ativo(s)")
    e.status, e.ativada_em = "ATIVA", datetime.now()
    db.flush()
    return e


def expirar_licencas(db: Session) -> int:
    n = 0
    for e in db.scalars(select(Extensao).where(Extensao.status == "ATIVA", Extensao.licenca_tipo == "SUBSCRICAO",
                                               Extensao.licenca_validade < date.today())):
        e.status = "EXPIRADA"
        n += 1
    return n


# ---- ITSM ---------------------------------------------------------------------------------------------------

SLA_HORAS = {"P1": 4, "P2": 8, "P3": 24, "P4": 72}


def prioridade(impacto: int, urgencia: int) -> str:
    soma = impacto + urgencia
    return "P1" if soma <= 2 else "P2" if soma == 3 else "P3" if soma == 4 else "P4"


def novo_numero(db: Session, prefixo: str) -> str:
    from app.modules.core.models import Coligada
    from app.modules.core.service import proximo_numero_coligada
    ano = date.today().year
    coligada = db.scalar(select(Coligada.id).order_by(Coligada.id))
    return f"{prefixo}-{ano}-{proximo_numero_coligada(db, coligada, f'ADM_{prefixo}_{ano}'):04d}"


def incidentes_vencidos(db: Session) -> list[IncidenteTI]:
    return list(db.scalars(select(IncidenteTI).where(IncidenteTI.status.in_(("ABERTO", "EM_ATENDIMENTO")),
                                                     IncidenteTI.prazo < datetime.now())))


# ---- homologação ----------------------------------------------------------------------------------------------

NOMES = ["Ana", "Bruno", "Carla", "Diego", "Elisa", "Fábio", "Gabriela", "Heitor", "Iara", "João", "Karina", "Lucas"]
SOBRENOMES = ["Silva", "Souza", "Oliveira", "Pereira", "Costa", "Rodrigues", "Almeida", "Lima", "Gomes", "Ribeiro"]


def _cpf_ficticio(rnd: random.Random) -> str:
    base = [rnd.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        soma = sum(d * p for d, p in zip(base, range(len(base) + 1, 1, -1)))
        dv = (soma * 10) % 11
        base.append(0 if dv == 10 else dv)
    return "".join(map(str, base))


def _cnpj_ficticio(rnd: random.Random) -> str:
    base = [rnd.randint(0, 9) for _ in range(8)] + [0, 0, 0, 1]
    for pesos in ([5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2], [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]):
        r = sum(d * p for d, p in zip(base, pesos)) % 11
        base.append(0 if r < 2 else 11 - r)
    return "".join(map(str, base))


def mascarar(valor: str) -> str:
    digitos = re.sub(r"\D", "", valor or "")
    if len(digitos) in (11, 14):
        return digitos[:3] + "*" * (len(digitos) - 5) + digitos[-2:]
    if "@" in (valor or ""):
        u, d = valor.split("@", 1)
        return u[:1] + "***@" + d
    return (valor or "")[:1] + "***"


def gerar_dados_sinteticos(especificacao: dict, semente: int, mascara: bool) -> dict:
    """Gera registros fictícios determinísticos (CPF/CNPJ com dígito válido, e-mails em example.com)."""
    rnd = random.Random(semente)
    saida = {}
    for entidade, qtd in especificacao.items():
        qtd = int(qtd)
        if qtd < 0 or qtd > 1000:
            raise RegraNegocio(f"{entidade}: quantidade entre 0 e 1000")
        linhas = []
        for i in range(qtd):
            nome = f"{rnd.choice(NOMES)} {rnd.choice(SOBRENOMES)}"
            if entidade == "clientes" or entidade == "funcionarios":
                doc = _cpf_ficticio(rnd)
            elif entidade == "fornecedores":
                doc = _cnpj_ficticio(rnd)
                nome = f"{rnd.choice(SOBRENOMES)} {rnd.choice(['Comércio', 'Serviços', 'Indústria'])} Ltda"
            else:
                raise RegraNegocio(f"Entidade sintética não suportada: {entidade} (clientes, fornecedores, "
                                   "funcionarios)")
            email = f"{nome.split()[0].lower()}.{i + 1}@example.com"
            linha = {"nome": nome, "documento": doc, "email": email}
            if entidade == "funcionarios":
                linha["salario"] = round(rnd.uniform(1600, 15000), 2)
            if mascara:
                linha["documento"], linha["email"] = mascarar(doc), mascarar(email)
            linhas.append(linha)
        saida[entidade] = linhas
    return saida
