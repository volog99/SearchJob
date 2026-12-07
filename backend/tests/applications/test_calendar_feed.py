"""Feed ICS in abbonamento (spec funzioni prima del collaudo §2.6): contenuto, UID stabili, token per profilo."""

import uuid
from datetime import UTC, date, datetime, timedelta

from fastapi.testclient import TestClient
from icalendar import Calendar
from sqlmodel import Session, select

from searchjob.applications import calendar_token
from searchjob.applications.calendar_feed import deadline_ics, feed
from searchjob.applications.followup import followup_days
from searchjob.applications.ics import interview_ics
from searchjob.applications.models import Application
from searchjob.core.config import settings
from searchjob.jobs.models import Job, JobMatch
from searchjob.models import User
from searchjob.monitor.schemas import ServerErrorEvent
from searchjob.profiles.models import CalendarToken, Profile
from searchjob.settings.service import get_settings
from tests.utils.user import authentication_token_from_email, create_random_user
from tests.utils.utils import random_email

API = settings.API_V1_STR
NOW = datetime(2026, 12, 7, 9, 0, tzinfo=UTC)
BASE = "http://localhost:8000"


def _profile(db: Session, name: str = "Feed") -> Profile:
    user = create_random_user(db)
    profile = Profile(owner_id=user.id, name=f"{name} {uuid.uuid4().hex[:12]}",
                      sheet={"basics": {"name": "Mario Finto", "email": "mario.finto@example.com"}})
    db.add(profile)
    db.commit()
    return profile


def _job(db: Session, profile: Profile, **data: object) -> Job:
    job = Job(profile_id=profile.id, data={"title": "Magazziniere", "company": "Acme Finta", **data})
    db.add(job)
    db.commit()
    return job


def _events(text: str) -> dict[str, object]:
    return {str(c["UID"]): c for c in Calendar.from_ical(text).walk() if c.name == "VEVENT"}


def test_empty_profile_gives_a_valid_calendar(db: Session) -> None:
    text = feed(db, _profile(db), base=BASE, now=NOW)
    cal = Calendar.from_ical(text)
    assert [c for c in cal.walk() if c.name == "VEVENT"] == []
    assert text.startswith("BEGIN:VCALENDAR\r\n") and text.endswith("END:VCALENDAR\r\n")


def test_feed_has_interviews_deadlines_and_followups(db: Session) -> None:
    profile = _profile(db)
    interview_job = _job(db, profile, title="Carrellista", comune="Bergamo")
    app = Application(profile_id=profile.id, job_id=interview_job.id, status="colloquio",
                      interview_at=NOW + timedelta(days=2), interview_minutes=45, interview_location="Via Finta 1")
    no_minutes = Application(profile_id=profile.id, job_id=_job(db, profile, title="Mulettista").id, status="colloquio",
                             interview_at=NOW + timedelta(days=3))
    saved = _job(db, profile, title="Operaio", expires_at="2026-12-20")
    not_saved = _job(db, profile, title="Non salvato", expires_at="2026-12-21")
    db.add(JobMatch(job_id=saved.id, profile_id=profile.id, status="salvato"))
    db.add(JobMatch(job_id=not_saved.id, profile_id=profile.id, status="nuovo"))
    sent = Application(profile_id=profile.id, job_id=_job(db, profile, title="Inviata").id, status="inviata",
                       sent_at=datetime(2026, 12, 1, 10, 0, tzinfo=UTC))
    outside = Application(profile_id=profile.id, job_id=_job(db, profile, title="Fuori").id, status="inviata",
                          channel="fuori:portale", sent_at=datetime(2026, 12, 1, 10, 0, tzinfo=UTC))
    db.add_all([app, no_minutes, sent, outside])
    db.commit()

    events = _events(feed(db, profile, base=BASE, now=NOW))
    assert set(events) == {f"{app.id}@searchjob", f"{no_minutes.id}@searchjob", f"scadenza-{saved.id}@searchjob",
                           f"sollecito-{sent.id}@searchjob"}
    talk = events[f"{app.id}@searchjob"]
    assert (talk["DTEND"].dt - talk["DTSTART"].dt) == timedelta(minutes=45)  # durata di #209, non 60 fissi
    assert str(talk["LOCATION"]) == "Via Finta 1" and "Carrellista" in str(talk["SUMMARY"])
    assert str(talk["URL"]).endswith(f"/candidature?app={app.id}")
    other = events[f"{no_minutes.id}@searchjob"]
    assert (other["DTEND"].dt - other["DTSTART"].dt) == timedelta(minutes=60)  # durata non nota: un'ora
    deadline = events[f"scadenza-{saved.id}@searchjob"]
    assert deadline["DTSTART"].dt == date(2026, 12, 20) and deadline["DTEND"].dt == date(2026, 12, 21)
    followup = events[f"sollecito-{sent.id}@searchjob"]
    days = get_settings(db).followup_days  # i giorni del sollecito delle Impostazioni (10 di serie)
    assert followup["DTSTART"].dt == date(2026, 12, 1) + timedelta(days=days)


