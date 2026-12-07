"""andamento_invio

Dati di «Andamento» sulla candidatura (spec funzioni §2.9, contratto C0 dell'invio): chi ha inviato, codice
dell'ultima fermata e secondi del capo. Candidature di prima: `sent_by` vuoto = «non noto», `capo_seconds` 0.

Revision ID: 0132
Revises: 0131
Create Date: 2026-12-07 19:10:35.178089

"""
from alembic import op
import sqlalchemy as sa
import sqlmodel.sql.sqltypes


# revision identifiers, used by Alembic.
revision = '0132'
down_revision = '0131'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('application', schema=None) as batch_op:
        batch_op.add_column(sa.Column('sent_by', sqlmodel.sql.sqltypes.AutoString(length=10), nullable=True))
        batch_op.add_column(sa.Column('stop_code', sqlmodel.sql.sqltypes.AutoString(length=30), nullable=True))
        batch_op.add_column(sa.Column('capo_seconds', sa.Integer(), server_default='0', nullable=False))


def downgrade():
    with op.batch_alter_table('application', schema=None) as batch_op:
        batch_op.drop_column('capo_seconds')
        batch_op.drop_column('stop_code')
        batch_op.drop_column('sent_by')
