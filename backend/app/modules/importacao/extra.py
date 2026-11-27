"""Central de importações — origem por conector (banco legado e API), agendamento, aprovação da carga e
pendências com de-para.

- Banco legado: só consulta (SELECT/WITH, uma instrução), em transação somente leitura e com limite de linhas.
  Funciona com qualquer banco que o SQLAlchemy abra com o driver instalado (PostgreSQL e SQLite vêm prontos; Oracle,
  SQL Server e MySQL pedem o driver no container).
- API: GET com os cabeçalhos guardados (cifrados), a lista no caminho informado do JSON e paginação pela URL da
  próxima página.
- Agendamento: a rotina `importacoes_agendadas` roda os conectores vencidos; com `executar_automatico`, a carga
  sem pendência e sem aprovação exigida entra sozinha.
- Aprovação: regra por entidade com valor ou linhas mínimas; quem carregou não aprova, e a aprovação vale para as
  linhas aprovadas (o checksum muda se a carga for revalidada com outros dados).
"""
import hashlib
import json
import re
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.importacao.extra_models import (
    AprovacaoCarga, ConectorOrigem, DeParaImportacao, ExecucaoConector, RegraAprovacaoCarga,
)
from app.modules.importacao.models import (
    CONCLUIDO, L_INVALIDA, L_VALIDA, REJEITADO, REVERTIDO, ImportacaoJob, ImportacaoLinha,
)

TIMEOUT_API = 30
MAX_PAGINAS = 50
_SO_LEITURA = re.compile(r"^\s*(select|with)\b", re.I)
_PROIBIDO = re.compile(r"\b(insert|update|delete|merge|drop|alter|create|truncate|grant|revoke|exec|execute|call|"
                       r"copy|attach|pragma|vacuum|replace|lock)\b", re.I)


# ---- leitura das origens --------------------------------------------------------------------------

def validar_consulta(sql: str) -> str:
    sql = (sql or "").strip().rstrip(";").strip()
    if not _SO_LEITURA.match(sql):
        raise RegraNegocio("A consulta ao banco legado deve começar com SELECT ou WITH")
    if ";" in sql:
        raise RegraNegocio("Uma única instrução por consulta")
    sem_textos = re.sub(r"'[^']*'", "''", sql)
    if _PROIBIDO.search(sem_textos):
        raise RegraNegocio("A consulta ao banco legado é somente leitura (sem comandos de alteração)")
    return sql


def _valor(v):
    if isinstance(v, Decimal):
        return str(v)
    if isinstance(v, (datetime,)):
        return v.isoformat(sep=" ")
    if hasattr(v, "isoformat"):
        return v.isoformat()
    if isinstance(v, (bytes, bytearray)):
        return v.hex()
    return v


_DIALETOS_BANCO = ("postgresql", "postgres", "mysql", "mariadb", "mssql", "oracle")


def validar_dsn(dsn: str) -> None:
    """Pentest PT11: o conector lia qualquer banco, inclusive o arquivo SQLite do próprio ERP (hash de senha, MFA,
    dados de todas as empresas). Só dialetos de banco legado conhecidos, nunca o banco do ERP, destino de rede pela
    política de destinos. SQLite só com IMPORTACAO_PERMITIR_SQLITE=true (testes/homologação)."""
    import os
    from sqlalchemy.engine import make_url
    from sqlalchemy.exc import ArgumentError
    from app.config import settings
    from app.modules.seguranca.destinos import exigir_host_permitido
    try:
        url = make_url((dsn or "").strip())
    except (ArgumentError, ValueError):
        raise RegraNegocio("Endereço do banco legado inválido") from None
    dialeto = url.get_backend_name()
    proprio = make_url(settings.database_url)
    if dialeto == "sqlite":
        if os.getenv("IMPORTACAO_PERMITIR_SQLITE", "false").lower() != "true":
            raise RegraNegocio("Banco legado SQLite não é aceito neste ambiente")
        from pathlib import Path
        if url.database in (None, "", ":memory:"):
            raise RegraNegocio("Informe o arquivo do banco legado")
        if (proprio.get_backend_name() == "sqlite" and proprio.database not in (None, "", ":memory:")
                and Path(url.database).resolve() == Path(proprio.database).resolve()):
            raise RegraNegocio("O conector não pode ler o banco do próprio ERP")
        return
    if dialeto not in _DIALETOS_BANCO:
        raise RegraNegocio(f"Tipo de banco não aceito: {dialeto}. Use: PostgreSQL, MySQL/MariaDB, SQL Server ou Oracle")
    if not url.host:
        raise RegraNegocio("Informe o servidor do banco legado no endereço")
    if (proprio.get_backend_name() == dialeto and (proprio.host or "").lower() == url.host.lower()
            and (proprio.port or 0) == (url.port or 0) and proprio.database == url.database):
        raise RegraNegocio("O conector não pode ler o banco do próprio ERP")
    exigir_host_permitido(url.host, "Banco legado")


