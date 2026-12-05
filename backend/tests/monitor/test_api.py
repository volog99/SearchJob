"""Rotte del monitor: solo amministratore, flusso SSE con ripresa e «azzera», stato in alto."""

import json
from collections.abc import Generator
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, delete

from searchjob import monitor
from searchjob.ai.models import ProviderConnection
from searchjob.api.routes import monitor as route
from searchjob.core import browser
from searchjob.core.config import settings
from searchjob.core.tasks import Task
from searchjob.monitor.schemas import AffinityEvent, LinksEvent

STREAM = f"{settings.API_V1_STR}/monitor/stream"
STATUS = f"{settings.API_V1_STR}/monitor/status"


@pytest.fixture(autouse=True)
def _fast_stream(monkeypatch: pytest.MonkeyPatch) -> Generator[None]:
    monkeypatch.setattr(route, "STREAM_SECONDS", 0.3)
    monkeypatch.setattr(route, "POLL_SECONDS", 0.05)
    route.forget_ollama()
    monitor.clear()
    yield
    monitor.clear()
    route.forget_ollama()


@pytest.fixture
def no_connections(db: Session) -> Generator[None]:
    db.exec(delete(ProviderConnection))  # type: ignore[call-overload]
    db.commit()
    yield
    db.exec(delete(ProviderConnection))  # type: ignore[call-overload]
    db.commit()


def _events(text: str) -> list[dict[str, Any]]:
    """Blocchi SSE come dizionari (`event`, `id`, `data` già letto come JSON)."""
    out = []
    for block in text.replace("\r\n", "\n").split("\n\n"):
        fields: dict[str, Any] = {}
        for line in block.splitlines():
            if line.startswith(":") or ":" not in line:
                continue
            key, value = line.split(":", 1)
            fields[key] = value.removeprefix(" ")
        if "data" in fields:
            fields["data"] = json.loads(fields["data"])
        if fields:
            out.append(fields)
    return out


@pytest.mark.parametrize("url", [STREAM, STATUS])
def test_without_token_401(client: TestClient, url: str) -> None:
    assert client.get(url).status_code == 401
    assert client.get(url, headers={"Authorization": "Bearer non-valido"}).status_code == 401


