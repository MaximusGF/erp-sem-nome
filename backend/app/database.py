from datetime import datetime

from sqlalchemy import DateTime, create_engine, event, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from sqlalchemy.pool import StaticPool

from app import relogio
from app.config import settings

_sqlite = settings.database_url.startswith("sqlite")


def opcoes_engine(url: str) -> dict:
    """Parâmetros do engine conforme o banco. No PostgreSQL, a sessão usa o fuso de operação (TZ): `now()` gravado
    em coluna sem fuso sai no horário local, igual ao `datetime.now()` da aplicação."""
    kwargs: dict = {"pool_pre_ping": True}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        if url in ("sqlite://", "sqlite:///:memory:"):
            kwargs["poolclass"] = StaticPool
    elif url.startswith("postgresql"):
        kwargs["connect_args"] = {"options": f"-c timezone={settings.tz}"}
        # pool por processo: com WEB_CONCURRENCY workers, o total de conexões chega a
        # workers × (DB_POOL_SIZE + DB_MAX_OVERFLOW) + 1 (liderança do agendador); fique abaixo do max_connections (100)
        kwargs.update(pool_size=settings.db_pool_size, max_overflow=settings.db_max_overflow,
                      pool_recycle=settings.db_pool_recycle, pool_timeout=settings.db_pool_timeout)
    return kwargs


engine = create_engine(settings.database_url, **opcoes_engine(settings.database_url))

if _sqlite:
    @event.listens_for(engine, "connect")
    def _sqlite_fk(dbapi_conn, _):
        dbapi_conn.execute("PRAGMA foreign_keys=ON")

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def _agora_local() -> datetime:
    # indireção: os testes simulam o relógio trocando `relogio._utc`
    return relogio.agora()


class Timestamped:
    id: Mapped[int] = mapped_column(primary_key=True)
    # o valor vem da aplicação, no fuso de operação (igual no PostgreSQL e no SQLite dos testes, cujo
    # CURRENT_TIMESTAMP é UTC); o padrão do banco fica para inserções fora do ORM
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=_agora_local, server_default=func.now())
    atualizado_em: Mapped[datetime] = mapped_column(DateTime, default=_agora_local, server_default=func.now(),
                                                    onupdate=_agora_local)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
