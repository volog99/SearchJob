"""contatti_origine: `Contact.origin` («manuale» per i contatti già presenti, «linkedin» per la rete importata)

Revision ID: 0117
Revises: 0115
Create Date: 2026-12-07 15:09:13.238814

"""
from alembic import op
import sqlalchemy as sa
import sqlmodel.sql.sqltypes


# revision identifiers, used by Alembic.
revision = '0117'
down_revision = '0115'
branch_labels = None
depends_on = None


# Niente `batch_alter_table`: su SQLite il ritorno ricreerebbe `contact` e perderebbe i trigger della ricerca
# veloce (`contact_fts_*`, migrazione 0086). ADD e DROP COLUMN nativi bastano (SQLite >= 3.35).
def upgrade():
    op.add_column('contact', sa.Column('origin', sqlmodel.sql.sqltypes.AutoString(length=20),
                                       server_default='manuale', nullable=False))


def downgrade():
    op.drop_column('contact', 'origin')
