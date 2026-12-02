"""cohort versions, a log of changes, and each person's current program

Revision ID: a7c9e1f3b5d2
Revises: f6b8d2e4a1c3
Create Date: 2026-12-10 15:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a7c9e1f3b5d2'
down_revision: Union[str, Sequence[str], None] = 'f6b8d2e4a1c3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('cohorts', schema=None) as batch_op:
        batch_op.add_column(sa.Column('version', sa.Integer(), server_default='0', nullable=False))
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.add_column(sa.Column('current_program_id', sa.String(), nullable=True))
    op.create_table(
        'cohort_changes',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('cohort_id', sa.String(), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('key', sa.String(), nullable=False),
        sa.Column('user_id', sa.String(), nullable=True),
        sa.Column('at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    with op.batch_alter_table('cohort_changes', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_cohort_changes_cohort_id'), ['cohort_id'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('cohort_changes', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_cohort_changes_cohort_id'))
    op.drop_table('cohort_changes')
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.drop_column('current_program_id')
    with op.batch_alter_table('cohorts', schema=None) as batch_op:
        batch_op.drop_column('version')
