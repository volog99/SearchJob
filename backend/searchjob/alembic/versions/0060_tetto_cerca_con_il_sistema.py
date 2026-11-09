"""tetto_cerca_con_il_sistema

Revision ID: 0060
Revises: 0059
Create Date: 2026-11-09 23:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '0060'
down_revision = '0059'
branch_labels = None
depends_on = None


def upgrade():
    # «Cerca con il sistema» (spec Selezione rapida §4): tetto di spesa AI al mese, 1 € di default
    with op.batch_alter_table('app_settings', schema=None) as batch_op:
        batch_op.add_column(sa.Column('system_search_monthly_cap_eur', sa.Float(), nullable=False,
                                      server_default='1.0'))


def downgrade():
    with op.batch_alter_table('app_settings', schema=None) as batch_op:
        batch_op.drop_column('system_search_monthly_cap_eur')
