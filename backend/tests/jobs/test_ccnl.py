"""CCNL e minimi (spec Annunci affidabili §6.2), regole locali senza token."""

import uuid
from pathlib import Path

import pytest
from sqlmodel import Session, select

from searchjob.jobs import ccnl
from searchjob.jobs.models import JobPosting
from searchjob.jobs.score import score_job
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.settings.models import AppSettings

FIX = Path(__file__).parents[1] / "fixtures" / "ccnl" / "minimi.yaml"


@pytest.fixture(autouse=True)
def _minimi(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ccnl, "MINIMI", FIX)
    ccnl._minimi.cache_clear()


@pytest.mark.parametrize(("text", "code", "level"), [
    ("Contratto CCNL Commercio Confcommercio, 4° livello, full time", "H011", "4"),
    ("Si offre CCNL metalmeccanico industria livello C3", "C011", "C3"),
    ("Assunzione con C.C.N.L. Logistica, trasporto merci e spedizione, livello 5", "I100", "5"),
    ("CCNL Multiservizi, II livello", "K511", "2"),
])
def test_match(text: str, code: str, level: str) -> None:
    m = ccnl.match_ccnl(text)
    assert m is not None and m.code == code and m.level == level


def test_labels() -> None:
    cfg = AppSettings()
    assert [lbl["text"] for lbl in ccnl.ccnl_labels("Magazziniere full time a Bergamo", None, cfg)] == ["CCNL non indicato"]
    unknown = ccnl.ccnl_labels("Applichiamo il CCNL Sicurezza Privata Alfa", None, cfg)
    assert [lbl["text"] for lbl in unknown] == ["CCNL non presente nell'archivio CNEL"] and unknown[0]["malus"] == 0
    below = ccnl.ccnl_labels("CCNL Commercio Confcommercio 4° livello", 20000, cfg)  # minimo 1800 × 14 = 25.200
    assert [(lbl["text"], lbl["malus"]) for lbl in below] == [("⚠ Sotto i minimi contrattuali", 15)]
    assert ccnl.ccnl_labels("CCNL Commercio Confcommercio 4° livello", 26000, cfg) == []
    assert ccnl.ccnl_labels("CCNL Turismo, 3° livello", 10000, cfg) == []  # settore senza minimi: nessun controllo
    assert ccnl.ccnl_labels("CCNL Commercio senza livello", 10000, cfg) == []  # livello assente: nessun controllo


def test_score_uses_ccnl_months_and_malus(db: Session) -> None:
    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name="Ccnl")  # type: ignore[union-attr]
    text = "Addetto vendite, CCNL Commercio Confcommercio 4° livello, RAL 20.000"
    m = score_job(profile, uuid.uuid4(), JobPosting(title="Addetto", description=text, salary_min=20000,
                                                    salary_unit="ral"), ai_fit=80, pros=[], gaps=[], scam_flags=[])
    assert any(lbl["kind"] == "sotto_minimi" for lbl in m.labels)
    net = next(lbl for lbl in m.labels if lbl["kind"] == "netto")
    assert "14 mensilità" in " ".join(net.get("notes", []))


@pytest.mark.parametrize("text", ["CCNL Commercio Confcommercio 4° livello, part-time 20 ore settimanali",
                                  "CCNL Commercio Confcommercio 4° livello, orario 24h/settimana",
                                  "CCNL Commercio Confcommercio 4° livello, Part time verticale",
                                  "CCNL Commercio Confcommercio 4° livello, assunzione a tempo parziale"])
def test_part_time_not_compared_with_full_time_minimum(text: str) -> None:
    from searchjob.settings.models import AppSettings

    assert ccnl.ccnl_labels(text, 13000, AppSettings()) == []


@pytest.mark.parametrize("hours", ["40 ore settimanali", "38h/settimana", "36 ore a settimana"])
def test_full_time_hours_are_compared_with_the_minimum(hours: str) -> None:
    """Falso positivo del part-time (T4): «40 ore settimanali» è un tempo pieno, non toglie il confronto."""
    from searchjob.settings.models import AppSettings

    text = f"CCNL Commercio Confcommercio 4° livello, {hours}"
    assert [lbl["kind"] for lbl in ccnl.ccnl_labels(text, 13000, AppSettings())] == ["sotto_minimi"]
    assert ccnl.minimum_status(text, 13000)[1] == "sotto"
