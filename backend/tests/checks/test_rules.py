from datetime import date

import pytest
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.catalog import load_catalog
from searchjob.ai.models import AiCall, AiSettings, ProviderConnection, RoleSetting
from searchjob.ai.recommend import recommend
from searchjob.ai.roles import load_role
from searchjob.checks.models import Finding
from searchjob.checks.rules import career_gaps, date_mismatches, expiries, run_checks
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.profiles.sheet import Sheet
from tests.fakes.fake_provider import FakeProvider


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
    assert career_gaps(empty) == [] and date_mismatches(empty, []) == [] and expiries(empty, date(2026, 1, 16)) == []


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


@pytest.fixture()
def quality_level(db: Session):  # type: ignore[no-untyped-def]
    for table in (AiCall, RoleSetting, ProviderConnection, AiSettings):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.add_all([ProviderConnection(kind="api", provider="anthropic", label="cloud"), AiSettings(id=1, level="qualita")])
    db.commit()
    yield
    db.exec(delete(AiSettings))  # type: ignore[call-overload]  (il livello non resta agli altri test)
    db.commit()


@pytest.mark.usefixtures("quality_level")
def test_form_check_uses_economico_level(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeProvider(['{"findings": []}'])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name="Forma",  # type: ignore[union-attr]
                      sheet={"work": [{"name": "A", "startDate": "2019-01"}]})
    db.add(profile)
    db.commit()
    run_checks(db, profile)
    anthropic = [m for m in load_catalog() if m.provider == "anthropic"]
    req = load_role("revisore").requirements
    cheap = recommend(req, anthropic, "economico").best
    assert cheap is not None and cheap.id != recommend(req, anthropic, "qualita").best.id  # type: ignore[union-attr]
    assert [c["model"] for c in fake.calls] == [cheap.id]


@pytest.mark.usefixtures("quality_level")
def test_empty_profile_check_makes_no_ai_call(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeProvider([])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name="Vuoto", sheet={})  # type: ignore[union-attr]
    db.add(profile)
    db.commit()
    assert run_checks(db, profile) == [] and fake.calls == []


def test_form_check_never_sends_identity_documents(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    """Revisore (ruolo automatico): solo documenti analizzati, mai d'identità, nemmeno con la categoria vuota e il
    testo che lo dice, mai nel dubbio; la Salute sì (spec Provider AI liberi §3, §5.2)."""
    from searchjob.documents.models import Document

    fake = FakeProvider(['{"findings": []}'])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name="Riservati",  # type: ignore[union-attr]
                      sheet={"work": [{"name": "A", "startDate": "2019-01"}]})
    db.add(profile)
    db.commit()
    identity_text = "CARTA DI IDENTITA\nCognome Rossi\nC<ITACA00000AA0<<<<<<<<<<<<<<<"
    for n, (cat, text, status, extra) in enumerate((
            ("lavoro", "testo del cv", "analizzato", {}), ("salute", "verbale sanitario", "analizzato", {}),
            ("identita", "carta segreta", "analizzato", {}),
            ("annuncio", "bando di un ente", "analizzato", {}),  # l'allegato di un annuncio non parla dell'utente
            (None, identity_text, "analizzato", {}),  # categoria vuota: decide il testo, riconosciuto sul PC
            (None, "foto sfocata illeggibile", "analizzato", {"read_method": "ocr", "ocr_confidence": 20.0}),
            ("lavoro", "testo in attesa", "da_confermare", {}))):
        db.add(Document(profile_id=profile.id, sha256=f"r{n}", original_name=f"{n}.pdf", storage_path="x",
                        category=cat, text=text, status=status, **extra))
    db.commit()
    run_checks(db, profile)
    sent = str(fake.calls)
    assert "testo del cv" in sent and "verbale sanitario" in sent and "carta segreta" not in sent
    assert "bando di un ente" not in sent and "Rossi" not in sent and "sfocata" not in sent
    assert "testo in attesa" not in sent
