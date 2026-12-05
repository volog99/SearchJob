"""B19: giorni e mesi a Roma, d'inverno (UTC+1) e d'estate (UTC+2) (regola 57)."""

import uuid
from datetime import UTC, datetime
from typing import Any

import pytest
from sqlmodel import Session, select

from searchjob.core import clock

WINTER = datetime(2026, 1, 15, 23, 30, tzinfo=UTC)  # a Roma è già il 16 alle 00:30
SUMMER = datetime(2026, 7, 15, 22, 30, tzinfo=UTC)  # a Roma è già il 16 alle 00:30


@pytest.mark.parametrize(("now", "start"), [(WINTER, datetime(2026, 1, 15, 23, tzinfo=UTC)),
                                            (SUMMER, datetime(2026, 7, 15, 22, tzinfo=UTC))])
def test_day_start_is_rome_midnight(now: datetime, start: datetime) -> None:
    assert clock.day_start(now) == start


@pytest.mark.parametrize("now", [WINTER, SUMMER, WINTER.replace(tzinfo=None)])
def test_local_date(now: datetime) -> None:
    assert clock.local_date(now).day == 16


def _fixed(monkeypatch: pytest.MonkeyPatch, module: Any, now: datetime) -> None:
    class Fixed(datetime):
        @classmethod
        def now(cls, tz: Any = None) -> datetime:  # type: ignore[override]
            return now if tz else now.replace(tzinfo=None)

    monkeypatch.setattr(module, "datetime", Fixed)


@pytest.mark.parametrize("now", [WINTER, SUMMER])
def test_assistant_sent_day_in_rome(db: Session, now: datetime) -> None:
    from searchjob.applications.models import Application
    from searchjob.assistant.tools import _applications
    from searchjob.jobs.models import Job
    from searchjob.models import User
    from searchjob.profiles.models import Profile

    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name=f"Roma {uuid.uuid4().hex[:12]}")  # type: ignore[union-attr]
    db.add(profile)
    db.commit()
    job = Job(profile_id=profile.id, data={"title": "Magazziniere"})
    db.add(job)
    db.commit()
    db.add(Application(profile_id=profile.id, job_id=job.id, status="inviata", sent_at=now))
    db.commit()
    [row] = _applications(db, profile, {})
    assert row["inviata_il"].endswith("-16")


@pytest.mark.parametrize("now", [datetime(2026, 1, 31, 23, 30, tzinfo=UTC), datetime(2026, 7, 31, 22, 30, tzinfo=UTC)])
def test_dashboard_month_starts_in_rome(db: Session, now: datetime) -> None:
    from datetime import timedelta

    from searchjob.ai.models import AiCall
    from searchjob.dashboard.service import _system
    from searchjob.models import User
    from searchjob.profiles.models import Profile

    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name=f"Mese {uuid.uuid4().hex[:12]}")  # type: ignore[union-attr]
    db.add(profile)
    db.commit()
    month = clock.month_start(now)
    db.add_all([AiCall(role="x", model="m", profile_id=profile.id, input_tokens=7, created_at=month + timedelta(minutes=10)),
                AiCall(role="x", model="m", profile_id=profile.id, input_tokens=1000, created_at=month - timedelta(minutes=10))])
    db.commit()
    assert _system(db, profile, now).tokens_month == 7


@pytest.mark.parametrize(("now", "fires"), [
    (datetime(2026, 1, 12, 7, 30, tzinfo=UTC), True),   # lunedì 8:30 a Roma (inverno)
    (datetime(2026, 7, 13, 6, 30, tzinfo=UTC), True),   # lunedì 8:30 a Roma (estate)
    (datetime(2026, 7, 13, 5, 30, tzinfo=UTC), False),  # lunedì 7:30 a Roma
    (datetime(2026, 1, 11, 23, 30, tzinfo=UTC), False),  # lunedì 00:30 a Roma
])
def test_weekly_summary_monday_8_in_rome(monkeypatch: pytest.MonkeyPatch, now: datetime, fires: bool) -> None:
    from searchjob.applications import summary

    calls: list[bool] = []
    _fixed(monkeypatch, summary, now)
    monkeypatch.setattr(summary, "_last_check", -1e9)
    monkeypatch.setattr(summary, "send_weekly_summaries", lambda session: calls.append(True))
    summary.poll_weekly()
    assert bool(calls) is fires


