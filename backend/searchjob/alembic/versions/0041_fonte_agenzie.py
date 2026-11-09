"""fonte predefinita Agenzie per il lavoro: indice unico esteso

Revision ID: 0041
Revises: 0040
"""

from alembic import op
import sqlalchemy as sa

revision = "0041"
down_revision = "0040"
branch_labels = None
depends_on = None

OLD = "kind IN ('email_alert', 'manual', 'adzuna', 'jooble', 'inpa', 'gu_concorsi')"
NEW = "kind IN ('email_alert', 'manual', 'adzuna', 'jooble', 'inpa', 'gu_concorsi', 'agency')"


def upgrade() -> None:
    op.drop_index("uq_source_default_kind", table_name="source")
    op.create_index("uq_source_default_kind", "source", ["profile_id", "kind"], unique=True,
                    sqlite_where=sa.text(NEW))


def downgrade() -> None:
    op.drop_index("uq_source_default_kind", table_name="source")
    op.create_index("uq_source_default_kind", "source", ["profile_id", "kind"], unique=True,
                    sqlite_where=sa.text(OLD))
