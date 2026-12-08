"""I10: ritmo e attesa dalle Impostazioni, esportazione dopo ogni giro, tracce dell'invio per il dettaglio. Dati finti."""

import json
import sqlite3
import sys
import uuid
from collections.abc import Generator
from contextlib import closing
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from searchjob.applications import export, gate, sent_outcome
from searchjob.applications.forms.outcome import Evidence
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.core import files, synced
from searchjob.core.config import settings
from searchjob.core.synced import is_synced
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
    # profilo e configurazioni finte: il risultato non dipende dal PC (OneDrive, Dropbox veri) né dal sistema
    for key in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
        monkeypatch.delenv(key, raising=False)
    for key, sub in (("USERPROFILE", "utente"), ("HOME", "utente"), ("APPDATA", "roaming"),
                     ("LOCALAPPDATA", "local"), ("XDG_CONFIG_HOME", "config")):
        (tmp_path / sub).mkdir(exist_ok=True)
        monkeypatch.setenv(key, str(tmp_path / sub))
    monkeypatch.setattr(synced, "_drivefs_registry", lambda: None)  # mai il registro vero di Windows
    yield
    update_settings(db, dict.fromkeys(FIELDS), log=False)


def _app(db: Session, **fields: object) -> Application:
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    profile = Profile(owner_id=owner.id, name=f"Vuoto {uuid.uuid4().hex[:12]}", sheet={})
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


def _export_in(db: Session, client: TestClient, headers: dict[str, str], monkeypatch: pytest.MonkeyPatch,
               data: Path) -> tuple[bool, bool]:
    """Esporta con la cartella dei dati in `data`: (file scritto, avviso di Impostazioni)."""
    monkeypatch.setattr(files, "FILES_DIR", data / "files")
    app = _app(db)
    update_settings(db, {"export_after_run": True}, log=False)
    export.after_run(db, app.profile_id)
    blocked = client.get(f"{URL}/auto-send", headers=headers).json()["export_blocked"]
    return bool(list(data.rglob("*.xlsx"))), blocked


@pytest.mark.parametrize("folder", ["Desktop", "Documenti", "Documents", "Scrivania"])
def test_normal_desktop_and_documents_get_the_export(db: Session, client: TestClient, tmp_path: Path,
                                                    superuser_token_headers: dict[str, str],
                                                    monkeypatch: pytest.MonkeyPatch, folder: str) -> None:
    """Falso positivo del 07/12/2026: Desktop e Documenti non reindirizzati non sono sincronizzati."""
    data = tmp_path / "utente" / folder / "SearchJob" / "data"
    assert _export_in(db, client, superuser_token_headers, monkeypatch, data) == (True, False)


@pytest.mark.parametrize("root", ["OneDrive", "OneDrive - Ditta Finta"])
def test_desktop_redirected_into_onedrive_gets_no_export(db: Session, client: TestClient, tmp_path: Path,
                                                        superuser_token_headers: dict[str, str],
                                                        monkeypatch: pytest.MonkeyPatch, root: str) -> None:
    monkeypatch.setenv("OneDriveCommercial", str(tmp_path / "utente" / root))
    data = tmp_path / "utente" / root / "Desktop" / "SearchJob" / "data"
    assert _export_in(db, client, superuser_token_headers, monkeypatch, data) == (False, True)


