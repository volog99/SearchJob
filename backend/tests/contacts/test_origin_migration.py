"""Migrazione 0117: `Contact.origin`, «manuale» per i contatti già presenti (spec funzioni §2.1); la ricerca veloce
(`contact_fts`, aggiornata da trigger) continua a funzionare dopo l'andata e il ritorno. Solo dati finti."""

import sqlite3
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

from searchjob.core.config import settings

BACKEND = Path(__file__).parents[2]
REVISION = "0117"


def _triggers(con: sqlite3.Connection) -> set[str]:
    return {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='trigger' AND tbl_name='contact'")}


def test_existing_contacts_become_manual(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db = tmp_path / "origine.db"
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite:///{db.as_posix()}")  # mai il database dei test
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "searchjob" / "alembic"))
    command.upgrade(cfg, f"{REVISION}-1")
    with sqlite3.connect(db) as con:  # senza PRAGMA foreign_keys: basta il contatto, il profilo non serve
        con.execute("INSERT INTO contact (id, profile_id, name, email, status, email_bounced, alt_values, "
                    "not_same_as, created_at, updated_at) VALUES ('c1', 'p1', 'Mario Finto', 'm@finto.it', "
                    "'normal', 0, '[]', '[]', '2026-12-01 10:00:00', '2026-12-01 10:00:00')")
        before = _triggers(con)
    command.upgrade(cfg, REVISION)
    with sqlite3.connect(db) as con:
        assert con.execute("SELECT origin FROM contact").fetchall() == [("manuale",)]
        assert _triggers(con) == before  # nessuna tabella ricreata: i trigger della ricerca restano
    command.downgrade(cfg, f"{REVISION}-1")
    with sqlite3.connect(db) as con:
        assert "origin" not in {r[1] for r in con.execute("PRAGMA table_info(contact)")}
        assert _triggers(con) == before
        assert con.execute("SELECT name FROM contact").fetchall() == [("Mario Finto",)]
    command.upgrade(cfg, REVISION)
    with sqlite3.connect(db) as con:
        assert con.execute("SELECT origin FROM contact").fetchall() == [("manuale",)]