@pytest.mark.parametrize("now", [WINTER, SUMMER])
def test_daily_cap_counts_from_rome_midnight(db: Session, monkeypatch: pytest.MonkeyPatch, now: datetime) -> None:
    """Candidatura inviata alle 00:10 di Roma (ancora «ieri» in UTC): conta nel tetto di oggi."""
    from datetime import timedelta

    from searchjob.applications import quick_apply as qa
    from searchjob.applications.models import Application
    from searchjob.jobs.models import Job
    from searchjob.models import User
    from searchjob.profiles.models import Profile
    from searchjob.settings.service import update_settings

    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name=f"Tetto {uuid.uuid4().hex[:12]}")  # type: ignore[union-attr]
    db.add(profile)
    db.commit()
    job = Job(profile_id=profile.id, data={"title": "Magazziniere"})
    db.add(job)
    db.commit()
    sent = Application(profile_id=profile.id, job_id=job.id, status="inviata",
                       sent_at=clock.day_start(now) + timedelta(minutes=10))
    db.add(sent)
    db.commit()
    _fixed(monkeypatch, clock, now)
    update_settings(db, {"daily_apply_cap": 1})
    try:
        other = Application(profile_id=profile.id, job_id=job.id)  # la nuova candidatura, non salvata
        assert qa._limit_reason(db, profile, other, None)
    finally:
        update_settings(db, {"daily_apply_cap": None})


# SB3: niente date.today() (ora del PC); «oggi» per l'utente è il giorno a Roma (ruff DTZ011 accesa)
def test_job_expiry_uses_rome_day(monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.jobs.models import JobPosting
    from searchjob.jobs.rules import hard_exclusions
    from searchjob.profiles.preferences import Preferences
    from searchjob.profiles.sheet import Sheet

    _fixed(monkeypatch, clock, WINTER)  # a Roma è il 16, in UTC ancora il 15

    def expired(day: str) -> bool:
        job = JobPosting(title="Magazziniere", expires_at=day)
        return "Annuncio scaduto" in hard_exclusions(job, Preferences(), Sheet())

    assert expired("2026-01-15") and not expired("2026-01-16")


@pytest.mark.parametrize("now", [WINTER, SUMMER])
def test_letter_date_is_rome_day(monkeypatch: pytest.MonkeyPatch, now: datetime) -> None:
    from searchjob.cv.render import render_letter_html
    from searchjob.profiles.contacts import Contacts
    from searchjob.profiles.sheet import Sheet

    _fixed(monkeypatch, clock, now)
    assert f"16/{now.month:02d}/2026" in render_letter_html(Sheet(), Contacts(), ["Gentile azienda"], None)


def test_experience_years_count_the_rome_month(monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.cv.fidelity import experience_years
    from searchjob.profiles.sheet import Sheet

    _fixed(monkeypatch, clock, datetime(2026, 1, 31, 23, 30, tzinfo=UTC))  # a Roma è già il 1° febbraio
    work = [{"name": "Ditta Finta", "position": "Magazziniere", "startDate": "02/2025"}]
    assert experience_years(Sheet.model_validate({"work": work})) == 1.0
    assert experience_years(Sheet()) == 0  # profilo vuoto: niente errori


def test_checks_expiry_uses_rome_day(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.checks.rules import run_checks
    from searchjob.models import User
    from searchjob.profiles.models import Profile

    _fixed(monkeypatch, clock, WINTER)
    owner = db.exec(select(User)).first()
    sheet = {"attestati": [{"nome": "Ieri", "scadenza": "2026-01-15"}, {"nome": "Oggi", "scadenza": "2026-01-16"}]}
    profile = Profile(owner_id=owner.id, name="Scadenze a Roma", sheet=sheet)  # type: ignore[union-attr]
    db.add(profile)
    db.commit()
    messages = {f.message for f in run_checks(db, profile, use_ai=False)}
    assert messages == {"Attestato «Ieri» è scaduto/a.", "Attestato «Oggi» scade il 16/01/2026."}


def test_cv_quality_present_is_the_rome_month(monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.cv.quality import quality
    from searchjob.profiles.sheet import Sheet

    _fixed(monkeypatch, clock, datetime(2026, 1, 31, 23, 30, tzinfo=UTC))  # a Roma è già febbraio

    def date_notes(work: list[dict[str, str]]) -> list[str]:
        return [s.text for s in quality(Sheet.model_validate({"work": work}), None).suggestions if s.kind == "date"]

    # in UTC «present» sarebbe gennaio, prima dell'inizio; con il mese reale le due esperienze si sovrapporrebbero
    assert date_notes([{"position": "Cuoco", "startDate": "2026-02", "endDate": "present"}]) == []
    assert date_notes([{"position": "Cuoco", "startDate": "2025-01", "endDate": "present"},
                       {"position": "Aiuto cuoco", "startDate": "2026-02", "endDate": "2026-02"}]) == []
    assert date_notes([]) == []  # profilo vuoto: niente errori


def test_sfl_reminders_use_the_rome_day(monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.applications import sfl

    days: list[Any] = []
    monkeypatch.setattr(sfl, "_last_check", float("-inf"))
    monkeypatch.setattr(sfl, "sfl_reminders", lambda session, today: days.append(today) or 0)
    _fixed(monkeypatch, clock, WINTER)
    sfl.poll_sfl()
    assert [str(d) for d in days] == ["2026-01-16"]
