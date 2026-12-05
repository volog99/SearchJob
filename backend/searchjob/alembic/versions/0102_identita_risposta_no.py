"""identita_risposta_no: `document.identity_user_says_no` (risposta «No» a «È un documento d'identità?» per un
documento nel dubbio, spec Provider AI liberi §5.3)

Nessun riempimento: i documenti già presenti hanno la colonna falsa (`server_default`), cioè «nel dubbio è identità»
come prima.

Revision ID: 0102
Revises: 0101
Create Date: 2026-12-05 12:00:00.000000

"""
import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = '0102'
down_revision = '0101'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('document', schema=None) as batch_op:
        batch_op.add_column(sa.Column('identity_user_says_no', sa.Boolean(), server_default='0', nullable=False))


def downgrade():
    with op.batch_alter_table('document', schema=None) as batch_op:
        batch_op.drop_column('identity_user_says_no')
