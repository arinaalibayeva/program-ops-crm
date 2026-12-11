"""keeping a program's events in a Google calendar

Revision ID: f8b0d2e4a6c8
Revises: e7a9c1d3f5b7
Create Date: 2026-12-11 17:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'f8b0d2e4a6c8'
down_revision: Union[str, Sequence[str], None] = 'e7a9c1d3f5b7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    op.create_table(
        'google_calendars',
        sa.Column('program_id', sa.String(), nullable=False),
        sa.Column('google_email', sa.String(), nullable=False),
        sa.Column('calendar_id', sa.String(), nullable=False),
        sa.Column('refresh_token', sa.Text(), nullable=False),
        sa.Column('access_token', sa.Text(), nullable=True),
        sa.Column('access_expires_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('connected_by', sa.String(), nullable=False),
        sa.Column('connected_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('synced_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('problem', sa.String(), nullable=True),
        sa.Column('needs_reconnect', sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.ForeignKeyConstraint(['program_id'], ['programs.id'], name='google_calendars_program_id_fkey'),
        sa.PrimaryKeyConstraint('program_id'),
    )
    op.create_table(
        'google_events',
        sa.Column('program_id', sa.String(), nullable=False),
        sa.Column('event_id', sa.String(), nullable=False),
        sa.Column('google_id', sa.String(), nullable=False),
        sa.Column('fingerprint', sa.String(), nullable=False),
        sa.ForeignKeyConstraint(['program_id'], ['programs.id'], name='google_events_program_id_fkey'),
        sa.PrimaryKeyConstraint('program_id', 'event_id'),
    )
    # On Postgres, links between rows are checked when a change is saved, as
    # everywhere else (see migration e7a9c1d3f5b7).
    if op.get_context().dialect.name == 'postgresql':
        for table in ('google_calendars', 'google_events'):
            op.execute(f'ALTER TABLE {table} ALTER CONSTRAINT {table}_program_id_fkey DEFERRABLE INITIALLY DEFERRED')

def downgrade() -> None:
    op.drop_table('google_events')
    op.drop_table('google_calendars')