@pytest.mark.parametrize("url", [STREAM, STATUS])
def test_expired_admin_token_401(client: TestClient, db: Session, url: str) -> None:
    from datetime import timedelta

    from sqlmodel import select

    from searchjob.core.security import create_access_token
    from searchjob.models import User

    admin = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    token = create_access_token(admin.id, timedelta(seconds=-5))
    monitor.publish(AffinityEvent(jobs=3))
    r = client.get(url, headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401 and "affinita" not in r.text


@pytest.mark.parametrize("url", [STREAM, STATUS])
def test_normal_user_403(client: TestClient, normal_user_token_headers: dict[str, str], url: str) -> None:
    monitor.publish(AffinityEvent(jobs=3))
    r = client.get(url, headers=normal_user_token_headers)
    assert r.status_code == 403 and "affinita" not in r.text


def test_stream_sends_the_buffer_and_closes_by_itself(client: TestClient,
                                                      superuser_token_headers: dict[str, str]) -> None:
    monitor.publish(LinksEvent(checked=2, dead=1))
    r = client.get(STREAM, headers=superuser_token_headers)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    events = _events(r.text)
    assert [e["event"] for e in events] == ["evento"]
    assert events[0]["data"]["event"] == {"type": "link", "checked": 2, "dead": 1}
    assert events[0]["id"] == events[0]["data"]["id"]


def test_stream_resumes_from_last_event_id(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    monitor.publish(LinksEvent(checked=1, dead=0))
    first = _events(client.get(STREAM, headers=superuser_token_headers).text)
    monitor.publish(LinksEvent(checked=2, dead=0))
    again = _events(client.get(STREAM, headers=superuser_token_headers | {"Last-Event-ID": first[-1]["id"]}).text)
    assert [e["data"]["event"]["checked"] for e in again] == [2]


def test_stream_unknown_id_sends_reset_then_everything(client: TestClient,
                                                       superuser_token_headers: dict[str, str]) -> None:
    monitor.publish(LinksEvent(checked=1, dead=0))
    events = _events(client.get(STREAM, headers=superuser_token_headers | {"Last-Event-ID": "vecchioavvio:9"}).text)
    assert [e["event"] for e in events] == ["azzera", "evento"]


def test_stream_delivers_events_published_while_open(client: TestClient, superuser_token_headers: dict[str, str],
                                                     monkeypatch: pytest.MonkeyPatch) -> None:
    calls = {"n": 0}
    real = route.since

    def since_then_publish(last_id: str | None) -> tuple[bool, list[Any]]:
        calls["n"] += 1
        if calls["n"] == 2:
            monitor.publish(AffinityEvent(jobs=7))  # arriva a flusso già aperto
        return real(last_id)

    monkeypatch.setattr(route, "since", since_then_publish)
    events = _events(client.get(STREAM, headers=superuser_token_headers).text)
    assert [e["data"]["event"]["type"] for e in events] == ["affinita"]


def test_permission_session_is_closed_before_the_first_read(client: TestClient,
                                                            superuser_token_headers: dict[str, str],
                                                            monkeypatch: pytest.MonkeyPatch) -> None:
    steps: list[str] = []

    class TracedSession(Session):
        def close(self) -> None:
            steps.append("chiusa")
            super().close()

    real = route.since
    monkeypatch.setattr(route, "Session", TracedSession)
    monkeypatch.setattr(route, "since", lambda last_id: (steps.append("lettura"), real(last_id))[1])
    assert client.get(STREAM, headers=superuser_token_headers).status_code == 200
    assert steps[0] == "chiusa" and "lettura" in steps


def _change_superuser(user_id: Any, change: str) -> None:
    from searchjob.core.db import engine
    from searchjob.core.security import get_password_hash
    from searchjob.models import User

    with Session(engine) as s:
        user = s.get(User, user_id)
        assert user is not None
        if change == "superuser":
            user.is_superuser = False
        elif change == "attivo":
            user.is_active = False
        else:
            user.hashed_password = get_password_hash("una-password-nuova")
        s.add(user)
        s.commit()


@pytest.mark.parametrize("change", ["superuser", "attivo", "password"])
def test_stream_closes_when_the_permission_is_gone(client: TestClient, monkeypatch: pytest.MonkeyPatch,
                                                   change: str) -> None:
    """Permesso ricontrollato durante il flusso: tolto l'amministratore, disattivato l'utente o cambiata la
    password, il flusso si chiude e le voci dopo non escono. Utente creato apposta (mai i fixture condivisi)."""
    import time

    from searchjob import crud
    from searchjob.core.db import engine
    from searchjob.models import User, UserCreate
    from tests.utils.user import user_authentication_headers
    from tests.utils.utils import random_email, random_lower_string

    monkeypatch.setattr(route, "STREAM_SECONDS", 5.0)
    monkeypatch.setattr(route, "RECHECK_SECONDS", 0.0)
    password = random_lower_string()
    with Session(engine) as s:
        user = crud.create_user(session=s, user_create=UserCreate(email=random_email(), password=password,
                                                                    is_superuser=True))
        user_id, email = user.id, user.email
    headers = user_authentication_headers(client=client, email=email, password=password)
    real, calls = route.since, {"n": 0}

    def since_then_change(last_id: str | None) -> tuple[bool, list[Any]]:
        out = real(last_id)
        calls["n"] += 1
        if calls["n"] == 1:
            _change_superuser(user_id, change)
            monitor.publish(AffinityEvent(jobs=99))  # dopo la revoca: non deve uscire
        return out

    monkeypatch.setattr(route, "since", since_then_change)
    try:
        started = time.monotonic()
        r = client.get(STREAM, headers=headers)
        assert r.status_code == 200
        assert time.monotonic() - started < 3 and "affinita" not in r.text
    finally:
        with Session(engine) as s:
            s.delete(s.get(User, user_id))
            s.commit()


def test_permission_recheck_session_is_short_and_closed(client: TestClient, superuser_token_headers: dict[str, str],
                                                        monkeypatch: pytest.MonkeyPatch) -> None:
    opened: list[str] = []

    class TracedSession(Session):
        def close(self) -> None:
            opened.append("chiusa")
            super().close()

    monkeypatch.setattr(route, "RECHECK_SECONDS", 0.0)
    monkeypatch.setattr(route, "Session", TracedSession)
    assert client.get(STREAM, headers=superuser_token_headers).status_code == 200
    assert len(opened) >= 3  # permesso iniziale più almeno due ricontrolli, ognuno con la sua sessione chiusa


def test_status_without_connections(client: TestClient, superuser_token_headers: dict[str, str],
                                    no_connections: None) -> None:
    r = client.get(STATUS, headers=superuser_token_headers)
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"ollama", "browser_in_use", "queued", "running"}
    assert body["ollama"] == "non_collegato" and body["browser_in_use"] is False


def test_status_counts_queued_and_running_work(client: TestClient, superuser_token_headers: dict[str, str],
                                               db: Session) -> None:
    before = client.get(STATUS, headers=superuser_token_headers).json()
    work = [Task(kind="monitor.prova", payload={"nota": "Mario Rossi"}), Task(kind="monitor.prova", status="running")]
    db.add_all(work)
    db.commit()
    try:
        r = client.get(STATUS, headers=superuser_token_headers)
        after = r.json()
        assert (after["queued"], after["running"]) == (before["queued"] + 1, before["running"] + 1)
        assert "Mario" not in r.text and "monitor.prova" not in r.text
    finally:
        for task in work:
            db.delete(task)
        db.commit()


def _local_connection(db: Session, base_url: str = "http://localhost:11434/v1") -> None:
    db.add(ProviderConnection(kind="locale", provider="ollama", label="Il PC di Mario", base_url=base_url))
    db.commit()


def test_status_with_ollama_off(client: TestClient, superuser_token_headers: dict[str, str], db: Session,
                                no_connections: None, monkeypatch: pytest.MonkeyPatch) -> None:
    _local_connection(db)

    def refused(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("rifiutata", request=request)

    monkeypatch.setattr(route, "_probe_client", lambda: httpx.Client(transport=httpx.MockTransport(refused)))
    r = client.get(STATUS, headers=superuser_token_headers)
    assert r.json()["ollama"] == "spento"
    assert "Mario" not in r.text


def test_status_with_ollama_answering_is_remembered(client: TestClient, superuser_token_headers: dict[str, str],
                                                    db: Session, no_connections: None,
                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    _local_connection(db)
    seen: list[str] = []

    def models(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(200, json={"data": [{"id": "qwen3"}]})

    monkeypatch.setattr(route, "_probe_client", lambda: httpx.Client(transport=httpx.MockTransport(models)))
    assert client.get(STATUS, headers=superuser_token_headers).json()["ollama"] == "attivo"
    assert client.get(STATUS, headers=superuser_token_headers).json()["ollama"] == "attivo"
    assert seen == ["http://localhost:11434/v1/models"]  # la seconda risposta viene dalla memoria di 10 s


def test_status_cloud_connection_is_not_ollama(client: TestClient, superuser_token_headers: dict[str, str],
                                               db: Session, no_connections: None) -> None:
    db.add(ProviderConnection(kind="api", provider="openai", label="Cloud"))
    db.commit()
    assert client.get(STATUS, headers=superuser_token_headers).json()["ollama"] == "non_collegato"


def test_probe_client_waits_at_most_one_second() -> None:
    with route._probe_client() as c:
        assert c.timeout.connect == c.timeout.read == 1.0


def test_browser_counter_also_after_an_error(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    with browser.in_use_scope():
        assert browser.in_use() == 1
        assert client.get(STATUS, headers=superuser_token_headers).json()["browser_in_use"] is True
    with pytest.raises(RuntimeError), browser.in_use_scope():
        raise RuntimeError("Chromium non trovato")
    assert browser.in_use() == 0
    assert client.get(STATUS, headers=superuser_token_headers).json()["browser_in_use"] is False


def test_browser_counted_while_a_pdf_is_made_even_if_chromium_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    import contextlib

    import playwright.sync_api

    from searchjob.cv import render

    seen: list[int] = []

    def broken(p: object) -> None:
        seen.append(browser.in_use())
        raise RuntimeError("Chromium non trovato")

    monkeypatch.setattr(playwright.sync_api, "sync_playwright", lambda: contextlib.nullcontext(object()))
    monkeypatch.setattr(browser, "launch_chromium", broken)
    with pytest.raises(RuntimeError):
        render.html_to_pdf("<p>CV</p>")
    assert seen == [1] and browser.in_use() == 0


def test_every_chromium_launch_is_counted() -> None:
    """Ogni file che avvia Chromium lo fa dentro `in_use_scope()`: lo stato del monitor non mente."""
    root = Path(route.__file__).parents[2]
    users = [p for p in root.rglob("*.py") if "launch_chromium(" in p.read_text(encoding="utf-8")
             and p.name != "browser.py"]
    assert len(users) >= 3
    assert [p.name for p in users if "in_use_scope()" not in p.read_text(encoding="utf-8")] == []


def test_stream_is_documented_with_entry(client: TestClient) -> None:
    schema = client.get(f"{settings.API_V1_STR}/openapi.json").json()
    text = json.dumps(schema["paths"][STREAM]["get"])
    assert "MonitorEntry" in text
    assert "MonitorStatus" in schema["components"]["schemas"]