def test_closed_applications_and_old_followups_stay_out(db: Session) -> None:
    profile = _profile(db)
    closed = [Application(profile_id=profile.id, job_id=_job(db, profile, title=status).id, status=status,
                          interview_at=NOW + timedelta(days=1)) for status in ("rifiutata", "ritirata")]
    old = Application(profile_id=profile.id, job_id=_job(db, profile, title="Vecchia").id, status="inviata",
                      sent_at=NOW - timedelta(days=200))  # sollecito scaduto da più di 90 giorni
    spontaneous = Application(profile_id=profile.id, job_id=_job(db, profile, title="Spontanea").id, status="inviata",
                              kind="spontaneous", sent_at=datetime(2026, 12, 1, 10, 0, tzinfo=UTC))
    db.add_all([*closed, old, spontaneous])
    db.commit()
    events = _events(feed(db, profile, base=BASE, now=NOW))
    assert set(events) == {f"sollecito-{spontaneous.id}@searchjob"}
    days = followup_days("spontaneous", get_settings(db))
    assert events[f"sollecito-{spontaneous.id}@searchjob"]["DTSTART"].dt == date(2026, 12, 1) + timedelta(days=days)


def test_control_characters_never_reach_the_file() -> None:
    text = interview_ics(uuid.uuid4(), "Colloquio\rBEGIN:VALARM\x00\x07 fine\tok", NOW)
    assert "\x00" not in text and "\x07" not in text
    assert all("\r" not in line and "\n" not in line for line in text.split("\r\n"))  # \r solo nei fine riga
    event = next(c for c in Calendar.from_ical(text).walk() if c.name == "VEVENT")
    assert str(event["SUMMARY"]) == "Colloquio\nBEGIN:VALARM fine\tok"
    assert not [c for c in Calendar.from_ical(text).walk() if c.name == "VALARM"]


def test_uid_matches_downloaded_interview_ics_and_is_stable(db: Session) -> None:
    profile = _profile(db)
    app = Application(profile_id=profile.id, job_id=_job(db, profile).id, status="colloquio",
                      interview_at=NOW + timedelta(days=1))
    db.add(app)
    db.commit()
    single = _events(interview_ics(app.id, "Colloquio", NOW + timedelta(days=1)))
    first, second = feed(db, profile, base=BASE, now=NOW), feed(db, profile, base=BASE, now=NOW + timedelta(hours=1))
    assert set(_events(first)) == set(single) == set(_events(second))


def test_folding_and_no_profile_data(db: Session) -> None:
    profile = _profile(db)
    app = Application(profile_id=profile.id, status="colloquio", interview_at=NOW + timedelta(days=1),
                      job_id=_job(db, profile, title="Àddetto, magazzino; " + "x" * 150).id)
    db.add(app)
    db.commit()
    text = feed(db, profile, base=BASE, now=NOW)
    assert all(len(line.encode()) <= 75 for line in text.split("\r\n"))
    assert "Mario" not in text and "example.com" not in text and profile.name not in text


def _headers(client: TestClient, db: Session) -> dict[str, str]:
    return authentication_token_from_email(client=client, email=random_email(), db=db)


def _new_profile(client: TestClient, headers: dict[str, str]) -> str:
    return str(client.post(f"{API}/profiles/", json={"name": f"Cal {uuid.uuid4().hex[:12]}"}, headers=headers).json()["id"])


