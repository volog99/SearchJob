"""Cassaforte senza password (spec 2026-11-12 §2): chiave protetta dall'account (DPAPI su Windows), apertura da sola
all'avvio, migrazione della cassaforte con master password, backup che porta con sé la chiave."""

import os
import sys
from pathlib import Path

import pytest

from searchjob.core import keyguard
from searchjob.core.backup import make_backup, restore_backup
from searchjob.core.db import engine
from searchjob.core.vault import Vault


@pytest.fixture
def key_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(keyguard, "data_dir", lambda: tmp_path)
    # «DPAPI» finto: reversibile e diverso dal testo in chiaro, come quello vero
    monkeypatch.setattr(keyguard, "_protect", lambda b: b"DPAPI" + bytes(x ^ 0x5A for x in b))
    monkeypatch.setattr(keyguard, "_unprotect", lambda b: bytes(x ^ 0x5A for x in b[5:]) if b.startswith(b"DPAPI")
                        else (_ for _ in ()).throw(OSError("altro account")))
    return tmp_path


def _vault() -> Vault:
    v = Vault(engine)
    v.reset()
    return v


def test_key_saved_protected_and_read_back(key_dir: Path) -> None:
    key = os.urandom(32)
    keyguard.save_key(key)
    raw = (key_dir / keyguard.KEY_FILE).read_bytes()
    assert key not in raw  # sul disco non c'è la chiave in chiaro
    assert keyguard.load_key() == key
    if sys.platform != "win32":
        assert (key_dir / keyguard.KEY_FILE).stat().st_mode & 0o077 == 0  # solo per l'utente


def test_new_install_opens_by_itself(key_dir: Path) -> None:
    v = _vault()
    assert keyguard.auto_unlock(v) is True and v.is_unlocked
    v.put_secret("api:prova", "segreto")
    v.lock()  # «riavvio»
    assert keyguard.auto_unlock(v) is True
    assert v.get_secret("api:prova") == "segreto"


def test_existing_vault_asks_the_password_once(key_dir: Path) -> None:
    v = _vault()
    v.setup("vecchia-master-password")
    v.put_secret("api:prova", "segreto")
    v.lock()
    assert keyguard.auto_unlock(v) is False  # nessuna chiave salvata: si chiede la password, una volta
    assert v.unlock("vecchia-master-password")
    keyguard.remember(v)
    v.lock()
    assert keyguard.auto_unlock(v) is True  # da qui in poi si apre da sola
    assert v.get_secret("api:prova") == "segreto"


def test_unreadable_key_keeps_the_vault_closed(key_dir: Path) -> None:
    v = _vault()
    v.setup("password-di-prova")
    v.lock()
    (key_dir / keyguard.KEY_FILE).write_bytes(b"chiave di un altro account")
    assert keyguard.auto_unlock(v) is False  # nessun crash, nessun dato perso: si torna alla password
    assert v.is_unlocked is False


def test_backup_carries_the_key_to_another_pc(key_dir: Path, tmp_path: Path) -> None:
    src = tmp_path / "a"
    (src / "files").mkdir(parents=True)
    key = os.urandom(32)
    blob = make_backup(src, "password-del-backup", vault_key=key)
    assert key not in blob
    dest = tmp_path / "b"
    restore_backup(blob, "password-del-backup", dest)
    assert keyguard.load_key(dest) == key  # sul «nuovo PC» la chiave è salvata protetta, accanto ai dati
