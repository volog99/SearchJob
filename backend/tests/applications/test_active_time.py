"""Tempo del capo sulla candidatura (spec funzioni prima del collaudo §2.9, scelta 5a)."""

import uuid
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from searchjob.applications import active_time
from searchjob.applications.models import Application
from searchjob.core.config import settings
from searchjob.jobs.models import Job
from searchjob.models import User
from searchjob.profiles.models import Profile

NOW = datetime(2026, 12, 7, 10, tzinfo=UTC)


def _app(db: Session) -> Application:
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"Tempo {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.flush()
    job = Job(profile_id=p.id, data={})
    db.add(job)
    db.flush()
    app = Application(profile_id=p.id, job_id=job.id)
    db.add(app)
    db.commit()
    return app


def _url(app_id: object) -> str:
    return f"{settings.API_V1_STR}/applications/{app_id}/active-time"


def test_seconds_add_up(db: Session) -> None:
    app = _app(db)
    before = app.updated_at
    assert active_time.add(db, app, 30, now=NOW) == 30
    assert active_time.add(db, app, 45, now=NOW) == 45
    db.refresh(app)
    assert app.capo_seconds == 75
    assert app.updated_at == before  # il tempo non è una modifica della candidatura


def test_two_hours_per_request(db: Session) -> None:
    app = _app(db)
    assert active_time.add(db, app, 10 * 3600, now=NOW) == 7200
    assert app.capo_seconds == 7200


def test_eight_hours_per_day(db: Session) -> None:
    app = _app(db)
    added = [active_time.add(db, app, 7200, now=NOW + timedelta(minutes=i)) for i in range(5)]
    assert added == [7200, 7200, 7200, 7200, 0]
    assert app.capo_seconds == 8 * 3600
    assert active_time.add(db, app, 60, now=NOW + timedelta(days=1)) == 60  # il giorno dopo si riparte


def test_route_adds_and_events_stay_clean(client: TestClient, superuser_token_headers: dict[str, str],
                                          db: Session) -> None:
    app = _app(db)
    r = client.post(_url(app.id), headers=superuser_token_headers,
                    json={"profile_id": str(app.profile_id), "seconds": 42})
    assert r.status_code == 204, r.text
    db.refresh(app)
    assert app.capo_seconds == 42
    events = client.get(f"{settings.API_V1_STR}/applications/{app.id}/events", headers=superuser_token_headers)
    assert events.json() == []


def test_route_404_for_another_profile(client: TestClient, superuser_token_headers: dict[str, str],
                                       normal_user_token_headers: dict[str, str], db: Session) -> None:
    app, other = _app(db), _app(db)
    body = {"profile_id": str(other.profile_id), "seconds": 42}
    assert client.post(_url(app.id), headers=superuser_token_headers, json=body).status_code == 404
    body = {"profile_id": str(app.profile_id), "seconds": 42}
    assert client.post(_url(app.id), headers=normal_user_token_headers, json=body).status_code == 404
    assert client.post(_url(uuid.uuid4()), headers=superuser_token_headers, json=body).status_code == 404
    assert client.post(_url(app.id), headers=superuser_token_headers,
                       json={**body, "seconds": -5}).status_code == 422
    db.refresh(app)
    assert app.capo_seconds == 0
