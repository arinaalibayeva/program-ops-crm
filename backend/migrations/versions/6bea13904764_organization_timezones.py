"""organization time zones

Each organization's "today", deadlines and event times follow its own time
zone. Existing organizations start on UTC; a manager can change it in settings.

Revision ID: 6bea13904764
Revises: 05db9cd6aad8
Create Date: 2026-12-09 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '6bea13904764'
down_revision: Union[str, Sequence[str], None] = '05db9cd6aad8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table('organizations', schema=None) as batch_op:
        batch_op.add_column(sa.Column('timezone', sa.String(), server_default='UTC', nullable=False))


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('organizations', schema=None) as batch_op:
        batch_op.drop_column('timezone')
