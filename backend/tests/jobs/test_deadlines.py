"""Annunci in scadenza (spec otto funzioni §2.1): salvati o con candidatura in preparazione, entro N giorni."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlmodel import Session, select

from searchjob.applications.models import Application
from searchjob.jobs.deadlines import deadline_todo
from searchjob.jobs.models import Job, JobMatch
from searchjob.models import User
from searchjob.profiles.models import Profile

NOW = datetime(2026, 11, 12, 9, 0, tzinfo=UTC)


def _profile(db: Session) -> Profile:
    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name="Prova scadenze")
    db.add(p)
    db.commit()
    return p


def _job(db: Session, p: Profile, expires: str | None, status: str | None = "salvato", title: str = "Magazziniere"
         ) -> Job:
    job = Job(id=uuid.uuid4(), profile_id=p.id, source="prova",
              data={"title": title, "company": "Ditta Finta", "expires_at": expires})
    db.add(job)
    if status:
        db.add(JobMatch(job_id=job.id, profile_id=p.id, status=status))
    db.commit()
    return job


def test_saved_jobs_expiring_soon_are_listed(db: Session) -> None:
    p = _profile(db)
    soon = _job(db, p, (NOW + timedelta(days=2)).date().isoformat())
    _job(db, p, (NOW + timedelta(days=9)).date().isoformat(), title="Lontano")
    _job(db, p, (NOW - timedelta(days=1)).date().isoformat(), title="Scaduto")
    _job(db, p, (NOW + timedelta(days=1)).date().isoformat(), status="nuovo", title="Non salvato")
    items = deadline_todo(db, p, NOW, 3)
    assert [(i.text, i.link) for i in items] == [
        ("Scade tra 2 giorni: Magazziniere – Ditta Finta", f"/annunci?annuncio={soon.id}")]


def test_today_tomorrow_and_draft_application(db: Session) -> None:
    p = _profile(db)
    _job(db, p, NOW.date().isoformat(), title="Oggi")
    draft = _job(db, p, (NOW + timedelta(days=1)).isoformat(), status=None, title="Bozza")
    db.add(Application(profile_id=p.id, job_id=draft.id))
    db.commit()
    texts = [i.text for i in deadline_todo(db, p, NOW, 3)]
    assert texts == ["Scade oggi: Oggi – Ditta Finta", "Scade domani: Bozza – Ditta Finta"]


def test_missing_or_bad_dates_and_switch_off(db: Session) -> None:
    p = _profile(db)
    _job(db, p, None)
    _job(db, p, "entro fine mese")
    _job(db, p, "")
    assert deadline_todo(db, p, NOW, 3) == []
    _job(db, p, NOW.date().isoformat())
    assert deadline_todo(db, p, NOW, 0) == [] and deadline_todo(db, p, NOW, None) == []
