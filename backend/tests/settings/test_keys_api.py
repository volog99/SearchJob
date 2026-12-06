import uuid
from collections.abc import Generator
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlmodel import Session, delete

from searchjob.ai import keycheck as ai_keycheck
from searchjob.ai.models import AiCall, ProviderConnection, RoleSetting
from searchjob.api.routes import keys as keys_route
from searchjob.core import keys
from searchjob.core.config import settings
from searchjob.core.db import engine
from searchjob.core.keys_models import KeyStatus, KeyUsage, ServiceKey
from searchjob.core.vault import vault
from searchjob.jobs import keycheck as svc_keycheck
from searchjob.settings.keys import merge_offers, overview
from tests.fakes.fake_provider import FakeProvider

API = f"{settings.API_V1_STR}/keys"


@pytest.fixture(autouse=True)
def _clean(db: Session, monkeypatch: pytest.MonkeyPatch) -> Generator[None]:
    monkeypatch.setattr(keys_route, "VERIFY_EVERY_S", 0.0)
    keys_route._pending.clear()
    vault.reset()
    vault.setup("password-test")

    def wipe() -> None:
        for table in (AiCall, RoleSetting, ProviderConnection, ServiceKey, KeyStatus, KeyUsage):
            db.exec(delete(table))  # type: ignore[call-overload]
        db.commit()

    wipe()
    yield
    wipe()
    vault.reset()


def _conn(db: Session, provider: str = "anthropic", label: str = "Personale", **kw: object) -> ProviderConnection:
    conn = ProviderConnection(kind="api", provider=provider, label=label, **kw)  # type: ignore[arg-type]
    db.add(conn)
    db.commit()
    db.refresh(conn)
    return conn


def _call(db: Session, conn: ProviderConnection, at: datetime, tin: int = 100, tout: int = 10,
          cost: float = 0.5) -> None:
    db.add(AiCall(role="r", model="m", connection_id=conn.id, input_tokens=tin, output_tokens=tout,
                  cost_eur=cost, created_at=at))
    db.commit()


def _row(db: Session, key_id: object, now: datetime | None = None):  # type: ignore[no-untyped-def]
    return next(k for k in overview(db, now) if k.id == key_id)


def test_no_calls_and_no_credit(db: Session) -> None:
    conn = _conn(db)
    row = _row(db, conn.id)
    assert row.usage.month.input_tokens == 0 and row.usage.total.calls == 0
    assert row.balance.source is None and row.balance.value is None
    assert row.kind == "ai" and row.service_name.startswith("Anthropic")


def test_estimate_counts_only_after_credit(db: Session) -> None:
    loaded_at = datetime.now(UTC) - timedelta(hours=2)
    conn = _conn(db, credit_loaded_eur=10.0, credit_loaded_at=loaded_at)
    _call(db, conn, loaded_at - timedelta(minutes=5), cost=5.0)  # prima del credito: non conta
    _call(db, conn, loaded_at + timedelta(minutes=5), cost=2.0)
    _call(db, conn, loaded_at + timedelta(minutes=10), cost=1.0)
    bal = _row(db, conn.id).balance
    assert (bal.source, bal.value, bal.unit, bal.below_zero) == ("stima", 7.0, "EUR", False)


def test_negative_estimate_is_zero_with_flag(db: Session) -> None:
    loaded_at = datetime.now(UTC) - timedelta(hours=1)
    conn = _conn(db, credit_loaded_eur=1.0, credit_loaded_at=loaded_at)
    _call(db, conn, loaded_at + timedelta(minutes=1), cost=3.0)
    db.add(KeyStatus(key_ref=str(conn.id), alert_below=2.0))
    db.commit()
    bal = _row(db, conn.id).balance
    assert (bal.value, bal.below_zero, bal.low) == (0.0, True, True)


