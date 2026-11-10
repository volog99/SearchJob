"""abbonamento_proprietario

Revision ID: 0065
Revises: 0062
Create Date: 2026-11-10 09:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '0065'
down_revision = '0062'
branch_labels = None
depends_on = None


def upgrade():
    # Abbonamento (spec §4.1): l'amministratore che lo attiva è il solo che può usarlo (vuoto = nessuno)
    with op.batch_alter_table('provider_connection', schema=None) as batch_op:
        batch_op.add_column(sa.Column('owner_id', sa.Uuid(), nullable=True))
        batch_op.create_foreign_key('fk_provider_connection_owner_id_user', 'user', ['owner_id'], ['id'],
                                    ondelete='CASCADE')
    # Un tipo «abbonamento» su un altro provider (vecchi dati incoerenti) torna una normale chiave API
    op.execute("UPDATE provider_connection SET kind = 'api' "
               "WHERE kind = 'abbonamento' AND provider != 'claude_abbonamento'")


def downgrade():
    with op.batch_alter_table('provider_connection', schema=None) as batch_op:
        batch_op.drop_constraint('fk_provider_connection_owner_id_user', type_='foreignkey')
        batch_op.drop_column('owner_id')
