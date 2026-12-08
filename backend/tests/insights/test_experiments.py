import uuid
from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlmodel import Session, delete, select

from searchjob.applications.models import Application, ApplicationEvent
from searchjob.insights.experiments import (
    active_experiment,
    advance,
    assign,
    catalog,
    override,
)
from searchjob.insights.models import ApplicationVariant, Experiment
from searchjob.jobs.models import Job
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.settings.service import update_settings

NOW = datetime(2026, 11, 9, 12, tzinfo=UTC)


@pytest.fixture
def profile(db: Session) -> Generator[Profile]:
    db.exec(delete(ApplicationVariant))  # type: ignore[call-overload]
    db.exec(delete(Experiment))  # type: ignore[call-overload]
    db.commit()
    update_settings(db, {"experiments_enabled": True})  # di serie sono spenti (spec ridisegno §5.0)
    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name=f"Exp {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    yield p
    db.exec(delete(Experiment))  # type: ignore[call-overload]  # gli altri test partono dal catalogo (regola 37)
    db.commit()
    update_settings(db, {"experiments_enabled": None})


def _app(db: Session, profile: Profile, app_id: uuid.UUID | None = None, *, positive: bool = False) -> Application:
    job = Job(profile_id=profile.id, data={"title": "Magazziniere"})
    db.add(job)
    db.commit()
    app = Application(id=app_id or uuid.uuid4(), profile_id=profile.id, job_id=job.id, status="inviata",
                      sent_at=NOW - timedelta(days=40))
    db.add(app)
    db.commit()
    if positive:
        db.add(ApplicationEvent(application_id=app.id, kind="risposta_colloquio", created_at=NOW - timedelta(days=35)))
        db.commit()
    return app


def test_catalog_has_four_experiments() -> None:
    assert [e.key for e in catalog()] == ["lettera", "oggetto", "cv_sommario", "cv_colonne", "fascia"]
    assert catalog()[0].variants["A"].label == "lettera breve"


def test_assignment_repeatable_with_seed(db: Session, profile: Profile) -> None:
    fixed = uuid.UUID("12345678-1234-5678-1234-567812345678")
    first = assign(db, _app(db, profile, fixed), seed="seme")
    db.exec(delete(ApplicationVariant))  # type: ignore[call-overload]
    db.commit()
    again = assign(db, db.get(Application, fixed), seed="seme")  # type: ignore[arg-type]
    assert first and again and (first.experiment, first.variant) == (again.experiment, again.variant)
    variants = {assign(db, _app(db, profile), seed="seme").variant for _ in range(40)}  # type: ignore[union-attr]
    assert variants == {"A", "B"}  # 50/50


def test_only_one_active_and_disabled(db: Session, profile: Profile) -> None:
    from searchjob.settings.service import update_settings

    assert active_experiment(db).key == "lettera"  # type: ignore[union-attr]
    update_settings(db, {"experiments_enabled": False})
    try:
        assert assign(db, _app(db, profile)) is None
    finally:
        update_settings(db, {"experiments_enabled": True})


def test_manual_change_leaves_experiment(db: Session, profile: Profile) -> None:
    app = _app(db, profile)
    assigned = assign(db, app, seed="x")
    assert assigned is not None
    override(db, app, "B" if assigned.variant == "A" else "A")
    row = db.get(ApplicationVariant, app.id)
    assert row is not None and row.overridden


def test_advance_to_next_experiment(db: Session, profile: Profile) -> None:
    update_settings(db, {"exp_min_n": 15})
    for i in range(30):  # A: 2/15 positive, B: 12/15 positive
        app = _app(db, profile)
        db.add(ApplicationVariant(application_id=app.id, experiment="lettera", variant="A" if i % 2 else "B"))
        db.commit()
        if (i % 2 == 0 and i < 24) or (i % 2 == 1 and i < 4):
            db.add(ApplicationEvent(application_id=app.id, kind="risposta_colloquio", created_at=NOW - timedelta(days=30)))
            db.commit()
    result = advance(db, profile, now=NOW)
    update_settings(db, {"exp_min_n": None})
    assert result == "winner:B"
    assert db.get(Experiment, "lettera").status == "done"  # type: ignore[union-attr]
    assert active_experiment(db).key == "oggetto"  # type: ignore[union-attr]


def test_outreach_respects_send_window(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.companies import outreach as out_mod
    from searchjob.companies.letter import PreparedLetter
    from searchjob.companies.models import Company, CompanyContact

    for key in ("lettera", "oggetto", "cv_sommario", "cv_colonne"):  # «fascia» diventa l'esperimento attivo
        db.add(Experiment(key=key, status="done"))
    db.commit()
    monkeypatch.setattr(out_mod, "prepare_letter", lambda s, p, c: PreparedLetter("Lettera", None, True))
    # id fissi: la variante viene dall'hash dell'id, e con id casuali 1 volta su 128 finivano tutte nella stessa
    companies = [Company(id=uuid.uuid5(uuid.NAMESPACE_URL, f"searchjob-test/fascia/{i}"), profile_id=profile.id,
                         name=f"Ditta {i}", name_norm=f"ditta {i}", domain=f"fascia{i}-{uuid.uuid4().hex[:12]}.it",
                         found_by=["web"]) for i in range(8)]
    db.add_all(companies)
    for c in companies:
        db.add(CompanyContact(company_id=c.id, kind="email", value=f"hr@{c.domain}"))
    db.commit()
    evening = datetime(2026, 11, 9, 20, tzinfo=UTC)
    items = out_mod.enqueue(db, profile, [c.id for c in companies], "C", now=evening)
    assert {i.variant for i in items} == {"A", "B"}
    def _aware(v: datetime) -> datetime:
        return v if v.tzinfo else v.replace(tzinfo=UTC)

    for item in items:
        hour = _aware(item.scheduled_time).astimezone(ZoneInfo("Europe/Rome")).hour  # type: ignore[arg-type]  # fasce in ora italiana
        assert (9 <= hour < 12) if item.variant == "A" else (14 <= hour < 17)
