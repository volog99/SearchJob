import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from searchjob.core.backup import BackupError, make_backup, restore_backup
from searchjob.core.config import settings
from searchjob.core.vault import vault


def _data_dir(tmp: Path) -> Path:
    d = tmp / "data"
    (d / "files" / "p1").mkdir(parents=True)
    (d / "files" / "p1" / "cv.pdf").write_bytes(b"CIFRATO")
    con = sqlite3.connect(d / "searchjob.db")
    con.execute("create table t(x)")
    con.execute("insert into t values ('ok')")
    con.commit()
    con.close()
    return d


def test_backup_restore_roundtrip(tmp_path: Path) -> None:
    src = _data_dir(tmp_path / "a")
    blob = make_backup(src, "password-master")
    assert b"CIFRATO" not in blob
    dest = tmp_path / "b" / "data"
    restore_backup(blob, "password-master", dest)
    assert (dest / "files" / "p1" / "cv.pdf").read_bytes() == b"CIFRATO"
    con = sqlite3.connect(dest / "searchjob.restore.db")
    assert con.execute("select x from t").fetchone() == ("ok",)


def test_restore_wrong_password_fails(tmp_path: Path) -> None:
    blob = make_backup(_data_dir(tmp_path / "a"), "giusta-password")
    with pytest.raises(BackupError):
        restore_backup(blob, "sbagliata-password", tmp_path / "b")


def test_backup_requires_unlocked_vault(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    vault.reset()
    vault.setup("password-test")
    vault.lock()
    r = client.post(f"{settings.API_V1_STR}/backup", json={"password": "password-test"}, headers=superuser_token_headers)
    assert r.status_code == 409
    vault.unlock("password-test")
    # senza master password (spec 2026-11-12) la password del backup è libera e il file porta la chiave
    ok = client.post(f"{settings.API_V1_STR}/backup", json={"password": "altra-password"}, headers=superuser_token_headers)
    assert ok.status_code == 200 and vault.key() not in ok.content


def test_pending_restore_drops_old_wal_and_shm(tmp_path: Path) -> None:
    """B8: il ripristino toglie i file -wal/-shm del database vecchio (dati mescolati)."""
    from searchjob.core.backup import apply_pending_restore

    src = _data_dir(tmp_path / "a")
    dest = tmp_path / "b" / "data"
    restore_backup(make_backup(src, "password-master"), "password-master", dest)
    (dest / "searchjob.db").write_bytes(b"vecchio")
    for suffix in ("-wal", "-shm"):
        (dest / f"searchjob.db{suffix}").write_bytes(b"vecchio")
    assert apply_pending_restore(dest)
    assert not (dest / "searchjob.db-wal").exists() and not (dest / "searchjob.db-shm").exists()
    con = sqlite3.connect(dest / "searchjob.db")
    assert con.execute("select x from t").fetchone() == ("ok",)
    con.close()


def test_pending_restore_keeps_the_current_database_in_backup(tmp_path: Path) -> None:
    """Il database sostituito non si perde: resta in data/backup con il suo -wal (anche fuori da avvia.ps1)."""
    from searchjob.core.backup import BEFORE_RESTORE, apply_pending_restore

    dest = tmp_path / "data"
    restore_backup(make_backup(_data_dir(tmp_path / "a"), "password-master"), "password-master", dest)
    (dest / "searchjob.db").write_bytes(b"attuale")
    (dest / "searchjob.db-wal").write_bytes(b"attuale-wal")
    assert apply_pending_restore(dest)
    [saved] = list((dest / "backup").iterdir())
    assert saved.name.endswith(BEFORE_RESTORE)
    assert (saved / "searchjob.db").read_bytes() == b"attuale"
    assert (saved / "searchjob.db-wal").read_bytes() == b"attuale-wal"


def test_pending_restore_without_a_current_database(tmp_path: Path) -> None:
    from searchjob.core.backup import apply_pending_restore

    dest = tmp_path / "data"
    restore_backup(make_backup(_data_dir(tmp_path / "a"), "password-master"), "password-master", dest)
    assert apply_pending_restore(dest) and not (dest / "backup").exists()


def test_engine_disposed_at_shutdown(monkeypatch: pytest.MonkeyPatch) -> None:
    """B8: allo spegnimento si chiudono le connessioni (il -wal si riversa nel database)."""
    from searchjob.core.db import engine
    from searchjob.main import app

    calls: list[bool] = []
    monkeypatch.setattr(engine, "dispose", lambda *a, **k: calls.append(True))
    with TestClient(app):
        pass
    assert calls == [True]