def ler_banco(dsn: str, consulta: str, limite: int) -> list[dict]:
    from sqlalchemy import create_engine, text
    sql = validar_consulta(consulta)
    validar_dsn(dsn)  # também na execução: o cadastro antigo ou a política podem ter mudado
    try:
        engine = create_engine(dsn, pool_pre_ping=True)
    except Exception as exc:  # noqa: BLE001 - DSN ruim ou driver ausente
        raise RegraNegocio(f"Não foi possível abrir o banco legado: {exc}") from exc
    try:
        with engine.connect() as con:
            if engine.dialect.name == "postgresql":
                con.execute(text("SET TRANSACTION READ ONLY"))
            elif engine.dialect.name == "sqlite":
                con.exec_driver_sql("PRAGMA query_only = ON")
            elif engine.dialect.name in ("mysql", "mariadb"):
                con.execute(text("SET SESSION TRANSACTION READ ONLY"))
            resultado = con.execute(text(sql))
            colunas = [str(c).lower() for c in resultado.keys()]
            linhas = resultado.fetchmany(limite + 1)
            con.rollback()
    except RegraNegocio:
        raise
    except Exception as exc:  # noqa: BLE001
        raise RegraNegocio(f"Consulta ao banco legado falhou: {exc}") from exc
    finally:
        engine.dispose()
    if len(linhas) > limite:
        raise RegraNegocio(f"A consulta trouxe mais de {limite} linhas: filtre ou aumente o limite do conector")
    return [{c: _valor(v) for c, v in zip(colunas, linha)} for linha in linhas]


def _caminho(dado, caminho: str | None):
    if not caminho:
        return dado
    for parte in caminho.split("."):
        if isinstance(dado, dict):
            dado = dado.get(parte)
        elif isinstance(dado, list) and parte.isdigit():
            dado = dado[int(parte)] if int(parte) < len(dado) else None
        else:
            return None
    return dado


TRANSPORTES_TESTE: dict[int, object] = {}  # conector_id → httpx.MockTransport (testes)


def ler_api(url: str, cabecalhos: dict, caminho_lista: str | None, campo_proxima: str | None, limite: int,
            transporte=None) -> list[dict]:
    import httpx
    from app.modules.seguranca.destinos import exigir_url_permitida
    linhas, paginas, proxima = [], 0, url
    with httpx.Client(timeout=TIMEOUT_API, transport=transporte, follow_redirects=False) as c:
        while proxima and paginas < MAX_PAGINAS:
            # pentest PT12: cada página — a URL da próxima vem da resposta remota e também pode apontar para dentro
            exigir_url_permitida(str(proxima), "API de origem")
            try:
                r = c.get(proxima, headers=cabecalhos)
            except httpx.HTTPError as exc:
                raise RegraNegocio(f"API de origem indisponível: {type(exc).__name__}") from exc
            if r.status_code >= 400:  # sem o corpo: devolvê-lo transformava o conector em leitor de serviços alheios
                raise RegraNegocio(f"API de origem respondeu {r.status_code}")
            try:
                corpo = r.json()
            except ValueError as exc:
                raise RegraNegocio("API de origem não devolveu JSON") from exc
            lista = _caminho(corpo, caminho_lista)
            if not isinstance(lista, list):
                raise RegraNegocio(f"'{caminho_lista or '(raiz)'}' não é uma lista no JSON da API")
            for item in lista:
                if not isinstance(item, dict):
                    raise RegraNegocio("Os itens da lista devem ser objetos")
                linhas.append({str(k).lower(): (json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v)
                               for k, v in item.items()})
            if len(linhas) > limite:
                raise RegraNegocio(f"A API trouxe mais de {limite} linhas: filtre ou aumente o limite do conector")
            paginas += 1
            proxima = _caminho(corpo, campo_proxima) if campo_proxima else None
    return linhas