def test_route_token_wrong_regenerate_and_off(client: TestClient, db: Session) -> None:
    h = _headers(client, db)
    pid = _new_profile(client, h)
    base = f"{API}/profiles/{pid}/calendar-feed"
    assert client.get(base, headers=h).json()["active"] is False
    created = client.post(base, headers=h).json()
    assert created["active"] is True and created["path"].startswith(f"{API}/calendar/")
    r = client.get(created["path"])  # senza accesso: basta il token
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/calendar")
    assert r.headers["cache-control"] == "no-store"
    assert client.get(base, headers=h).json() == {"active": True, "path": None}  # il token in chiaro non si rilegge
    assert client.get(f"{API}/calendar/{'x' * 43}/searchjob.ics").status_code == 404
    again = client.post(base, headers=h).json()  # «Rigenera»: il vecchio indirizzo smette di funzionare
    assert client.get(created["path"]).status_code == 404 and client.get(again["path"]).status_code == 200
    assert client.delete(base, headers=h).status_code == 200
    assert client.get(again["path"]).status_code == 404
    assert client.get(base, headers=h).json()["active"] is False


def test_only_the_hash_is_stored(client: TestClient, db: Session) -> None:
    h = _headers(client, db)
    pid = _new_profile(client, h)
    path = client.post(f"{API}/profiles/{pid}/calendar-feed", headers=h).json()["path"]
    token = path.split("/")[-2]
    db.expire_all()
    row = db.get(CalendarToken, uuid.UUID(pid))
    assert row is not None and token not in row.token_hash and len(row.token_hash) == 64


def test_two_profiles_two_tokens_each_sees_its_own(client: TestClient, db: Session) -> None:
    h = _headers(client, db)
    paths = {}
    for title in ("Primo lavoro", "Secondo lavoro"):
        pid = _new_profile(client, h)
        profile = db.get(Profile, uuid.UUID(pid))
        assert profile is not None
        db.add(Application(profile_id=profile.id, job_id=_job(db, profile, title=title).id, status="colloquio",
                           interview_at=datetime.now(UTC) + timedelta(days=1)))
        db.add(Application(profile_id=profile.id, job_id=_job(db, profile, title=f"{title} inviato").id,
                           status="inviata", sent_at=datetime.now(UTC)))
        saved = _job(db, profile, title=f"{title} salvato",
                     expires_at=(datetime.now(UTC).date() + timedelta(days=5)).isoformat())
        db.add(JobMatch(job_id=saved.id, profile_id=profile.id, status="salvato"))
        db.commit()
        paths[title] = client.post(f"{API}/profiles/{pid}/calendar-feed", headers=h).json()["path"]
    first, second = client.get(paths["Primo lavoro"]).text, client.get(paths["Secondo lavoro"]).text
    assert "Primo lavoro" in first and "Secondo lavoro" not in first
    assert "Secondo lavoro" in second and "Primo lavoro" not in second
    for text in (first, second):  # colloquio, sollecito e scadenza: tre eventi, solo i propri
        assert sorted(str(e["SUMMARY"]).split(":")[0] for e in _events(text).values()) == [
            "Colloquio", "Scadenza", "Sollecito"]
    links = {str(e["URL"]) for e in _events(first).values()}  # base vera della richiesta, non FRONTEND_HOST
    assert links and all(link.startswith(("http://testserver/candidature?app=", "http://testserver/annunci?annuncio="))
                         for link in links)
    download = client.get(f"{API}/profiles/{pid}/calendar.ics", headers=h).text
    assert "URL:http://testserver/candidature?app=" in download


def test_other_user_cannot_touch_my_feed(client: TestClient, db: Session) -> None:
    pid = _new_profile(client, _headers(client, db))
    stranger = _headers(client, db)
    for method in ("get", "post", "delete"):
        assert getattr(client, method)(f"{API}/profiles/{pid}/calendar-feed", headers=stranger).status_code == 404
    assert client.get(f"{API}/profiles/{pid}/calendar.ics", headers=stranger).status_code == 404


def test_download_all_needs_login(client: TestClient, db: Session) -> None:
    h = _headers(client, db)
    pid = _new_profile(client, h)
    assert client.get(f"{API}/profiles/{pid}/calendar.ics").status_code == 401
    r = client.get(f"{API}/profiles/{pid}/calendar.ics", headers=h)
    assert r.status_code == 200 and r.text.startswith("BEGIN:VCALENDAR")
    assert "attachment" in r.headers["content-disposition"]


