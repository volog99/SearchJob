"""ritmo_richieste_lista_vuota

Revision ID: 0111
Revises: 0107
Create Date: 2026-12-06 19:58:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '0111'
down_revision = '0107'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('app_settings', schema=None) as batch_op:
        batch_op.add_column(sa.Column('request_pace_seconds', sa.Float(), nullable=False, server_default='2.0'))
        batch_op.add_column(sa.Column('site_pace', sa.JSON(), nullable=True, server_default='{}'))
        batch_op.alter_column('blocked_list', existing_type=sa.Boolean(), existing_nullable=False,
                              server_default=sa.false())
    op.execute("UPDATE app_settings SET blocked_list = 0")  # decisione del 06/12/2026: la lista parte vuota


def downgrade():
    with op.batch_alter_table('app_settings', schema=None) as batch_op:
        batch_op.alter_column('blocked_list', existing_type=sa.Boolean(), existing_nullable=False,
                              server_default=sa.true())
        batch_op.drop_column('site_pace')
        batch_op.drop_column('request_pace_seconds')
