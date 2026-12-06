"""Controllo giornaliero gratuito delle chiavi salvate (spec Verifica chiavi §6): mai richieste a pagamento."""

from collections.abc import Generator
from datetime import UTC, datetime, timedelta

import pytest
from sqlmodel import Session, delete

from searchjob.ai import keycheck as ai_keycheck
from searchjob.ai.models import ProviderConnection
from searchjob.core.keys_models import KeyStatus
from searchjob.core.vault import vault
from searchjob.settings import keys_daily as keys_mod
from tests.fakes.fake_provider import FakeProvider

NOW = datetime(2026, 11, 10, 8, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def _clean(db: Session) -> Generator[None]:
    vault.reset()
    vault.setup("password-test")
    for table in (KeyStatus, ProviderConnection):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.commit()
    yield
    for table in (KeyStatus, ProviderConnection):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.commit()
    vault.reset()


def _conn(db: Session, provider: str) -> ProviderConnection:
    conn = ProviderConnection(kind="api", provider=provider, label=provider, secret_name=f"api:test-{provider}")
    vault.put_secret(conn.secret_name, "chiave-finta")  # type: ignore[arg-type]
    db.add(conn)
    db.commit()
    db.refresh(conn)
    return conn


def test_daily_check_only_free_services_once_a_day(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    called: list[str] = []

    def provider(conn: ProviderConnection, _key: str | None) -> FakeProvider:
        called.append(conn.provider)
        return FakeProvider([], models=["modello-finto"])

    monkeypatch.setattr(ai_keycheck, "make_provider", provider)
    monkeypatch.setattr(ai_keycheck, "_openrouter_credit", lambda conn, key: {})
    free, paid = _conn(db, "openrouter"), _conn(db, "anthropic")
    assert keys_mod.daily_check(db, NOW) == 1
    assert called == ["openrouter"]  # Anthropic costerebbe: mai in automatico
    assert db.get(KeyStatus, str(free.id)).ok is True  # type: ignore[union-attr]
    assert db.get(KeyStatus, str(paid.id)) is None
    assert keys_mod.daily_check(db, NOW + timedelta(hours=5)) == 0  # già fatto oggi
    assert keys_mod.daily_check(db, NOW + timedelta(hours=25)) == 1


def test_daily_check_runs_with_vault_locked(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    """R9, decisione D: le chiavi stanno in un livello che il blocco non chiude, il controllo giornaliero continua."""
    _conn(db, "openrouter")
    vault.lock()
    seen: list[str | None] = []

    def provider(conn: ProviderConnection, key: str | None) -> FakeProvider:
        seen.append(key)
        return FakeProvider([], models=["modello-finto"])

    monkeypatch.setattr(ai_keycheck, "make_provider", provider)
    monkeypatch.setattr(ai_keycheck, "_openrouter_credit", lambda conn, key: {})
    assert keys_mod.daily_check(db, NOW) == 1 and seen == ["chiave-finta"]
