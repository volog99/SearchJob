"""R9, decisione D: chiavi di fonti e AI in un livello a parte (DPAPI), che il blocco della cassaforte non chiude.
Prove sulle vie da cui un segreto potrebbe uscire: log, backup, AiCall, risposte API, Monitor, messaggi d'errore."""

import io
import logging
import os
import zipfile
from collections.abc import Generator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.models import AiCall, ProviderConnection, RoleSetting
from searchjob.ai.providers.base import ProviderError
from searchjob.core import keyguard, logs, redact
from searchjob.core.backup import make_backup
from searchjob.core.config import settings
from searchjob.core.db import engine
from searchjob.core.vault import Secret, Vault, VaultLocked, decrypt, encrypt, vault
from tests.fakes.fake_provider import FakeProvider
from tests.monitor.test_emit_ai import _conn, _run, env  # noqa: F401

CANARY = "sk-ant-CANARINO-0123456789abcdef"
API = f"{settings.API_V1_STR}/keys"


@pytest.fixture
def key_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(keyguard, "data_dir", lambda: tmp_path)
    monkeypatch.setattr(keyguard, "_protect", lambda b: b"DPAPI" + bytes(x ^ 0x5A for x in b))
    monkeypatch.setattr(keyguard, "_unprotect", lambda b: bytes(x ^ 0x5A for x in b[5:]))
    return tmp_path


@pytest.fixture
def v(key_dir: Path) -> Generator[Vault]:
    vv = Vault(engine)
    vv.reset()
    vv.setup("password-test")
    yield vv
    vv.reset()


def _blob(name: str) -> bytes:
    with Session(engine) as s:
        row = s.get(Secret, name)
    assert row is not None
    return row.blob


def test_keys_survive_the_lock_but_other_secrets_do_not(v: Vault) -> None:
    v.put_secret("api:uno", CANARY)
    v.put_secret("smtp:a@b.it", "password-posta")
    v.lock()
    assert v.get_secret("api:uno") == CANARY  # il blocco non chiude le chiavi
    with pytest.raises(VaultLocked):
        v.get_secret("smtp:a@b.it")  # password dei portali e documenti restano chiusi


def test_key_blob_is_not_readable_with_the_vault_key(v: Vault) -> None:
    v.put_secret("key:xyz:api_key", CANARY)
    with pytest.raises(Exception):  # noqa: B017 - cifrato con un'altra chiave
        decrypt(v.key(), _blob("key:xyz:api_key"))


def test_keys_file_holds_only_the_protected_blob(v: Vault, key_dir: Path) -> None:
    v.put_secret("api:uno", CANARY)
    raw = (key_dir / keyguard.KEYS_FILE).read_bytes()
    assert raw.startswith(b"DPAPI") and CANARY.encode() not in raw
    key = keyguard.load_keys_key()
    assert key is not None and raw != key


def test_legacy_rows_are_migrated_without_loss(v: Vault) -> None:
    with Session(engine) as s:  # come le scriveva la versione precedente: cifrate con la chiave della cassaforte
        s.merge(Secret(name="api:vecchia", blob=encrypt(v.key(), CANARY.encode())))
        s.merge(Secret(name="key:k1:api_key", blob=encrypt(v.key(), b"altra")))
        s.commit()
    assert v.migrate_keys_tier() == 2
    v.lock()
    assert v.get_secret("api:vecchia") == CANARY and v.get_secret("key:k1:api_key") == "altra"
    assert v.migrate_keys_tier() == 0  # una seconda volta non cambia niente


def test_legacy_row_with_locked_vault_is_kept(v: Vault) -> None:
    with Session(engine) as s:
        s.merge(Secret(name="api:vecchia", blob=encrypt(v.key(), CANARY.encode())))
        s.commit()
    v.lock()
    with pytest.raises(VaultLocked):
        v.get_secret("api:vecchia")  # non si perde: si migra alla prossima apertura
    assert v.unlock("password-test")
    assert v.get_secret("api:vecchia") == CANARY


def test_downgrade_gives_back_the_old_format(v: Vault) -> None:
    v.put_secret("api:uno", CANARY)
    v.put_secret("key:k:api_key", "due")
    assert v.downgrade_keys_tier() == 2
    assert decrypt(v.key(), _blob("api:uno")) == CANARY.encode()  # la versione precedente la legge così
    assert decrypt(v.key(), _blob("key:k:api_key")) == b"due"
    assert v.get_secret("api:uno") == CANARY  # e questa versione la rilegge e la rimette nel livello


def test_auto_unlock_migrates(key_dir: Path) -> None:
    vv = Vault(engine)
    vv.reset()
    assert keyguard.auto_unlock(vv)
    with Session(engine) as s:
        s.merge(Secret(name="api:vecchia", blob=encrypt(vv.key(), CANARY.encode())))
        s.commit()
    vv.lock()
    vv._keys_key = None  # riavvio
    assert keyguard.auto_unlock(vv)
    with pytest.raises(Exception):  # noqa: B017
        decrypt(vv.key(), _blob("api:vecchia"))
    vv.reset()


def test_master_password_vault_still_opens_the_key_tier(key_dir: Path) -> None:
    vv = Vault(engine)
    vv.reset()
    vv.setup("pw")
    vv.put_secret("api:uno", CANARY)
    vv.lock()
    vv._keys_key = None
    assert keyguard.auto_unlock(vv) is False  # cassaforte ancora chiusa
    assert vv.get_secret("api:uno") == CANARY  # ma le chiavi sono aperte
    vv.reset()


