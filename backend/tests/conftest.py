import os
import sqlite3

# TEST_DATABASE_URL permite rodar a suíte contra PostgreSQL (padrão: SQLite em memória)
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", "sqlite://")
os.environ["SEED_DEMO"] = "true"
os.environ["AGENDADOR_ATIVO"] = "false"  # os testes chamam as rotinas diretamente
os.environ["VIGILANCIA_ATIVA"] = "false"  # toda a suíte sai do mesmo IP; test_vigilancia liga e ajusta os limites
os.environ["ADMIN_PASSWORD"] = "Teste@1234"
os.environ.setdefault("ENCRYPTION_KEY", "chave-de-teste-para-certificados")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402

# O SQLite não aplica VARCHAR(n); o PostgreSQL recusa. Nos testes, gravar texto maior que a coluna é erro, para o
# problema aparecer aqui e não na subida em produção.
from sqlalchemy import String, event  # noqa: E402
from sqlalchemy.orm import Session as _Sessao  # noqa: E402


@event.listens_for(_Sessao, "before_flush")
def _conferir_tamanho_texto(sessao, _contexto, _instancias):
    for obj in list(sessao.new) + list(sessao.dirty):
        tabela = getattr(obj, "__table__", None)
        if tabela is None:
            continue
        for coluna in tabela.columns:
            if isinstance(coluna.type, String) and coluna.type.length:
                valor = getattr(obj, coluna.key, None)
                if isinstance(valor, str) and len(valor) > coluna.type.length:
                    raise ValueError(f"{tabela.name}.{coluna.name}: {len(valor)} caracteres em VARCHAR({coluna.type.length})"
                                     f" — o PostgreSQL recusaria: {valor[:60]!r}")


# Banco modelo: o esquema e a carga de demonstração são montados uma vez; cada teste recebe uma cópia restaurada
# pelo backup nativo do SQLite (milissegundos, em vez de recriar ~300 tabelas e a carga a cada teste).
_EM_MEMORIA = engine.url.get_backend_name() == "sqlite" and engine.url.database in (None, "", ":memory:")
_modelo: sqlite3.Connection | None = None


def _restaurar_modelo() -> bool:
    """Copia o banco modelo sobre a conexão do teste. Falso quando ainda não há modelo (ou não é SQLite em memória)."""
    if not _EM_MEMORIA or _modelo is None:
        app.state.banco_pronto = False
        Base.metadata.drop_all(engine)
        return False
    conexao = engine.raw_connection()
    try:
        _modelo.backup(conexao.driver_connection)
    finally:
        conexao.close()  # StaticPool: devolve a conexão única ao pool, sem fechá-la
    app.state.banco_pronto = True  # a subida da API não precisa recriar esquema nem carga
    return True


def _guardar_modelo() -> None:
    global _modelo
    if not _EM_MEMORIA or _modelo is not None:
        return
    conexao = engine.raw_connection()
    try:
        _modelo = sqlite3.connect(":memory:", check_same_thread=False)
        conexao.driver_connection.backup(_modelo)
    finally:
        conexao.close()


@pytest.fixture()
def client():
    from app.limite_login import limitador
    from app.modules.integracoes.plataforma import zerar_cotas
    _restaurar_modelo()
    zerar_cotas()  # a cota por credencial é contada em memória; ids de credencial se repetem entre testes
    limitador.zerar()  # falhas de login por IP também (todos os testes chegam do mesmo "IP")
    with TestClient(app) as c:  # a subida cria o esquema e a carga só no primeiro teste (depois já existem)
        _guardar_modelo()
        r = c.post("/api/auth/login", data={"username": "admin@erp.local", "password": "Teste@1234"})
        assert r.status_code == 200, r.text
        c.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
        yield c