def test_token_goes_away_with_profile_and_user(db: Session) -> None:
    for what in ("profile", "user"):
        profile = _profile(db)
        pid = profile.id
        token = calendar_token.issue(db, pid)
        assert calendar_token.profile_for(db, token) is not None
        target = profile if what == "profile" else db.get(User, profile.owner_id)
        db.delete(target)
        db.commit()
        db.expire_all()
        assert calendar_token.profile_for(db, token) is None
        assert db.exec(select(CalendarToken).where(CalendarToken.profile_id == pid)).first() is None


def test_inactive_owner_gets_404(client: TestClient, db: Session) -> None:
    profile = _profile(db)
    token = calendar_token.issue(db, profile.id)
    owner = db.get(User, profile.owner_id)
    assert owner is not None
    owner.is_active = False
    db.add(owner)
    db.commit()
    assert client.get(f"{API}/calendar/{token}/searchjob.ics").status_code == 404


def test_one_deadline_has_the_same_uid_as_the_feed(db: Session) -> None:
    """«Aggiungi al calendario» di un concorso: lo stesso UID del feed, così chi ha anche l'abbonamento non duplica."""
    profile = _profile(db)
    job = _job(db, profile, title="Istruttore amministrativo", company="Comune Finto", expires_at="2026-12-20")
    db.add(JobMatch(profile_id=profile.id, job_id=job.id, status="salvato"))
    db.commit()
    single = _events(deadline_ics(db, profile, job.id, base=BASE) or "")
    assert list(single) == [f"scadenza-{job.id}@searchjob"]
    event = single[f"scadenza-{job.id}@searchjob"]
    assert event["SUMMARY"] == "Scadenza: Istruttore amministrativo — Comune Finto"
    assert event["DTSTART"].dt == date(2026, 12, 20)
    assert str(event["URL"]) == f"{BASE}/annunci?annuncio={job.id}"
    assert f"scadenza-{job.id}@searchjob" in _events(feed(db, profile, base=BASE, now=NOW))
    assert "Mario Finto" not in (deadline_ics(db, profile, job.id, base=BASE) or "")


def test_one_deadline_without_date_or_of_another_profile(db: Session) -> None:
    profile, other = _profile(db), _profile(db, "Altro")
    assert deadline_ics(db, profile, _job(db, profile).id, base=BASE) is None  # nessuna scadenza scritta
    assert deadline_ics(db, profile, _job(db, profile, expires_at="non so").id, base=BASE) is None
    try:
        deadline_ics(db, profile, _job(db, other, expires_at="2026-12-20").id, base=BASE)
    except LookupError:
        pass
    else:
        raise AssertionError("la scadenza di un altro profilo non si legge")


def test_one_deadline_route(client: TestClient, db: Session) -> None:
    h = _headers(client, db)
    pid = _new_profile(client, h)
    profile = db.get(Profile, uuid.UUID(pid))
    assert profile is not None
    job = _job(db, profile, title="Concorso finto", expires_at="2026-12-20")
    path = f"{API}/profiles/{pid}/jobs/{job.id}/scadenza.ics"
    assert client.get(path).status_code == 401
    r = client.get(path, headers=h)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/calendar")
    assert "attachment" in r.headers["content-disposition"]
    assert f"UID:scadenza-{job.id}@searchjob" in r.text
    no_date = _job(db, profile, title="Senza data")
    r = client.get(f"{API}/profiles/{pid}/jobs/{no_date.id}/scadenza.ics", headers=h)
    assert r.status_code == 422 and "scadenza" in r.json()["detail"]
    stranger = _headers(client, db)
    assert client.get(path, headers=stranger).status_code == 404
    other_pid = _new_profile(client, stranger)  # il proprio profilo con l'annuncio di un altro: 404
    assert client.get(f"{API}/profiles/{other_pid}/jobs/{job.id}/scadenza.ics", headers=stranger).status_code == 404


def test_feed_route_is_a_valid_monitor_template() -> None:
    assert ServerErrorEvent(method="GET", route=f"{API}/calendar/{{token}}/searchjob.ics").route
