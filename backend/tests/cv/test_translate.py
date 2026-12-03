import json
import uuid

import pytest
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.cv.fidelity import FidelityError
from searchjob.cv.models import CvTranslation
from searchjob.cv.translate import is_english, translate_sheet
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.profiles.sheet import Sheet
from tests.fakes.fake_provider import FakeProvider

SHEET = {"basics": {"name": "Mario Finto", "label": "Magazziniere",
                    "summary": "Magazziniere con 8 anni di esperienza."},
         "work": [{"name": "Ditta Finta", "position": "Magazziniere", "startDate": "2016-01", "endDate": "2024-06",
                   "highlights": ["Gestivo 300 spedizioni al giorno dal 2018"]}],
         "education": [{"institution": "ITIS Finto", "studyType": "Diploma di perito industriale"}],
         "skills": [{"name": "Gestione magazzino"}]}


def _answer(highlight: str = "Handled 300 shipments a day since 2018", study: str = "technical high school diploma"):
    return {"label": "Warehouse worker", "summary": "Warehouse worker with 8 years of experience.",
            "skills_order": ["Warehouse management"], "highlights": {"0": [highlight]},
            "traduzione": {"work": [{"position": "Warehouse worker"}], "education": [{"studyType": study}],
                           "skills": ["Warehouse management"]}}


@pytest.fixture
def profile(db: Session) -> Profile:
    db.exec(delete(CvTranslation))  # type: ignore[call-overload]  # cache condivisa tra i test (regola 37)
    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name=f"Tr {uuid.uuid4().hex[:12]}", sheet=SHEET)
    db.add_all([p, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    return p


def _fake(monkeypatch: pytest.MonkeyPatch, *answers: dict) -> FakeProvider:
    fake = FakeProvider([json.dumps(a) for a in answers])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    return fake


def test_translation_keeps_italian_title_and_is_cached(db: Session, profile: Profile,
                                                       monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _fake(monkeypatch, _answer(), {"findings": []})
    sheet = Sheet.model_validate(SHEET)
    english = translate_sheet(db, profile, sheet)
    assert english.work[0].position == "Warehouse worker"
    assert english.education[0].studyType == "Diploma di perito industriale (technical high school diploma)"
    assert english.work[0].startDate == "2016-01"  # date copiate, mai tradotte
    assert len(fake.calls) == 2  # traduzione + confronto del Revisore
    sent = fake.calls[0]["messages"][-1]["content"]
    assert "Mario Finto" not in sent  # testo pseudonimizzato
    again = translate_sheet(db, profile, sheet)
    assert again == english and len(fake.calls) == 2  # cache: zero chiamate


def test_different_date_blocks(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    _fake(monkeypatch, _answer(highlight="Handled 300 shipments a day since 2019"))
    with pytest.raises(FidelityError) as exc:
        translate_sheet(db, profile, Sheet.model_validate(SHEET))
    assert "2018" in str(exc.value.violations)


def test_reviewer_difference_blocks(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    _fake(monkeypatch, _answer(), {"findings": [{"kind": "traduzione_diversa", "message": "ruolo cambiato"}]})
    with pytest.raises(FidelityError):
        translate_sheet(db, profile, Sheet.model_validate(SHEET))


def test_language_detection() -> None:
    assert is_english("We are looking for a warehouse operator with experience in the logistics of our company")
    assert not is_english("Cerchiamo un magazziniere con esperienza nella logistica della nostra azienda")
    assert not is_english("")


def test_italian_with_prepositions_is_not_english() -> None:
    assert not is_english("Cerchiamo magazziniere a Milano, in zona Lambrate. Turni in orario a giornata, "
                          "contratto a tempo determinato in somministrazione")


def test_extra_highlight_blocks(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    answer = _answer()
    answer["highlights"]["0"].append("Managed 12 people")  # punto inventato in più
    _fake(monkeypatch, answer, {"findings": []})
    with pytest.raises(FidelityError):
        translate_sheet(db, profile, Sheet.model_validate(SHEET))


def test_changed_number_in_skill_blocks(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    answer = _answer()
    answer["traduzione"]["skills"] = ["Warehouse management (10 years)"]
    _fake(monkeypatch, answer, {"findings": []})
    with pytest.raises(FidelityError):
        translate_sheet(db, profile, Sheet.model_validate(SHEET))


def test_empty_summary_stays_empty(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    _fake(monkeypatch, _answer(), {"findings": []})
    sheet = Sheet.model_validate({**SHEET, "basics": {"name": "Mario Finto"}})
    english = translate_sheet(db, profile, sheet)
    assert not english.basics.summary and not english.basics.label  # l'AI non scrive ciò che non c'è
