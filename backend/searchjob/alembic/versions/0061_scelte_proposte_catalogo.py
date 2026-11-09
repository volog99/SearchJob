"""scelte_proposte_catalogo

Revision ID: 0061
Revises: 0064
Create Date: 2026-11-09 23:30:00.000000

"""
from alembic import op
import sqlalchemy as sa
import sqlmodel.sql.sqltypes


# revision identifiers, used by Alembic.
revision = '0061'
down_revision = '0064'
branch_labels = None
depends_on = None


def upgrade():
    # proposte di «Cerca con il sistema» aggiunte alla libreria o scartate per 90 giorni (spec Selezione rapida §4)
    op.create_table('catalog_decision',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('owner_id', sa.Uuid(), nullable=False),
    sa.Column('tipo', sqlmodel.sql.sqltypes.AutoString(length=40), nullable=False),
    sa.Column('key', sqlmodel.sql.sqltypes.AutoString(length=500), nullable=False),
    sa.Column('label', sqlmodel.sql.sqltypes.AutoString(length=300), nullable=False),
    sa.Column('data', sa.JSON(), nullable=True),
    sa.Column('status', sqlmodel.sql.sqltypes.AutoString(length=12), nullable=False),
    sa.Column('created_at', sqlmodel.sql.sqltypes.UTCDateTime(), nullable=False),
    sa.ForeignKeyConstraint(['owner_id'], ['user.id'], name='fk_catalog_decision_owner_id_user', ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name='pk_catalog_decision'),
    sa.UniqueConstraint('owner_id', 'tipo', 'key', name='uq_catalog_decision_owner_tipo_key')
    )
    with op.batch_alter_table('catalog_decision', schema=None) as batch_op:
        batch_op.create_index('ix_catalog_decision_owner_id', ['owner_id'], unique=False)


def downgrade():
    with op.batch_alter_table('catalog_decision', schema=None) as batch_op:
        batch_op.drop_index('ix_catalog_decision_owner_id')
    op.drop_table('catalog_decision')
