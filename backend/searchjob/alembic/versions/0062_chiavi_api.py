"""chiavi_api

Revision ID: 0062
Revises: 0063
Create Date: 2026-11-09 23:30:00.000000

"""
import uuid
from datetime import UTC, datetime

from alembic import op
import sqlalchemy as sa
import sqlmodel


# revision identifiers, used by Alembic.
revision = '0062'
down_revision = '0063'
branch_labels = None
depends_on = None

# Segreti di oggi → campi della chiave «Principale» (spec Selezione rapida §6.3). I blob cifrati non
# dipendono dal nome (AES-GCM senza dati associati): basta rinominarli.
MOVES = {
    'adzuna': (('api:adzuna_id', 'app_id'), ('api:adzuna_key', 'app_key')),
    'jooble': (('api:jooble', 'api_key'),),
    'tavily': (('api:tavily', 'api_key'),),
    'google_places': (('api:google_places', 'api_key'),),
    'reddit': (('api:reddit', '_json'),),  # JSON con client_id, client_secret, username, password
}
LEGACY_ADZUNA = ('api:adzuna', '_pair')  # vecchio formato "id:chiave"


def _service_key_table() -> sa.Table:
    return sa.table('service_key', sa.column('id', sa.Uuid()), sa.column('service', sa.String()),
                    sa.column('label', sa.String()), sa.column('position', sa.Integer()),
                    sa.column('created_at', sqlmodel.sql.sqltypes.UTCDateTime()))


def _names(bind) -> set[str]:
    return {r[0] for r in bind.execute(sa.text('SELECT name FROM secret'))}


def _rename(bind, old: str, new: str) -> None:
    bind.execute(sa.text('UPDATE secret SET name = :new WHERE name = :old'), {'new': new, 'old': old})


def upgrade():
    op.create_table('service_key',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('service', sqlmodel.sql.sqltypes.AutoString(length=40), nullable=False),
    sa.Column('label', sqlmodel.sql.sqltypes.AutoString(length=80), nullable=False),
    sa.Column('position', sa.Integer(), nullable=False, server_default='0'),
    sa.Column('created_at', sqlmodel.sql.sqltypes.UTCDateTime(), nullable=False),
    sa.PrimaryKeyConstraint('id', name='pk_service_key')
    )
    op.create_index('ix_service_key_service', 'service_key', ['service'], unique=False)
    op.create_table('key_status',
    sa.Column('key_ref', sqlmodel.sql.sqltypes.AutoString(length=40), nullable=False),
    sa.Column('ok', sa.Boolean(), nullable=True),
    sa.Column('reason', sqlmodel.sql.sqltypes.AutoString(length=200), nullable=True),
    sa.Column('credit', sa.Float(), nullable=True),
    sa.Column('credit_limit', sa.Float(), nullable=True),
    sa.Column('credit_unit', sqlmodel.sql.sqltypes.AutoString(length=20), nullable=True),
    sa.Column('offers', sa.JSON(), nullable=True),
    sa.Column('checked_at', sqlmodel.sql.sqltypes.UTCDateTime(), nullable=True),
    sa.Column('alert_below', sa.Float(), nullable=True),
    sa.PrimaryKeyConstraint('key_ref', name='pk_key_status')
    )
    op.create_table('key_usage',
    sa.Column('key_id', sa.Uuid(), nullable=False),
    sa.Column('month', sqlmodel.sql.sqltypes.AutoString(length=7), nullable=False),
    sa.Column('requests', sa.Integer(), nullable=False, server_default='0'),
    sa.PrimaryKeyConstraint('key_id', 'month', name='pk_key_usage')
    )
    with op.batch_alter_table('provider_connection', schema=None) as batch_op:
        batch_op.add_column(sa.Column('credit_loaded_eur', sa.Float(), nullable=True))
        batch_op.add_column(sa.Column('credit_loaded_at', sqlmodel.sql.sqltypes.UTCDateTime(), nullable=True))
    with op.batch_alter_table('app_settings', schema=None) as batch_op:
        batch_op.add_column(sa.Column('notify_events', sa.JSON(), nullable=False, server_default='{}'))

    bind = op.get_bind()
    names = _names(bind)
    rows = []
    for service, moves in MOVES.items():
        present = [(old, field) for old, field in moves if old in names]
        if service == 'adzuna' and not present and LEGACY_ADZUNA[0] in names:
            present = [LEGACY_ADZUNA]
        if not present:
            continue
        key_id = uuid.uuid4()
        rows.append({'id': key_id, 'service': service, 'label': 'Principale', 'position': 0,
                     'created_at': datetime.now(UTC)})
        for old, field in present:
            _rename(bind, old, f'key:{key_id}:{field}')
    if rows:
        op.bulk_insert(_service_key_table(), rows)


def downgrade():
    bind = op.get_bind()
    seen: set[str] = set()
    t = _service_key_table()
    keys = bind.execute(sa.select(t.c.id, t.c.service).order_by(t.c.service, t.c.position)).all()
    for key_id, service in keys:
        fields = {field: old for old, field in MOVES.get(service, ())}
        if service == 'adzuna':
            fields[LEGACY_ADZUNA[1]] = LEGACY_ADZUNA[0]
        for name in [n for n in _names(bind) if n.startswith(f'key:{key_id}:')]:
            field = name.rsplit(':', 1)[1]
            if service not in seen and field in fields:
                _rename(bind, name, fields[field])  # la prima chiave torna al nome di prima
            else:
                bind.execute(sa.text('DELETE FROM secret WHERE name = :n'), {'n': name})
        seen.add(service)
    with op.batch_alter_table('app_settings', schema=None) as batch_op:
        batch_op.drop_column('notify_events')
    with op.batch_alter_table('provider_connection', schema=None) as batch_op:
        batch_op.drop_column('credit_loaded_at')
        batch_op.drop_column('credit_loaded_eur')
    op.drop_table('key_usage')
    op.drop_table('key_status')
    op.drop_index('ix_service_key_service', table_name='service_key')
    op.drop_table('service_key')
