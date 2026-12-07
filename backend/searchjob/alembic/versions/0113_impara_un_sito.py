"""impara_un_sito

Revision ID: 0113
Revises: 0111
Create Date: 2026-12-06 22:30:00.000000

"""
from alembic import op
import sqlalchemy as sa
import sqlmodel.sql.sqltypes


# revision identifiers, used by Alembic.
revision = '0113'
down_revision = '0111'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('site_learning',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('source_id', sa.Uuid(), nullable=False),
    sa.Column('profile_id', sa.Uuid(), nullable=False),
    sa.Column('status', sqlmodel.sql.sqltypes.AutoString(length=12), nullable=False),
    sa.Column('step', sqlmodel.sql.sqltypes.AutoString(length=12), nullable=False),
    sa.Column('login_url', sqlmodel.sql.sqltypes.AutoString(length=1000), nullable=True),
    sa.Column('question', sqlmodel.sql.sqltypes.AutoString(length=1200), nullable=True),
    sa.Column('answer', sqlmodel.sql.sqltypes.AutoString(length=20), nullable=True),
    sa.Column('captchas', sa.Integer(), nullable=False),
    sa.Column('confirmed', sa.Boolean(), nullable=False),
    sa.Column('only_login', sa.Boolean(), nullable=False),
    sa.Column('login_ok', sa.Boolean(), nullable=False),
    sa.Column('events', sa.JSON(), nullable=True),
    sa.Column('draft', sa.JSON(), nullable=True),
    sa.Column('updated_at', sqlmodel.sql.sqltypes.UTCDateTime(), nullable=False),
    sa.ForeignKeyConstraint(['profile_id'], ['profile.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['source_id'], ['source.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('site_learning', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_site_learning_profile_id'), ['profile_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_site_learning_source_id'), ['source_id'], unique=True)


def downgrade():
    with op.batch_alter_table('site_learning', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_site_learning_source_id'))
        batch_op.drop_index(batch_op.f('ix_site_learning_profile_id'))
    op.drop_table('site_learning')