@pytest.mark.parametrize(("boundary", "before", "after"), [
    (datetime(2026, 2, 1, tzinfo=UTC) - timedelta(hours=1), "inverno", "UTC+1"),
    (datetime(2026, 8, 1, tzinfo=UTC) - timedelta(hours=2), "estate", "UTC+2"),
])
def test_month_changes_at_rome_midnight(db: Session, boundary: datetime, before: str, after: str) -> None:
    conn = _conn(db)
    _call(db, conn, boundary - timedelta(minutes=1), tin=1000, tout=100)  # mese prima a Roma
    _call(db, conn, boundary + timedelta(minutes=1), tin=7, tout=3)  # già il mese nuovo a Roma
    month = _row(db, conn.id, now=boundary + timedelta(minutes=30)).usage
    assert (month.month.input_tokens, month.month.output_tokens, month.month.calls) == (7, 3, 1)
    assert month.total.input_tokens == 1007
    prev = _row(db, conn.id, now=boundary - timedelta(minutes=30)).usage.month
    assert prev.input_tokens == 1000


def test_two_keys_do_not_mix(db: Session) -> None:
    a, b = _conn(db, label="Personale"), _conn(db, label="Lavoro")
    now = datetime.now(UTC)
    _call(db, a, now, tin=11, tout=1)
    _call(db, b, now, tin=22, tout=2)
    _call(db, b, now, tin=22, tout=2)
    assert _row(db, a.id).usage.month.input_tokens == 11
    assert _row(db, b.id).usage.month.input_tokens == 44 and _row(db, b.id).usage.month.calls == 2


def test_local_is_free_and_service_balance_wins(db: Session) -> None:
    local = _conn(db, provider="ollama", label="PC")
    remote = _conn(db, provider="openrouter", label="Lavoro", credit_loaded_eur=50.0,
                   credit_loaded_at=datetime.now(UTC))
    db.add(KeyStatus(key_ref=str(remote.id), credit=8.12, credit_unit="USD"))
    db.commit()
    assert _row(db, local.id).balance.source == "gratis"
    assert (_row(db, remote.id).balance.source, _row(db, remote.id).balance.value) == ("servizio", 8.12)


def test_service_key_requests_this_month(db: Session) -> None:
    key = keys.add_key(db, "tavily", {"api_key": "tvly-finta"})
    keys.record_use(key.id, 3)
    db.add(KeyUsage(key_id=key.id, month="2020-01", requests=40))
    db.commit()
    row = _row(db, key.id)
    assert (row.usage.month.requests, row.usage.total.requests) == (3, 43)
    assert row.group == "annunci" and [o["ok"] for o in row.offers] == [None, None]  # «da provare»


def test_overview_query_count_is_constant(db: Session) -> None:
    now = datetime.now(UTC)
    for i in range(12):
        conn = _conn(db, label=f"k{i}")
        for _ in range(3):
            _call(db, conn, now)
        keys.add_key(db, "jooble", {"api_key": f"j{i}"})
    count = {"n": 0}

    def counter(*_: object) -> None:
        count["n"] += 1

    event.listen(engine, "before_cursor_execute", counter)
    try:
        assert len(overview(db)) == 24
    finally:
        event.remove(engine, "before_cursor_execute", counter)
    assert count["n"] <= 6


def test_admin_only(client: TestClient, normal_user_token_headers: dict[str, str]) -> None:
    assert client.get(API, headers=normal_user_token_headers).status_code == 403
    assert client.post(f"{API}/verify", json={"service": "jooble", "values": {}},
                       headers=normal_user_token_headers).status_code == 403
    # le chiavi valgono per tutti gli utenti: solo l'amministratore le salva o le cancella (regola 101)
    body = {"service": "jooble", "values": {"api_key": "chiave-finta"}}
    assert client.post(API, json=body, headers=normal_user_token_headers).status_code == 403
    assert client.delete(f"{API}/{uuid.uuid4()}", headers=normal_user_token_headers).status_code == 403