# ---- conectores -----------------------------------------------------------------------------------

def cifrar_json(dado) -> bytes:
    from app.modules.fiscal.certificados import cifrar
    return cifrar(json.dumps(dado).encode())


def decifrar_json(dado: bytes | None):
    from app.modules.fiscal.certificados import decifrar
    return json.loads(decifrar(dado).decode()) if dado else None


def proxima_execucao(c: ConectorOrigem, agora: datetime | None = None) -> datetime | None:
    agora = agora or datetime.now()
    if c.frequencia == "MANUAL" or not c.ativo:
        return None
    if c.frequencia == "HORARIA":
        return agora.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    alvo = agora.replace(hour=c.hora, minute=0, second=0, microsecond=0)
    if c.frequencia == "DIARIA":
        return alvo if alvo > agora else alvo + timedelta(days=1)
    dias = (c.dia_semana - agora.weekday()) % 7
    alvo = alvo + timedelta(days=dias)
    return alvo if alvo > agora else alvo + timedelta(days=7)


def ler_conector(c: ConectorOrigem) -> list[dict]:
    endereco = decifrar_json(c.endereco_cifrado)
    if c.tipo == "BANCO":
        return ler_banco(endereco, c.consulta or "", c.limite_linhas)
    return ler_api(endereco, decifrar_json(c.cabecalhos_cifrados) or {}, c.consulta, c.campo_proxima_pagina,
                   c.limite_linhas, TRANSPORTES_TESTE.get(c.id))


def executar_conector(db: Session, c: ConectorOrigem, usuario_id: int, origem: str = "MANUAL") -> ExecucaoConector:
    """Lê a origem, cria e valida a carga; com `executar_automatico`, executa se não houver pendência nem aprovação."""
    from app.modules.importacao import service
    ex = ExecucaoConector(conector_id=c.id, origem=origem, inicio=datetime.now())
    db.add(ex)
    db.flush()
    try:
        with db.begin_nested():
            linhas = ler_conector(c)
            ex.linhas = len(linhas)
            if not linhas:
                ex.sucesso, ex.mensagem = True, "Origem sem linhas"
            else:
                conteudo = json.dumps(linhas, ensure_ascii=False, sort_keys=True, default=str).encode()
                job = service.criar_job(
                    db, coligada_id=c.coligada_id, filial_id=c.filial_id, entidade=c.entidade, modo=c.modo,
                    arquivo_nome=f"conector:{c.nome}"[:200], conteudo=conteudo,
                    idempotency_key=f"CON{c.id}-{datetime.now():%Y%m%d%H%M%S%f}", usuario_id=usuario_id,
                    mapeamento=json.loads(c.mapeamento) if c.mapeamento else None,
                    padroes=json.loads(c.padroes) if c.padroes else None, sistema_id=c.sistema_id,
                    linhas_lidas=linhas, formato_lido=c.tipo)
                service.validar(db, job, usuario_id)
                ex.job_id = job.id
                mensagem = f"Carga {job.id}: {job.validas} válida(s), {job.invalidas} com pendência"
                if c.executar_automatico and job.validas and not job.invalidas and regra_aplicavel(db, job) is None:
                    service.executar(db, job, usuario_id, c.atualizar_existentes)
                    mensagem += f"; executada ({job.criadas} criada(s), {job.atualizadas} atualizada(s))"
                ex.sucesso, ex.mensagem = True, mensagem
    except RegraNegocio as exc:
        ex.sucesso, ex.mensagem = False, str(exc)[:2000]
    ex.fim = datetime.now()
    c.proxima_execucao = proxima_execucao(c)
    db.flush()
    return ex


def executar_agendados(db: Session, agora: datetime | None = None) -> dict:
    agora = agora or datetime.now()
    rodados = erros = 0
    for c in list(db.scalars(select(ConectorOrigem).where(ConectorOrigem.ativo.is_(True),
                                                          ConectorOrigem.frequencia != "MANUAL",
                                                          ConectorOrigem.proxima_execucao.is_not(None),
                                                          ConectorOrigem.proxima_execucao <= agora))):
        if c.usuario_id is None:
            c.proxima_execucao = None
            continue
        ex = executar_conector(db, c, c.usuario_id, "AGENDA")
        rodados += 1
        erros += not ex.sucesso
    return {"conectores": rodados, "erros": erros}


