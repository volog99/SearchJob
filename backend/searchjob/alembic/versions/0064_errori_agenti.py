"""errori degli agenti e regole apprese

Revision ID: 0064
Revises: 0060
Create Date: 2026-11-09 23:00:00

"""
from alembic import op
import sqlalchemy as sa
import sqlmodel.sql.sqltypes


# revision identifiers, used by Alembic.
revision = '0064'
down_revision = '0060'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('agent_error',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('role', sqlmodel.sql.sqltypes.AutoString(length=60), nullable=False),
    sa.Column('kind', sqlmodel.sql.sqltypes.AutoString(length=60), nullable=False),
    sa.Column('severity', sqlmodel.sql.sqltypes.AutoString(length=10), server_default='medio', nullable=False),
    sa.Column('status', sqlmodel.sql.sqltypes.AutoString(length=10), server_default='aperto', nullable=False),
    sa.Column('count', sa.Integer(), server_default='1', nullable=False),
    sa.Column('first_at', sqlmodel.sql.sqltypes.UTCDateTime(), nullable=False),
    sa.Column('last_at', sqlmodel.sql.sqltypes.UTCDateTime(), nullable=False),
    sa.Column('samples', sa.JSON(), nullable=False),
    sa.Column('repeated_after_rule', sa.Boolean(), server_default=sa.false(), nullable=False),
    sa.Column('proposal', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
    sa.Column('proposal_reason', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
    sa.PrimaryKeyConstraint('id', name='pk_agent_error'),
    sa.UniqueConstraint('role', 'kind', name='uq_agent_error_role_kind')
    )
    op.create_table('role_rule',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('role', sqlmodel.sql.sqltypes.AutoString(length=60), nullable=False),
    sa.Column('text', sqlmodel.sql.sqltypes.AutoString(length=300), nullable=False),
    sa.Column('active', sa.Boolean(), server_default=sa.true(), nullable=False),
    sa.Column('agent_error_id', sa.Uuid(), nullable=True),
    sa.Column('created_at', sqlmodel.sql.sqltypes.UTCDateTime(), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.ForeignKeyConstraint(['agent_error_id'], ['agent_error.id'], name='fk_role_rule_agent_error_id',
                            ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name='pk_role_rule')
    )
    with op.batch_alter_table('role_rule', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_role_rule_role'), ['role'], unique=False)


def downgrade():
    with op.batch_alter_table('role_rule', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_role_rule_role'))
    op.drop_table('role_rule')
    op.drop_table('agent_error')
