"""Execução segura de sentenças SQL somente leitura.

Camadas de proteção:
1. Análise da sentença: apenas um comando SELECT/WITH, sem palavras de escrita, travas ou funções perigosas,
   sem acesso a tabelas de segurança.
2. Conexão: no PostgreSQL usa o usuário `erp_consulta`, que só tem SELECT nas tabelas de negócio
   (sem acesso a usuários, sessões, senhas e certificados); no SQLite liga `PRAGMA query_only`.
3. Transação: READ ONLY com statement_timeout; sempre desfeita ao final.
"""
import re
import time
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.common import RegraNegocio
from app.config import settings
from app.database import engine as engine_principal

PROIBIDAS = (
    "INSERT", "UPDATE", "DELETE", "MERGE", "UPSERT", "DROP", "ALTER", "CREATE", "TRUNCATE", "GRANT", "REVOKE",
    "COPY", "CALL", "DO", "EXEC", "EXECUTE", "VACUUM", "ANALYZE", "CLUSTER", "REINDEX", "LOCK", "SET", "RESET",
    "COMMENT", "REFRESH", "LISTEN", "NOTIFY", "UNLISTEN", "PREPARE", "DEALLOCATE", "DISCARD", "IMPORT", "INTO",
    "ATTACH", "DETACH", "PRAGMA", "SECURITY", "OWNER",
)
FUNCOES_PROIBIDAS = ("pg_sleep", "pg_read_file", "pg_read_binary_file", "pg_ls_dir", "lo_import", "lo_export",
                     "dblink", "pg_terminate_backend", "pg_cancel_backend", "set_config", "pg_reload_conf",
                     "load_extension", "randomblob", "zeroblob", "current_setting",
                     # claude-2 — pentest CL04: funções que executam o SQL recebido como texto (furavam a lista de
                     # tabelas protegidas, porque o texto entre aspas não era inspecionado) e leitura de objeto grande
                     "query_to_xml", "query_to_xmlschema", "query_to_xml_and_xmlschema", "table_to_xml",
                     "table_to_xmlschema", "table_to_xml_and_xmlschema", "cursor_to_xml", "cursor_to_xmlschema",
                     "schema_to_xml", "schema_to_xmlschema", "schema_to_xml_and_xmlschema", "database_to_xml",
                     "database_to_xmlschema", "database_to_xml_and_xmlschema", "ts_stat", "ts_rewrite",
                     "lo_get", "lo_open", "loread", "lo_from_bytea")
TABELAS_PROTEGIDAS = ("usuarios", "sessoes", "senha_historico", "certificados_digitais", "chaves_api",
                      "politica_senha", "usuario_acessos", "usuario_filiais", "integracoes", "auditoria",
                      "auditoria_alteracoes")
# claude-2: conversas do chat interno são privadas de quem participa; não entram em consulta SQL
TABELAS_PROTEGIDAS = TABELAS_PROTEGIDAS + ("chat_conversas", "chat_participantes", "chat_mensagens")
# claude-2: biometria facial é dado sensível (LGPD art. 11): vetores, desafios e miniaturas fora da consulta SQL
TABELAS_PROTEGIDAS = TABELAS_PROTEGIDAS + ("rh_biometrias_faciais", "rh_ponto_facial_desafios", "rh_ponto_facial_tentativas")
# claude-1 — dicionário: colunas com segredo (senha, hash de login, token, chave cifrada). A tabela que tiver uma
# delas também fica protegida — `SELECT *` não pode devolver segredo — e não aparece no dicionário de dados.
COLUNA_SENSIVEL = re.compile(
    r"^(senha.*|.*_senha|segredos?|segredo_.*|.*_segredo|.*secret.*|token|.*token_hash|token_id_hash|"
    r"token_pagamento|convite_hash|licenca_chave_hash|cofre_.*|.*_cifrad[oa]s?|.*criptografad[oa]s?|pfx.*|jti|"
    r"code_verifier|nonce|codigos_recuperacao|tentativas_falhas|bloqueado_ate)$")


def tabelas_protegidas() -> frozenset[str]:
    """Lista fixa + toda tabela do modelo com coluna sensível (calculada no primeiro uso)."""
    global _protegidas
    if _protegidas is None:
        from app.database import Base
        sensiveis = {t.name for t in Base.metadata.tables.values()
                     if any(COLUNA_SENSIVEL.match(c.name) for c in t.columns)}
        _protegidas = frozenset(TABELAS_PROTEGIDAS) | frozenset(sensiveis)
    return _protegidas


