import uuid
from collections.abc import Generator
from datetime import UTC, datetime, timedelta

import pytest
from sqlmodel import Session, delete, select

from searchjob.applications.models import Application, ApplicationEvent
from searchjob.insights.models import Experiment, InsightProposal
from searchjob.insights.proposals import apply, generate, ignore, revert
from searchjob.jobs.models import Job, JobMatch, Source
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.settings.models import AppSettings
from searchjob.settings.service import get_settings

NOW = datetime(2026, 11, 9, 12, tzinfo=UTC)


@pytest.fixture
def profile(db: Session) -> Generator[Profile]:
    for model in (InsightProposal, Experiment, AppSettings):
        db.exec(delete(model))  # type: ignore[call-overload]
    db.commit()
    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name=f"Prop {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    yield p
    db.exec(delete(Experiment))  # type: ignore[call-overload]
    db.commit()


def _apps(db: Session, profile: Profile, n: int, *, positive: int = 0, score: int = 85,
          source: Source | None = None) -> None:
    for i in range(n):
        job = Job(profile_id=profile.id, source=source.kind if source else "adzuna",
                  source_id=source.id if source else None, data={"title": "Magazziniere"})
        db.add(job)
        db.commit()
        db.add(JobMatch(job_id=job.id, profile_id=profile.id, score=score))
        app = Application(profile_id=profile.id, job_id=job.id, status="inviata", sent_at=NOW - timedelta(days=40))
        db.add(app)
        db.commit()
        if i < positive:
            db.add(ApplicationEvent(application_id=app.id, kind="risposta_colloquio", created_at=NOW - timedelta(days=35)))
            db.commit()


def _source(db: Session, profile: Profile) -> Source:
    src = Source(profile_id=profile.id, kind="jsonld", name="Sito inutile", config={"url": "https://x.it"})
    db.add(src)
    db.commit()
    return src


def test_under_15_no_proposals(db: Session, profile: Profile) -> None:
    _apps(db, profile, 14, source=_source(db, profile))
    assert generate(db, profile, now=NOW) == []


def test_disable_source_apply_and_revert(db: Session, profile: Profile) -> None:
    src = _source(db, profile)
    _apps(db, profile, 15, source=src)
    _apps(db, profile, 15, positive=6)
    [prop] = [p for p in generate(db, profile, now=NOW) if p.kind == "disattiva_fonte"]
    assert prop.evidence["candidature"] == 15 and prop.evidence["positive"] == 0
    apply(db, prop)
    db.refresh(src)
    assert src.status == "disattiva" and prop.status == "applied"
    revert(db, prop)
    db.refresh(src)
    assert src.status == "attiva" and prop.status == "reverted"
    assert generate(db, profile, now=NOW) == []  # non si ripropone la stessa cosa


def test_raise_threshold_apply_and_revert(db: Session, profile: Profile) -> None:
    _apps(db, profile, 20, positive=1, score=72)
    _apps(db, profile, 20, positive=10, score=85)
    before = get_settings(db).score_threshold
    [prop] = [p for p in generate(db, profile, now=NOW) if p.kind == "soglia"]
    assert prop.evidence["fascia"] == "70–79" and prop.new_value == {"score_threshold": 8}
    apply(db, prop)
    assert get_settings(db).score_threshold == 8
    revert(db, prop)
    assert get_settings(db).score_threshold == before


def test_winning_variant_and_send_window(db: Session, profile: Profile) -> None:
    _apps(db, profile, 15)
    db.add(Experiment(key="lettera", status="done", result="winner:B"))
    db.add(Experiment(key="fascia", status="done", result="winner:A"))
    db.add(Experiment(key="oggetto", status="done", result="no_difference"))
    db.commit()
    kinds = {p.kind: p for p in generate(db, profile, now=NOW)}
    assert set(kinds) == {"variante", "fascia"}
    apply(db, kinds["variante"])
    apply(db, kinds["fascia"])
    cfg = get_settings(db)
    assert cfg.default_variants == {"lettera": "lunga"} and cfg.default_send_window == "mattina"
    revert(db, kinds["variante"])
    assert get_settings(db).default_variants == {}


def test_deleted_source_discards_proposal(db: Session, profile: Profile) -> None:
    src = _source(db, profile)
    _apps(db, profile, 15, source=src)
    [prop] = [p for p in generate(db, profile, now=NOW) if p.kind == "disattiva_fonte"]
    db.delete(src)
    db.commit()
    assert apply(db, prop) is False
    assert prop.status == "scartata"


def test_ignore(db: Session, profile: Profile) -> None:
    _apps(db, profile, 15, source=_source(db, profile))
    [prop] = [p for p in generate(db, profile, now=NOW) if p.kind == "disattiva_fonte"]
    ignore(db, prop)
    assert prop.status == "ignored" and generate(db, profile, now=NOW) == []


def test_api_insights_and_proposals(client, superuser_token_headers: dict[str, str], db: Session) -> None:  # noqa: ANN001
    from searchjob.core.config import settings

    for model in (InsightProposal, Experiment, AppSettings):
        db.exec(delete(model))  # type: ignore[call-overload]
    db.commit()
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"ApiIns {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    src = _source(db, p)
    _apps(db, p, 15, source=src)
    base = f"{settings.API_V1_STR}/profiles/{p.id}/insights"
    data = client.get(base, headers=superuser_token_headers, params={"by": "tipo"}).json()
    assert data["groups"][0]["n"] == 15 and data["groups"][0]["sufficient"] is False  # ne servono 30 (invio §7)
    assert data["experiments"][0]["key"] == "lettera"
    [prop] = client.get(f"{base}/proposals", headers=superuser_token_headers).json()
    url = f"{settings.API_V1_STR}/insights/proposals/{prop['id']}"
    assert client.post(f"{url}/apply", headers=superuser_token_headers).json()["status"] == "applied"
    assert client.post(f"{url}/revert", headers=superuser_token_headers).json()["status"] == "reverted"
    db.exec(delete(Experiment))  # type: ignore[call-overload]
    db.commit()


def test_under_15_even_with_finished_experiment(db: Session, profile: Profile) -> None:
    _apps(db, profile, 10)
    db.add(Experiment(key="lettera", status="done", result="winner:B"))
    db.commit()
    assert generate(db, profile, now=NOW) == []


def test_small_difference_no_threshold_proposal(db: Session, profile: Profile) -> None:
    _apps(db, profile, 20, positive=8, score=72)
    _apps(db, profile, 20, positive=9, score=85)
    assert not [p for p in generate(db, profile, now=NOW) if p.kind == "soglia"]
