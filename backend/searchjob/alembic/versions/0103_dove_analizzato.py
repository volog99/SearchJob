"""Dove l'AI ha analizzato il testo di un documento (pc o cloud).

Revision ID: 0103
Revises: 0102
"""

import sqlalchemy as sa
import sqlmodel
from alembic import op

revision = '0103'
down_revision = '0102'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('document') as batch_op:
        batch_op.add_column(sa.Column('analyzed_on', sqlmodel.sql.sqltypes.AutoString(length=5), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('document') as batch_op:
        batch_op.drop_column('analyzed_on')
