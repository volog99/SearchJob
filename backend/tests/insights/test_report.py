"""Rapporto «Andamento»: solo numeri, in locale (spec funzioni prima del collaudo §2.9)."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlmodel import Session, select

from searchjob.ai.models import AiCall
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.courses.models import CourseResult
from searchjob.insights import report as report_mod
from searchjob.insights.metrics import group_rates
from searchjob.jobs.models import Job, JobMatch
from searchjob.models import User
from searchjob.offers.models import OfferDetails
from searchjob.profiles.models import Profile

NOW = datetime(2026, 12, 7, 12, tzinfo=UTC)
START = NOW - timedelta(days=90)


@pytest.fixture
def profile(db: Session) -> Profile:
    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name=f"And {uuid.uuid4().hex[:12]}", sheet={})
    db.add(p)
    db.commit()
    return p


def _job(db: Session, profile: Profile, *, days_ago: int = 50, match: bool = True) -> Job:
    job = Job(profile_id=profile.id, source="adzuna", data={"title": "Magazziniere"},
              created_at=NOW - timedelta(days=days_ago))
    db.add(job)
    db.commit()
    if match:
        db.add(JobMatch(job_id=job.id, profile_id=profile.id, score=85))
        db.commit()
    return job


def _app(db: Session, profile: Profile, *, days_ago: int = 40, reply_after: int | None = None,
         status: str = "inviata", **fields: object) -> Application:
    sent = NOW - timedelta(days=days_ago)
    app = Application(profile_id=profile.id, job_id=_job(db, profile).id, status=status, sent_at=sent,
                      **fields)  # type: ignore[arg-type]
    db.add(app)
    db.commit()
    if reply_after is not None:
        db.add(ApplicationEvent(application_id=app.id, kind="risposta_colloquio",
                                created_at=sent + timedelta(days=reply_after)))
        db.commit()
    return app


def _report(db: Session, profile: Profile) -> report_mod.AndamentoReport:
    return report_mod.report(db, profile, START, NOW)


def test_empty_profile_says_why(db: Session, profile: Profile) -> None:
    r = _report(db, profile)
    assert [s.count for s in r.funnel.steps] == [0] * 6
    assert [s.conversion for s in r.funnel.steps] == [None] * 6
    assert r.groups == {"fonte": [], "canale": [], "voto": [], "variante": []}
    assert r.auto.da_solo == r.auto.capo == r.auto.non_noto == 0 and r.auto.stops == {}
    assert r.capo_minutes.average is None and r.ai_cost.per_sent is None
    for section in (r.funnel, r.auto, r.capo_minutes, r.ai_cost, r.pay, r.skills, r.concorsi):
        assert section.reason, section


def test_funnel_by_period_with_conversion(db: Session, profile: Profile) -> None:
    _app(db, profile, reply_after=3)
    _app(db, profile)
    _job(db, profile, match=False)
    _job(db, profile, days_ago=200)  # fuori periodo
    _app(db, profile, days_ago=100)  # inviata prima del periodo (il suo annuncio è nel periodo)
    r = _report(db, profile)
    assert [(s.key, s.count) for s in r.funnel.steps] == [
        ("trovati", 4), ("analizzati", 3), ("candidati", 2), ("risposte", 1), ("colloqui", 1), ("offerte", 0)]
    assert [s.conversion for s in r.funnel.steps][:4] == [None, 0.75, 0.667, 0.5]
    assert r.funnel.note == "per periodo, non per coorte" and r.funnel.reason is None


def test_median_and_p75_need_three_measures(db: Session, profile: Profile) -> None:
    _app(db, profile, reply_after=2)
    _app(db, profile, reply_after=4)
    rate = group_rates(db, profile, "fonte", None, now=NOW)[0]
    assert rate.median_days is None and rate.p75_days is None
    _app(db, profile, reply_after=12)
    rate = group_rates(db, profile, "fonte", None, now=NOW)[0]
    assert (rate.median_days, rate.p75_days) == (4.0, 8.0)


def test_auto_stops_and_unknown_sender(db: Session, profile: Profile) -> None:
    _app(db, profile, sent_by="da_solo")
    _app(db, profile, sent_by="capo")
    _app(db, profile)  # di prima: «non noto»
    for code, days in (("captcha", 5), ("captcha", 6), ("limite", 5), ("truffa", 200)):
        app = Application(profile_id=profile.id, job_id=_job(db, profile).id, status="serve_intervento",
                          stop_code=code, created_at=NOW - timedelta(days=300))
        db.add(app)
        db.commit()
        db.add(ApplicationEvent(application_id=app.id, kind="serve_intervento", created_at=NOW - timedelta(days=days)))
        db.commit()
    auto = _report(db, profile).auto
    assert (auto.da_solo, auto.capo, auto.non_noto) == (1, 1, 1)
    assert auto.stops == {"captcha": 2, "limite": 1}


def test_capo_minutes_skip_applications_never_measured(db: Session, profile: Profile) -> None:
    _app(db, profile)  # di prima: non misurata
    _app(db, profile, sent_by="capo", capo_seconds=600)
    _app(db, profile, sent_by="da_solo")
    minutes = _report(db, profile).capo_minutes
    assert (minutes.average, minutes.applications) == (5.0, 2)


def test_ai_cost_per_week_role_and_sent(db: Session, profile: Profile) -> None:
    _app(db, profile)
    _app(db, profile)
    other = Profile(owner_id=profile.owner_id, name=f"Altro {uuid.uuid4().hex[:12]}")
    db.add(other)
    db.commit()
    before = _report(db, profile).ai_cost.unassigned_eur
    for role, cost, days, who in (("copywriter", 0.5, 1, profile.id), ("selezionatore", 0.3, 8, profile.id),
                                  ("copywriter", 9.0, 200, profile.id), ("copywriter", 7.0, 1, other.id),
                                  ("assistente", 0.1, 1, None)):
        db.add(AiCall(role=role, model="finto", profile_id=who, cost_eur=cost, created_at=NOW - timedelta(days=days)))
    db.commit()
    cost = _report(db, profile).ai_cost
    assert cost.total_eur == 0.8 and cost.per_sent == 0.4
    assert cost.by_role == {"copywriter": 0.5, "selezionatore": 0.3}
    assert [(w.week.isoformat(), w.eur) for w in cost.weeks] == [("2026-11-23", 0.3), ("2026-11-30", 0.5)]
    assert round(cost.unassigned_eur - before, 3) == 0.1


def test_pay_against_eurostat(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    app = _app(db, profile, status="offerta")
    db.add(OfferDetails(application_id=app.id, ral=24000))
    db.commit()
    ref = report_mod.ReferencePay(group="OC4", label="impiegati d'ufficio", gross_year=30000, year=2022,
                                  updated="2025-01-01")
    monkeypatch.setattr(report_mod, "reference_for", lambda session, a: report_mod.ReferenceOut(reference=ref))
    pay = _report(db, profile).pay
    assert [(p.ral, p.reference) for p in pay.items] == [(24000, ref)] and pay.reason is None


def test_missing_skills_with_saved_courses(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    def item(label: str, have: bool = False) -> report_mod.SkillDemand:
        return report_mod.SkillDemand(uri=label, label=label, count=3, have=have, course_query=label)

    items = [item("Excel", have=True), *(item(f"Competenza {i}") for i in range(7))]
    monkeypatch.setattr(report_mod, "demand_view",
                        lambda s, p: report_mod.SkillDemandView(status="ok", items=items))
    db.add(CourseResult(profile_id=profile.id, gap="competenza 0", title="Corso finto", url="https://es.invalid/c"))
    db.commit()
    skills = _report(db, profile).skills
    assert [s.label for s in skills.items] == [f"Competenza {i}" for i in range(5)]
    assert [c.title for c in skills.items[0].courses] == ["Corso finto"] and skills.items[1].courses == []