def test_verify_then_save_keeps_result(client: TestClient, superuser_token_headers: dict[str, str],
                                       monkeypatch: pytest.MonkeyPatch) -> None:
    def ok(request: httpx.Request) -> httpx.Response:
        assert "magazziniere" in str(request.url)
        return httpx.Response(200, json={"results": []})

    monkeypatch.setattr(svc_keycheck, "make_client", lambda: httpx.Client(transport=httpx.MockTransport(ok)))
    body = {"service": "adzuna", "values": {"app_id": "id-finto", "app_key": "chiave-finta"}}
    check = client.post(f"{API}/verify", json=body, headers=superuser_token_headers).json()
    assert check["ok"] is True and check["offers"][0]["label"] == "Ricerca annunci in Italia"
    saved = client.post(API, json={**body, "label": ""}, headers=superuser_token_headers).json()
    assert saved["label"] == "Principale" and saved["ok"] is True and saved["checked_at"]
    assert saved["offers"][0]["ok"] is True and "app_key" not in str(saved)
    assert keys.get_key("adzuna")["app_key"] == "chiave-finta"  # type: ignore[index]
    again = client.post(API, json=body, headers=superuser_token_headers).json()
    assert again["label"] == "Principale 2" and again["ok"] is None  # nessuna verifica in sospeso


