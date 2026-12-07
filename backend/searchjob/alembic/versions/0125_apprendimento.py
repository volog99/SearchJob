"""apprendimento

Unisce le teste 0122 e 0124. Motivo nel registro delle modifiche; esperimenti: 30 invii per variante e tetto 60
(solo se ancora di serie); tetto di «Da solo» al massimo 5 al giorno (spec dell'invio automatico §7).

Revision ID: 0125
Revises: 0122, 0124
Create Date: 2026-12-07 21:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
import sqlmodel.sql.sqltypes


# revision identifiers, used by Alembic.
revision = '0125'
down_revision = ('0122', '0124')
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('setting_change', schema=None) as batch_op:
        batch_op.add_column(sa.Column('reason', sqlmodel.sql.sqltypes.AutoString(length=300), nullable=True))
    op.execute("UPDATE app_settings SET exp_min_n = 30 WHERE exp_min_n = 15")
    op.execute("UPDATE app_settings SET exp_cap = 60 WHERE exp_cap = 40")
    op.execute("UPDATE app_settings SET auto_apply_daily_cap = 5 WHERE auto_apply_daily_cap > 5")


def downgrade():
    with op.batch_alter_table('setting_change', schema=None) as batch_op:
        batch_op.drop_column('reason')