# ---- aprovação da carga ---------------------------------------------------------------------------

def _checksum_linhas(job: ImportacaoJob) -> str:
    h = hashlib.sha256()
    for linha in job.linhas:
        if linha.estado == L_VALIDA:
            h.update(f"{linha.numero}|{linha.dados}".encode())
    return h.hexdigest()


def regra_aplicavel(db: Session, job: ImportacaoJob) -> RegraAprovacaoCarga | None:
    for r in db.scalars(select(RegraAprovacaoCarga).where(RegraAprovacaoCarga.coligada_id == job.coligada_id,
                                                         RegraAprovacaoCarga.ativo.is_(True),
                                                         RegraAprovacaoCarga.entidade.in_((job.entidade, "*")))
                        .order_by(RegraAprovacaoCarga.entidade.desc())):
        if (job.valor_total or 0) >= r.valor_minimo and (job.validas or 0) >= r.linhas_minimas:
            return r
    return None


def exigir_aprovacao(db: Session, job: ImportacaoJob) -> None:
    regra = regra_aplicavel(db, job)
    if regra is None:
        return
    ap = db.scalar(select(AprovacaoCarga).where(AprovacaoCarga.job_id == job.id))
    if ap is None or ap.estado != "APROVADA":
        raise RegraNegocio("Carga exige aprovação antes de executar" + (": aguardando decisão" if ap and ap.estado == "PENDENTE"
                                                                       else ": solicite a aprovação"))
    if ap.checksum_aprovado != _checksum_linhas(job):
        raise RegraNegocio("As linhas mudaram depois da aprovação: solicite nova aprovação")


def solicitar_aprovacao(db: Session, job: ImportacaoJob, usuario_id: int) -> AprovacaoCarga:
    if job.estado in (CONCLUIDO, REVERTIDO, REJEITADO):
        raise RegraNegocio(f"Carga {job.estado.lower()}")
    regra = regra_aplicavel(db, job)
    if regra is None:
        raise RegraNegocio("Esta carga não exige aprovação")
    ap = db.scalar(select(AprovacaoCarga).where(AprovacaoCarga.job_id == job.id))
    if ap is None:
        ap = AprovacaoCarga(job_id=job.id, regra_id=regra.id, solicitado_em=datetime.now())
        db.add(ap)
    ap.estado, ap.solicitado_por, ap.solicitado_em = "PENDENTE", usuario_id, datetime.now()
    ap.decidido_por = ap.decidido_em = ap.comentario = ap.checksum_aprovado = None
    db.flush()
    return ap


def decidir_aprovacao(db: Session, job: ImportacaoJob, usuario, aprovar: bool, comentario: str | None) -> AprovacaoCarga:
    from app.modules.seguranca.models import UsuarioAcesso
    ap = db.scalar(select(AprovacaoCarga).where(AprovacaoCarga.job_id == job.id))
    if ap is None or ap.estado != "PENDENTE":
        raise RegraNegocio("Não há aprovação pendente para esta carga")
    if usuario.id in (job.usuario_id, ap.solicitado_por):
        raise RegraNegocio("Quem carregou ou pediu a aprovação não aprova a própria carga")
    regra = db.get(RegraAprovacaoCarga, ap.regra_id) if ap.regra_id else None
    if regra and regra.perfil_id and not usuario.admin and not db.scalar(
            select(func.count()).select_from(UsuarioAcesso).where(UsuarioAcesso.usuario_id == usuario.id,
                                                                  UsuarioAcesso.coligada_id == job.coligada_id,
                                                                  UsuarioAcesso.perfil_id == regra.perfil_id)):
        raise RegraNegocio("Aprovação reservada ao perfil definido na regra")
    if not aprovar and not (comentario or "").strip():
        raise RegraNegocio("Informe o motivo da rejeição")
    ap.estado = "APROVADA" if aprovar else "REJEITADA"
    ap.decidido_por, ap.decidido_em, ap.comentario = usuario.id, datetime.now(), comentario
    ap.checksum_aprovado = _checksum_linhas(job) if aprovar else None
    db.flush()
    return ap


