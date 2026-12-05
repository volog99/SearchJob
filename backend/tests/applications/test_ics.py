import uuid
from datetime import UTC, datetime

from icalendar import Calendar
from sqlmodel import Session

from searchjob.applications.ics import interview_ics
from searchjob.applications.models import Application
from searchjob.core.config import settings
from searchjob.jobs.models import Job

API = settings.API_V1_STR
START = datetime(2026, 11, 20, 9, 30, tzinfo=UTC)  # 10:30 a Roma


def test_ics_parses_with_icalendar() -> None:
    app_id = uuid.uuid4()
    text = interview_ics(app_id, "Colloquio Magazziniere", START, 45, "Via Roma 1, Bergamo", "Portare il CV")
    event = next(c for c in Calendar.from_ical(text).walk() if c.name == "VEVENT")
    assert str(event["UID"]) == f"{app_id}@searchjob"
    assert event["DTSTART"].dt.hour == 10 and str(event["DTSTART"].dt.tzinfo) == "Europe/Rome"
    assert (event["DTEND"].dt - event["DTSTART"].dt).seconds == 45 * 60
    assert str(event["LOCATION"]) == "Via Roma 1, Bergamo" and str(event["SUMMARY"]) == "Colloquio Magazziniere"
    assert "\r\n" in text and text.endswith("END:VCALENDAR\r\n")


def test_escaping_and_folding() -> None:
    title = "Colloquio, Società Àccento; prova\\ " + "x" * 200
    text = interview_ics(uuid.uuid4(), title, START, description="riga uno\nriga due")
    assert all(len(line.encode()) <= 75 for line in text.split("\r\n"))
    event = next(c for c in Calendar.from_ical(text).walk() if c.name == "VEVENT")
    assert str(event["SUMMARY"]) == title and str(event["DESCRIPTION"]) == "riga uno\nriga due"


def test_rome_timezone_summer() -> None:
    text = interview_ics(uuid.uuid4(), "Estate", datetime(2026, 7, 1, 8, 0, tzinfo=UTC))
    event = next(c for c in Calendar.from_ical(text).walk() if c.name == "VEVENT")
    assert event["DTSTART"].dt.hour == 10  # ora legale: UTC+2


def test_ics_endpoint(client, superuser_token_headers, db: Session) -> None:  # type: ignore[no-untyped-def]
    h = superuser_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": f"Ics {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    job = Job(profile_id=uuid.UUID(pid), data={"title": "Magazziniere", "company": "Acme Finta"})
    db.add(job)
    db.commit()
    app = Application(profile_id=uuid.UUID(pid), job_id=job.id, status="colloquio")
    db.add(app)
    db.commit()
    url = f"{API}/applications/{app.id}/interview.ics"
    assert client.get(url, headers=h).status_code == 404  # data del colloquio non ancora nota
    r = client.put(f"{API}/applications/{app.id}/interview", headers=h,
                   json={"interview_at": "2026-11-20T10:30:00+01:00", "location": "Bergamo"})
    assert r.status_code == 200
    ics = client.get(url, headers=h)
    assert ics.status_code == 200 and ics.headers["content-type"].startswith("text/calendar")
    assert "filename*=UTF-8''" in ics.headers["content-disposition"] and "Colloquio" in ics.text
