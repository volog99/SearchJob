import io
import os
import sqlite3
import zipfile
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from searchjob.core import clock
from searchjob.core.backup import MAGIC, BackupError, make_backup, restore_backup
from searchjob.core.config import settings
from searchjob.core.dbcheck import code_head
from searchjob.core.vault import derive_key, encrypt, vault


def _data_dir(tmp: Path) -> Path:
    d = tmp / "data"
    (d / "files" / "p1").mkdir(parents=True)
    (d / "files" / "p1" / "cv.pdf").write_bytes(b"CIFRATO")
    con = sqlite3.connect(d / "searchjob.db")
    con.execute("create table t(x)")
    con.execute("insert into t values ('ok')")
    for table in ("job", "profile"):  # le tabelle principali che il ripristino controlla
        con.execute(f"create table {table}(id)")
    con.execute("create table alembic_version(version_num)")
    con.execute("insert into alembic_version values (?)", (code_head(),))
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


def test_restore_route_reads_the_uploaded_file(client: TestClient, superuser_token_headers: dict[str, str],
                                               tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """La rotta del ripristino è `def` (SE-4) e legge il file caricato senza `await`: file buono, password
    sbagliata e file che non è un backup."""
    from searchjob.api.routes import backup as route

    dest = tmp_path / "b" / "data"
    monkeypatch.setattr(route, "DATA_DIR", dest)
    blob = make_backup(_data_dir(tmp_path / "a"), "password-master")
    url, h = f"{settings.API_V1_STR}/backup/restore", superuser_token_headers
    bad = client.post(url, headers=h, data={"password": "sbagliata"}, files={"file": ("b.sjbak", blob)})
    assert bad.status_code == 400 and bad.json()["detail"] == "Password errata o backup danneggiato"
    other = client.post(url, headers=h, data={"password": "x"}, files={"file": ("b.sjbak", b"non un backup")})
    assert other.status_code == 400 and other.json()["detail"] == "File di backup non riconosciuto"
    ok = client.post(url, headers=h, data={"password": "password-master"}, files={"file": ("b.sjbak", blob)})
    assert ok.status_code == 200 and (dest / "files" / "p1" / "cv.pdf").read_bytes() == b"CIFRATO"


def test_backup_requires_unlocked_vault(client: TestClient, superuser_token_headers: dict[str, str],
                                       monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(clock, "today_rome", lambda now=None: date(2026, 1, 16))  # niente tempo reale (SB3)
    vault.reset()
    vault.setup("password-test")
    vault.lock()
    r = client.post(f"{settings.API_V1_STR}/backup", json={"password": "password-test"}, headers=superuser_token_headers)
    assert r.status_code == 409
    vault.unlock("password-test")
    # senza master password (spec 2026-11-12) la password del backup è libera e il file porta la chiave
    ok = client.post(f"{settings.API_V1_STR}/backup", json={"password": "altra-password"}, headers=superuser_token_headers)
    assert ok.status_code == 200 and vault.key() not in ok.content
    assert 'filename="searchjob-backup-20260116.sjbak"' in ok.headers["content-disposition"]  # giorno a Roma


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


def test_restore_from_file_never_stages_a_broken_database(tmp_path: Path) -> None:
    """Errore 453: il database del file .sjbak passa dalla stessa verifica del ripristino dai backup automatici."""
    raw = io.BytesIO()
    with zipfile.ZipFile(raw, "w") as z:  # file .sjbak con un database rotto (make_backup non lo farebbe)
        z.writestr("searchjob.db", b"non sono un database" * 100)
        z.writestr("files/p1/cv.pdf", b"CIFRATO")
    salt = os.urandom(16)
    blob = MAGIC + salt + encrypt(derive_key("password-master", salt), raw.getvalue())
    dest = tmp_path / "b" / "data"
    dest.mkdir(parents=True)
    (dest / "searchjob.restore.db-wal").write_bytes(b"rimasto")
    with pytest.raises(BackupError):
        restore_backup(blob, "password-master", dest)
    assert not (dest / "searchjob.restore.db").exists()
    assert not (dest / "searchjob.restore.db.tmp").exists()
    assert not (dest / "files").exists()  # niente file a metà se il database è rotto


def test_restore_from_file_drops_a_leftover_wal(tmp_path: Path) -> None:
    dest = tmp_path / "b" / "data"
    dest.mkdir(parents=True)
    (dest / "searchjob.restore.db-wal").write_bytes(b"rimasto")
    restore_backup(make_backup(_data_dir(tmp_path / "a"), "password-master"), "password-master", dest)
    assert (dest / "searchjob.restore.db").is_file()
    assert not (dest / "searchjob.restore.db-wal").exists()


def test_pending_restore_waits_if_the_wal_cannot_be_moved(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Errore 452: se il -wal non si sposta, il database torna al suo posto e il ripristino aspetta."""
    from searchjob.core.backup import RESTORE_DB, apply_pending_restore

    dest = tmp_path / "data"
    restore_backup(make_backup(_data_dir(tmp_path / "a"), "password-master"), "password-master", dest)
    (dest / "searchjob.db").write_bytes(b"attuale")
    (dest / "searchjob.db-wal").write_bytes(b"attuale-wal")
    real = Path.replace

    def locked(self: Path, target: str | Path) -> Path:
        if self.name == "searchjob.db-wal":
            raise PermissionError("file in uso")
        return real(self, target)

    monkeypatch.setattr(Path, "replace", locked)
    assert apply_pending_restore(dest) is False
    assert (dest / "searchjob.db").read_bytes() == b"attuale"
    assert (dest / "searchjob.db-wal").read_bytes() == b"attuale-wal"
    assert (dest / RESTORE_DB).is_file()
    assert not any((dest / "backup").iterdir()) if (dest / "backup").exists() else True


def _set_version(db: Path, version: str) -> None:
    con = sqlite3.connect(db)
    with con:
        con.execute("update alembic_version set version_num = ?", (version,))
    con.close()


def test_restore_of_an_older_schema_asks_for_a_restart(tmp_path: Path) -> None:
    """Errore 451: il database messo dopo `alembic upgrade` di avvia.ps1 ha lo schema vecchio: si avvisa di
    riavviare, e l'avviso sparisce quando al riavvio lo schema è aggiornato."""
    from searchjob.core import startup
    from searchjob.core.backup import RESTORE_DB, apply_pending_restore

    dest = tmp_path / "data"
    restore_backup(make_backup(_data_dir(tmp_path / "a"), "password-master"), "password-master", dest)
    _set_version(dest / RESTORE_DB, "0001")
    assert apply_pending_restore(dest)
    assert (dest / startup.RESTORE_SIGNAL).is_file()
    assert apply_pending_restore(dest) is False  # riavvio senza migrazione: l'avviso resta
    assert (dest / startup.RESTORE_SIGNAL).is_file()
    _set_version(dest / "searchjob.db", str(code_head()))  # avvia.ps1 ha migrato
    apply_pending_restore(dest)
    assert not (dest / startup.RESTORE_SIGNAL).exists()


def test_restore_of_the_current_schema_needs_no_restart(tmp_path: Path) -> None:
    from searchjob.core import startup
    from searchjob.core.backup import apply_pending_restore

    dest = tmp_path / "data"
    restore_backup(make_backup(_data_dir(tmp_path / "a"), "password-master"), "password-master", dest)
    assert apply_pending_restore(dest)
    assert not (dest / startup.RESTORE_SIGNAL).exists()


BOTH = ("searchjob.db", "searchjob.db-wal")


def _lock(monkeypatch: pytest.MonkeyPatch, *, source: str = "", back: tuple[str, ...] = ()) -> None:
    """File bloccati su Windows: `Path.replace` fallisce per il file `source` e per i file `back` quando tornano dalla
    cartella `_prima-del-ripristino` a data/."""
    from searchjob.core.backup import BEFORE_RESTORE

    real = Path.replace

    def locked(self: Path, target: str | Path) -> Path:
        if self.name == source or (self.name in back and BEFORE_RESTORE in self.parent.name):
            raise PermissionError("file in uso")
        return real(self, target)

    monkeypatch.setattr(Path, "replace", locked)


def _current(dest: Path) -> None:
    restore_backup(make_backup(_data_dir(dest.parent / "a"), "password-master"), "password-master", dest)
    (dest / "searchjob.db").write_bytes(b"attuale")
    (dest / "searchjob.db-wal").write_bytes(b"attuale-wal")


def test_pending_restore_starts_even_if_the_database_cannot_go_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Errore 455: se il ritorno indietro fallisce l'avvio prosegue, il database resta in data/backup e l'app chiede
    un riavvio; al riavvio il ripristino si completa e l'avviso sparisce."""
    from searchjob.core import startup
    from searchjob.core.backup import RESTORE_DB, apply_pending_restore

    dest = tmp_path / "data"
    _current(dest)
    _lock(monkeypatch, source="searchjob.db-wal", back=BOTH)
    assert apply_pending_restore(dest) is False
    [saved] = list((dest / "backup").iterdir())
    assert (saved / "searchjob.db").read_bytes() == b"attuale"  # non perso
    assert (dest / RESTORE_DB).is_file() and (dest / startup.RESTORE_SIGNAL).is_file()
    monkeypatch.undo()
    assert apply_pending_restore(dest)
    con = sqlite3.connect(dest / "searchjob.db")
    assert con.execute("select x from t").fetchone() == ("ok",)
    con.close()
    assert not (dest / startup.RESTORE_SIGNAL).exists()


def test_pending_restore_puts_the_database_back_if_the_swap_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Errore 456: se il database preparato non va al suo posto, quello attuale torna dalla cartella del backup e il
    ripristino aspetta il prossimo avvio."""
    from searchjob.core import startup
    from searchjob.core.backup import RESTORE_DB, apply_pending_restore

    dest = tmp_path / "data"
    _current(dest)
    _lock(monkeypatch, source=RESTORE_DB)
    assert apply_pending_restore(dest) is False
    assert (dest / "searchjob.db").read_bytes() == b"attuale"
    assert (dest / "searchjob.db-wal").read_bytes() == b"attuale-wal"
    assert (dest / RESTORE_DB).is_file() and not (dest / startup.RESTORE_SIGNAL).exists()
    assert not any((dest / "backup").iterdir())


def test_pending_restore_starts_even_if_swap_and_put_back_fail(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from searchjob.core import startup
    from searchjob.core.backup import RESTORE_DB, apply_pending_restore

    dest = tmp_path / "data"
    _current(dest)
    _lock(monkeypatch, source=RESTORE_DB, back=BOTH)
    assert apply_pending_restore(dest) is False
    [saved] = list((dest / "backup").iterdir())
    assert (saved / "searchjob.db").read_bytes() == b"attuale"
    assert (dest / RESTORE_DB).is_file() and (dest / startup.RESTORE_SIGNAL).is_file()


def test_pending_restore_never_puts_the_database_back_without_its_wal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Errore 457: se il -wal non torna, il database resta con lui nella cartella (niente transazioni perse) e il
    ripristino si completa al riavvio; db e -wal vecchi restano insieme."""
    from searchjob.core import startup
    from searchjob.core.backup import RESTORE_DB, apply_pending_restore

    dest = tmp_path / "data"
    _current(dest)
    _lock(monkeypatch, source=RESTORE_DB, back=("searchjob.db-wal",))
    assert apply_pending_restore(dest) is False
    assert not (dest / "searchjob.db").exists() and not (dest / "searchjob.db-wal").exists()
    [saved] = list((dest / "backup").iterdir())
    assert (saved / "searchjob.db").read_bytes() == b"attuale"
    assert (saved / "searchjob.db-wal").read_bytes() == b"attuale-wal"
    assert (dest / RESTORE_DB).is_file() and (dest / startup.RESTORE_SIGNAL).is_file()
    monkeypatch.undo()
    assert apply_pending_restore(dest)
    assert sorted(p.name for p in saved.iterdir()) == ["searchjob.db", "searchjob.db-wal"]
    assert not (dest / startup.RESTORE_SIGNAL).exists()


def test_engine_disposed_at_shutdown(monkeypatch: pytest.MonkeyPatch) -> None:
    """B8: allo spegnimento si chiudono le connessioni (il -wal si riversa nel database)."""
    from searchjob.core.db import engine
    from searchjob.main import app

    calls: list[bool] = []
    monkeypatch.setattr(engine, "dispose", lambda *a, **k: calls.append(True))
    with TestClient(app):
        pass
    assert calls == [True]