def test_build_provider_works_with_locked_vault(v: Vault, db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.core import vault as vault_mod

    monkeypatch.setattr(runner, "vault", v)
    monkeypatch.setattr(vault_mod, "vault", v)
    conn = ProviderConnection(kind="api", provider="anthropic", label="t", secret_name="api:t")
    v.put_secret("api:t", CANARY)
    v.lock()
    prov = runner.build_provider(conn)  # niente VaultLocked
    assert prov is not None


# ---- vie d'uscita -------------------------------------------------------------------------------------------

def test_scrub_removes_known_values_and_common_shapes() -> None:
    redact.remember("valore-segreto-lungo")
    assert "valore-segreto-lungo" not in redact.scrub("errore con valore-segreto-lungo dentro")
    assert CANARY not in redact.scrub(f"401 per {CANARY}")
    assert "AIzaSyABCDEFGHIJKLMNOPQRSTUV" not in redact.scrub("https://x.it/v1?key=AIzaSyABCDEFGHIJKLMNOPQRSTUV&a=1")
    assert "abcdef123456789" not in redact.scrub("Authorization: Bearer abcdef123456789")
    assert redact.scrub("Nessun segreto qui, 42 annunci") == "Nessun segreto qui, 42 annunci"  # niente falsi positivi


def test_log_never_carries_a_key(v: Vault, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "logs" / "server.log"
    monkeypatch.setattr(logs, "LOG_PATH", path)
    handler = logs.setup_server_log()
    try:
        v.put_secret("api:uno", CANARY)
        log = logging.getLogger("searchjob.prova")
        log.warning("chiamata fallita con %s", CANARY)
        try:
            raise ValueError(f"401 per {CANARY}")
        except ValueError:
            log.exception("errore")
        handler.flush()
    finally:
        logs.close_server_log()
    assert CANARY not in path.read_text(encoding="utf-8")


def test_backup_has_no_plain_key_and_carries_the_keys_key_inside(v: Vault, tmp_path: Path) -> None:
    v.put_secret("api:uno", CANARY)
    blob = make_backup(tmp_path, "pw-backup", vault_key=v.key(), keys_key=keyguard.load_keys_key())
    assert CANARY.encode() not in blob
    from searchjob.core.backup import MAGIC

    raw = decrypt(__import__("searchjob.core.vault", fromlist=["derive_key"]).derive_key("pw-backup", blob[len(MAGIC):len(MAGIC) + 16]),
                  blob[len(MAGIC) + 16:])
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        assert "keys.key.raw" in z.namelist()
        assert all(CANARY.encode() not in z.read(n) for n in z.namelist())


def test_restore_puts_the_keys_key_back_protected(v: Vault, tmp_path: Path, key_dir: Path) -> None:
    from searchjob.core.backup import restore_backup

    v.put_secret("api:uno", CANARY)
    key = keyguard.load_keys_key()
    blob = make_backup(tmp_path, "pw", vault_key=v.key(), keys_key=key)
    other = tmp_path / "altro"
    restore_backup(blob, "pw", other)
    raw = (other / keyguard.KEYS_FILE).read_bytes()
    assert raw.startswith(b"DPAPI") and keyguard.load_keys_key(other) == key


@pytest.fixture
def _clean_ai(db: Session) -> Generator[None]:
    for t in (AiCall, RoleSetting, ProviderConnection):
        db.exec(delete(t))  # type: ignore[call-overload]
    db.commit()
    yield
    for t in (AiCall, RoleSetting, ProviderConnection):
        db.exec(delete(t))  # type: ignore[call-overload]
    db.commit()


def test_ai_call_error_and_exception_never_carry_a_key(env: dict[str, Any]) -> None:  # noqa: F811
    leak = ProviderError("auth", f"401 per la chiave {CANARY} su https://x.it/v1?key={CANARY}")
    _conn(env, "cloud", fake=FakeProvider([leak] * 10))
    with pytest.raises(runner.AllModelsFailed) as info:
        _run(env)
    assert CANARY not in str(info.value) and all(CANARY not in r for r in info.value.reasons)
    rows = env["db"].exec(select(AiCall)).all()
    assert rows and all(CANARY not in (r.error or "") for r in rows)  # AiCall


def test_api_responses_never_carry_a_key(client: TestClient, superuser_token_headers: dict[str, str],
                                         key_dir: Path, db: Session, _clean_ai: None) -> None:
    vault.reset()
    vault.setup("password-test")
    body = {"service": "anthropic", "label": "Prova", "values": {"api_key": CANARY}}
    r = client.post(API, headers=superuser_token_headers, json=body)
    texts = [r.text]
    for path in ("", "/../ai/connections", "/../ai/status"):
        texts.append(client.get(f"{API}{path}", headers=superuser_token_headers).text)
    vault.lock()
    texts.append(client.get(API, headers=superuser_token_headers).text)
    assert all(CANARY not in t for t in texts)
    vault.reset()


def test_monitor_cleaner_drops_a_key() -> None:
    from searchjob.monitor.clean import clean_model, clean_name

    assert CANARY not in clean_model(f"modello {CANARY}")
    assert CANARY not in clean_name(f"fonte {CANARY}")


def test_get_key_with_locked_vault_for_sources(v: Vault, db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.core import keys

    monkeypatch.setattr(keys, "vault", v)
    monkeypatch.setattr(keys, "_engine", lambda: engine)
    svc = next(iter(keys.services()))
    values = dict.fromkeys(keys.fields_of(svc), CANARY)
    with Session(engine) as s:
        keys.add_key(s, svc, values)
    v.lock()
    got = keys.get_key(svc)
    assert got is not None and got[keys.fields_of(svc)[0]] == CANARY  # niente VaultLocked
    with Session(engine) as s:
        for k in keys.list_keys(s, svc):
            keys.delete_key(s, k)
    _ = os
