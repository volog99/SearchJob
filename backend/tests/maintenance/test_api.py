"""Rotte della manutenzione (solo amministratore) e attività mensile con l'avviso in app."""

import shutil
import sqlite3
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from searchjob.core.config import settings
from searchjob.core.tasks import Task
from searchjob.jobs.models import Job, JobMatch
from searchjob.maintenance import Locations, schedule, service
from searchjob.maintenance.service import search_running as real_search_running
from searchjob.models import User
from searchjob.notifications.models import Notification
from searchjob.profiles.models import Profile
from searchjob.settings.service import update_settings
from tests.maintenance.helpers import make_engine

API = f"{settings.API_V1_STR}/maintenance"


@pytest.fixture
def loc(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Locations]:
    data = tmp_path / "data"
    data.mkdir()
    engine = make_engine(data / "searchjob.db")
    engine.dispose()
    here = Locations(data_dir=data, db_path=data / "searchjob.db")
    monkeypatch.setattr(service, "locations", lambda: here)
    yield here


def test_only_the_admin(client: TestClient, normal_user_token_headers: dict[str, str], loc: Locations) -> None:
    assert client.get(API, headers=normal_user_token_headers).status_code == 403
    assert client.post(f"{API}/run", headers=normal_user_token_headers).status_code == 403
    assert client.post(f"{API}/cleanup", json={"confirm": True}, headers=normal_user_token_headers).status_code == 403


def test_status_then_run(client: TestClient, superuser_token_headers: dict[str, str], loc: Locations) -> None:
    before = client.get(API, headers=superuser_token_headers).json()
    assert before["last_at"] is None and before["database_bytes"] > 0 and before["problem"] is None
    after = client.post(f"{API}/run", headers=superuser_token_headers).json()
    assert after["ok"] is True and after["last_at"] and after["backup_bytes"] > 0


def test_cleanup_needs_explicit_confirmation(client: TestClient, superuser_token_headers: dict[str, str],
                                             loc: Locations) -> None:
    preview = client.get(f"{API}/cleanup", params={"months": 120}, headers=superuser_token_headers)
    assert preview.status_code == 200 and preview.json()["months"] == 120
    assert client.post(f"{API}/cleanup", json={"months": 120}, headers=superuser_token_headers).status_code == 422
    assert client.post(f"{API}/cleanup", json={"months": 120, "confirm": False},
                       headers=superuser_token_headers).status_code == 422
    done = client.post(f"{API}/cleanup", json={"months": 120, "confirm": True}, headers=superuser_token_headers)
    assert done.status_code == 200 and done.json()["months"] == 120
    assert client.get(f"{API}/cleanup", params={"months": 0}, headers=superuser_token_headers).status_code == 422


def test_cleanup_months_empty_uses_the_default(client: TestClient, superuser_token_headers: dict[str, str],
                                               db: Session, loc: Locations) -> None:
    update_settings(db, {"cleanup_months": None})
    assert client.get(f"{API}/cleanup", headers=superuser_token_headers).json()["months"] == 6
    r = client.put(f"{settings.API_V1_STR}/settings/app", json={"cleanup_months": 12}, headers=superuser_token_headers)
    assert r.status_code == 200 and r.json()["cleanup_months"] == 12
    assert client.get(f"{API}/cleanup", headers=superuser_token_headers).json()["months"] == 12
    update_settings(db, {"cleanup_months": 6})


def test_restore_without_any_backup(client: TestClient, superuser_token_headers: dict[str, str],
                                    loc: Locations) -> None:
    r = client.post(f"{API}/restore", headers=superuser_token_headers)
    assert r.status_code == 409 and "backup" in r.json()["detail"]


@pytest.fixture
def admin_profile(db: Session) -> Iterator[Profile]:
    admin = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    profile = Profile(owner_id=admin.id, name="Manutenzione finta")
    db.add(profile)
    db.commit()
    yield profile
    db.delete(profile)
    db.commit()


