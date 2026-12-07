"""I10: ritmo e attesa dalle Impostazioni, esportazione dopo ogni giro, tracce dell'invio per il dettaglio. Dati finti."""

import uuid
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from searchjob.applications import export, gate, sent_outcome
from searchjob.applications.forms.outcome import Evidence
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.core import files
from searchjob.core.config import settings
from searchjob.core.paths import is_synced
from searchjob.jobs.models import Job
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.settings.service import update_settings

URL = f"{settings.API_V1_STR}/settings/app"
FIELDS = ("auto_apply_site_gap_min", "auto_apply_company_wait_days", "auto_learn_min_vote", "auto_learn_max_vote",
          "export_after_run")


@pytest.fixture(autouse=True)
def _clean(db: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[None]:
    monkeypatch.setattr(files, "FILES_DIR", tmp_path / "files")  # il repo può stare in una cartella sincronizzata
    yield
    update_settings(db, dict.fromkeys(FIELDS), log=False)


def _app(db: Session, **fields: object) -> Application:
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    profile = Profile(owner_id=owner.id, name=f"Vuoto {uuid.uuid4().hex[:8]}", sheet={})
    db.add(profile)
    db.flush()
    job = Job(profile_id=profile.id, data={})
    db.add(job)
    db.flush()
    app = Application(profile_id=profile.id, job_id=job.id, status="inviata", **fields)
    db.add(app)
    db.commit()
    return app


def test_pace_and_company_wait_come_from_settings(db: Session) -> None:
    assert (gate.limits_for(db).per_site_gap_min, gate.limits_for(db).company_wait_days) == (20, 30)
    update_settings(db, {"auto_apply_site_gap_min": 45, "auto_apply_company_wait_days": 90}, log=False)
    assert (gate.limits_for(db).per_site_gap_min, gate.limits_for(db).company_wait_days) == (45, 90)


@pytest.mark.parametrize("body", [{"auto_apply_site_gap_min": 19}, {"auto_apply_company_wait_days": 6},
                                  {"auto_learn_min_vote": 6}, {"auto_learn_max_vote": 10}])
def test_settings_outside_the_limits_are_refused(client: TestClient, superuser_token_headers: dict[str, str],
                                                 body: dict[str, int]) -> None:
    assert client.put(URL, headers=superuser_token_headers, json=body).status_code == 422


def test_export_after_run_only_when_on_and_goes_with_the_profile(db: Session) -> None:
    app = _app(db)
    path = f"{app.profile_id}/esportazioni/candidature.xlsx"  # nella cartella del profilo: si cancella con lui
    export.after_run(db, app.profile_id)
    assert not (files.FILES_DIR / path).exists()
    update_settings(db, {"export_after_run": True}, log=False)
    export.after_run(db, app.profile_id)
    assert files.read_file(path)[:2] == b"PK"
    export.after_run(db, uuid.uuid4())  # profilo eliminato nel frattempo: nulla


def test_a_locked_export_file_never_stops_the_run(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    def locked(*a: object, **k: object) -> str:
        raise PermissionError("file aperto in Excel")

    monkeypatch.setattr(files, "save_file", locked)
    update_settings(db, {"export_after_run": True}, log=False)
    export.after_run(db, _app(db).profile_id)


def test_the_signals_of_the_send_are_written_in_the_log(db: Session) -> None:
    app = _app(db, channel="form")
    sent_outcome.record(db, app, Evidence(page=True, request=False, email=None))
    detail = db.exec(select(ApplicationEvent.detail).where(ApplicationEvent.application_id == app.id,
                                                          ApplicationEvent.kind == "segnali")).one()
    assert detail == "pagina di conferma sì · richiesta di invio accettata no · email dell'azienda non ancora"


def test_the_list_says_who_sent(client: TestClient, superuser_token_headers: dict[str, str], db: Session) -> None:
    app = _app(db, sent_by="da_solo")
    out = client.get(f"{settings.API_V1_STR}/profiles/{app.profile_id}/applications",
                     headers=superuser_token_headers).json()
    assert [a["sent_by"] for a in out] == ["da_solo"]


def test_turning_export_off_deletes_the_automatic_file(client: TestClient, superuser_token_headers: dict[str, str],
                                                       db: Session) -> None:
    app = _app(db)
    path = f"{app.profile_id}/esportazioni/candidature.xlsx"
    update_settings(db, {"export_after_run": True}, log=False)
    export.after_run(db, app.profile_id)
    assert (files.FILES_DIR / path).exists()
    client.put(URL, headers=superuser_token_headers, json={"daily_apply_cap": 3})  # un'altra voce: il file resta
    assert (files.FILES_DIR / path).exists()
    assert client.put(URL, headers=superuser_token_headers, json={"export_after_run": False}).status_code == 200
    assert not (files.FILES_DIR / path).exists()


@pytest.mark.parametrize("folder", ["OneDrive", "OneDrive - Ditta Finta", "Desktop", "Documenti", "Dropbox"])
def test_no_automatic_export_in_a_synced_data_folder(db: Session, client: TestClient, tmp_path: Path,
                                                    superuser_token_headers: dict[str, str],
                                                    monkeypatch: pytest.MonkeyPatch, folder: str) -> None:
    monkeypatch.setattr(files, "FILES_DIR", tmp_path / folder / "SearchJob" / "data" / "files")
    app = _app(db)
    update_settings(db, {"export_after_run": True}, log=False)
    export.after_run(db, app.profile_id)
    assert not list(tmp_path.rglob("*.xlsx"))
    assert client.get(f"{URL}/auto-send", headers=superuser_token_headers).json()["export_blocked"] is True


def test_synced_folder_recognition(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert not is_synced(tmp_path / "SearchJob" / "data")  # falso positivo: una cartella normale
    assert not is_synced(tmp_path / "mio-desktop-vecchio" / "data")
    monkeypatch.setenv("OneDrive", str(tmp_path / "nuvola"))
    assert is_synced(tmp_path / "nuvola" / "data")
