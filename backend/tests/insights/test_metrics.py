import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlmodel import Session, select

from searchjob.applications.models import Application, ApplicationEvent
from searchjob.insights.metrics import GROUPS, group_rates, outcome
from searchjob.jobs.models import Job, JobMatch
from searchjob.models import User
from searchjob.profiles.models import Profile

NOW = datetime(2026, 11, 9, 12, tzinfo=UTC)


@pytest.fixture
def profile(db: Session) -> Profile:
    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name=f"Ins {uuid.uuid4().hex[:12]}", sheet={"basics": {"location": {"city": "Bergamo"}}})
    db.add(p)
    db.commit()
    return p


def _app(db: Session, profile: Profile, *, source: str = "adzuna", status: str = "inviata", days_ago: int = 40,
         reply: str | None = None, reply_after: int = 3, score: int = 85, channel: str = "email",
         posted_days_before: int | None = 5) -> Application:
    sent = NOW - timedelta(days=days_ago)
    posted = (sent - timedelta(days=posted_days_before)).date().isoformat() if posted_days_before is not None else None
    job = Job(profile_id=profile.id, source=source, data={"title": "Magazziniere", "company": "X", "comune": "Bergamo",
                                                         "contract": "indeterminato", "posted_at": posted})
    db.add(job)
    db.commit()
    db.add(JobMatch(job_id=job.id, profile_id=profile.id, score=score))
    app = Application(profile_id=profile.id, job_id=job.id, channel=channel, status=status, sent_at=sent)
    db.add(app)
    db.commit()
    if reply:
        db.add(ApplicationEvent(application_id=app.id, kind=f"risposta_{reply}",
                                created_at=sent + timedelta(days=reply_after)))
        db.commit()
    return app


def _by(rates: list, key: str):  # noqa: ANN202
    return next(r for r in rates if r.key == key)


def test_three_rates_and_reply_time(db: Session, profile: Profile) -> None:
    _app(db, profile, status="colloquio", reply="colloquio", reply_after=2)
    _app(db, profile, status="rifiutata", reply="rifiuto", reply_after=4)
    _app(db, profile, status="serve_intervento", reply="documenti", reply_after=6)
    _app(db, profile)  # 40 giorni, nessuna risposta
    [row] = group_rates(db, profile, "tipo", None, now=NOW)
    assert row.key == "annuncio" and row.n == 4
    assert row.any_rate == 0.75 and row.positive_rate == 0.5 and row.interview_rate == 0.25
    assert row.avg_reply_days == 4.0


def test_thirty_days_rule(db: Session, profile: Profile) -> None:
    _app(db, profile, days_ago=10)  # ancora in attesa: non conta
    _app(db, profile, days_ago=31)  # nessuna risposta
    [row] = group_rates(db, profile, "fonte", None, now=NOW)
    assert row.n == 1 and row.any_rate == 0.0


def test_manual_correction_recalculates(db: Session, profile: Profile) -> None:
    app = _app(db, profile)
    assert outcome(db, app, NOW).positive is False
    app.status, app.status_manual = "colloquio", True  # corretto a mano dall'utente
    db.add(app)
    db.commit()
    result = outcome(db, app, NOW)
    assert result.replied and result.positive and result.interview


def test_groups_score_band_channel_age(db: Session, profile: Profile) -> None:
    _app(db, profile, score=92, reply="colloquio", status="colloquio")
    _app(db, profile, score=75, channel="form", posted_days_before=45)
    bands = {r.key for r in group_rates(db, profile, "punteggio", None, now=NOW)}
    assert bands == {"90+", "70–79"}
    assert {r.key for r in group_rates(db, profile, "canale", None, now=NOW)} == {"email", "modulo"}
    assert {r.key for r in group_rates(db, profile, "eta_annuncio", None, now=NOW)} == {"0–7 giorni", "oltre 30 giorni"}
    since = NOW - timedelta(days=35)
    assert group_rates(db, profile, "fonte", since, now=NOW) == []  # inviate prima del periodo
    assert set(GROUPS) >= {"fonte", "canale", "punteggio", "variante", "giorno", "fascia_oraria", "distanza",
                           "settore", "contratto", "tipo", "eta_annuncio"}


def test_empty_database(db: Session, profile: Profile) -> None:
    for by in GROUPS:
        assert group_rates(db, profile, by, None, now=NOW) == []


def test_automatic_acknowledgement_is_not_a_reply(db: Session, profile: Profile) -> None:
    _app(db, profile, reply="conferma")  # «abbiamo ricevuto la sua candidatura»
    [row] = group_rates(db, profile, "tipo", None, now=NOW)
    assert row.any_rate == 0.0 and row.avg_reply_days is None
