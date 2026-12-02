"""importing teams and events, and people without an email

Revision ID: c4e6a8b0d2f4
Revises: b3d5f7a9c1e2
Create Date: 2026-12-11 09:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c4e6a8b0d2f4'
down_revision: Union[str, Sequence[str], None] = 'b3d5f7a9c1e2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('people', schema=None) as batch_op:
        batch_op.alter_column('email', existing_type=sa.String(), nullable=True)
    with op.batch_alter_table('import_sources', schema=None) as batch_op:
        batch_op.add_column(sa.Column('kind', sa.String(), server_default='participants', nullable=False))
        batch_op.add_column(sa.Column('date_orders', sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('import_sources', schema=None) as batch_op:
        batch_op.drop_column('date_orders')
        batch_op.drop_column('kind')
    with op.batch_alter_table('people', schema=None) as batch_op:
        batch_op.alter_column('email', existing_type=sa.String(), nullable=False)
