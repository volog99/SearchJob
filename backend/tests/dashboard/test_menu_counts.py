"""Contatori del menu (R2/R4): annunci nuovi sopra la soglia (voto), mai numeri inventati."""

import uuid
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, delete, select

from searchjob.applications.models import Application
from searchjob.core.config import settings
from searchjob.dashboard.menu import menu_counts
from searchjob.jobs.models import Job, JobMatch
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.settings.models import AppSettings

API = settings.API_V1_STR


@pytest.fixture(autouse=True)
def _keep_threshold(db: Session):  # type: ignore[no-untyped-def]
    """La soglia è globale: un test che la cambia la rimette com'era (sporcava test_search e le notifiche)."""
    before = {s.id: s.score_threshold for s in db.exec(select(AppSettings)).all()}
    yield
    db.rollback()
    for s in db.exec(select(AppSettings)).all():
        if s.id in before:
            s.score_threshold = before[s.id]
            db.add(s)
        else:
            db.delete(s)
    db.commit()


def test_route_returns_the_counts(client: TestClient, superuser_token_headers: dict[str, str], db: Session) -> None:
    h = superuser_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": f"Rotta {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    assert client.get(f"{API}/profiles/{pid}/menu-counts", headers=h).json() == {"annunci": 0}


@pytest.fixture
def profile(db: Session) -> Profile:
    db.exec(delete(AppSettings))  # type: ignore[call-overload]
    db.commit()
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"Menu {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    return p


def _job(db: Session, p: Profile, score: int, *, status: str = "nuovo", active: bool = True, excluded: bool = False,
         source: str = "adzuna", applied: bool = False) -> Job:
    job = Job(profile_id=p.id, source=source, active=active, data={"title": "X"}, created_at=datetime.now(UTC))
    db.add(job)
    db.commit()
    db.add(JobMatch(job_id=job.id, profile_id=p.id, score=score, status=status,
                    excluded_reasons=["Annuncio scaduto"] if excluded else []))
    if applied:
        db.add(Application(profile_id=p.id, job_id=job.id, status="inviata"))
    db.commit()
    return job


def test_empty_profile_counts_nothing(db: Session, profile: Profile) -> None:
    assert menu_counts(db, profile).annunci == 0


def test_counts_only_new_usable_jobs_at_or_above_the_vote_threshold(db: Session, profile: Profile) -> None:
    _job(db, profile, 90)  # sì
    _job(db, profile, 65)  # sì: voto 7 = 65 punti
    _job(db, profile, 64)  # sotto la soglia
    _job(db, profile, 95, status="salvato")  # già visto
    _job(db, profile, 95, status="scartato")
    _job(db, profile, 95, active=False)
    _job(db, profile, 95, excluded=True)
    _job(db, profile, 95, source="spontanea")  # le spontanee non sono annunci
    _job(db, profile, 95, applied=True)  # già candidato
    assert menu_counts(db, profile).annunci == 2


def test_threshold_change_changes_the_count(db: Session, profile: Profile) -> None:
    _job(db, profile, 90)
    _job(db, profile, 70)
    cfg = AppSettings(score_threshold=9)
    db.add(cfg)
    db.commit()
    assert menu_counts(db, profile).annunci == 1
