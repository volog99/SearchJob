"""Migrazione 0101: i `RoleSetting` già presenti restano «da scegliere» (spec Provider AI liberi §9)."""

import sqlite3
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

from searchjob.core.config import settings

BACKEND = Path(__file__).parents[2]


def test_existing_role_settings_stay_pending(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db = tmp_path / "scelta.db"
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite:///{db.as_posix()}")  # mai il database dei test
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "searchjob" / "alembic"))
    command.upgrade(cfg, "0100")
    with sqlite3.connect(db) as con:  # righe di prima: `RoleSetting` creato da `reserve.mark` e un documento finto
        con.execute("INSERT INTO role_setting (role, mode, fallback, reserve_model) "
                    "VALUES ('lettore_foto', 'fisso', 'consigliato', 'qwen3-vl:8b')")
        con.execute("INSERT INTO document (id, profile_id, sha256, original_name, storage_path, encrypted, status, "
                    "created_at) VALUES ('d1', 'p1', 'abc', 'attestato-finto.pdf', 'x/y', 1, 'caricato', "
                    "'2026-12-01 10:00:00')")
    command.upgrade(cfg, "0101")
    with sqlite3.connect(db) as con:
        rows = con.execute("SELECT role, chosen_at FROM role_setting").fetchall()
        docs = con.execute("SELECT cloud_image_ok FROM document").fetchall()
    assert rows == [("lettore_foto", None)]
    assert docs == [(0,)]  # mai vuoto: falso per i documenti già presenti
    command.downgrade(cfg, "0100")
    with sqlite3.connect(db) as con:
        assert "cloud_image_ok" not in {r[1] for r in con.execute("PRAGMA table_info(document)")}
        assert "chosen_at" not in {r[1] for r in con.execute("PRAGMA table_info(role_setting)")}
    command.upgrade(cfg, "0101")
    with sqlite3.connect(db) as con:
        assert con.execute("SELECT cloud_image_ok FROM document").fetchall() == [(0,)]
