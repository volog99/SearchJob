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


# ---- il profilo di serie dà i voti di prima di R9 (decisione della regia, 06/12/2026) -----------------------

def _main_adj(job: JobPosting, prefs: Preferences) -> int:
    """Copia di `soft_adjustment` di main prima di R9 (solo i pezzi che non dipendono da distanza e apprendimento)."""
    from searchjob.jobs.rules import _plain, monthly_net

    adj = 0
    salary = job.salary_max or job.salary_min
    comparable = job.salary_unit in ("ral", "netto_mese") or (job.salary_unit is None and salary and salary >= 300)
    if prefs.salary_min and salary and comparable:
        adj += 5 if monthly_net(salary, job.salary_unit) >= monthly_net(prefs.salary_min, prefs.salary_unit) else -15
    if prefs.contracts and job.contract:
        adj += 0 if any(_plain(c) in _plain(job.contract) or _plain(job.contract) in _plain(c)
                        for c in prefs.contracts) else -10
    if prefs.schedules and job.schedule:
        adj += 0 if any(_plain(s) in _plain(job.schedule) for s in prefs.schedules) else -5
    if prefs.roles_wanted and any(_plain(r) in _plain(job.title) for r in prefs.roles_wanted if _plain(r)):
        adj += 10
    return adj


_SAMPLES = [
    JobPosting(salary_max=1000, salary_unit="netto_mese", contract="Stagionale", schedule="Part time",
               title="Senior magazziniere", company="Randstad", posted_at="2026-12-02",
               description="buoni pasto, full remote, 9 anni di esperienza"),
    JobPosting(salary_max=2000, salary_unit="netto_mese", contract="Indeterminato", schedule="Full time",
               title="Magazziniere", posted_at="2026-12-02"),
    JobPosting(contract="Apprendistato", schedule="Turni"),
    JobPosting(title="Developer", description="Excel magazzino carrello elevatore", schedule="Part time"),
    JobPosting(),
]


@pytest.mark.parametrize("job", _SAMPLES)
def test_default_levels_give_exactly_the_scores_of_today(job: JobPosting) -> None:
    from searchjob.jobs.rules import MAX_ADJ, MIN_ADJ

    prefs = Preferences(salary_min=1400, contracts=["Indeterminato"], schedules=["Full time"],
                        work_modes=["sede"], level="junior", roles_wanted=["magazziniere"])
    sheet = Sheet(skills=[Skill(name="Excel"), Skill(name="Magazzino"), Skill(name="Carrello elevatore")])
    assert _adj(job, prefs, None, sheet) == max(MIN_ADJ, min(MAX_ADJ, _main_adj(job, prefs)))


def test_new_criteria_are_off_by_default_and_none_exceeds_5() -> None:
    levels = default_criteria_levels()
    for key in ("w.mode", "w.lv", "w.exp", "w.agz", "w.ora", "w.fresh", "w.ben", "w.plus"):
        assert levels[key] == 0, key
    rel = default_reliability_levels()
    assert rel["a.nopay"] == rel["a.vague"] == rel["a.mail"] == 0


def test_hours_are_not_counted_twice() -> None:
    prefs = Preferences(schedules=["Full time"])
    job = JobPosting(schedule="Part time")
    both = _adj(job, prefs, {"w.tux": 2, "w.ora": 3})
    assert both == _adj(job, prefs, {"w.tux": 2, "w.ora": 0}) == -5  # il solo turno, non anche l'orario


def test_score_job_applies_quality_signals_at_once() -> None:
    import uuid

    from searchjob.jobs.score import score_job
    from searchjob.profiles.models import Profile

    profile = Profile(owner_id=uuid.uuid4(), name="Q")
    posting = JobPosting(title="Magazziniere", description="Corto", posted_at="2026-12-02")
    on = AppSettings(criteria_levels={}, reliability_levels={"a.vague": 3, "a.nopay": 3})
    off = AppSettings(criteria_levels={}, reliability_levels={"a.vague": 0, "a.nopay": 0})
    a = score_job(profile, uuid.uuid4(), posting, ai_fit=80, pros=[], gaps=[], scam_flags=[], now=NOW, cfg=on)
    b = score_job(profile, uuid.uuid4(), posting, ai_fit=80, pros=[], gaps=[], scam_flags=[], now=NOW, cfg=off)
    assert b.score - a.score == points("a.vague", 3) + points("a.nopay", 3)
    assert {"testo_vago", "senza_stipendio"} <= {lbl["kind"] for lbl in a.labels}
