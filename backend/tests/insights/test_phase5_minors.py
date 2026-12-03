"""Problemi minori rinviati della Fase 5: token per profilo, esperimenti su tutti i profili, varianti chiuse."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlmodel import Session, delete, select

from searchjob.ai.models import AiCall
from searchjob.ai.runner import _record
from searchjob.applications.models import Application
from searchjob.dashboard.service import dashboard
from searchjob.insights.experiments import assign, counts
from searchjob.insights.models import ApplicationVariant, Experiment
from searchjob.jobs.models import Job
from searchjob.models import User
from searchjob.profiles.models import Profile

NOW = datetime(2026, 11, 9, 12, tzinfo=UTC)


def _profile(db: Session) -> Profile:
    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name=f"M5 {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    return p


def _app(db: Session, p: Profile, variant: str, key: str = "lettera") -> Application:
    job = Job(profile_id=p.id, data={"title": "Magazziniere"})
    db.add(job)
    db.commit()
    app = Application(profile_id=p.id, job_id=job.id, status="inviata", sent_at=NOW - timedelta(days=40))
    db.add(app)
    db.commit()
    db.add(ApplicationVariant(application_id=app.id, experiment=key, variant=variant))
    db.commit()
    return app


def test_dashboard_tokens_are_per_profile(db: Session) -> None:
    db.exec(delete(AiCall))  # type: ignore[call-overload]
    a, b = _profile(db), _profile(db)
    _record(db, "valutatore", "m", uuid.uuid4(), 1000, 0, ok=True, profile_id=a.id)
    _record(db, "valutatore", "m", uuid.uuid4(), 5000, 0, ok=True, profile_id=b.id)
    assert dashboard(db, a, days=30, pertinent_only=False).system.tokens_month == 1000


def test_experiment_counts_all_profiles(db: Session) -> None:
    db.exec(delete(ApplicationVariant))  # type: ignore[call-overload]
    db.commit()
    a, b = _profile(db), _profile(db)
    _app(db, a, "A")
    _app(db, b, "B")
    c = counts(db, a, "lettera", NOW)  # l'esperimento è globale: contano le candidature di tutti i profili
    assert c["A"][1] == 1 and c["B"][1] == 1


def test_closed_experiment_variant_not_reused(db: Session) -> None:
    for model in (Experiment, ApplicationVariant):
        db.exec(delete(model))  # type: ignore[call-overload]
    db.add(Experiment(key="lettera", status="done", result="winner:B"))
    db.commit()
    p = _profile(db)
    app = _app(db, p, "B", key="lettera")  # assegnata quando era attivo «lettera»
    assert assign(db, app) is None  # ora è attivo «oggetto»: niente label di «oggetto» con la chiave «lettera»
    db.exec(delete(Experiment))  # type: ignore[call-overload]
    db.commit()
