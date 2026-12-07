"""Limiti di serie del clic manuale (spec dell'invio §6.3, scelta 2A): minimo 75 e 3 al giorno, senza falsi blocchi."""

import uuid
from datetime import UTC, datetime

import pytest
from sqlmodel import Session, select

from searchjob.applications import quick_apply as qa
from searchjob.applications.models import Application
from searchjob.core.config import settings
from searchjob.jobs.models import Job, JobMatch
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.settings.service import update_settings


@pytest.fixture(autouse=True)
def _defaults(db: Session):  # type: ignore[no-untyped-def]
    update_settings(db, {"daily_apply_cap": None, "min_apply_score": None}, log=False)  # i valori di serie
    yield
    update_settings(db, {"daily_apply_cap": None, "min_apply_score": None}, log=False)


def _profile(db: Session) -> Profile:
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"Limiti {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    return p


def _app(db: Session, p: Profile, **fields: object) -> Application:
    job = Job(profile_id=p.id, status="pronto", data={"title": "Magazziniere", "company": "Ditta Finta"})
    db.add(job)
    db.flush()
    app = Application(profile_id=p.id, job_id=job.id, **fields)
    db.add(app)
    db.commit()
    return app


def _match(app: Application, score: int, excluded: list[str] | None = None) -> JobMatch:
    return JobMatch(job_id=app.job_id, profile_id=app.profile_id, score=score, excluded_reasons=excluded or [])


def test_never_scored_postings_are_not_held_by_the_minimum(db: Session) -> None:
    p = _profile(db)
    app = _app(db, p)
    assert qa._limit_reason(db, p, app, None) is None  # annuncio senza valutazione
    assert qa._limit_reason(db, p, app, _match(app, 0, ["Fuori zona"])) is None  # escluso dalle regole, mai valutato


def test_below_the_minimum_says_where_to_change_it(db: Session) -> None:
    p = _profile(db)
    app = _app(db, p)
    reason = qa._limit_reason(db, p, app, _match(app, 60)) or ""
    assert "75" in reason and "Impostazioni › Candidature" in reason
    assert qa._limit_reason(db, p, app, _match(app, 80)) is None


def test_daily_cap_counts_only_what_searchjob_sent(db: Session) -> None:
    p = _profile(db)
    now = datetime.now(UTC)
    _app(db, p, channel="fuori:passaparola", status="inviata", sent_at=now)  # fatta fuori e segnata da te
    _app(db, p, status="inviata", sent_at=now, status_manual=True)  # stato corretto a mano
    _app(db, p, status="inviata", sent_at=now)
    _app(db, p, status="inviata", sent_at=now)
    app = _app(db, p)
    assert qa._limit_reason(db, p, app, _match(app, 90)) is None  # 2 inviate da SearchJob, tetto 3
    _app(db, p, status="inviata", sent_at=now)
    reason = qa._limit_reason(db, p, app, _match(app, 90)) or ""
    assert "(3)" in reason and "Impostazioni › Candidature" in reason


def test_correcting_the_status_of_a_real_send_keeps_it_in_the_cap(db: Session) -> None:
    """Un invio vero di SearchJob (segno `invio_in_corso`) poi corretto a mano conta ancora nel tetto."""
    from searchjob.applications.models import ApplicationEvent

    p = _profile(db)
    now = datetime.now(UTC)
    for _ in range(3):
        sent = _app(db, p, status="colloquio", sent_at=now, status_manual=True)
        db.add(ApplicationEvent(application_id=sent.id, kind="invio_in_corso"))
    db.commit()
    app = _app(db, p)
    assert "(3)" in (qa._limit_reason(db, p, app, _match(app, 90)) or "")
