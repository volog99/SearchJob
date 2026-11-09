"""Requisiti obbligatori e origine dei motivi (spec Annunci affidabili §4), senza token in più."""

import uuid
from typing import Any

import pytest
from sqlmodel import Session, select

from searchjob.jobs.models import JobPosting
from searchjob.jobs.requirements_check import check_requirement
from searchjob.jobs.score import score_job
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.profiles.sheet import Sheet

FULL = Sheet.model_validate({"patenti": [{"categorie": ["B"]}],
                             "education": [{"institution": "ITIS", "studyType": "Diploma di perito industriale"}],
                             "languages": [{"language": "Inglese", "fluency": "B1"}],
                             "certificates": [{"name": "Attestato HACCP"}]})


@pytest.mark.parametrize(("req", "expected"), [
    ({"tipo": "patente", "valore": "B"}, "ok"),
    ({"tipo": "patente", "valore": "C"}, "missing"),
    ({"tipo": "titolo", "valore": "diploma"}, "ok"),
    ({"tipo": "titolo", "valore": "laurea triennale"}, "missing"),
    ({"tipo": "lingua", "valore": "inglese B2"}, "missing"),
    ({"tipo": "lingua", "valore": "inglese A2"}, "ok"),
    ({"tipo": "abilitazione", "valore": "HACCP"}, "ok"),
    ({"tipo": "abilitazione", "valore": "patentino muletto"}, "unknown"),  # non si può escludere
    ({"tipo": "permesso", "valore": "permesso di soggiorno"}, "unknown"),
])
def test_check_requirement(req: dict, expected: str) -> None:
    assert check_requirement(req, FULL) == expected


def test_empty_sheet_is_unknown() -> None:
    empty = Sheet()
    assert {check_requirement({"tipo": t, "valore": v}, empty)
            for t, v in (("patente", "C"), ("titolo", "laurea"), ("lingua", "inglese B2"))} == {"unknown"}


def _profile(db: Session, sheet: dict) -> Any:
    owner = db.exec(select(User)).first()
    return Profile(owner_id=owner.id, name="Req", sheet=sheet)  # type: ignore[union-attr]


def test_missing_mandatory_caps_score(db: Session) -> None:
    profile = _profile(db, {"patenti": [{"categorie": ["B"]}]})
    posting = JobPosting(title="Autista", company="Acme")
    reqs = [{"tipo": "patente", "valore": "C", "obbligatorio": True},
            {"tipo": "lingua", "valore": "inglese B2", "obbligatorio": False}]
    capped = score_job(profile, uuid.uuid4(), posting, ai_fit=100, pros=[], gaps=[], scam_flags=[], requirements=reqs)
    assert capped.score <= 50 and any(lbl["text"] == "✗ Requisito mancante: C" for lbl in capped.labels)
    assert capped.requirements[0]["stato"] == "missing"
    unknown = score_job(_profile(db, {}), uuid.uuid4(), posting, ai_fit=100, pros=[], gaps=[], scam_flags=[],
                        requirements=reqs)
    assert unknown.score > 50 and any(lbl["text"] == "? Da verificare: C" for lbl in unknown.labels)
    old = score_job(profile, uuid.uuid4(), posting, ai_fit=100, pros=[], gaps=[], scam_flags=[])
    assert old.requirements == [] and old.score > 50  # output senza requisiti: come prima


def test_origins_stored(db: Session) -> None:
    profile = _profile(db, {})
    m = score_job(profile, uuid.uuid4(), JobPosting(title="X"), ai_fit=70, pros=["Esperienza in magazzino"],
                  gaps=["Turni notturni"], scam_flags=[], origins={"pros": ["annuncio"], "gaps": ["stima"]})
    assert m.origins == {"pros": ["annuncio"], "gaps": ["stima"]}


def test_soft_bonus_halved_when_reasons_only_estimated(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.jobs import score as score_mod
    monkeypatch.setattr(score_mod, "soft_adjustment", lambda *a, **k: 10)
    profile = _profile(db, {})
    kw: dict[str, Any] = {"ai_fit": 60, "pros": ["Vicino a casa"], "gaps": [], "scam_flags": []}
    explicit = score_job(profile, uuid.uuid4(), JobPosting(title="X"), origins={"pros": ["annuncio"]}, **kw)
    estimated = score_job(profile, uuid.uuid4(), JobPosting(title="X"), origins={"pros": ["stima"]}, **kw)
    assert explicit.score - estimated.score == 5