_protegidas: frozenset[str] | None = None


def visoes_seguras() -> frozenset[str]:
    from app.modules.consultas.visoes import VISOES
    return frozenset(VISOES)
# claude-1 — dicionário (fim)

VARIAVEIS = {"CODCOLIGADA", "CODFILIAL", "CODUSUARIO"}
MAX_LINHAS = 20000
TIMEOUT_MS = 30000


def _sem_comentarios_e_textos(sql: str) -> str:
    sql = re.sub(r"/\*.*?\*/", " ", sql, flags=re.S)
    sql = re.sub(r"--[^\n]*", " ", sql)
    return re.sub(r"'(?:[^']|'')*'", "''", sql)


def validar(sql: str, visoes_permitidas: frozenset[str] | set[str] = frozenset()) -> str:
    """Recusa o que não é leitura. `visoes_permitidas`: visões seguras que o usuário pode consultar (padrão: nenhuma)."""
    sentenca = sql.strip().rstrip(";").strip()
    if not sentenca:
        raise RegraNegocio("Sentença vazia")
    limpo = _sem_comentarios_e_textos(sentenca)
    if ";" in limpo:
        raise RegraNegocio("Apenas um comando por consulta")
    if not re.match(r"^\s*(SELECT|WITH)\b", limpo, re.I):
        raise RegraNegocio("A consulta deve conter somente cláusulas SELECT (ou WITH ... SELECT)")
    palavras = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", limpo.upper()))
    proibidas = sorted(palavras & set(PROIBIDAS))
    if proibidas:
        raise RegraNegocio(f"Comando não permitido em consultas: {', '.join(proibidas)}")
    if re.search(r"\bFOR\s+(UPDATE|SHARE|NO\s+KEY|KEY)\b", limpo, re.I):
        raise RegraNegocio("Consultas não podem travar registros (FOR UPDATE/SHARE)")
    # claude-2 — pentest CL04: funções e tabelas protegidas são procuradas no texto INTEIRO (com strings e comentários):
    # `query_to_xml('select … from usuarios')` e o nome entre aspas `"query_to_xml"(…)` passavam pela análise. Os
    # catálogos (pg_*, information_schema) seguem só fora das strings: sem função que execute texto, `'pg_tables'` é
    # apenas um texto (decisão do dicionário de dados, test_funcoes_liberadas_continuam_passando).
    baixo = sentenca.lower()
    if re.search(r"\bu&\s*['\"]", baixo):
        raise RegraNegocio("Identificador ou texto com escape Unicode (U&) não é permitido em consultas")
    for f in FUNCOES_PROIBIDAS:
        if re.search(rf"\b{f}\b", baixo):
            raise RegraNegocio(f"Função não permitida: {f}")
    for t in sorted(tabelas_protegidas()):  # claude-1 — dicionário: lista fixa + tabelas com coluna sensível
        if re.search(rf"\b{t}\b", baixo):
            raise RegraNegocio(f"Tabela protegida: {t}")
    for v in sorted(visoes_seguras() - set(visoes_permitidas)):  # claude-1 — dicionário: visão sem permissão
        if re.search(rf"\b{v}\b", baixo):
            raise RegraNegocio(f"Tabela protegida: {v}")
    # claude-1 — dicionário: qualquer identificador pg_* ou sqlite_* (pg_tables, pg_class, pg_stat_*, pg_roles,
    # sqlite_schema...) e o information_schema. Funções liberadas não começam com pg_.
    if re.search(r"\b(pg_[a-z0-9_$]*|sqlite_[a-z0-9_]*|information_schema)\b", limpo.lower()):
        raise RegraNegocio("Consulta a catálogos do banco não é permitida")
    return sentenca


def parametros(sql: str) -> list[str]:
    limpo = _sem_comentarios_e_textos(sql)
    return sorted(set(re.findall(r"(?<![:\w]):(?!\$)([A-Za-z_][A-Za-z0-9_]*)", limpo)))


def _preparar(sql: str, valores: dict, contexto: dict) -> tuple[str, dict]:
    binds = {}

    def var(m):
        nome = m.group(1).upper()
        if nome not in VARIAVEIS:
            raise RegraNegocio(f"Variável de contexto desconhecida: :${nome}")
        binds[f"ctx_{nome.lower()}"] = contexto.get(nome)
        return f":ctx_{nome.lower()}"

    sql = re.sub(r":\$([A-Za-z]+)", var, sql)
    for nome in parametros(sql):
        if nome.startswith("ctx_"):
            continue
        if nome not in valores:
            raise RegraNegocio(f"Informe o parâmetro :{nome}")
        binds[nome] = valores[nome]
    return sql, binds


