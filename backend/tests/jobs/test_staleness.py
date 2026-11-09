"""Annunci fantasma: età e ripubblicazioni (spec Annunci affidabili §3), senza token."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlmodel import Session, select

from searchjob.jobs.dedup import upsert_jobs
from searchjob.jobs.models import JobPosting
from searchjob.jobs.score import score_job
from searchjob.jobs.sources.base import RawJob
from searchjob.jobs.staleness import staleness
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.settings.models import AppSettings

NOW = datetime(2026, 11, 9, tzinfo=UTC)


def _day(days_ago: int) -> str:
    return (NOW - timedelta(days=days_ago)).date().isoformat()


def test_age_and_reposts() -> None:
    cfg = AppSettings()
    old = staleness(_day(46), [], NOW, cfg)
    assert [(lbl["kind"], lbl["malus"]) for lbl in old] == [("fantasma", 10)]
    assert staleness(_day(10), [], NOW, cfg) == []
    reposted = staleness(_day(2), [_day(80), _day(40), _day(2)], NOW, cfg)
    assert [(lbl["kind"], lbl["malus"]) for lbl in reposted] == [("ripubblicato", 5)]
    assert staleness(_day(2), [_day(200), _day(150), _day(2)], NOW, cfg) == []  # fuori dai 90 giorni
    assert staleness(None, [], NOW, cfg) == []  # data assente: nessun malus
    assert staleness("non una data", [], NOW, cfg) == []
    custom = AppSettings(stale_days=30, stale_malus=20)
    assert staleness(_day(31), [], NOW, custom)[0]["malus"] == 20


def test_score_applies_malus(db: Session) -> None:
    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name="Fantasma")  # type: ignore[union-attr]
    fresh = JobPosting(title="Magazziniere", company="Acme", posted_at=_day(1))
    stale = JobPosting(title="Magazziniere", company="Acme", posted_at=_day(100))
    a = score_job(profile, uuid.uuid4(), fresh, ai_fit=80, pros=[], gaps=[], scam_flags=[], now=NOW)
    b = score_job(profile, uuid.uuid4(), stale, ai_fit=80, pros=[], gaps=[], scam_flags=[], now=NOW)
    assert a.score - b.score == 10 and b.labels[0]["text"] == "Probabilmente non più attivo"


def test_repost_dates_collected_on_merge(db: Session) -> None:
    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name=f"Ripubbl {uuid.uuid4().hex[:4]}")  # type: ignore[union-attr]
    db.add(profile)
    db.commit()
    for days in (80, 40, 2, 2):  # l'ultima è la stessa data: non conta due volte
        raw = RawJob(source_kind="prova", url="https://esempio.it/annuncio/42", title="Magazziniere",
                     company="Acme", description="Magazziniere turno giorno", posted_at=_day(days),
                     fetched_at=NOW)
        upsert_jobs(db, profile, [raw])
    data: Any = db.exec(select(Profile)).first() and None
    from searchjob.jobs.models import Job
    job = db.exec(select(Job).where(Job.profile_id == profile.id)).one()
    assert len(job.data["posted_dates"]) == 3 and data is None


def test_labels_refreshed_when_list_is_shown(client, superuser_token_headers: dict[str, str], db: Session) -> None:  # noqa: ANN001
    from searchjob.core.config import settings
    from searchjob.jobs.models import Job, JobMatch
    from searchjob.profiles.models import Profile

    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"Old {uuid.uuid4().hex[:4]}")
    db.add(p)
    db.commit()
    old = (datetime.now(UTC) - timedelta(days=90)).date().isoformat()
    job = Job(profile_id=p.id, data={"title": "Magazziniere", "posted_at": old, "posted_dates": [old]})
    db.add(job)
    db.commit()
    db.add(JobMatch(job_id=job.id, profile_id=p.id, score=80, labels=[]))  # valutato quando era nuovo
    db.commit()
    [row] = client.get(f"{settings.API_V1_STR}/profiles/{p.id}/jobs", headers=superuser_token_headers).json()
    assert any(lbl["kind"] == "fantasma" for lbl in row["match"]["labels"]) and row["match"]["score"] < 80
    [again] = client.get(f"{settings.API_V1_STR}/profiles/{p.id}/jobs", headers=superuser_token_headers).json()
    assert again["match"]["score"] == row["match"]["score"]  # il malus si applica una volta sola