# ---- pendências e de-para -------------------------------------------------------------------------

def pendencias(db: Session, coligada_id: int, entidade: str | None = None) -> list[dict]:
    """Linhas com erro em cargas ainda abertas, agrupadas por causa (o mesmo código ausente aparece uma vez)."""
    stmt = (select(ImportacaoLinha, ImportacaoJob).join(ImportacaoJob, ImportacaoJob.id == ImportacaoLinha.job_id)
            .where(ImportacaoJob.coligada_id == coligada_id, ImportacaoLinha.estado == L_INVALIDA,
                   ImportacaoJob.estado.not_in((REVERTIDO,)))
            .order_by(ImportacaoJob.id.desc(), ImportacaoLinha.numero))
    if entidade:
        stmt = stmt.where(ImportacaoJob.entidade == entidade.upper())
    grupos: dict[tuple, dict] = {}
    for linha, job in db.execute(stmt.limit(5000)):
        causa = (linha.erros or "").split(";")[0]
        g = grupos.setdefault((job.entidade, causa), {"entidade": job.entidade, "causa": causa, "ocorrencias": 0,
                                                      "linhas": [], "campo_sugerido": None, "valor_sugerido": None})
        g["ocorrencias"] += 1
        if len(g["linhas"]) < 50:
            g["linhas"].append({"linha_id": linha.id, "job_id": job.id, "numero": linha.numero,
                                "dados": {k: v for k, v in json.loads(linha.dados).items() if k != "xml"},
                                "erros": linha.erros})
        m = re.search(r"'([^']+)'", causa)
        if m and g["valor_sugerido"] is None:
            g["valor_sugerido"] = m.group(1)
            dados = json.loads(linha.dados)
            g["campo_sugerido"] = next((k for k, v in dados.items() if str(v).strip() == m.group(1)), None)
    return sorted(grupos.values(), key=lambda g: -g["ocorrencias"])


def corrigir_linha(db: Session, linha: ImportacaoLinha, job: ImportacaoJob, novos: dict, usuario_id: int) -> ImportacaoLinha:
    from app.modules.importacao import service
    if job.estado in (CONCLUIDO, REVERTIDO):
        raise RegraNegocio(f"Carga {job.estado.lower()}: corrija na origem e carregue de novo")
    if linha.estado != L_INVALIDA:
        raise RegraNegocio("Só se corrige linha com pendência")
    dados = json.loads(linha.dados)
    dados.update({k: v for k, v in novos.items() if not str(k).startswith("_")})
    linha.dados = json.dumps(dados, ensure_ascii=False, default=str)
    service.validar(db, job, usuario_id)
    return linha


def criar_depara(db: Session, coligada_id: int, entidade: str, campo: str, origem: str, destino: str,
                 usuario_id: int) -> DeParaImportacao:
    if not campo or not origem or not destino:
        raise RegraNegocio("Informe campo, valor de origem e valor do ERP")
    existente = db.scalar(select(DeParaImportacao).where(
        DeParaImportacao.coligada_id == coligada_id, DeParaImportacao.entidade == entidade.upper(),
        DeParaImportacao.campo == campo, DeParaImportacao.valor_origem == origem))
    if existente:
        existente.valor_destino, existente.usuario_id = destino, usuario_id
        d = existente
    else:
        d = DeParaImportacao(coligada_id=coligada_id, entidade=entidade.upper(), campo=campo, valor_origem=origem,
                             valor_destino=destino, usuario_id=usuario_id)
        db.add(d)
    db.flush()
    return d


def revalidar_abertas(db: Session, coligada_id: int, entidade: str, usuario_id: int) -> int:
    """Depois de um de-para: revalida as cargas abertas da entidade que têm pendência."""
    from app.modules.importacao import service
    n = 0
    stmt = select(ImportacaoJob).where(ImportacaoJob.coligada_id == coligada_id, ImportacaoJob.invalidas > 0,
                                       ImportacaoJob.estado.not_in((CONCLUIDO, REVERTIDO)))
    if entidade != "*":
        stmt = stmt.where(ImportacaoJob.entidade == entidade.upper())
    for job in list(db.scalars(stmt)):
        job._depara_cache = None
        service.validar(db, job, usuario_id)
        n += 1
    return n
