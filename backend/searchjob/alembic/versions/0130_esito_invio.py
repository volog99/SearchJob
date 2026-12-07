"""esito_invio

Esito dell'invio sulla candidatura (spec dell'invio automatico §4.6): confermata | in_attesa | incerto.

Revision ID: 0130
Revises: 0129
Create Date: 2026-12-07 18:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
import sqlmodel.sql.sqltypes


# revision identifiers, used by Alembic.
revision = '0130'
down_revision = '0129'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('application', schema=None) as batch_op:
        batch_op.add_column(sa.Column('outcome', sqlmodel.sql.sqltypes.AutoString(length=12), nullable=True))


def downgrade():
    with op.batch_alter_table('application', schema=None) as batch_op:
        batch_op.drop_column('outcome')
