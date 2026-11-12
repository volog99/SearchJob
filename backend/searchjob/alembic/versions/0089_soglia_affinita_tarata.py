"""soglia_affinita_tarata: prefiltro dell'affinità da 25 % a 15 % (tarata su ~400 annunci veri)

Revision ID: 0089
Revises: 0088
Create Date: 2026-11-12 10:00:00

Cambia solo chi non ha mai toccato il valore e ha il prefiltro spento (25 era il valore di serie).
"""
from alembic import op

revision = '0089'
down_revision = '0088'
branch_labels = None
depends_on = None


def upgrade():
    op.execute("UPDATE app_settings SET affinity_threshold = 15 "
               "WHERE affinity_threshold = 25 AND affinity_prefilter = 0")
    with op.batch_alter_table('app_settings', schema=None) as batch_op:
        batch_op.alter_column('affinity_threshold', server_default='15')


def downgrade():
    with op.batch_alter_table('app_settings', schema=None) as batch_op:
        batch_op.alter_column('affinity_threshold', server_default='25')
