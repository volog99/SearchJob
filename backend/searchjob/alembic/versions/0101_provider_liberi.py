"""provider_liberi: `role_setting.chosen_at` (scelta iniziale del provider, spec Provider AI liberi §6) e
`document.cloud_image_ok` (immagine intera al cloud ricordata per un documento, §5.2)

Nessun riempimento: i `RoleSetting` già presenti restano «da scegliere» (`chosen_at` vuoto); i documenti già
presenti hanno `cloud_image_ok` falso (`server_default`), mai vuoto.

Revision ID: 0101
Revises: 0100
Create Date: 2026-12-05 01:29:50.121325

"""
import sqlalchemy as sa
import sqlmodel.sql.sqltypes
from alembic import op

# revision identifiers, used by Alembic.
revision = '0101'
down_revision = '0100'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('role_setting', schema=None) as batch_op:
        batch_op.add_column(sa.Column('chosen_at', sqlmodel.sql.sqltypes.UTCDateTime(), nullable=True))
    with op.batch_alter_table('document', schema=None) as batch_op:
        batch_op.add_column(sa.Column('cloud_image_ok', sa.Boolean(), server_default='0', nullable=False))


def downgrade():
    with op.batch_alter_table('document', schema=None) as batch_op:
        batch_op.drop_column('cloud_image_ok')
    with op.batch_alter_table('role_setting', schema=None) as batch_op:
        batch_op.drop_column('chosen_at')
