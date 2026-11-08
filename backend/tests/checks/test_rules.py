from datetime import date

from sqlmodel import Session, select

from searchjob.checks.models import Finding
from searchjob.checks.rules import career_gaps, date_mismatches, expiries, run_checks
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.profiles.sheet import Sheet


def _sheet(*works: tuple[str, str, str | None]) -> Sheet:
    return Sheet.model_validate({"work": [{"name": n, "startDate": s, "endDate": e} for n, s, e in works]})


def test_gap_over_3_months_detected_exactly_3_not() -> None:
    exactly_3 = _sheet(("A", "2019-05", "2021-08"), ("B", "2021-12", None))
    assert career_gaps(exactly_3) == []
    four = _sheet(("A", "2019-05", "2021-08"), ("B", "2022-01", None))
    found = career_gaps(four)
    assert len(found) == 1 and found[0].kind == "buco" and "4 mesi" in found[0].message


def test_overlapping_jobs_no_gap() -> None:
    assert career_gaps(_sheet(("A", "2018-01", "2022-12"), ("B", "2019-01", "2020-01"), ("C", "2023-01", None))) == []


def test_mismatch_cv_vs_percorso_end_date() -> None:
    sheet = _sheet(("Distribuzione Orobica S.p.A.", "2019-05", "2021-12"))
    other = [("Percorso lavoratore", {"name": "DISTRIBUZIONE OROBICA SPA", "startDate": "2019-05", "endDate": "2021-08"})]
    found = date_mismatches(sheet, other)
    assert len(found) == 1 and found[0].kind == "incongruenza"
    assert "2021-12" in found[0].message and "2021-08" in found[0].message
    assert found[0].action == {"op": "update", "path": "work/0", "value": {"endDate": "2021-08"}}


def test_expiry_in_59_days_flagged_61_not() -> None:
    today = date(2026, 11, 8)
    soon = Sheet.model_validate({"attestati": [{"nome": "Sicurezza", "scadenza": "2027-01-06"}]})
    later = Sheet.model_validate({"attestati": [{"nome": "Sicurezza", "scadenza": "2027-01-08"}]})
    assert len(expiries(soon, today)) == 1 and expiries(later, today) == []
    expired = Sheet.model_validate({"patenti": [{"categorie": ["C"], "cqc": True, "scadenza": "2026-10-01"}]})
    assert "scadut" in expiries(expired, today)[0].message.lower()


def test_empty_sheet_no_findings_no_error() -> None:
    empty = Sheet()
    assert career_gaps(empty) == [] and date_mismatches(empty, []) == [] and expiries(empty, date.today()) == []


def test_rerun_does_not_duplicate(db: Session) -> None:
    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name="Gap",  # type: ignore[union-attr]
                      sheet={"work": [{"name": "A", "startDate": "2019-01", "endDate": "2020-01"},
                                      {"name": "B", "startDate": "2021-01"}]})
    db.add(profile)
    db.commit()
    run_checks(db, profile, use_ai=False)
    run_checks(db, profile, use_ai=False)
    assert len(db.exec(select(Finding).where(Finding.profile_id == profile.id)).all()) == 1
