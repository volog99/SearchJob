"""Migrazione 0105: la soglia salvata come punteggio diventa un voto; i campi nuovi hanno i valori di serie."""

import json
import sqlite3
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

from searchjob.core.config import settings

BACKEND = Path(__file__).parents[2]


def _config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Config, Path]:
    db = tmp_path / "voto.db"
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite:///{db.as_posix()}")  # mai il database dei test
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "searchjob" / "alembic"))
    return cfg, db


@pytest.mark.parametrize("old,vote", [(70, 7), (65, 7), (64, 6), (95, 10), (0, 1), (80, 8)])
def test_threshold_becomes_a_vote(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, old: int, vote: int) -> None:
    cfg, db = _config(tmp_path, monkeypatch)
    command.upgrade(cfg, "0104")
    with sqlite3.connect(db) as con:
        cols = [r[1] for r in con.execute("PRAGMA table_info(app_settings)")]
        con.execute("INSERT INTO app_settings (" + ", ".join(cols) + ") VALUES (" + ", ".join("?" * len(cols)) + ")",
                    [old if c == "score_threshold" else 1 if c == "id" else _fill(c) for c in cols])
    command.upgrade(cfg, "0105")
    with sqlite3.connect(db) as con:
        row = con.execute("SELECT score_threshold, auto_apply, auto_apply_daily_cap, auto_apply_min_vote, "
                          "criteria_levels, reliability_levels, spont_daily_cap FROM app_settings").fetchone()
    assert row[:4] == (vote, 0, 3, 8)
    assert json.loads(row[4])["w.km"] == 3 and json.loads(row[5])["a.old"] == 2
    assert row[6] == 15  # le scelte già fatte non si cambiano di nascosto
    command.downgrade(cfg, "0104")
    with sqlite3.connect(db) as con:
        assert "auto_apply" not in {r[1] for r in con.execute("PRAGMA table_info(app_settings)")}
        assert con.execute("SELECT score_threshold FROM app_settings").fetchone()[0] == vote * 10


def test_empty_database_migrates(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cfg, db = _config(tmp_path, monkeypatch)
    command.upgrade(cfg, "0105")  # nessuna riga delle impostazioni, nessuna proposta: niente si rompe
    with sqlite3.connect(db) as con:
        assert con.execute("SELECT count(*) FROM app_settings").fetchone() == (0,)


def test_old_threshold_proposals_are_converted(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cfg, db = _config(tmp_path, monkeypatch)
    command.upgrade(cfg, "0104")
    with sqlite3.connect(db) as con:
        cols = [r[1] for r in con.execute("PRAGMA table_info(insight_proposal)")]
        row = {"id": "a" * 32, "kind": "soglia", "target": "score_threshold", "status": "new",
               "new_value": json.dumps({"score_threshold": 80}),
               "previous_value": json.dumps({"score_threshold": 70}), "evidence": "{}"}
        con.execute("INSERT INTO insight_proposal (" + ", ".join(cols) + ") VALUES (" + ", ".join("?" * len(cols)) + ")",
                    [row.get(c, _fill(c)) for c in cols])
    command.upgrade(cfg, "0105")
    with sqlite3.connect(db) as con:
        new, prev = con.execute("SELECT new_value, previous_value FROM insight_proposal").fetchone()
    assert json.loads(new) == {"score_threshold": 8} and json.loads(prev) == {"score_threshold": 7}
    command.downgrade(cfg, "0104")  # indietro: di nuovo punteggi (voto x 10)
    with sqlite3.connect(db) as con:
        new, prev = con.execute("SELECT new_value, previous_value FROM insight_proposal").fetchone()
    assert json.loads(new) == {"score_threshold": 80} and json.loads(prev) == {"score_threshold": 70}


def _fill(column: str) -> object:
    """Valore finto per le colonne che il test non guarda (sono tutte NOT NULL o facoltative)."""
    return {"search_every_hours": 24, "discovery_every_days": 30, "followup_days": 10, "spont_daily_cap": 15,
            "portals": "{}", "notify_events": "{}", "default_variants": "{}", "places_usage": "{}",
            "created_at": "2026-12-01 10:00:00", "profile_id": "p1"}.get(column, 0)
