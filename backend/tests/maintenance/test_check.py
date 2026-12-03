"""Manutenzione mensile (spec otto funzioni §2.6): backup, quick_check, VACUUM, optimize; ultimo backup buono."""

import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import text
from sqlmodel import Session

from searchjob.core.backup import RESTORE_DB
from searchjob.jobs.models import Job
from searchjob.maintenance import (
    Locations,
    check_and_compact,
    is_due,
    last_good_backup,
    quick_check,
    read_state,
    restore_last_good,
    status,
    usage,
)
from tests.maintenance.helpers import data_with_db, make_profile

NOW = datetime(2026, 12, 3, 10, 0, tzinfo=UTC)


def _corrupt(db: Path) -> None:
    """Pagine dopo la prima riempite di byte a caso: l'intestazione resta, il contenuto no."""
    raw = bytearray(db.read_bytes())
    for i in range(4096, len(raw), 7):
        raw[i] = 0x5A
    db.write_bytes(bytes(raw))


def test_empty_database_passes_and_is_compacted(tmp_path: Path) -> None:
    with data_with_db(tmp_path) as (loc, _engine):
        state = check_and_compact(loc, NOW)
    assert state.ok is True and state.problem is None and state.error is None
    assert state.last_at == NOW and state.backup
    backup = loc.data_dir / "backup" / state.backup / "searchjob.db"
    assert backup.is_file() and quick_check(backup) is None
    assert read_state(loc.data_dir) == state  # scritto in data/manutenzione.json


def test_missing_database_does_not_break(tmp_path: Path) -> None:
    db = tmp_path / "vuota" / "searchjob.db"
    loc = Locations(data_dir=db.parent, db_path=db)
    state = check_and_compact(loc, NOW)
    assert state.ok is None and state.error and state.last_at == NOW
    assert not db.exists()  # nessun database creato dal controllo
    assert usage(loc).model_dump() == {"database_bytes": 0, "files_bytes": 0, "backup_bytes": 0}


def test_vacuum_frees_space_and_keeps_quick_search_aligned(tmp_path: Path) -> None:
    with data_with_db(tmp_path) as (loc, engine):
        with Session(engine) as s:
            profile = make_profile(s)
            jobs = [Job(profile_id=profile.id, data={"title": f"Annuncio {i}", "description": "x" * 4000})
                    for i in range(300)]
            jobs.append(Job(profile_id=profile.id, data={"title": "Saldatore Bergamasco"}))
            s.add_all(jobs)
            s.commit()
            s.exec(text("DELETE FROM job WHERE json_extract(data, '$.title') LIKE 'Annuncio 1%'"))  # type: ignore[call-overload]
            s.commit()
        engine.dispose()
        state = check_and_compact(loc, NOW)
        assert state.ok is True and state.freed_bytes > 0
        with Session(engine) as s:
            found = s.exec(text("SELECT json_extract(j.data, '$.title') FROM job_fts f JOIN job j ON j.rowid = f.rowid "  # type: ignore[call-overload]
                                "WHERE job_fts MATCH 'bergamasco'")).all()
        assert [r[0] for r in found] == ["Saldatore Bergamasco"]


def test_corrupt_database_is_reported_and_not_compacted(tmp_path: Path) -> None:
    with data_with_db(tmp_path) as (loc, engine):
        with Session(engine) as s:
            profile = make_profile(s)
            s.add_all([Job(profile_id=profile.id, data={"title": "x" * 2000}) for _ in range(200)])
            s.commit()
        first = check_and_compact(loc, NOW - timedelta(days=31))  # backup buono del mese prima
        engine.dispose()
        assert first.ok is True
        _corrupt(loc.db_path)  # type: ignore[arg-type]
        state = check_and_compact(loc, NOW)
    assert state.ok is False and state.problem
    assert status(loc).problem == state.problem
    good = last_good_backup(loc)
    assert good is not None and good.parent.name == first.backup  # il backup del database rotto si salta


def test_restore_last_good_prepares_the_database_for_the_next_start(tmp_path: Path) -> None:
    with data_with_db(tmp_path) as (loc, _engine):
        first = check_and_compact(loc, NOW)
    broken = loc.data_dir / "backup" / "2099-01-01_00-00-00"  # più recente ma rotto: va saltato
    broken.mkdir(parents=True)
    (broken / "searchjob.db").write_bytes(b"non sono un database" * 100)
    used = restore_last_good(loc)
    assert used.name == first.backup
    assert (loc.data_dir / RESTORE_DB).is_file()
    after = status(loc)
    assert after.restore_pending is True and after.problem is None
    (loc.data_dir / RESTORE_DB).unlink()  # al riavvio `apply_pending_restore` lo usa e lo toglie
    assert status(loc).restore_pending is False


def test_rotation_keeps_three_maintenance_backups_and_nothing_else_is_touched(tmp_path: Path) -> None:
    with data_with_db(tmp_path) as (loc, _engine):
        startup = loc.data_dir / "backup" / "2026-01-01_08-00-00"  # backup di avvia.ps1: non è nostro
        startup.mkdir(parents=True)
        names = [check_and_compact(loc, NOW + timedelta(days=31 * i)).backup for i in range(5)]
    left = sorted(p.name for p in (loc.data_dir / "backup").iterdir())
    assert left == [startup.name, *names[-3:]]


def test_due_once_a_month(tmp_path: Path) -> None:
    with data_with_db(tmp_path) as (loc, _engine):
        assert is_due(loc, NOW)  # mai fatta
        check_and_compact(loc, NOW)
        assert not is_due(loc, NOW + timedelta(days=29))
        assert is_due(loc, NOW + timedelta(days=30))


def test_unreadable_state_file_counts_as_never_done(tmp_path: Path) -> None:
    (tmp_path / "manutenzione.json").write_text("{rotto", encoding="utf-8")
    assert read_state(tmp_path).last_at is None


def test_quick_check_on_a_file_that_is_not_a_database(tmp_path: Path) -> None:
    fake = tmp_path / "finto.db"
    fake.write_bytes(b"x" * 5000)
    assert quick_check(fake)
    con = sqlite3.connect(tmp_path / "vero.db")
    con.execute("CREATE TABLE t (a)")
    con.close()
    assert quick_check(tmp_path / "vero.db") is None
