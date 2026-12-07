"""formato_date_utente

Revision ID: 0115
Revises: 0113
Create Date: 2026-12-07 07:30:00.000000

"""
from alembic import op
import sqlalchemy as sa
import sqlmodel.sql.sqltypes


# revision identifiers, used by Alembic.
revision = '0115'
down_revision = '0114'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('user', schema=None) as batch_op:
        batch_op.add_column(sa.Column('date_format', sqlmodel.sql.sqltypes.AutoString(length=10), nullable=False,
                                      server_default='numerico'))


def downgrade():
    with op.batch_alter_table('user', schema=None) as batch_op:
        batch_op.drop_column('date_format')
