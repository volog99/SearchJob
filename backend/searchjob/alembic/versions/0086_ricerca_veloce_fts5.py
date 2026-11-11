"""ricerca_veloce_fts5: indice FTS5 di annunci, aziende e contatti con trigger (spec 2026-11-11 §5.1)

Revision ID: 0086
Revises: 0085
Create Date: 2026-11-11 21:00:00

SQL copiato da `searchjob/quicksearch/index.py` (la migrazione non cambia se quel file cambia).
"""
from alembic import op

revision = '0086'
down_revision = '0085'
branch_labels = None
depends_on = None


def upgrade():
    if op.get_bind().dialect.name != "sqlite":
        return  # altrove la ricerca ripiega su LIKE
    op.execute("CREATE VIRTUAL TABLE IF NOT EXISTS job_fts USING fts5(title, body, tokenize = 'unicode61 remove_diacritics 2')")
    op.execute("CREATE TRIGGER IF NOT EXISTS job_fts_ai AFTER INSERT ON job BEGIN INSERT INTO job_fts(rowid, title, body) VALUES (new.rowid, coalesce(json_extract(new.data, '$.title'), ''), coalesce(json_extract(new.data, '$.company'), '') || ' ' || coalesce(json_extract(new.data, '$.location'), '') || ' ' || coalesce(json_extract(new.data, '$.comune'), '') || ' ' || substr(coalesce(json_extract(new.data, '$.description'), ''), 1, 4000)); END")
    op.execute("CREATE TRIGGER IF NOT EXISTS job_fts_au AFTER UPDATE ON job BEGIN DELETE FROM job_fts WHERE rowid = old.rowid; INSERT INTO job_fts(rowid, title, body) VALUES (new.rowid, coalesce(json_extract(new.data, '$.title'), ''), coalesce(json_extract(new.data, '$.company'), '') || ' ' || coalesce(json_extract(new.data, '$.location'), '') || ' ' || coalesce(json_extract(new.data, '$.comune'), '') || ' ' || substr(coalesce(json_extract(new.data, '$.description'), ''), 1, 4000)); END")
    op.execute('CREATE TRIGGER IF NOT EXISTS job_fts_ad AFTER DELETE ON job BEGIN DELETE FROM job_fts WHERE rowid = old.rowid; END')
    op.execute("CREATE VIRTUAL TABLE IF NOT EXISTS company_fts USING fts5(title, body, tokenize = 'unicode61 remove_diacritics 2')")
    op.execute("CREATE TRIGGER IF NOT EXISTS company_fts_ai AFTER INSERT ON company BEGIN INSERT INTO company_fts(rowid, title, body) VALUES (new.rowid, coalesce(new.name, ''), coalesce(new.municipality, '') || ' ' || coalesce(new.sector, '')); END")
    op.execute("CREATE TRIGGER IF NOT EXISTS company_fts_au AFTER UPDATE ON company BEGIN DELETE FROM company_fts WHERE rowid = old.rowid; INSERT INTO company_fts(rowid, title, body) VALUES (new.rowid, coalesce(new.name, ''), coalesce(new.municipality, '') || ' ' || coalesce(new.sector, '')); END")
    op.execute('CREATE TRIGGER IF NOT EXISTS company_fts_ad AFTER DELETE ON company BEGIN DELETE FROM company_fts WHERE rowid = old.rowid; END')
    op.execute("CREATE VIRTUAL TABLE IF NOT EXISTS contact_fts USING fts5(title, body, tokenize = 'unicode61 remove_diacritics 2')")
    op.execute("CREATE TRIGGER IF NOT EXISTS contact_fts_ai AFTER INSERT ON contact BEGIN INSERT INTO contact_fts(rowid, title, body) VALUES (new.rowid, coalesce(new.name, ''), coalesce(new.company_name, '') || ' ' || coalesce(new.role, '')); END")
    op.execute("CREATE TRIGGER IF NOT EXISTS contact_fts_au AFTER UPDATE ON contact BEGIN DELETE FROM contact_fts WHERE rowid = old.rowid; INSERT INTO contact_fts(rowid, title, body) VALUES (new.rowid, coalesce(new.name, ''), coalesce(new.company_name, '') || ' ' || coalesce(new.role, '')); END")
    op.execute('CREATE TRIGGER IF NOT EXISTS contact_fts_ad AFTER DELETE ON contact BEGIN DELETE FROM contact_fts WHERE rowid = old.rowid; END')
    op.execute('DELETE FROM job_fts')
    op.execute("INSERT INTO job_fts(rowid, title, body) SELECT rowid, coalesce(json_extract(data, '$.title'), ''), coalesce(json_extract(data, '$.company'), '') || ' ' || coalesce(json_extract(data, '$.location'), '') || ' ' || coalesce(json_extract(data, '$.comune'), '') || ' ' || substr(coalesce(json_extract(data, '$.description'), ''), 1, 4000) FROM job")
    op.execute('DELETE FROM company_fts')
    op.execute("INSERT INTO company_fts(rowid, title, body) SELECT rowid, coalesce(name, ''), coalesce(municipality, '') || ' ' || coalesce(sector, '') FROM company")
    op.execute('DELETE FROM contact_fts')
    op.execute("INSERT INTO contact_fts(rowid, title, body) SELECT rowid, coalesce(name, ''), coalesce(company_name, '') || ' ' || coalesce(role, '') FROM contact")


def downgrade():
    if op.get_bind().dialect.name != "sqlite":
        return
    op.execute('DROP TRIGGER IF EXISTS job_fts_ai')
    op.execute('DROP TRIGGER IF EXISTS job_fts_au')
    op.execute('DROP TRIGGER IF EXISTS job_fts_ad')
    op.execute('DROP TRIGGER IF EXISTS company_fts_ai')
    op.execute('DROP TRIGGER IF EXISTS company_fts_au')
    op.execute('DROP TRIGGER IF EXISTS company_fts_ad')
    op.execute('DROP TRIGGER IF EXISTS contact_fts_ai')
    op.execute('DROP TRIGGER IF EXISTS contact_fts_au')
    op.execute('DROP TRIGGER IF EXISTS contact_fts_ad')
    op.execute('DROP TABLE IF EXISTS job_fts')
    op.execute('DROP TABLE IF EXISTS company_fts')
    op.execute('DROP TABLE IF EXISTS contact_fts')
