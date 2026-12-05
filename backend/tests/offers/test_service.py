"""Confronto offerte (spec Confronto offerte §2, §3, §5): precompilazione, netto, minimi, migliore per riga."""

import uuid
from datetime import date

import pytest
from sqlmodel import Session, select

from searchjob.applications.models import Application
from searchjob.jobs.models import Job
from searchjob.jobs.salary import net_monthly
from searchjob.models import User
from searchjob.offers.service import compare, prefill, update_offer
from searchjob.profiles.models import Profile

TODAY = date(2026, 11, 10)


@pytest.fixture
def profile(db: Session) -> Profile:
    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name=f"Offerte {uuid.uuid4().hex[:12]}")  # type: ignore[union-attr]
    db.add(p)
    db.commit()
    return p


def _offer(db: Session, profile: Profile, **data: object) -> Application:
    job = Job(profile_id=profile.id, source="manuale", data={"title": "Magazziniere", "company": "Ditta Finta",
                                                              "comune": "Bergamo", **data})
    db.add(job)
    db.commit()
    app = Application(profile_id=profile.id, job_id=job.id, status="offerta")
    db.add(app)
    db.commit()
    return app


def test_prefill_from_ad_with_origin(db: Session, profile: Profile) -> None:
    app = _offer(db, profile, salary_min=26000, salary_max=27000, salary_unit="ral", contract="tempo indeterminato",
                 description="CCNL Commercio terziario, livello 4")
    offer = prefill(db, app)
    assert offer.ral == 27000 and offer.contratto == "tempo indeterminato"
    assert offer.origine["ral"] == "annuncio" and offer.origine["contratto"] == "annuncio"
    offer = update_offer(db, app, {"ral": 28000, "prova_giorni": 60})
    assert offer.origine["ral"] == "manuale" and offer.origine["prova_giorni"] == "manuale"
    assert prefill(db, app).ral == 28000  # la precompilazione non sovrascrive le correzioni


def test_compare_net_best_and_expired(db: Session, profile: Profile) -> None:
    a = _offer(db, profile, salary_min=27000, salary_unit="ral")
    b = _offer(db, profile, salary_min=24000, salary_unit="ral")
    update_offer(db, a, {"prova_giorni": 60, "scadenza_risposta": "2026-11-05"})
    update_offer(db, b, {"prova_giorni": 30, "benefit": [{"nome": "Buoni pasto", "valore_mese": 160}]})
    cmp = compare(db, profile, [a.id, b.id], today=TODAY)
    col_a, col_b = cmp.columns
    assert col_a.net_month == pytest.approx(net_monthly(27000, comune="Bergamo").value, abs=0.01)  # type: ignore[union-attr]
    assert col_a.net_year == pytest.approx(col_a.net_month * 13, abs=0.1)  # type: ignore[operator]
    assert cmp.best["net_month"] == a.id and cmp.best["prova_giorni"] == b.id and cmp.best["welfare"] == b.id
    assert col_a.expired and not col_b.expired


def test_missing_ral_unknown_ccnl_and_part_time(db: Session, profile: Profile) -> None:
    empty = _offer(db, profile)
    part = _offer(db, profile, salary_min=15000, salary_unit="ral", schedule="part-time 20 ore",
                  description="CCNL Commercio terziario, livello 4")
    cols = {c.application_id: c for c in compare(db, profile, [empty.id, part.id], today=TODAY).columns}
    assert cols[empty.id].net_month is None and cols[empty.id].ccnl == "CCNL non indicato"
    assert cols[part.id].ccnl_status is None  # part-time: minimi non confrontati


def test_only_own_offers(db: Session, profile: Profile) -> None:
    owner = db.exec(select(User)).first()
    other = Profile(owner_id=owner.id, name="Altro")  # type: ignore[union-attr]
    db.add(other)
    db.commit()
    app = _offer(db, other, salary_min=20000, salary_unit="ral")
    with pytest.raises(LookupError):
        compare(db, profile, [app.id], today=TODAY)
    not_offer = _offer(db, profile)
    not_offer.status = "inviata"
    db.add(not_offer)
    db.commit()
    with pytest.raises(LookupError):
        compare(db, profile, [not_offer.id], today=TODAY)
