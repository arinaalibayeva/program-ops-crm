"""check links between rows when a change is saved, on Postgres too

Revision ID: e7a9c1d3f5b7
Revises: d5f7b9c1e3a5
Create Date: 2026-12-11 14:00:00

SQLite already does (db.py turns on defer_foreign_keys). Postgres checked each
row at once, so saving a program and its cohort together could be refused.
Only Postgres needs changing; SQLite can't alter a constraint and doesn't need to.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'e7a9c1d3f5b7'
down_revision: Union[str, Sequence[str], None] = 'd5f7b9c1e3a5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

FOREIGN_KEYS = sa.text(
    "SELECT tc.table_name, tc.constraint_name FROM information_schema.table_constraints tc "
    "WHERE tc.constraint_type = 'FOREIGN KEY' AND tc.table_schema = current_schema()"
)


def _set(timing: str) -> None:
    connection = op.get_bind()
    if connection.dialect.name != "postgresql":
        return
    for table, name in connection.execute(FOREIGN_KEYS).all():
        op.execute(f'ALTER TABLE "{table}" ALTER CONSTRAINT "{name}" {timing}')


def upgrade() -> None:
    _set("DEFERRABLE INITIALLY DEFERRED")


def downgrade() -> None:
    _set("NOT DEFERRABLE")
