"""allegati_annunci: `document.job_id`, l'annuncio da cui viene un allegato salvato (spec JS e formati §6)

Revision ID: 0100
Revises: 0099
Create Date: 2026-12-05 00:56:18.464581

"""
import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = '0100'
down_revision = '0099'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('document', schema=None) as batch_op:
        batch_op.add_column(sa.Column('job_id', sa.Uuid(), nullable=True))
        batch_op.create_index(batch_op.f('ix_document_job_id'), ['job_id'], unique=False)
        batch_op.create_foreign_key('fk_document_job_id_job', 'job', ['job_id'], ['id'], ondelete='SET NULL')


def downgrade():
    with op.batch_alter_table('document', schema=None) as batch_op:
        batch_op.drop_constraint('fk_document_job_id_job', type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_document_job_id'))
        batch_op.drop_column('job_id')
