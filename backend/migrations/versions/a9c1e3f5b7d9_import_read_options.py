"""how a synced sheet is read: its header row and grouped rows

Revision ID: a9c1e3f5b7d9
Revises: f8b0d2e4a6c8
Create Date: 2026-12-11 19:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a9c1e3f5b7d9'
down_revision: Union[str, Sequence[str], None] = 'f8b0d2e4a6c8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('import_sources', schema=None) as batch_op:
        batch_op.add_column(sa.Column('read_options', sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('import_sources', schema=None) as batch_op:
        batch_op.drop_column('read_options')
