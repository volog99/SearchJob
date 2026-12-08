"""Correzioni a mano dalla pagina Candidature: stato e colloquio."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlmodel import Session

from searchjob.applications.models import Application
from searchjob.core.config import settings
from searchjob.jobs.models import Job

API = settings.API_V1_STR


def _app(client: Any, h: dict[str, str], db: Session, **kw: Any) -> Application:
    pid = uuid.UUID(client.post(f"{API}/profiles/", json={"name": f"Rotte {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"])
    job = Job(profile_id=pid, data={"title": "Magazziniere", "company": "Acme Finta"})
    db.add(job)
    db.commit()
    app = Application(profile_id=pid, job_id=job.id, **kw)
    db.add(app)
    db.commit()
    return app


def test_manual_sent_sets_sent_at(client: Any, superuser_token_headers: dict[str, str], db: Session) -> None:
    app = _app(client, superuser_token_headers, db, status="serve_intervento", channel="form")
    r = client.put(f"{API}/applications/{app.id}/status", json={"status": "inviata"}, headers=superuser_token_headers)
    assert r.status_code == 200 and r.json()["sent_at"] is not None  # così valgono sollecito e risposte


def test_manual_sent_is_sent_by_the_boss_unless_already_known(client: Any, superuser_token_headers: dict[str, str],
                                                             db: Session) -> None:
    by_hand = _app(client, superuser_token_headers, db, status="serve_intervento", channel="form")
    auto = _app(client, superuser_token_headers, db, status="serve_intervento", channel="form")
    auto.sent_by = "da_solo"
    db.add(auto)
    db.commit()
    for app in (by_hand, auto):
        client.put(f"{API}/applications/{app.id}/status", json={"status": "inviata"}, headers=superuser_token_headers)
        db.refresh(app)
    assert by_hand.sent_by == "capo" and auto.sent_by == "da_solo"


def test_manual_sent_keeps_original_date(client: Any, superuser_token_headers: dict[str, str], db: Session) -> None:
    sent = datetime.now(UTC) - timedelta(days=5)
    app = _app(client, superuser_token_headers, db, status="risposta", sent_at=sent)
    client.put(f"{API}/applications/{app.id}/status", json={"status": "inviata"}, headers=superuser_token_headers)
    db.refresh(app)
    assert app.sent_at is not None and abs(app.sent_at.replace(tzinfo=UTC) - sent) < timedelta(seconds=1)


def test_naive_interview_time_is_422(client: Any, superuser_token_headers: dict[str, str], db: Session) -> None:
    app = _app(client, superuser_token_headers, db, status="colloquio")
    url = f"{API}/applications/{app.id}/interview"
    assert client.put(url, json={"interview_at": "2026-11-20T10:00:00"}, headers=superuser_token_headers).status_code == 422
    ok = client.put(url, json={"interview_at": "2026-11-20T10:00:00+01:00"}, headers=superuser_token_headers)
    assert ok.status_code == 200


def test_interview_duration_is_optional_and_saved(client: Any, superuser_token_headers: dict[str, str], db: Session) -> None:
    app = _app(client, superuser_token_headers, db, status="colloquio")
    url = f"{API}/applications/{app.id}/interview"
    body = {"interview_at": "2026-11-20T10:00:00+01:00"}
    assert client.put(url, json=body, headers=superuser_token_headers).json()["interview_minutes"] is None
    r = client.put(url, json={**body, "minutes": 45}, headers=superuser_token_headers)
    assert r.json()["interview_minutes"] == 45
    assert client.put(url, json={**body, "minutes": 1}, headers=superuser_token_headers).status_code == 422
