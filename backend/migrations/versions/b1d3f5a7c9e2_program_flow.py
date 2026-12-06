"""program flow: attendance taken, check-in codes, personal pages,
submissions, nudge follow-ups, excuses with an end, partner stages,
and an activity log with each subject's last-seen status

Revision ID: b1d3f5a7c9e2
Revises: a9c1e3f5b7d9
Create Date: 2026-12-11 22:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'b1d3f5a7c9e2'
down_revision: Union[str, Sequence[str], None] = 'a9c1e3f5b7d9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

FOREIGN_KEYS = [
    ('submissions', 'submissions_cohort_id_fkey'),
    ('submissions', 'submissions_requirement_id_fkey'),
    ('activities', 'activities_cohort_id_fkey'),
    ('status_marks', 'status_marks_cohort_id_fkey'),
]


def upgrade() -> None:
    with op.batch_alter_table('cohorts') as b:
        b.add_column(sa.Column('swept_on', sa.Date(), nullable=True))
    with op.batch_alter_table('enrollments') as b:
        b.add_column(sa.Column('access_token', sa.String(), nullable=True))
        b.create_index('ix_enrollments_access_token', ['access_token'], unique=True)
    with op.batch_alter_table('teams') as b:
        b.add_column(sa.Column('access_token', sa.String(), nullable=True))
        b.create_index('ix_teams_access_token', ['access_token'], unique=True)
    with op.batch_alter_table('partners') as b:
        b.add_column(sa.Column('stage', sa.String(), nullable=True))
        b.add_column(sa.Column('checklist', sa.JSON(), nullable=True))
    with op.batch_alter_table('nudges') as b:
        b.add_column(sa.Column('follow_up_on', sa.Date(), nullable=True))
        b.add_column(sa.Column('resolved_on', sa.Date(), nullable=True))
        b.add_column(sa.Column('outcome', sa.String(), nullable=True))
    with op.batch_alter_table('completions') as b:
        b.add_column(sa.Column('source', sa.String(), nullable=True))
    with op.batch_alter_table('exemptions') as b:
        b.add_column(sa.Column('until', sa.Date(), nullable=True))
    with op.batch_alter_table('events') as b:
        b.add_column(sa.Column('checkin_code', sa.String(), nullable=True))
        b.add_column(sa.Column('attendance_taken', sa.Boolean(), server_default=sa.false(), nullable=False))
        b.create_index('ix_events_checkin_code', ['checkin_code'], unique=True)
    # Rules that flagged "missing" now say "late": fixable, not impossible.
    op.execute("UPDATE rules SET status = 'late' WHERE status = 'missing'")

    op.create_table(
        'submissions',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('cohort_id', sa.String(), nullable=False),
        sa.Column('requirement_id', sa.String(), nullable=False),
        sa.Column('subject_id', sa.String(), nullable=False),
        sa.Column('url', sa.String(), nullable=True),
        sa.Column('text', sa.Text(), nullable=True),
        sa.Column('submitted_by', sa.String(), nullable=True),
        sa.Column('submitted_on', sa.Date(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['cohort_id'], ['cohorts.id'], name='submissions_cohort_id_fkey'),
        sa.ForeignKeyConstraint(['requirement_id'], ['requirements.id'], name='submissions_requirement_id_fkey'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_submissions_cohort_id', 'submissions', ['cohort_id'])
    op.create_index('ix_submissions_requirement_id', 'submissions', ['requirement_id'])
    op.create_index('ix_submissions_subject_id', 'submissions', ['subject_id'])
    op.create_table(
        'activities',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('cohort_id', sa.String(), nullable=False),
        sa.Column('subject_type', sa.String(), nullable=False),
        sa.Column('subject_id', sa.String(), nullable=False),
        sa.Column('kind', sa.String(), nullable=False),
        sa.Column('text', sa.Text(), nullable=False),
        sa.Column('tone', sa.String(), nullable=True),
        sa.Column('actor', sa.String(), nullable=True),
        sa.Column('on', sa.Date(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['cohort_id'], ['cohorts.id'], name='activities_cohort_id_fkey'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_activities_cohort_id', 'activities', ['cohort_id'])
    op.create_index('ix_activities_subject_id', 'activities', ['subject_id'])
    op.create_index('ix_activities_on', 'activities', ['on'])
    op.create_table(
        'status_marks',
        sa.Column('cohort_id', sa.String(), nullable=False),
        sa.Column('subject_id', sa.String(), nullable=False),
        sa.Column('status', sa.String(), nullable=False),
        sa.Column('since', sa.Date(), nullable=False),
        sa.ForeignKeyConstraint(['cohort_id'], ['cohorts.id'], name='status_marks_cohort_id_fkey'),
        sa.PrimaryKeyConstraint('cohort_id', 'subject_id'),
    )
    # On Postgres, links between rows are checked when a change is saved (see e7a9c1d3f5b7).
    if op.get_context().dialect.name == 'postgresql':
        for table, name in FOREIGN_KEYS:
            op.execute(f'ALTER TABLE {table} ALTER CONSTRAINT {name} DEFERRABLE INITIALLY DEFERRED')


def downgrade() -> None:
    op.drop_table('status_marks')
    op.drop_table('activities')
    op.drop_table('submissions')
    op.execute("UPDATE rules SET status = 'missing' WHERE status = 'late'")
    with op.batch_alter_table('events') as b:
        b.drop_index('ix_events_checkin_code')
        b.drop_column('attendance_taken')
        b.drop_column('checkin_code')
    with op.batch_alter_table('exemptions') as b:
        b.drop_column('until')
    with op.batch_alter_table('completions') as b:
        b.drop_column('source')
    with op.batch_alter_table('nudges') as b:
        b.drop_column('outcome')
        b.drop_column('resolved_on')
        b.drop_column('follow_up_on')
    with op.batch_alter_table('partners') as b:
        b.drop_column('checklist')
        b.drop_column('stage')
    with op.batch_alter_table('teams') as b:
        b.drop_index('ix_teams_access_token')
        b.drop_column('access_token')
    with op.batch_alter_table('enrollments') as b:
        b.drop_index('ix_enrollments_access_token')
        b.drop_column('access_token')
    with op.batch_alter_table('cohorts') as b:
        b.drop_column('swept_on')