_engine_consulta = None


def _engine():
    """PostgreSQL: conexão com o usuário somente leitura. SQLite: a própria base (com query_only)."""
    global _engine_consulta
    url = make_url(settings.database_url)
    # usuário dedicado só-leitura é opcional; sem ele, usa o banco principal em transação READ ONLY
    if url.get_backend_name() != "postgresql" or not settings.consulta_usuario:
        return engine_principal
    if _engine_consulta is None:
        _engine_consulta = create_engine(url.set(username=settings.consulta_usuario,
                                                 password=settings.consulta_senha), pool_pre_ping=True, pool_size=3)
    return _engine_consulta


def _json(v):
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    if isinstance(v, (bytes, bytearray, memoryview)):
        return "(binário)"
    return v


def executar(sql: str, valores: dict, contexto: dict, max_linhas: int = MAX_LINHAS,
             visoes_permitidas: frozenset[str] | set[str] = frozenset()) -> dict:
    sentenca, binds = _preparar(validar(sql, visoes_permitidas), valores, contexto)
    eng = _engine()
    inicio = time.perf_counter()
    with eng.connect() as conn:
        if eng.dialect.name == "postgresql":
            conn.execute(text("SET TRANSACTION READ ONLY"))
            conn.execute(text(f"SET LOCAL statement_timeout = {TIMEOUT_MS}"))
        else:
            conn.exec_driver_sql("PRAGMA query_only = ON")
        try:
            resultado = conn.execute(text(sentenca), binds)
            colunas = list(resultado.keys())
            linhas = [[_json(v) for v in linha] for linha in resultado.fetchmany(max_linhas + 1)]
        except RegraNegocio:
            raise
        except Exception as exc:  # noqa: BLE001 - erro do banco devolvido ao usuário de forma controlada
            mensagem = str(getattr(exc, "orig", exc)).split("\n")[0][:300]
            raise RegraNegocio(f"Erro na consulta: {mensagem}") from exc
        finally:
            conn.rollback()
            if eng.dialect.name != "postgresql":
                conn.exec_driver_sql("PRAGMA query_only = OFF")
    truncado = len(linhas) > max_linhas
    return {"colunas": colunas, "linhas": linhas[:max_linhas], "truncado": truncado,
            "tempo_ms": int((time.perf_counter() - inicio) * 1000)}


def configurar_usuario_somente_leitura() -> None:
    """Cria/atualiza o usuário do banco usado pelas consultas, com SELECT apenas nas tabelas de negócio."""
    if engine_principal.dialect.name != "postgresql":
        return
    usuario = settings.consulta_usuario
    if not re.fullmatch(r"[a-z_][a-z0-9_]{2,40}", usuario):
        raise RuntimeError("CONSULTA_DB_USER inválido")
    senha = settings.consulta_senha.replace("'", "''")
    with engine_principal.begin() as conn:
        existe = conn.execute(text("SELECT 1 FROM pg_roles WHERE rolname = :u"), {"u": usuario}).scalar()
        if not existe:
            conn.exec_driver_sql(f"CREATE ROLE {usuario} LOGIN PASSWORD '{senha}'")
        else:
            conn.exec_driver_sql(f"ALTER ROLE {usuario} LOGIN PASSWORD '{senha}'")
        conn.exec_driver_sql(f"ALTER ROLE {usuario} SET default_transaction_read_only = on")
        conn.exec_driver_sql(f"ALTER ROLE {usuario} SET statement_timeout = '{TIMEOUT_MS}'")
        banco = conn.execute(text("SELECT current_database()")).scalar()
        conn.exec_driver_sql(f'GRANT CONNECT ON DATABASE "{banco}" TO {usuario}')
        conn.exec_driver_sql(f"GRANT USAGE ON SCHEMA public TO {usuario}")
        conn.exec_driver_sql(f"REVOKE CREATE ON SCHEMA public FROM {usuario}")
        conn.exec_driver_sql(f"GRANT SELECT ON ALL TABLES IN SCHEMA public TO {usuario}")
        for tabela in sorted(tabelas_protegidas()):  # claude-1 — dicionário: inclui as tabelas com coluna sensível
            if conn.execute(text("SELECT to_regclass(:t)"), {"t": f"public.{tabela}"}).scalar():
                conn.exec_driver_sql(f"REVOKE ALL ON {tabela} FROM {usuario}")