def test_onedrive_variable_outside_the_profile(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OneDrive", str(tmp_path / "D" / "nuvola"))
    assert is_synced(tmp_path / "D" / "nuvola" / "Documenti" / "SearchJob" / "data")
    assert not is_synced(tmp_path / "D" / "altro" / "data")


@pytest.mark.parametrize("name", ["OneDrive", "Dropbox", "Dropbox (Ditta Finta)", "Google Drive", "My Drive",
                                  "iCloudDrive", "Nextcloud"])
def test_sync_folder_right_under_the_profile(tmp_path: Path, name: str) -> None:
    (tmp_path / "utente" / name).mkdir()
    assert is_synced(tmp_path / "utente" / name / "Desktop" / "data")
    assert not is_synced(tmp_path / "utente" / "Desktop" / "data")


def test_a_folder_named_like_a_cloud_elsewhere_is_not_synced(tmp_path: Path) -> None:
    """Falso positivo: il nome conta solo direttamente sotto il profilo; altrove servono i file di configurazione."""
    (tmp_path / "utente" / "progetti" / "Dropbox").mkdir(parents=True)
    assert not is_synced(tmp_path / "utente" / "progetti" / "Dropbox" / "data")
    assert not is_synced(tmp_path / "altro" / "OneDrive" / "data")


def test_dropbox_root_from_its_configuration(tmp_path: Path) -> None:
    (tmp_path / "local" / "Dropbox").mkdir()
    box = tmp_path / "E" / "Scatola"
    info = {"personal": {"path": str(box)}, "business": {"path": str(tmp_path / "E" / "Lavoro")}, "x": 1}
    (tmp_path / "local" / "Dropbox" / "info.json").write_text(json.dumps(info), encoding="utf-8")
    assert is_synced(box / "data") and is_synced(tmp_path / "E" / "Lavoro" / "data")
    assert not is_synced(tmp_path / "E" / "altro")


def test_nextcloud_root_from_its_configuration(tmp_path: Path) -> None:
    (tmp_path / "roaming" / "Nextcloud").mkdir()
    root = (tmp_path / "F" / "nube").as_posix()
    (tmp_path / "roaming" / "Nextcloud" / "nextcloud.cfg").write_text(
        f"[Accounts]\n0\\Folders\\1\\localPath={root}/\n0\\Folders\\1\\targetPath=/\n", encoding="utf-8")
    assert is_synced(tmp_path / "F" / "nube" / "data")
    assert not is_synced(tmp_path / "F" / "data")


def test_google_drive_root_from_its_configuration(tmp_path: Path) -> None:
    folder = tmp_path / "local" / "Google" / "DriveFS"
    folder.mkdir(parents=True)
    with closing(sqlite3.connect(folder / "root_preference_sqlite.db")) as db:
        db.execute("CREATE TABLE roots (title TEXT, last_seen_absolute_path TEXT)")
        db.execute("INSERT INTO roots VALUES ('Il mio Drive', ?)", (str(tmp_path / "G" / "Specchio"),))
        db.commit()
    assert is_synced(tmp_path / "G" / "Specchio" / "data")
    assert not is_synced(tmp_path / "G" / "data")


def test_unreadable_configuration_is_skipped(tmp_path: Path) -> None:
    (tmp_path / "roaming" / "Dropbox").mkdir()
    (tmp_path / "roaming" / "Dropbox" / "info.json").write_text("{rotto", encoding="utf-8")
    (tmp_path / "local" / "Google" / "DriveFS").mkdir(parents=True)
    (tmp_path / "local" / "Google" / "DriveFS" / "root_preference_sqlite.db").write_bytes(b"non un database")
    (tmp_path / "local" / "Dropbox").mkdir()  # un percorso relativo non diventa la cartella corrente
    (tmp_path / "local" / "Dropbox" / "info.json").write_text('{"personal": {"path": "."}}', encoding="utf-8")
    assert not is_synced(tmp_path / "utente" / "Desktop" / "data")
    assert not is_synced(Path("data"))


def test_a_synced_data_folder_removes_the_automatic_file_already_written(db: Session, tmp_path: Path,
                                                                         monkeypatch: pytest.MonkeyPatch) -> None:
    """La cartella dei dati finisce sotto OneDrive dopo un'esportazione: il file in chiaro già scritto si cancella."""
    app = _app(db)
    path = files.FILES_DIR / f"{app.profile_id}/esportazioni/candidature.xlsx"
    update_settings(db, {"export_after_run": True}, log=False)
    export.after_run(db, app.profile_id)
    assert path.exists()
    monkeypatch.setenv("OneDrive", str(tmp_path))
    export.after_run(db, app.profile_id)
    assert not path.exists()


@pytest.mark.parametrize("group", ["Folders", "FoldersWithPlaceholders", "Multifolders"])
def test_nextcloud_root_in_every_folder_group(tmp_path: Path, group: str) -> None:
    (tmp_path / "roaming" / "Nextcloud").mkdir()
    root = (tmp_path / "F" / group).as_posix()
    (tmp_path / "roaming" / "Nextcloud" / "nextcloud.cfg").write_text(
        f"[Accounts]\n0\\{group}\\2\\localPath={root}/\n", encoding="utf-8")
    assert is_synced(tmp_path / "F" / group / "data")
    assert not is_synced(tmp_path / "F" / "data")


def test_google_drive_streaming_drive_from_the_registry(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Google Drive in streaming monta un'unità virtuale (G:\\): il punto di montaggio sta nel registro."""
    mount = tmp_path / "G"
    prefs = {"per_account_preferences": [{"key": "1", "value": {"mount_point_path": str(mount)}}]}
    monkeypatch.setattr(synced, "_drivefs_registry", lambda: json.dumps(prefs))
    assert is_synced(mount / "Il mio Drive" / "data")
    assert not is_synced(tmp_path / "H" / "data")


@pytest.mark.parametrize("raw", [None, "", "{rotto", "[]", "{}", '{"per_account_preferences": [{"value": 3}]}',
                                 '{"per_account_preferences": [{"value": {"mount_point_path": ""}}]}'])
def test_unreadable_google_drive_registry_is_skipped(monkeypatch: pytest.MonkeyPatch, raw: str | None) -> None:
    monkeypatch.setattr(synced, "_drivefs_registry", lambda: raw)
    assert synced._drivefs_mounts() == []


def test_google_drive_bare_letter_becomes_a_drive(monkeypatch: pytest.MonkeyPatch) -> None:
    prefs = {"per_account_preferences": [{"key": "1", "value": {"mount_point_path": "G"}},
                                         {"key": "2", "value": {"mount_point_path": "H:\\"}}]}
    monkeypatch.setattr(synced, "_drivefs_registry", lambda: json.dumps(prefs))
    assert synced._drivefs_mounts() == ["G:\\", "H:\\"]


def test_google_drive_streaming_drive_from_its_database(tmp_path: Path) -> None:
    folder = tmp_path / "local" / "Google" / "DriveFS"
    folder.mkdir(parents=True)
    with closing(sqlite3.connect(folder / "root_preference_sqlite.db")) as db:
        db.execute("CREATE TABLE media (name TEXT, fs_type INTEGER, last_mount_point TEXT)")
        db.execute("INSERT INTO media VALUES ('Google Drive', 10, ?)", (str(tmp_path / "G"),))
        db.execute("INSERT INTO media VALUES ('Chiavetta', 2, ?)", (str(tmp_path / "U"),))
        db.commit()
    assert is_synced(tmp_path / "G" / "Il mio Drive" / "data")
    assert not is_synced(tmp_path / "U" / "data")


@pytest.mark.parametrize("name", ["My Drivers", "Dropboxes", "OneDriveBackup", "Nextcloudy", "icloudfoto"])
def test_a_profile_folder_that_only_starts_like_a_cloud_is_not_synced(tmp_path: Path, name: str) -> None:
    """Falso positivo: «My Drivers» non è «My Drive»; vale il nome intero o seguito da spazio, trattino, parentesi."""
    (tmp_path / "utente" / name).mkdir()
    assert not is_synced(tmp_path / "utente" / name / "data")


@pytest.mark.parametrize("name", ["OneDrive-Ditta", "iCloud Drive", "Il mio Drive"])
def test_profile_folder_names_with_a_separator(tmp_path: Path, name: str) -> None:
    (tmp_path / "utente" / name).mkdir()
    assert is_synced(tmp_path / "utente" / name / "data")


def _link(link: Path, target: Path) -> None:
    """Symlink, o junction su Windows senza i permessi per i symlink."""
    try:
        link.symlink_to(target, target_is_directory=True)
    except OSError:
        if sys.platform != "win32":
            raise
        import _winapi

        _winapi.CreateJunction(str(target), str(link))


def test_a_link_into_a_sync_root_is_synced(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Un collegamento (symlink o junction) fuori dalla radice che porta dentro: conta il percorso reale."""
    inside = tmp_path / "D" / "nuvola" / "Desktop"
    (inside / "data").mkdir(parents=True)
    monkeypatch.setenv("OneDrive", str(tmp_path / "D" / "nuvola"))
    _link(tmp_path / "scorciatoia", inside)
    assert is_synced(tmp_path / "scorciatoia" / "data")
    assert not is_synced(tmp_path / "D" / "data")


@pytest.mark.skipif(sys.platform != "win32", reason="maiuscole e minuscole contano solo su Windows")
def test_case_does_not_matter_on_windows(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "D" / "Nuvola" / "Data").mkdir(parents=True)
    monkeypatch.setenv("OneDrive", str(tmp_path / "D" / "NUVOLA"))
    assert is_synced(tmp_path / "D" / "nuvola" / "DATA")
