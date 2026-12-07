"""informativa

Testo dell'informativa privacy modificabile (invio automatico, tappa I10).

Revision ID: 0133
Revises: 0131
"""
import sqlalchemy as sa
from alembic import op

revision = '0133'
down_revision = '0131'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('app_settings') as batch_op:
        batch_op.add_column(sa.Column('privacy_note', sa.String(length=600), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('app_settings') as batch_op:
        batch_op.drop_column('privacy_note')
