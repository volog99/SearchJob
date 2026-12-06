"""Spesa AI del mese per provider, con il tetto (R9, F54): dati finti, nessun token."""

from collections.abc import Generator
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, delete

from searchjob.ai.models import AiCall, ProviderConnection
from searchjob.core.config import settings
from searchjob.settings.ai_spend import ai_spend

NOW = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def _clean(db: Session) -> Generator[None]:
    for t in (AiCall, ProviderConnection):
        db.exec(delete(t))  # type: ignore[call-overload]
    db.commit()
    yield
    for t in (AiCall, ProviderConnection):
        db.exec(delete(t))  # type: ignore[call-overload]
    db.commit()


def _conn(db: Session, provider: str, label: str, cap: float | None = None, kind: str = "api") -> ProviderConnection:
    c = ProviderConnection(kind=kind, provider=provider, label=label, monthly_budget_eur=cap)
    db.add(c)
    db.commit()
    db.refresh(c)
    return c


def _call(db: Session, c: ProviderConnection, cost: float, at: datetime = NOW) -> None:
    db.add(AiCall(role="r", model="m", connection_id=c.id, cost_eur=cost, created_at=at))
    db.commit()


def test_no_connections_is_an_empty_summary(db: Session) -> None:
    out = ai_spend(db, NOW)
    assert (out.spent_eur, out.cap_eur, out.per_provider, out.under_pace) == (0.0, None, [], None)
    assert out.month == "2026-12" and out.month_name == "dicembre"


def test_spend_is_summed_per_provider_with_the_cap(db: Session) -> None:
    a, b = _conn(db, "anthropic", "Principale", 5.0), _conn(db, "openai", "Secondo", 3.0)
    _call(db, a, 0.40)
    _call(db, a, 0.10)
    _call(db, b, 1.00)
    _call(db, a, 9.0, at=datetime(2026, 11, 30, 12, tzinfo=UTC))  # mese scorso: non conta
    out = ai_spend(db, NOW)
    assert out.spent_eur == 1.5 and out.cap_eur == 8.0
    assert {(r.label, r.spent_eur, r.cap_eur) for r in out.per_provider} == {("Principale", 0.5, 5.0), ("Secondo", 1.0, 3.0)}
    assert out.percent_of_cap == pytest.approx(18.75, abs=0.1)


def test_pace_compares_with_the_days_of_the_month(db: Session) -> None:
    a = _conn(db, "anthropic", "Principale", 10.0)
    _call(db, a, 2.0)  # 20 % del tetto a metà mese (48 %): sotto il ritmo
    assert ai_spend(db, NOW).under_pace is True
    _call(db, a, 5.0)  # 70 %: sopra
    assert ai_spend(db, NOW).under_pace is False


def test_local_models_cost_nothing_and_have_no_cap(db: Session) -> None:
    pc = _conn(db, "ollama", "PC di casa", kind="locale")
    _call(db, pc, 0.0)
    out = ai_spend(db, NOW)
    assert out.spent_eur == 0.0 and out.cap_eur is None and out.under_pace is None


def test_route(client: TestClient, superuser_token_headers: dict[str, str], db: Session) -> None:
    r = client.get(f"{settings.API_V1_STR}/ai/spend", headers=superuser_token_headers)
    assert r.status_code == 200 and r.json()["per_provider"] == []
    assert client.get(f"{settings.API_V1_STR}/ai/spend").status_code == 401


def test_percent_counts_only_providers_with_a_cap(db: Session) -> None:
    capped, free = _conn(db, "anthropic", "Con tetto", 10.0), _conn(db, "openai", "Senza tetto")
    _call(db, capped, 1.0)
    _call(db, free, 3.0)  # non è coperta da nessun tetto: non entra nella barra
    out = ai_spend(db, NOW)
    assert out.percent_of_cap == 10.0 and out.capped_eur == 1.0
    assert out.uncapped_eur == 3.0 and out.spent_eur == 4.0


def test_route_filters_by_user(client: TestClient, superuser_token_headers: dict[str, str],
                               normal_user_token_headers: dict[str, str], db: Session) -> None:
    from sqlmodel import select

    from searchjob.models import User

    admin = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    mine = ProviderConnection(kind="abbonamento", provider="claude", label="Mio abbonamento", owner_id=admin.id)
    shared = _conn(db, "anthropic", "Chiave comune", 5.0)
    db.add(mine)
    db.commit()
    url = f"{settings.API_V1_STR}/ai/spend"
    seen = lambda h: {r["label"] for r in client.get(url, headers=h).json()["per_provider"]}  # noqa: E731
    assert seen(superuser_token_headers) == {"Mio abbonamento", shared.label}
    assert seen(normal_user_token_headers) == {shared.label}  # l'abbonamento dell'altro non si vede
