"""esito_invio

Esito dell'invio sulla candidatura (spec dell'invio automatico §4.6): confermata | in_attesa | incerto.
Unisce anche le due teste del ramo dell'invio (0116 cancello, 0120 ricette).

Revision ID: 0124
Revises: 0116, 0120
Create Date: 2026-12-07 18:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
import sqlmodel.sql.sqltypes


# revision identifiers, used by Alembic.
revision = '0124'
down_revision = ('0116', '0120')
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('application', schema=None) as batch_op:
        batch_op.add_column(sa.Column('outcome', sqlmodel.sql.sqltypes.AutoString(length=12), nullable=True))


def downgrade():
    with op.batch_alter_table('application', schema=None) as batch_op:
        batch_op.drop_column('outcome')
