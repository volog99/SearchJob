"""fonti predefinite inPA e Gazzetta Ufficiale: indice unico esteso

Revision ID: 0040
Revises: 0039
"""

from alembic import op
import sqlalchemy as sa

revision = "0040"
down_revision = "0039"
branch_labels = None
depends_on = None

OLD = "kind IN ('email_alert', 'manual', 'adzuna', 'jooble')"
NEW = "kind IN ('email_alert', 'manual', 'adzuna', 'jooble', 'inpa', 'gu_concorsi')"


def upgrade() -> None:
    op.drop_index("uq_source_default_kind", table_name="source")
    op.create_index("uq_source_default_kind", "source", ["profile_id", "kind"], unique=True,
                    sqlite_where=sa.text(NEW))


def downgrade() -> None:
    op.drop_index("uq_source_default_kind", table_name="source")
    op.create_index("uq_source_default_kind", "source", ["profile_id", "kind"], unique=True,
                    sqlite_where=sa.text(OLD))
