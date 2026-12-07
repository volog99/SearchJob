"""Agenda del Pannello (R9, F54 dal critico R4): «Prossimo impegno» e «Poi, in agenda». Dati finti."""

import uuid
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlmodel import Session, delete, select

from searchjob.applications.models import Application
from searchjob.core.config import settings
from searchjob.dashboard.agenda import agenda
from searchjob.jobs.models import Job, JobMatch
from searchjob.models import User
from searchjob.profiles.models import Profile

NOW = datetime(2026, 12, 3, 10, 0, tzinfo=UTC)


def _profile(db: Session, name: str = "Prova agenda") -> Profile:
    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name=name)
    db.add(p)
    db.commit()
    return p


def _job(db: Session, p: Profile, title: str, expires: str | None = None, saved: bool = False) -> Job:
    job = Job(id=uuid.uuid4(), profile_id=p.id, source="prova",
              data={"title": title, "company": "Ditta Finta", "expires_at": expires})
    db.add(job)
    db.commit()
    if saved:
        db.add(JobMatch(job_id=job.id, profile_id=p.id, score=70, status="salvato"))
        db.commit()
    return job


def _interview(db: Session, p: Profile, job: Job, when: datetime) -> None:
    db.add(Application(profile_id=p.id, job_id=job.id, status="colloquio", interview_at=when))
    db.commit()


def test_empty_profile_has_an_empty_agenda(db: Session) -> None:
    out = agenda(db, _profile(db), NOW)
    assert out.next is None and out.later == []


def test_next_is_the_soonest_future_interview_and_the_rest_follows_by_date(db: Session) -> None:
    p = _profile(db)
    _interview(db, p, _job(db, p, "Passato"), NOW - timedelta(days=1))  # già fatto: fuori
    _interview(db, p, _job(db, p, "Lontano"), NOW + timedelta(days=9))
    _interview(db, p, _job(db, p, "Domani"), NOW + timedelta(days=1))
    _job(db, p, "Scade presto", expires="2026-12-05", saved=True)
    _job(db, p, "Non salvato", expires="2026-12-04", saved=False)  # senza salvataggio non è un impegno
    out = agenda(db, p, NOW)
    assert out.next is not None and "Domani" in out.next.title and out.next.kind == "colloquio"
    assert [i.title.split(" – ")[0] for i in out.later] == ["Scade presto", "Lontano"]
    assert out.later[0].kind == "scadenza" and out.later[0].all_day


def test_other_profiles_and_far_dates_stay_out(db: Session) -> None:
    mine, other = _profile(db, "Mio"), _profile(db, "Altro")
    _interview(db, other, _job(db, other, "Dell'altro"), NOW + timedelta(days=1))
    _interview(db, mine, _job(db, mine, "Troppo lontano"), NOW + timedelta(days=90))
    out = agenda(db, mine, NOW)
    assert out.next is None and out.later == []


def test_route_returns_the_agenda(client: TestClient, superuser_token_headers: dict[str, str], db: Session) -> None:
    p = _profile(db, "Via API")
    r = client.get(f"{settings.API_V1_STR}/profiles/{p.id}/agenda", headers=superuser_token_headers)
    assert r.status_code == 200 and r.json() == {"next": None, "later": []}
    db.exec(delete(Application).where(Application.profile_id == p.id))  # type: ignore[call-overload]
    db.commit()


def test_an_interview_already_started_today_stays_visible(db: Session) -> None:
    p = _profile(db)
    today = datetime(2026, 12, 4, 10, 0, tzinfo=UTC)  # le 11 a Roma
    _interview(db, p, _job(db, p, "Iniziato"), datetime(2026, 12, 4, 8, 0, tzinfo=UTC))  # 09:00 a Roma
    out = agenda(db, p, today)
    assert out.next is not None and "Iniziato" in out.next.title


def test_a_deadline_today_does_not_come_before_an_interview_today(db: Session) -> None:
    p = _profile(db)
    now = datetime(2026, 12, 4, 7, 0, tzinfo=UTC)
    _job(db, p, "Scade oggi", expires="2026-12-04", saved=True)
    _interview(db, p, _job(db, p, "Colloquio 17:51"), datetime(2026, 12, 4, 16, 51, tzinfo=UTC))
    out = agenda(db, p, now)
    assert out.next is not None and out.next.kind == "colloquio"
    assert [i.kind for i in out.later] == ["scadenza"]


def test_another_profile_gets_404(client: TestClient, normal_user_token_headers: dict[str, str], db: Session) -> None:
    p = _profile(db, "Del capo")  # appartiene al primo utente, non a quello normale
    r = client.get(f"{settings.API_V1_STR}/profiles/{p.id}/agenda", headers=normal_user_token_headers)
    assert r.status_code == 404


def test_items_expose_application_job_and_duration(db: Session) -> None:
    p = _profile(db)
    job = _job(db, p, "Con durata")
    when = NOW + timedelta(days=1)
    db.add(Application(profile_id=p.id, job_id=job.id, status="colloquio", interview_at=when, interview_minutes=45))
    scad = _job(db, p, "Scade", expires="2026-12-05", saved=True)
    db.commit()
    out = agenda(db, p, NOW)
    assert out.next is not None
    items = {i.kind: i for i in [out.next, *out.later]}
    colloquio = items["colloquio"]
    assert colloquio.job_id == job.id and colloquio.application_id is not None
    assert colloquio.interview_minutes == 45 and colloquio.end == when + timedelta(minutes=45)
    assert items["scadenza"].job_id == scad.id and items["scadenza"].application_id is None
    assert items["scadenza"].end is None


def test_interview_without_duration_has_no_end(db: Session) -> None:
    p = _profile(db)
    _interview(db, p, _job(db, p, "Senza durata"), NOW + timedelta(days=1))
    out = agenda(db, p, NOW)
    assert out.next is not None and out.next.interview_minutes is None and out.next.end is None


def test_prep_ready_only_when_the_interview_sheet_exists(db: Session) -> None:
    """R10a: l'agenda segna i colloqui con la scheda «Prepara il colloquio» già fatta; gli altri no."""
    from searchjob.applications.models import InterviewPrep

    p = _profile(db)
    first, second = _job(db, p, "Con scheda"), _job(db, p, "Senza scheda")
    when = NOW + timedelta(days=1)
    for job, hours in ((first, 0), (second, 3)):
        db.add(Application(profile_id=p.id, job_id=job.id, status="colloquio",
                           interview_at=when + timedelta(hours=hours)))
    db.commit()
    app = db.exec(select(Application).where(Application.job_id == first.id)).one()
    db.add(InterviewPrep(application_id=app.id, data={"domande": []}))
    db.commit()
    out = agenda(db, p, NOW)
    assert out.next is not None and out.next.title.startswith("Con scheda") and out.next.prep_ready is True
    assert [i.prep_ready for i in out.later] == [False]
