"""informativa

Informativa modificabile, ritmo, attesa, limiti dell'apprendimento ed esportazione (tappa I10).

Revision ID: 0133
Revises: 0132
"""
import sqlalchemy as sa
from alembic import op

revision = '0133'
down_revision = '0132'
branch_labels = None
depends_on = None

NUMBERS = (('auto_apply_site_gap_min', '20'), ('auto_apply_company_wait_days', '30'),
           ('auto_learn_min_vote', '7'), ('auto_learn_max_vote', '9'))


def upgrade() -> None:
    with op.batch_alter_table('app_settings') as batch_op:
        batch_op.add_column(sa.Column('privacy_note', sa.String(length=600), nullable=True))
        for name, default in NUMBERS:
            batch_op.add_column(sa.Column(name, sa.Integer(), nullable=False, server_default=default))
        batch_op.add_column(sa.Column('export_after_run', sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade() -> None:
    with op.batch_alter_table('app_settings') as batch_op:
        batch_op.drop_column('privacy_note')
        for name, _ in NUMBERS:
            batch_op.drop_column(name)
        batch_op.drop_column('export_after_run')
