"""fonte_non_risponde

Revision ID: 0110
Revises: 0109
Create Date: 2026-12-07 00:50:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '0110'
down_revision = '0109'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('app_settings', schema=None) as batch_op:
        batch_op.add_column(sa.Column('source_notify_after', sa.Integer(), server_default='3', nullable=True))
        batch_op.add_column(sa.Column('source_off_after', sa.Integer(), nullable=True))


def downgrade():
    with op.batch_alter_table('app_settings', schema=None) as batch_op:
        batch_op.drop_column('source_off_after')
        batch_op.drop_column('source_notify_after')
