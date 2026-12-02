"""The migrations build exactly the tables the models describe.

Tests make their tables straight from the models, but real databases are built
by the migrations. This catches a model change without a migration (or a
migration that doesn't match), which every other test would miss."""

from pathlib import Path

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine

from app.config import settings
from app.db import Base

BACKEND = Path(__file__).resolve().parent.parent


def test_migrations_match_the_models(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'migrated.db'}"
    # migrations/env.py reads the database from settings.
    monkeypatch.setattr(settings, "database_url", url)
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "migrations"))
    command.upgrade(config, "head")

    with create_engine(url).connect() as connection:
        differences = compare_metadata(MigrationContext.configure(connection), Base.metadata)
    assert differences == [], "Models and migrations differ; add a migration:\n" + "\n".join(map(str, differences))


def test_migrations_go_back_down(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "database_url", f"sqlite:///{tmp_path / 'down.db'}")
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "migrations"))
    command.upgrade(config, "head")
    command.downgrade(config, "-2")
    command.upgrade(config, "head")
