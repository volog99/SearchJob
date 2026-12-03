import uuid
from pathlib import Path

import pytest
from sqlmodel import Session, select

from searchjob.jobs import esco
from searchjob.jobs.backfill import backfill
from searchjob.jobs.models import Job
from searchjob.jobs.occupation import normalize_title, occupation
from searchjob.jobs.requirements import compare, extract_requirements
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.profiles.sheet import Sheet


@pytest.fixture
def esco_index(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(esco, "ESCO_DIR", Path(__file__).parents[1] / "fixtures" / "esco")
    esco.load_index.cache_clear()
    yield
    esco.load_index.cache_clear()


def test_same_esco_occupation_for_different_titles(esco_index: None) -> None:
    a = occupation("Magazziniere (m/f) - Bergamo")
    b = occupation("ADDETTO AL MAGAZZINO turno notte")
    c = occupation("Operatore di magazzino rif. 12345")
    assert a == b == c and a[0] == "http://data.europa.eu/esco/occupation/finto-1" and a[1] == "magazziniere"


def test_unknown_title_is_normalized(esco_index: None) -> None:
    assert occupation("Sviluppatore Python (m/f/x) - Milano") == (None, "sviluppatore python")
    assert normalize_title("Barista F/M/NB – Sede di Roma rif. AB-123") == "barista"


def _kinds(reqs: list) -> dict[str, dict]:
    return {r["tipo"]: r for r in reqs}


@pytest.mark.parametrize(("text", "tipo", "valore"), [
    ("Richiesta patente B e automunito", "patente", "B"),
    ("Indispensabile patente C+E con CQC", "patente", "CE"),
    ("Requisiti: diploma di scuola superiore", "titolo", "diploma"),
    ("Richiesta laurea magistrale in ingegneria", "titolo", "laurea magistrale"),
    ("Almeno 2 anni di esperienza nel ruolo", "esperienza", "2"),
    ("Necessaria esperienza pregressa nella mansione", "esperienza", "sì"),
    ("Richiesta conoscenza della lingua inglese livello B1", "lingua", "inglese B1"),
    ("Indispensabile attestato HACCP", "abilitazione", "HACCP"),
    ("Richiesto patentino del muletto", "abilitazione", "carrello elevatore"),
    ("Necessaria abilitazione PLE", "abilitazione", "PLE"),
])
def test_one_case_per_rule(text: str, tipo: str, valore: str) -> None:
    reqs, none = extract_requirements(text)
    assert _kinds(reqs)[tipo]["valore"] == valore and _kinds(reqs)[tipo]["obbligatorio"] is True
    assert none is False


def test_mandatory_vs_preferred() -> None:
    reqs, none = extract_requirements("Gradita patente B. Costituisce titolo preferenziale la conoscenza dell'inglese.")
    assert all(r["obbligatorio"] is False for r in reqs) and {r["tipo"] for r in reqs} == {"patente", "lingua"}
    assert none is True  # nessun requisito obbligatorio


@pytest.mark.parametrize("text", ["Nessuna esperienza richiesta, formazione a carico dell'azienda",
                                  "Anche prima esperienza", "Cerchiamo persone anche senza esperienza"])
def test_no_requirements_phrases(text: str) -> None:
    assert extract_requirements(text)[1] is True


@pytest.mark.parametrize("text", ["Offriamo un'esperienza formativa in un ambiente dinamico",
                                  "Gradita la Patente Europea del Computer (ECDL)",
                                  "Brevettato il nostro sistema, la patente del prodotto"])
def test_false_positives(text: str) -> None:
    reqs, _ = extract_requirements(text)
    assert not [r for r in reqs if r["tipo"] in ("esperienza", "patente")]


def test_compare_full_and_empty_profile() -> None:
    full = Sheet.model_validate({"patenti": [{"categorie": ["B"]}],
                                 "work": [{"name": "X", "startDate": "2018-01", "endDate": "2024-01"}],
                                 "languages": [{"language": "Inglese", "fluency": "B2"}]})
    assert compare({"tipo": "patente", "valore": "B"}, full) == "ok"
    assert compare({"tipo": "patente", "valore": "CE"}, full) == "missing"
    assert compare({"tipo": "esperienza", "valore": "2"}, full) == "ok"
    assert compare({"tipo": "esperienza", "valore": "10"}, full) == "missing"
    assert compare({"tipo": "lingua", "valore": "inglese B1"}, full) == "ok"
    empty = Sheet()
    for req in ({"tipo": "patente", "valore": "B"}, {"tipo": "esperienza", "valore": "2"},
                {"tipo": "lingua", "valore": "inglese B1"}):
        assert compare(req, empty) == "unknown"


def test_backfill_idempotent(db: Session, esco_index: None) -> None:
    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name=f"Bf {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    job = Job(profile_id=p.id, data={"title": "Magazziniere", "description": "Richiesta patente B"})
    db.add(job)
    db.commit()
    assert backfill(db) >= 1
    db.refresh(job)
    assert job.occupation_label == "magazziniere" and job.requirements[0]["tipo"] == "patente"
    snapshot = (job.occupation_code, job.occupation_label, list(job.requirements), job.no_requirements)
    assert backfill(db) == 0
    db.refresh(job)
    assert (job.occupation_code, job.occupation_label, list(job.requirements), job.no_requirements) == snapshot


def test_ideal_candidate_is_still_mandatory() -> None:
    reqs, none = extract_requirements("Il candidato ideale è in possesso di diploma e patente B")
    assert all(r["obbligatorio"] for r in reqs) and none is False


def test_preferred_word_of_next_item_does_not_leak() -> None:
    reqs, _ = extract_requirements("Richiesto diploma, gradita conoscenza della lingua inglese")
    assert _kinds(reqs)["titolo"]["obbligatorio"] is True and _kinds(reqs)["lingua"]["obbligatorio"] is False


def test_alternatives_take_the_lowest_level() -> None:
    reqs, _ = extract_requirements("Requisiti: diploma o laurea in materie economiche")
    assert _kinds(reqs)["titolo"]["valore"] == "diploma o laurea"
    sheet = Sheet.model_validate({"education": [{"institution": "ITIS", "studyType": "Diploma di perito"}],
                                  "patenti": [{"categorie": ["B"]}]})
    assert compare({"tipo": "titolo", "valore": "diploma o laurea"}, sheet) == "ok"
    assert compare({"tipo": "patente", "valore": "B o C"}, sheet) == "ok"
    assert compare({"tipo": "titolo", "valore": "laurea o laurea magistrale"}, sheet) == "missing"
