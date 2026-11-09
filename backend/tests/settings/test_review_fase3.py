"""Correzioni della revisione Fase 3: dizionari uniti, chiamate senza prezzo, notifiche emesse, Reddit contato."""

from datetime import UTC, datetime
from typing import Any

import pytest
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.models import AiCall, ProviderConnection
from searchjob.ai.providers.base import ProviderError
from searchjob.core import keys
from searchjob.jobs import reputation, search
from searchjob.models import User
from searchjob.notifications.models import Notification
from searchjob.profiles.models import Profile
from searchjob.settings.keys import overview
from searchjob.settings.models import AppSettings
from searchjob.settings.service import update_settings
from tests.ai.test_runner_limits import _run, env  # noqa: F401  (fixture condivisa)


@pytest.fixture()
def profile(db: Session) -> Profile:
    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name="Notifiche finte", sheet={})  # type: ignore[union-attr]
    db.add(p)
    db.commit()
    return p


def _kinds(db: Session, profile_id: Any) -> list[str]:
    return [n.kind for n in db.exec(select(Notification).where(Notification.profile_id == profile_id)).all()]


def test_dict_settings_are_merged_not_replaced(db: Session) -> None:
    db.exec(delete(AppSettings))  # type: ignore[call-overload]
    db.commit()
    update_settings(db, {"notify_events": {"risposta": {"app": False}}})
    update_settings(db, {"notify_events": {"sollecito": {"app": False}}})
    done = update_settings(db, {"notify_events": {"risposta": {"email": True}}, "portals": {"indeed": True}})
    assert done.notify_events == {"risposta": {"app": False, "email": True}, "sollecito": {"app": False}}
    assert update_settings(db, {"portals": {"linkedin": True}}).portals == {"indeed": True, "linkedin": True}
    assert update_settings(db, {"notify_events": None}).notify_events == {}  # null = predefinito
    db.exec(delete(AppSettings))  # type: ignore[call-overload]
    db.commit()


def test_unpriced_calls_counted(db: Session) -> None:
    conn = ProviderConnection(kind="api", provider="openrouter", label="Prezzi ignoti")
    db.add(conn)
    db.commit()
    now = datetime.now(UTC)
    priced = runner.load_catalog()[0].id
    for model in ("modello-sconosciuto", "modello-sconosciuto", priced):
        db.add(AiCall(role="r", model=model, connection_id=conn.id, input_tokens=10, output_tokens=5, created_at=now))
    db.add(AiCall(role="r", model="altro-ignoto", connection_id=conn.id, created_at=now, ok=False))  # 0 token
    db.commit()
    row = next(k for k in overview(db) if k.id == conn.id)
    assert row.usage.month.unpriced_calls == 2
    assert row.usage.month.calls == 4


def test_auth_error_notifies_key(env: dict) -> None:  # noqa: F811
    env["make"]()
    env["fake"].responses = [ProviderError("auth", "chiave rifiutata")]
    with pytest.raises(runner.AllModelsFailed):
        _run(env)
    assert "chiave" in _kinds(env["db"], env["profile"].id)


def test_budget_reached_notifies_spending_cap(env: dict) -> None:  # noqa: F811
    env["make"]()
    db = env["db"]
    conn = db.exec(select(ProviderConnection)).first()
    conn.monthly_budget_eur = 1.0
    db.add(conn)
    db.add(AiCall(role="r", model="m", connection_id=conn.id, cost_eur=2.0))
    db.commit()
    with pytest.raises(runner.AllModelsFailed):
        _run(env)
    assert "tetto_spesa" in _kinds(db, env["profile"].id)


def test_search_with_errors_notifies(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    def pipeline(session: Session, prof: Any, stats: Any) -> None:
        stats.errors.append("Adzuna: chiave non valida")

    monkeypatch.setattr(search, "_pipeline", pipeline)
    search.run_search(db, profile)
    assert "ricerca_errori" in _kinds(db, profile.id)


def test_clean_search_does_not_notify_errors(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(search, "_pipeline", lambda session, prof, stats: None)
    search.run_search(db, profile)
    assert "ricerca_errori" not in _kinds(db, profile.id)


def test_reddit_counts_requests(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    used: list[tuple[Any, int]] = []
    monkeypatch.setattr(keys, "get_key", lambda service: {"client_id": "x", "_id": "k-reddit"})
    monkeypatch.setattr(keys, "record_use", lambda key_id, n=1: used.append((key_id, n)))
    monkeypatch.setattr("searchjob.jobs.sources.reddit.search_reddit", lambda d, client, creds: [])
    monkeypatch.setattr(reputation, "collect_reviews", lambda domain, reddit=None: reddit(domain) if reddit else [])
    monkeypatch.setattr(reputation, "get_settings", lambda session: AppSettings(reviews_reddit=True))
    reputation._default_collect(db)("portalefinto.it")
    assert used == [("k-reddit", 2)]  # token + ricerca
