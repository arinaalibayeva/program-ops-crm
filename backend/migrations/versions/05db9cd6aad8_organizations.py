"""organizations

Adds organizations, which own programs, staff accounts and people. Everything
already in the database becomes the demo organization's, since until now there
was only ever one set of data.

Revision ID: 05db9cd6aad8
Revises: c4e8a1f2b905
Create Date: 2026-12-07 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '05db9cd6aad8'
down_revision: Union[str, Sequence[str], None] = 'c4e8a1f2b905'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

DEMO_ORG_ID = 'org-demo'
DEMO_ORG_NAME = 'Demo organization'
OWNED = ('programs', 'users', 'people')


def upgrade() -> None:
    """Upgrade schema."""
    organizations = op.create_table(
        'organizations',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.execute(organizations.insert().values(id=DEMO_ORG_ID, name=DEMO_ORG_NAME, created_at=sa.func.now()))

    # Add the column empty, give existing rows to the demo organization, then require it.
    for table in OWNED:
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.add_column(sa.Column('organization_id', sa.String(), nullable=True))
        op.execute(sa.text(f"UPDATE {table} SET organization_id = :org").bindparams(org=DEMO_ORG_ID))
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.alter_column('organization_id', existing_type=sa.String(), nullable=False)
            batch_op.create_foreign_key(
                f'fk_{table}_organization_id', 'organizations', ['organization_id'], ['id']
            )
            batch_op.create_index(batch_op.f(f'ix_{table}_organization_id'), ['organization_id'], unique=False)

    # The same email can now be a participant in two organizations, each with its own record.
    with op.batch_alter_table('people', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_people_email'))
        batch_op.create_index(batch_op.f('ix_people_email'), ['email'], unique=False)
        batch_op.create_unique_constraint('uq_people_organization_email', ['organization_id', 'email'])


def downgrade() -> None:
    """Downgrade schema. Only safe while there's one organization: emails must be unique again."""
    with op.batch_alter_table('people', schema=None) as batch_op:
        batch_op.drop_constraint('uq_people_organization_email', type_='unique')
        batch_op.drop_index(batch_op.f('ix_people_email'))
        batch_op.create_index(batch_op.f('ix_people_email'), ['email'], unique=True)
    for table in reversed(OWNED):
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.drop_index(batch_op.f(f'ix_{table}_organization_id'))
            batch_op.drop_constraint(f'fk_{table}_organization_id', type_='foreignkey')
            batch_op.drop_column('organization_id')
    op.drop_table('organizations')
