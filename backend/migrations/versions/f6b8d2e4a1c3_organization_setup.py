"""organization setup from the sign-up questions

Revision ID: f6b8d2e4a1c3
Revises: e5a7c3d1b2f4
Create Date: 2026-12-10 12:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'f6b8d2e4a1c3'
down_revision: Union[str, Sequence[str], None] = 'e5a7c3d1b2f4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Empty for existing organizations, which then use the defaults.
    with op.batch_alter_table('organizations', schema=None) as batch_op:
        batch_op.add_column(sa.Column('setup', sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('organizations', schema=None) as batch_op:
        batch_op.drop_column('setup')
