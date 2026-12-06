from collections.abc import Generator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlmodel import Session, delete, select

from searchjob.core import clock, keys
from searchjob.core.keys_models import KeyStatus, KeyUsage, ServiceKey
from searchjob.core.vault import Secret, VaultLocked, vault


@pytest.fixture(autouse=True)
def _clean(db: Session) -> Generator[None]:
    vault.reset()
    vault.setup("password-test")
    for table in (ServiceKey, KeyStatus, KeyUsage):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.commit()
    yield
    for table in (ServiceKey, KeyStatus, KeyUsage):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.commit()
    vault.reset()


@pytest.mark.parametrize(("now", "expected"), [
    (datetime(2026, 1, 31, 23, 30, tzinfo=UTC), datetime(2026, 1, 31, 23, 0, tzinfo=UTC)),  # inverno: già febbraio a Roma
    (datetime(2026, 1, 31, 22, 59, tzinfo=UTC), datetime(2025, 12, 31, 23, 0, tzinfo=UTC)),
    (datetime(2026, 7, 31, 22, 30, tzinfo=UTC), datetime(2026, 7, 31, 22, 0, tzinfo=UTC)),  # estate: UTC+2
    (datetime(2026, 7, 31, 21, 59, tzinfo=UTC), datetime(2026, 6, 30, 22, 0, tzinfo=UTC)),
])
def test_month_start_rome(now: datetime, expected: datetime) -> None:
    assert clock.month_start(now) == expected


def test_month_key_rome() -> None:
    assert clock.month_key(datetime(2026, 7, 31, 22, 30, tzinfo=UTC)) == "2026-08"
    assert clock.month_key(datetime(2026, 1, 31, 22, 59, tzinfo=UTC)) == "2026-01"


def test_add_get_and_labels(db: Session) -> None:
    assert keys.get_key("adzuna") is None and not keys.has_key("adzuna")
    first = keys.add_key(db, "adzuna", {"app_id": " id-finto ", "app_key": "chiave-finta"})
    second = keys.add_key(db, "adzuna", {"app_id": "id-2", "app_key": "k-2"}, label="")
    assert (first.label, second.label) == ("Principale", "Principale 2")
    assert vault.has_secret(keys.secret_name(first.id, "app_id"))
    got = keys.get_key("adzuna")
    assert got == {"app_id": "id-finto", "app_key": "chiave-finta", "_id": str(first.id)}
    assert keys.has_key("adzuna")


def test_get_key_skips_broken_and_incomplete(db: Session) -> None:
    broken = keys.add_key(db, "jooble", {"api_key": "rotta"})
    empty = keys.add_key(db, "adzuna", {"app_id": "solo-id"})  # incompleta: mai usata
    good = keys.add_key(db, "jooble", {"api_key": "buona"})
    db.add(KeyStatus(key_ref=str(broken.id), ok=False))
    db.commit()
    assert keys.get_key("jooble") == {"api_key": "buona", "_id": str(good.id)}
    assert keys.get_key("adzuna") is None and not keys.has_key("adzuna")
    assert empty.label == "Principale"


def test_move_first_and_delete(db: Session) -> None:
    a = keys.add_key(db, "tavily", {"api_key": "tvly-a"})
    b = keys.add_key(db, "tavily", {"api_key": "tvly-b"})
    keys.move_first(db, b)
    assert keys.get_key("tavily")["_id"] == str(b.id)  # type: ignore[index]
    keys.delete_key(db, b)
    assert keys.get_key("tavily")["_id"] == str(a.id)  # type: ignore[index]
    assert not db.exec(select(Secret).where(Secret.name == keys.secret_name(b.id, "api_key"))).first()


def test_locked_vault_does_not_close_the_keys(db: Session) -> None:
    keys.add_key(db, "jooble", {"api_key": "k"})
    vault.lock()
    assert keys.has_key("jooble")
    got = keys.get_key("jooble")  # R9, decisione D: le chiavi stanno in un livello che il blocco non chiude
    assert got is not None and got["api_key"] == "k"
    with pytest.raises(VaultLocked):
        vault.get_secret("smtp:qualcuno@example.com")  # password della posta e documenti restano chiusi


def test_record_use_counts_per_month(db: Session) -> None:
    key = keys.add_key(db, "jooble", {"api_key": "k"})
    keys.record_use(key.id)
    keys.record_use(str(key.id), 2)
    keys.record_use(None)
    keys.record_use("non-un-uuid")  # ignorato, non solleva
    db.expire_all()
    row = db.get(KeyUsage, (key.id, clock.month_key()))
    assert row is not None and row.requests == 3


def test_no_hand_written_secret_names() -> None:
    root = Path(keys.__file__).parents[1]
    offenders = [str(p.relative_to(root)) for p in root.rglob("*.py")
                 if "alembic" not in p.parts and p.name not in ("keys.py", "vault.py") and '"api:' in p.read_text(encoding="utf-8")]
    assert offenders == []


def test_legacy_formats_after_migration(db: Session) -> None:
    adz = keys.add_key(db, "adzuna", {})
    vault.put_secret(keys.secret_name(adz.id, "_pair"), "vecchio:formato")
    red = keys.add_key(db, "reddit", {})
    vault.put_secret(keys.secret_name(red.id, "_json"),
                     '{"client_id": "c", "client_secret": "s", "username": "u", "password": "p"}')
    assert keys.has_key("adzuna") and keys.has_key("reddit")
    assert keys.get_key("adzuna") == {"app_id": "vecchio", "app_key": "formato", "_id": str(adz.id)}
    assert keys.get_key("reddit") == {"client_id": "c", "client_secret": "s", "username": "u", "password": "p",
                                      "_id": str(red.id)}
    keys.delete_key(db, adz)
    assert not vault.has_secret(keys.secret_name(adz.id, "_pair"))
