"""ritmo_richieste_lista_vuota

Revision ID: 0111
Revises: 0109
Create Date: 2026-12-06 19:58:00.000000

"""
import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = '0111'
down_revision = '0109'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('app_settings', schema=None) as batch_op:
        batch_op.add_column(sa.Column('request_pace_seconds', sa.Float(), nullable=False, server_default='2.0'))
        batch_op.add_column(sa.Column('site_pace', sa.JSON(), nullable=True, server_default='{}'))
        batch_op.add_column(sa.Column('open_portals', sa.JSON(), nullable=True, server_default='[]'))
        batch_op.alter_column('blocked_list', existing_type=sa.Boolean(), existing_nullable=False,
                              server_default=sa.false())
        batch_op.alter_column('respect_robots', existing_type=sa.Boolean(), existing_nullable=False,
                              server_default=sa.false())
    # decisioni del capo del 06/12/2026: la lista dei portali parte vuota, robots.txt è solo informazione
    op.execute("UPDATE app_settings SET blocked_list = 0, respect_robots = 0")


def downgrade():
    # Torna solo il valore di serie: le scelte di prima su lista e robots.txt non si ripristinano (salvarle chiederebbe
    # una tabella o una colonna fuori dal modello) e le righe esistenti restano spente finché l'utente non le riaccende.
    with op.batch_alter_table('app_settings', schema=None) as batch_op:
        batch_op.alter_column('respect_robots', existing_type=sa.Boolean(), existing_nullable=False,
                              server_default=sa.true())
        batch_op.alter_column('blocked_list', existing_type=sa.Boolean(), existing_nullable=False,
                              server_default=sa.true())
        batch_op.drop_column('open_portals')
        batch_op.drop_column('site_pace')
        batch_op.drop_column('request_pace_seconds')