def _notes(db: Session, profile: Profile) -> list[Notification]:
    db.expire_all()
    return list(db.exec(select(Notification).where(Notification.profile_id == profile.id,
                                                   Notification.kind == "manutenzione")))


def test_monthly_run_proposes_cleanup_without_deleting(db: Session, admin_profile: Profile,
                                                       loc: Locations) -> None:
    now = datetime.now(UTC)
    job = Job(profile_id=admin_profile.id, data={"title": "Vecchio"}, created_at=now - timedelta(days=400))
    db.add(job)
    db.commit()
    db.add(JobMatch(job_id=job.id, profile_id=admin_profile.id, status="scartato",
                    discarded_at=now - timedelta(days=400)))
    db.commit()
    update_settings(db, {"cleanup_months": 6})
    assert schedule.run_if_due(now) is not None
    notes = _notes(db, admin_profile)
    assert len(notes) == 1 and "liberare spazio" in notes[0].title and notes[0].link == "/settings/sistema"
    assert db.get(Job, job.id) is not None  # solo proposta: niente cancellato
    assert schedule.run_if_due(now + timedelta(days=1)) is None  # una volta al mese


def test_monthly_run_with_cleanup_off_proposes_nothing(db: Session, admin_profile: Profile, loc: Locations) -> None:
    update_settings(db, {"cleanup_months": 0})
    assert schedule.run_if_due(datetime.now(UTC)) is not None
    assert _notes(db, admin_profile) == []
    update_settings(db, {"cleanup_months": 6})


def test_monthly_run_warns_about_a_damaged_database(db: Session, admin_profile: Profile, loc: Locations) -> None:
    assert loc.db_path is not None
    loc.db_path.write_bytes(b"rotto" * 2000)
    for suffix in ("-wal", "-shm"):
        Path(f"{loc.db_path}{suffix}").unlink(missing_ok=True)
    state = schedule.run_if_due(datetime.now(UTC))
    assert state is not None and state.problem
    notes = _notes(db, admin_profile)
    assert len(notes) == 1 and "database" in notes[0].title.lower()


def test_no_maintenance_while_a_search_runs(client: TestClient, superuser_token_headers: dict[str, str],
                                            db: Session, loc: Locations, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service, "search_running", real_search_running)  # qui il controllo vero, sui task
    task = Task(kind="search.run", status="running")
    db.add(task)
    db.commit()
    try:
        r = client.post(f"{API}/run", headers=superuser_token_headers)
        assert r.status_code == 409 and r.json()["detail"] == "È in corso una ricerca: riprova tra poco"
        assert schedule.run_if_due(datetime.now(UTC)) is None
        assert service.is_due(loc, datetime.now(UTC)) and not loc.backup_dir.exists()  # si riprova all'ora dopo
    finally:
        db.delete(task)
        db.commit()


def test_errors_reach_the_ui_without_raw_text(client: TestClient, superuser_token_headers: dict[str, str],
                                              loc: Locations, monkeypatch: pytest.MonkeyPatch) -> None:
    startup = loc.backup_dir / "2026-01-01_08-00-00"  # un backup buono da proporre
    startup.mkdir(parents=True)
    assert loc.db_path is not None
    shutil.copy2(loc.db_path, startup / "searchjob.db")

    def broken(_src: Path, dst: Path) -> None:  # copia interrotta a metà
        dst.write_bytes(b"")
        raise sqlite3.OperationalError("disk I/O error in C:/Users/persona-finta/segreto")

    monkeypatch.setattr(service, "copy_database", broken)
    run = client.post(f"{API}/run", headers=superuser_token_headers)
    assert run.status_code == 200 and run.json()["error"] == "Backup non riuscito"
    restore = client.post(f"{API}/restore", headers=superuser_token_headers)
    assert restore.status_code == 500 and "segreto" not in restore.text
    assert restore.json()["detail"] == "Ripristino non riuscito: i dettagli sono nel log"
    assert service.status(loc).restore_pending is False  # nessun database a metà usato al prossimo avvio