def test_invalid_key_reason_never_contains_secret(client: TestClient, superuser_token_headers: dict[str, str],
                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(svc_keycheck, "make_client", lambda: httpx.Client(
        transport=httpx.MockTransport(lambda r: httpx.Response(401, text="bad segreto-xyz"))))
    r = client.post(f"{API}/verify", json={"service": "jooble", "values": {"api_key": "segreto-xyz"}},
                    headers=superuser_token_headers).json()
    assert r["ok"] is False and r["reason"] == "Chiave non valida o senza permessi" and "segreto" not in str(r)
    empty = client.post(f"{API}/verify", json={"service": "jooble", "values": {}}, headers=superuser_token_headers)
    assert empty.json()["ok"] is False  # campo vuoto: nessuna rottura
    assert client.post(f"{API}/verify", json={"service": "boh"}, headers=superuser_token_headers).status_code == 422


def test_tavily_credit_from_service(client: TestClient, superuser_token_headers: dict[str, str],
                                    monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(svc_keycheck, "make_client", lambda: httpx.Client(transport=httpx.MockTransport(
        lambda r: httpx.Response(200, json={"key": {"usage": 188, "limit": 1000}}))))
    body = {"service": "tavily", "values": {"api_key": "tvly-finta"}}
    client.post(f"{API}/verify", json=body, headers=superuser_token_headers)
    saved = client.post(API, json=body, headers=superuser_token_headers).json()
    assert saved["balance"] == {"value": 812.0, "unit": "ricerche", "limit": 1000.0, "source": "servizio",
                                "since": saved["checked_at"], "below_zero": False, "low": False}


def test_ai_key_offers_new_and_missing(client: TestClient, superuser_token_headers: dict[str, str],
                                       monkeypatch: pytest.MonkeyPatch) -> None:
    models = ["claude-opus-5-5", "claude-sonnet-5-5", "modello-sconosciuto"]
    monkeypatch.setattr(ai_keycheck, "make_provider", lambda conn, key: FakeProvider([], models=list(models)))
    body = {"service": "anthropic", "values": {"api_key": "sk-ant-finta"}, "label": "Personale"}
    saved = client.post(API, json=body, headers=superuser_token_headers).json()
    assert saved["kind"] == "ai" and saved["label"] == "Personale" and saved["offers"] == []
    row = client.post(f"{API}/{saved['id']}/verify", headers=superuser_token_headers).json()
    offers = {o["id"]: o for o in row["offers"]}
    assert offers["claude-opus-5-5"]["in_catalog"] and "visione" in offers["claude-opus-5-5"]["caps"]
    assert offers["modello-sconosciuto"]["in_catalog"] is False and not offers["claude-opus-5-5"]["new"]
    models[:] = ["claude-opus-5-5", "claude-haiku-5-5"]
    offers = {o["id"]: o for o in client.post(f"{API}/{saved['id']}/verify",
                                              headers=superuser_token_headers).json()["offers"]}
    assert offers["claude-haiku-5-5"]["new"] and offers["claude-sonnet-5-5"]["missing"]
    offers = {o["id"]: o for o in client.post(f"{API}/{saved['id']}/verify",
                                              headers=superuser_token_headers).json()["offers"]}
    assert "claude-sonnet-5-5" not in offers and not offers["claude-haiku-5-5"]["new"]


def test_patch_credit_order_and_delete(client: TestClient, superuser_token_headers: dict[str, str],
                                       db: Session) -> None:
    h = superuser_token_headers
    conn = _conn(db)
    row = client.patch(f"{API}/{conn.id}", json={"credit_loaded_eur": 20}, headers=h).json()
    assert row["credit_loaded_eur"] == 20 and row["credit_loaded_at"] and row["balance"]["source"] == "stima"
    row = client.patch(f"{API}/{conn.id}", json={"credit_loaded_eur": None, "alert_below": 5}, headers=h).json()
    assert row["balance"]["source"] is None and row["alert_below"] == 5
    a = keys.add_key(db, "jooble", {"api_key": "a"})
    b = keys.add_key(db, "jooble", {"api_key": "b"})
    client.patch(f"{API}/{b.id}", json={"first": True, "label": "Lavoro"}, headers=h)
    assert keys.get_key("jooble")["_id"] == str(b.id)  # type: ignore[index]
    assert client.delete(f"{API}/{a.id}", headers=h).status_code == 200
    assert not vault.has_secret(keys.secret_name(a.id, "api_key"))
    assert client.delete(f"{API}/{conn.id}", headers=h).status_code == 200
    assert client.patch(f"{API}/{conn.id}", json={}, headers=h).status_code == 404


def test_locked_vault_and_throttle(client: TestClient, superuser_token_headers: dict[str, str],
                                   monkeypatch: pytest.MonkeyPatch) -> None:
    h = superuser_token_headers
    vault.lock()
    # R9, decisione D: salvare una chiave con la cassaforte bloccata ora funziona (livello delle chiavi a parte)
    assert client.post(API, json={"service": "jooble", "values": {"api_key": "x"}}, headers=h).status_code == 200
    assert client.get(API, headers=h).status_code == 200  # la lista si legge anche a cassaforte bloccata
    monkeypatch.setattr(keys_route, "VERIFY_EVERY_S", 60.0)
    keys_route._last_verify.clear()
    body = {"service": "brave", "values": {"api_key": "x"}}
    offline = client.post(f"{API}/verify", json=body, headers=h).json()  # rete assente nei test
    assert offline["ok"] is None and offline["reason"] == "Servizio non raggiungibile"
    assert client.post(f"{API}/verify", json=body, headers=h).status_code == 429


def test_merge_offers_marks_new_only_after_first_check() -> None:
    now = datetime(2026, 11, 9, tzinfo=UTC)
    first = merge_offers([], [{"id": "a"}], now)
    assert first[0]["new"] is False and first[0]["first_seen"] == now.isoformat()


def test_verify_new_ai_key_says_what_searchjob_would_use(client: TestClient, superuser_token_headers: dict[str, str],
                                                         monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ai_keycheck, "make_provider",
                        lambda conn, key: FakeProvider([], models=["claude-haiku-5-5", "claude-sonnet-5-5"]))
    keys_route._last_verify.clear()
    before = len(client.get(API, headers=superuser_token_headers).json())
    out = client.post(f"{API}/verify", json={"service": "anthropic", "values": {"api_key": "sk-ant-finta"}},
                      headers=superuser_token_headers).json()
    assert out["would_use"] and {r["model"] for r in out["would_use"]} <= {"claude-haiku-5-5", "claude-sonnet-5-5",
                                                                           None}
    assert len(client.get(API, headers=superuser_token_headers).json()) == before  # la verifica non salva
