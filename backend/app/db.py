from collections.abc import Iterator

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import settings


def normalize_url(url: str) -> str:
    """Hosted providers hand out postgres:// URLs; SQLAlchemy needs the driver named."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    return url


def enforce_foreign_keys(engine: Engine) -> Engine:
    """SQLite ignores foreign keys unless each connection turns them on, so a
    bug could leave rows pointing at nothing. Postgres always checks them.

    They're checked when a transaction commits rather than after each statement
    (defer_foreign_keys): the models have no relationships to tell SQLAlchemy
    which rows to insert first, so only the finished change is judged.

    Postgres does the same through the constraints themselves, made DEFERRABLE
    INITIALLY DEFERRED by migration e7a9c1d3f5b7. A later migration that adds a
    foreign key should do the same on Postgres, as f8b0d2e4a6c8 does. (Not in
    the models: SQLite records it, and the models would then differ from it.)"""
    if engine.dialect.name == "sqlite":

        @event.listens_for(engine, "connect")
        def _on(connection, _record):
            # SQLAlchemy starts transactions itself (below) instead of the
            # driver doing it later on its own, so the setting lands inside one.
            connection.isolation_level = None
            cursor = connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        @event.listens_for(engine, "begin")
        def _begin(connection):
            connection.exec_driver_sql("BEGIN")
            # Resets at every commit and rollback, so it's set for each transaction.
            connection.exec_driver_sql("PRAGMA defer_foreign_keys=ON")

    return engine


# Migrations use their own engine (migrations/env.py), since SQLite rebuilds
# tables to change them, which foreign key checks would get in the way of.
engine = enforce_foreign_keys(create_engine(normalize_url(settings.database_url)))
SessionLocal = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_session() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session
