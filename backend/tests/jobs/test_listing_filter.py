"""R8: una candidatura fatta fuori (`Job.source = "fuori"`) non è un annuncio: gli elenchi e i calcoli sugli annunci
la escludono tutti, con la stessa condizione (`jobs.models.is_listing`). Un test per ogni punto. Solo dati finti."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlmodel import Session, select

from searchjob.core.config import settings
from searchjob.jobs import freshness, saved_search
from searchjob.jobs import search as search_mod
from searchjob.jobs.models import Job, JobMatch, is_listing
from searchjob.models import User
from searchjob.notes import links
from searchjob.profiles.models import Profile


def _setup(db: Session) -> tuple[Profile, Job, Job]:
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"Fuori {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    jobs = []
    for source in ("manuale", "fuori"):
        job = Job(profile_id=p.id, source=source, data={"title": f"Ruolo {source}", "company": "Zeta Unica"},
                  created_at=datetime.now(UTC) - timedelta(hours=1), status="pronto")
        db.add(job)
        db.add(JobMatch(job_id=job.id, profile_id=p.id, score=80, status="nuovo"))
        jobs.append(job)
    db.commit()
    return p, jobs[0], jobs[1]


def test_helper_keeps_only_real_listings(db: Session) -> None:
    p, listing, outside = _setup(db)
    spont = Job(profile_id=p.id, source="spontanea", data={})
    db.add(spont)
    db.commit()
    ids = set(db.exec(select(Job.id).where(Job.profile_id == p.id, is_listing())).all())
    assert ids == {listing.id}
    assert outside.id not in ids and spont.id not in ids


def test_saved_search_counts_skip_outside_applications(db: Session) -> None:
    p, _, _ = _setup(db)
    s = saved_search.SavedSearch(profile_id=p.id, name="Tutto", filters={},
                                 last_seen_at=datetime.now(UTC) - timedelta(hours=10))
    db.add(s)
    db.commit()
    assert saved_search.new_counts(db, p, [s])[s.id] == 1  # solo l'annuncio vero


def test_label_refresh_skips_outside_applications(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    p, listing, _ = _setup(db)
    seen: list[Any] = []
    monkeypatch.setattr(freshness, "_refresh", lambda session, jobs, stored, now: seen.extend(jobs) or [])
    freshness.save_fresh_labels(db, p.id)
    assert [j.id for j in seen] == [listing.id]


def test_commute_precompute_skips_outside_applications(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    p, _, _ = _setup(db)
    seen: list[Any] = []
    from searchjob.commute import service
    monkeypatch.setattr(service, "precompute", lambda session, profile, postings: seen.extend(postings))
    search_mod._precompute_commute(db, p)
    assert [x.title for x in seen] == ["Ruolo manuale"]


def test_note_link_targets_skip_outside_applications(db: Session) -> None:
    p, _, _ = _setup(db)
    found = [t for t in links.targets(db, p.id, "Ruolo") if t["kind"] == "job"]
    assert [t["label"] for t in found] == ["Ruolo manuale — Zeta Unica"]
