"""Criteri a 4 livelli collegati al punteggio (R9, F3-F6): i punti li decide il livello, i predefiniti restano
vicini a oggi, un dato mancante è neutro e un profilo vuoto non rompe nulla."""

from datetime import UTC, datetime

import pytest

from searchjob.jobs.levels import (
    default_criteria_levels,
    default_reliability_levels,
    points,
)
from searchjob.jobs.models import JobPosting
from searchjob.jobs.rules import soft_adjustment
from searchjob.profiles import Preferences, Sheet
from searchjob.profiles.sheet import Skill, WorkItem
from searchjob.settings.models import AppSettings

NOW = datetime(2026, 12, 3, 10, 0, tzinfo=UTC)


def _adj(job: JobPosting, prefs: Preferences, levels: dict[str, int] | None = None, sheet: Sheet | None = None) -> int:
    return soft_adjustment(job, prefs, None, None, levels=levels, sheet=sheet, now=NOW)


def test_empty_profile_and_empty_job_change_nothing() -> None:
    assert _adj(JobPosting(), Preferences()) == 0
    assert _adj(JobPosting(), Preferences(), sheet=Sheet()) == 0


def test_contract_mismatch_follows_the_level() -> None:
    job, prefs = JobPosting(contract="Determinato"), Preferences(contracts=["Indeterminato"])
    assert _adj(job, prefs, {"w.ct": 0}) == 0
    assert _adj(job, prefs, {"w.ct": 1}) == -3
    assert _adj(job, prefs, {"w.ct": 3}) == -10


def test_pay_below_follows_the_level_and_the_default_is_within_5_of_today() -> None:
    job, prefs = JobPosting(salary_max=1000, salary_unit="netto_mese"), Preferences(salary_min=1400)
    assert abs(_adj(job, prefs) - (-15)) <= 5
    assert _adj(job, prefs, {"w.pay": 3}) < _adj(job, prefs, {"w.pay": 1}) < 0 == _adj(job, prefs, {"w.pay": 0})


def test_fresh_posting_is_a_plus_only_when_recent() -> None:
    prefs = Preferences()
    assert _adj(JobPosting(posted_at="2026-12-02"), prefs, {"w.fresh": 3}) == 8
    assert _adj(JobPosting(posted_at="2026-11-01"), prefs, {"w.fresh": 3}) == 0
    assert _adj(JobPosting(posted_at="non una data"), prefs, {"w.fresh": 3}) == 0


def test_benefits_in_the_text() -> None:
    job = JobPosting(description="Offriamo buoni pasto e welfare aziendale")
    assert _adj(job, Preferences(), {"w.ben": 3}) == 8
    assert _adj(JobPosting(description="Offriamo un buon ambiente"), Preferences(), {"w.ben": 3}) == 0  # falso positivo


def test_extra_skills_need_three_matches() -> None:
    sheet = Sheet(skills=[Skill(name="Excel"), Skill(name="Magazzino"), Skill(name="Carrello elevatore")])
    full = JobPosting(description="Usi Excel, gestisci il magazzino con il carrello elevatore")
    assert _adj(full, Preferences(), {"w.plus": 3}, sheet) == 10
    assert _adj(JobPosting(description="Solo Excel"), Preferences(), {"w.plus": 3}, sheet) == 0


def test_working_mode_differs_only_when_both_sides_are_known() -> None:
    prefs = Preferences(work_modes=["sede"])
    assert _adj(JobPosting(description="Lavoro in full remote"), prefs, {"w.mode": 3}) == -20
    assert _adj(JobPosting(description="Lavoro in sede a Bergamo"), prefs, {"w.mode": 3}) == 0
    assert _adj(JobPosting(description="Lavoro in full remote"), Preferences(), {"w.mode": 3}) == 0


def test_different_level_from_the_title() -> None:
    assert _adj(JobPosting(title="Senior developer"), Preferences(level="junior"), {"w.lv": 3}) == -20
    assert _adj(JobPosting(title="Senior developer"), Preferences(level="senior"), {"w.lv": 3}) == 0
    assert _adj(JobPosting(title="Developer"), Preferences(level="junior"), {"w.lv": 3}) == 0


def test_higher_experience_needs_a_work_history() -> None:
    job = JobPosting(description="Richiesti almeno 5 anni di esperienza nel ruolo")
    assert _adj(job, Preferences(), {"w.exp": 3}, Sheet()) == 0  # scheda vuota: neutro
    short = Sheet(work=[WorkItem(name="Ditta", startDate="2024-01", endDate="2025-01")])
    assert _adj(job, Preferences(), {"w.exp": 3}, short) == -20
    long = Sheet(work=[WorkItem(name="Ditta", startDate="2015-01", endDate="2025-01")])
    assert _adj(job, Preferences(), {"w.exp": 3}, long) == 0


def test_agency_posting() -> None:
    assert _adj(JobPosting(company="Randstad Italia"), Preferences(), {"w.agz": 3}) == -12
    assert _adj(JobPosting(company="Randomica Srl"), Preferences(), {"w.agz": 3}) == 0  # falso positivo


def test_different_hours() -> None:
    prefs = Preferences(schedules=["Full time"])
    assert _adj(JobPosting(schedule="Part time"), prefs, {"w.ora": 3, "w.tux": 0}) == -20
    assert _adj(JobPosting(schedule="Full time"), prefs, {"w.ora": 3, "w.tu": 0}) == 0


def test_default_levels_cover_every_criterion_and_total_stays_clamped() -> None:
    job = JobPosting(description="full remote, 9 anni di esperienza", contract="Determinato", schedule="Part time",
                     salary_max=500, salary_unit="netto_mese", title="Senior", company="Adecco")
    prefs = Preferences(work_modes=["sede"], contracts=["Indeterminato"], schedules=["Full time"], salary_min=1400,
                        level="junior")
    all_max = dict.fromkeys(default_criteria_levels(), 3)
    assert -20 <= _adj(job, prefs, all_max, Sheet()) <= 10


def test_reliability_view_uses_levels_only_when_changed() -> None:
    from searchjob.jobs.levels import reliability_view

    cfg = AppSettings(stale_malus=7)
    assert reliability_view(cfg, default_reliability_levels()).stale_malus == 7  # livello di serie: vale il vecchio valore
    changed = {**default_reliability_levels(), "a.old": 3}
    assert reliability_view(cfg, changed).stale_malus == points("a.old", 3)
    assert reliability_view(cfg, None).stale_malus == 7  # niente livelli: invariato


def test_requirement_cap_follows_the_level_only_when_changed() -> None:
    from searchjob.jobs.levels import requirement_cap

    cfg = AppSettings(requirement_cap=40)
    assert requirement_cap(cfg, default_criteria_levels()) == 40
    assert requirement_cap(cfg, {**default_criteria_levels(), "w.req": 3}) == 30
    assert requirement_cap(cfg, {**default_criteria_levels(), "w.req": 0}) == 100


@pytest.mark.parametrize("key", ["w.fresh", "w.ben", "w.plus", "w.mode", "w.lv", "w.exp", "w.agz", "w.ora"])
def test_level_zero_means_no_effect(key: str) -> None:
    job = JobPosting(posted_at="2026-12-02", description="buoni pasto full remote 9 anni di esperienza", title="Senior",
                     company="Randstad", schedule="Part time")
    prefs = Preferences(work_modes=["sede"], level="junior", schedules=["Full time"])
    base = dict.fromkeys(default_criteria_levels(), 0)
    assert _adj(job, prefs, base, Sheet()) == 0
    assert _adj(job, prefs, {**base, key: 0}, Sheet()) == 0
