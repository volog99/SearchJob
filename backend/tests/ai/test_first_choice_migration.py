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
    with sqlite3.connect(db) as con:  # riga creata da `reserve.mark` prima della migrazione
        con.execute("INSERT INTO role_setting (role, mode, fallback, reserve_model) "
                    "VALUES ('lettore_foto', 'fisso', 'consigliato', 'qwen3-vl:8b')")
    command.upgrade(cfg, "0101")
    with sqlite3.connect(db) as con:
        rows = con.execute("SELECT role, chosen_at FROM role_setting").fetchall()
    assert rows == [("lettore_foto", None)]
    command.downgrade(cfg, "0100")
