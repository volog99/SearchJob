"""accensione

Tappa I11 (spec dell'invio automatico §6.3): da qui «Da solo» invia davvero. Un interruttore acceso prima, quando
non inviava nulla, non vale come scelta di inviare da solo: riparte spento e il capo lo riaccende se vuole.

Revision ID: 0135
Revises: 0134
"""
from alembic import op

revision = '0135'
down_revision = '0134'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("UPDATE app_settings SET auto_apply = false")


def downgrade() -> None:
    pass  # all'indietro non si riaccende nulla
