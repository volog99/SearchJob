"""ruoli_configurazioni_riserva

Revision ID: 0063
Revises: 0061
Create Date: 2026-11-09 23:30:00.000000

"""
from alembic import op
import sqlalchemy as sa
import sqlmodel


# revision identifiers, used by Alembic.
revision = '0063'
down_revision = '0061'
branch_labels = None
depends_on = None


def upgrade():
    # Ruoli AI (spec Selezione rapida §7.3–7.4): configurazioni con nome per utente e riserva per ruolo
    op.create_table('role_config',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('owner_id', sa.Uuid(), nullable=False),
    sa.Column('name', sqlmodel.sql.sqltypes.AutoString(length=80), nullable=False),
    sa.Column('level', sqlmodel.sql.sqltypes.AutoString(length=12), nullable=False, server_default='bilanciato'),
    sa.Column('choices', sa.JSON(), nullable=False, server_default='{}'),
    sa.Column('active', sa.Boolean(), nullable=False, server_default='0'),
    sa.Column('builtin', sa.Boolean(), nullable=False, server_default='0'),
    sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
    sa.ForeignKeyConstraint(['owner_id'], ['user.id'], name='fk_role_config_owner_id_user', ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name='pk_role_config'),
    sa.UniqueConstraint('owner_id', 'name', name='uq_role_config_owner_name')
    )
    with op.batch_alter_table('role_config', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_role_config_owner_id'), ['owner_id'], unique=False)

    with op.batch_alter_table('role_setting', schema=None) as batch_op:
        batch_op.add_column(sa.Column('fallback', sqlmodel.sql.sqltypes.AutoString(length=12), nullable=False,
                                      server_default='consigliato'))
        batch_op.add_column(sa.Column('reserve_model', sqlmodel.sql.sqltypes.AutoString(length=120), nullable=True))
        batch_op.add_column(sa.Column('reserve_reason', sqlmodel.sql.sqltypes.AutoString(length=300), nullable=True))
        batch_op.add_column(sa.Column('reserve_since', sa.DateTime(), nullable=True))


def downgrade():
    with op.batch_alter_table('role_setting', schema=None) as batch_op:
        batch_op.drop_column('reserve_since')
        batch_op.drop_column('reserve_reason')
        batch_op.drop_column('reserve_model')
        batch_op.drop_column('fallback')

    with op.batch_alter_table('role_config', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_role_config_owner_id'))

    op.drop_table('role_config')
