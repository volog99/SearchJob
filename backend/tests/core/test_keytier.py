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


# ---- correzioni della revisione di sicurezza (R9) -----------------------------------------------------------

def test_passwords_stay_in_the_closed_tier(v: Vault) -> None:
    for name in ("key:abc:password", "key:abc:_json"):  # password dell'account Reddit e vecchio JSON che la contiene
        v.put_secret(name, "password-reddit-lunga")
        assert decrypt(v.key(), _blob(name)) == b"password-reddit-lunga"
    v.lock()
    for name in ("key:abc:password", "key:abc:_json"):
        with pytest.raises(VaultLocked):
            v.get_secret(name)


def _break_keys_file(key_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (key_dir / keyguard.KEYS_FILE).write_bytes(b"DPAPI-altro-account")

    def boom(_: bytes) -> bytes:
        raise OSError("DPAPI: chiave non leggibile da questo account")

    monkeypatch.setattr(keyguard, "_unprotect", boom)


def test_unreadable_keys_file_is_a_vault_locked_error_and_unlock_never_500(
        client: TestClient, superuser_token_headers: dict[str, str], key_dir: Path,
        monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.core.vault import KeysTierUnreadable

    vault.reset()
    vault.setup("password-test")
    vault.lock()
    vault._keys_key = None
    _break_keys_file(key_dir, monkeypatch)
    with pytest.raises(KeysTierUnreadable):
        vault.put_secret("api:x", CANARY)
    assert issubclass(KeysTierUnreadable, VaultLocked)
    h = superuser_token_headers
    r = client.post(f"{settings.API_V1_STR}/vault/unlock", headers=h, json={"password": "password-test"})
    assert r.status_code == 200, r.text
    st = client.get(f"{settings.API_V1_STR}/vault/status", headers=h).json()
    assert st["keys_readable"] is False
    vault.reset()


def test_reset_keys_recovers_from_unreadable_file(
        client: TestClient, superuser_token_headers: dict[str, str], key_dir: Path,
        monkeypatch: pytest.MonkeyPatch) -> None:
    vault.reset()
    vault.setup("password-test")
    vault.put_secret("api:vecchia", CANARY)
    vault._keys_key = None
    _break_keys_file(key_dir, monkeypatch)
    h = superuser_token_headers
    r = client.post(f"{settings.API_V1_STR}/vault/reset-keys", headers=h)
    assert r.status_code == 200 and r.json()["keys_readable"] is True
    assert not vault.has_secret("api:vecchia")  # le chiavi illegibili sono tolte: si riaggiungono
    assert list(key_dir.glob("keys.key.illeggibile-*"))
    monkeypatch.setattr(keyguard, "_unprotect", lambda b: bytes(x ^ 0x5A for x in b[5:]))
    vault.put_secret("api:nuova", CANARY)
    assert vault.get_secret("api:nuova") == CANARY
    vault.reset()


def test_keys_file_is_written_atomically_with_private_mode(tmp_path: Path) -> None:
    keyguard.save_key(b"x" * 32, tmp_path, keyguard.KEYS_FILE)
    assert [p.name for p in tmp_path.iterdir()] == [keyguard.KEYS_FILE]  # nessun file temporaneo
    if os.name != "nt":
        assert (tmp_path / keyguard.KEYS_FILE).stat().st_mode & 0o777 == 0o600


def test_keys_key_creation_is_locked_against_two_threads(key_dir: Path) -> None:
    import threading

    out: list[bytes] = []
    ts = [threading.Thread(target=lambda: out.append(keyguard.keys_key_or_create())) for _ in range(8)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert len(set(out)) == 1 and keyguard.load_keys_key() == out[0]


def test_restore_does_not_replace_keys_key_before_the_database(
        tmp_path: Path, key_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import sqlite3

    from searchjob.core import backup
    from searchjob.core.backup import apply_pending_restore, restore_backup

    monkeypatch.setattr(backup, "verify_copy", lambda _p: None)
    monkeypatch.setattr(backup, "schema_version", lambda _p: "x")
    monkeypatch.setattr(backup, "code_head", lambda: "x")

    src = tmp_path / "src"
    src.mkdir()
    sqlite3.connect(src / "searchjob.db").close()
    blob = make_backup(src, "pw", keys_key=b"N" * 32)
    dst = tmp_path / "dst"
    dst.mkdir()
    keyguard.save_keys_key(b"V" * 32, dst)
    restore_backup(blob, "pw", dst)
    assert keyguard.load_keys_key(dst) == b"V" * 32  # il database è ancora quello vecchio: la chiave non cambia
    (dst / "searchjob.db").write_bytes(b"")
    apply_pending_restore(dst)
    assert keyguard.load_keys_key(dst) == b"N" * 32


def test_friendly_scrubs_the_returned_text() -> None:
    from searchjob.core.backup import BackupError
    from searchjob.core.errors import friendly

    assert "abcdef0123456789" not in friendly(BackupError("fallito url?api_key=abcdef0123456789"))


@pytest.mark.parametrize("secret", [
    "tvly-abcdefghijklmnop1234", "gsk_abcdefghijklmnop1234", "hf_abcdefghijklmnop1234",
    "xai-abcdefghijklmnop1234", "Basic QWxhZGRpbjpvcGVuIHNlc2FtZQ=="])
def test_scrub_knows_more_key_shapes(secret: str) -> None:
    assert secret.split()[-1] not in redact.scrub(f"errore con {secret} nel testo")


def test_scrub_removes_a_remembered_value_without_prefix() -> None:
    redact.remember("Zq9xW3kLm7Pd2Rt5")
    assert "Zq9xW3kLm7Pd2Rt5" not in redact.scrub("401 per Zq9xW3kLm7Pd2Rt5 su brave")


def test_remember_and_scrub_are_thread_safe() -> None:
    import threading

    errors: list[BaseException] = []

    def writer() -> None:
        for i in range(3000):
            redact.remember(f"valore-segreto-{i:06d}")

    def reader() -> None:
        try:
            for _ in range(300):
                redact.scrub("niente da vedere qui")
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    ts = [threading.Thread(target=writer)] + [threading.Thread(target=reader) for _ in range(3)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert not errors


CANARY2 = "q7Zk2mPx9LdRv4TnW8sYb3HcJf6GaE1u"  # tipo Brave o Mistral: nessun prefisso che scrub conosca


def test_key_without_prefix_is_known_after_being_read_and_never_leaks(v: Vault, tmp_path: Path,
                                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    v.put_secret("key:brave:api_key", CANARY2)
    redact.forget_all()  # processo nuovo: il valore non è ancora stato letto
    assert v.get_secret("key:brave:api_key") == CANARY2
    path = tmp_path / "logs" / "server.log"
    monkeypatch.setattr(logs, "LOG_PATH", path)
    handler = logs.setup_server_log()
    try:
        try:
            raise ValueError(f"401 per {CANARY2}")
        except ValueError:
            logging.getLogger("searchjob.prova").exception("errore")
        handler.flush()
    finally:
        logs.close_server_log()
    assert CANARY2 not in path.read_text(encoding="utf-8")
    assert CANARY2 not in redact.scrub(f"https://api.x.it/v1?q=1&token={CANARY2}&a=1 e {CANARY2}")


def test_key_without_prefix_never_reaches_ai_call_or_api(env: dict[str, Any]) -> None:  # noqa: F811
    redact.remember(CANARY2)
    leak = ProviderError("auth", f"401 per la chiave {CANARY2}")
    _conn(env, "cloud", fake=FakeProvider([leak] * 10))
    with pytest.raises(runner.AllModelsFailed) as info:
        _run(env)
    assert CANARY2 not in str(info.value) and all(CANARY2 not in r for r in info.value.reasons)
    assert all(CANARY2 not in (r.error or "") for r in env["db"].exec(select(AiCall)).all())


def test_return_command_gives_back_the_old_format_and_refuses_with_a_closed_vault(
    v: Vault, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    from searchjob.__main__ import main
    from searchjob.core import vault as vault_module

    monkeypatch.setattr(vault_module, "vault", v)
    v.put_secret("api:uno", CANARY)
    assert main(["ritorno-chiavi"]) == 0
    assert decrypt(v.key(), _blob("api:uno")) == CANARY.encode()
    out = capsys.readouterr().out
    assert "1 chiave" in out and CANARY not in out
    v.lock()
    monkeypatch.setattr(keyguard, "load_key", lambda *a, **k: None)
    assert main(["ritorno-chiavi"]) == 1
    assert "cassaforte" in capsys.readouterr().err.lower()


def test_status_da_l_ora_di_apertura(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    vault.reset()
    h = superuser_token_headers
    url = f"{settings.API_V1_STR}/vault/status"
    assert client.get(url, headers=h).json()["unlocked_at"] is None
    vault.setup("password-test")
    assert client.get(url, headers=h).json()["unlocked_at"] is not None
    vault.lock()
    assert client.get(url, headers=h).json()["unlocked_at"] is None
    vault.reset()
