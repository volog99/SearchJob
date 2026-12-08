"""Migrazione 0135 (tappa I11, spec dell'invio §6.3): con l'accensione «Da solo» invia davvero, quindi riparte spento.

Un interruttore acceso prima di I11 non inviava nulla (pezzi mancanti): non vale come scelta di inviare da solo."""

import sqlite3
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

from searchjob.core.config import settings

BACKEND = Path(__file__).parents[2]


def test_auto_apply_switched_on_before_i11_starts_off(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db = tmp_path / "accensione.db"
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite:///{db.as_posix()}")  # mai il database dei test
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "searchjob" / "alembic"))
    command.upgrade(cfg, "0134")
    with sqlite3.connect(db) as con:  # «Da solo» acceso quando non inviava ancora; le colonne obbligatorie a zero
        needed = [r[1] for r in con.execute("PRAGMA table_info(app_settings)")
                  if r[3] and r[4] is None and r[1] not in ("id", "auto_apply")]
        con.execute(f"INSERT INTO app_settings (id, auto_apply{''.join(', ' + c for c in needed)}) "
                    f"VALUES (1, 1{', 0' * len(needed)})")
    command.upgrade(cfg, "0135")
    with sqlite3.connect(db) as con:
        assert con.execute("SELECT auto_apply FROM app_settings").fetchall() == [(0,)]
    command.downgrade(cfg, "0134")  # all'indietro non si riaccende nulla
    with sqlite3.connect(db) as con:
        assert con.execute("SELECT auto_apply FROM app_settings").fetchall() == [(0,)]
