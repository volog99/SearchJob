"""Netto mensile offline (spec Annunci affidabili §6.1). Casi calcolati a mano (vedi i commenti)."""

from pathlib import Path
from typing import Any

import pytest

from searchjob.jobs import salary

FIX = Path(__file__).parents[1] / "fixtures" / "fisco"


@pytest.fixture(autouse=True)
def _addcom(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(salary, "ADDCOM_DIR", FIX)
    salary._addcom.cache_clear()


def test_employee_30k_lombardy_no_comune() -> None:
    # contributi 2757 → imponibile 27243; IRPEF 6265,89; detrazioni 1979,29 + 65 + cuneo 1000 = 3044,29
    # IRPEF netta 3221,60; regionale Lombardia 184,50 + 193,44 = 377,94 → netto 23643,46 / 13
    r = salary.net_monthly(30000, regione="lombardia", months=13)
    assert r is not None and r.value == pytest.approx(1818.73, abs=0.5)
    assert any("comunale non inclusa" in n for n in r.notes)


def test_apprentice_18k_with_cuneo_exempt_share() -> None:
    # contributi 5,84% = 1051,20 → imponibile 16948,80; IRPEF 3898,22 − detrazione 2921,61 = 976,61
    # cuneo esentasse 4,8% × 16948,80 = 813,54; regionale 215,29 → netto 16570,44 / 13
    r = salary.net_monthly(18000, regione="lombardia", months=13, apprentice=True)
    assert r is not None and r.value == pytest.approx(1274.65, abs=0.5)


def test_comune_rate_and_previous_year_fallback() -> None:
    bergamo = salary.net_monthly(30000, comune="Bergamo", months=13)  # 0,8% su 27243 = 217,94
    assert bergamo is not None and bergamo.value == pytest.approx((23643.46 - 217.94) / 13, abs=0.5)
    milano = salary.net_monthly(30000, comune="Milano", months=13)  # «0*» nel 2026 → 2025 allo 0,8%
    assert milano is not None and milano.value == pytest.approx(bergamo.value, abs=0.01)
    assert any("2025" in n for n in milano.notes)
    # soglia di esenzione 15.000 superata: 0,8% sull'intero reddito (non è una franchigia)
    treviglio = salary.net_monthly(30000, comune="Treviglio", months=13)
    assert treviglio is not None and treviglio.value == pytest.approx(bergamo.value, abs=0.01)
    # fasce progressive reali (Acquafredda): 15000 × 0,38% + 12243 × 0,40% = 105,97; regione Lombardia da BS
    acquafredda = salary.net_monthly(30000, comune="Acquafredda", months=13)
    assert acquafredda is not None and acquafredda.value == pytest.approx((23643.46 - 105.97) / 13, abs=0.5)


def test_missing_data() -> None:
    assert salary.net_monthly(None) is None and salary.net_monthly(0) is None
    future = salary.net_monthly(30000, regione="lombardia", year=2030)
    assert future is not None and future.year_used == 2026 and any("tabelle 2026" in n for n in future.notes)
    no_region = salary.net_monthly(30000)
    assert no_region is not None and any("regionale non inclusa" in n for n in no_region.notes)


def test_forfettario() -> None:
    # ricavi 40000 × 0,78 = 31200; INPS 26,07% = 8133,84; imponibile 23066,16 × 15% = 3459,92 → 28406,24 / 12
    r = salary.forfettario(40000, "professionisti")
    assert r is not None and r.value == pytest.approx(2367.19, abs=0.5) and "indicativa" in r.notes[0]
    start = salary.forfettario(40000, "professionisti", startup=True)  # 5%: 1153,31 → 30712,85 / 12
    assert start is not None and start.value == pytest.approx(2559.40, abs=0.5)
    assert salary.forfettario(40000, "inesistente") is None


def test_net_label_on_scored_job(db: Any) -> None:
    import uuid as _uuid

    from sqlmodel import select

    from searchjob.jobs.models import JobPosting
    from searchjob.jobs.score import score_job
    from searchjob.models import User
    from searchjob.profiles.models import Profile
    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name="Netto")
    with_ral = score_job(profile, _uuid.uuid4(), JobPosting(title="X", salary_min=30000, salary_unit="ral",
                                                          location="Bergamo"), ai_fit=60, pros=[], gaps=[], scam_flags=[])
    assert any(lbl["kind"] == "netto" and "1.802" in lbl["text"] for lbl in with_ral.labels), with_ral.labels
    monthly = score_job(profile, _uuid.uuid4(), JobPosting(title="X", salary_min=1400, salary_unit="netto_mese"),
                        ai_fit=60, pros=[], gaps=[], scam_flags=[])
    assert not any(lbl["kind"] == "netto" for lbl in monthly.labels)  # già netto: nessun calcolo
