"""Risposte aperte di motivazione (spec 2026-12-07 §4.5 punto 4): solo i fatti della lettera, con la fedeltà."""

import json

import pytest
from sqlmodel import Session, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.applications import letter
from searchjob.applications.letter import open_answer
from searchjob.models import User
from searchjob.privacy.destination import Data
from searchjob.profiles import Missing, Resolved, usable_in_auto
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider
from tests.fakes.hostile import HOSTILE, leaks

SHEET = {"basics": {"name": "Marco Bianchi", "email": "marco.finto@example.com"}, "patenti": [{"categorie": ["B"]}],
         "work": [{"name": "Logistica Nord", "position": "Carrellista", "startDate": "2022-03"},
                  {"name": "Magazzini Sud", "position": "Magazziniere", "startDate": "2019-01", "endDate": "2022-02"}]}
LETTER = ["Gentili responsabili,", "sono Marco Bianchi.", "Lavoro come carrellista presso Logistica Nord.",
          "Il vostro magazzino mi interessa."]
QUESTION = "Perché vuoi lavorare con noi?"
GOOD = ["Mi interessa il vostro magazzino.", "Lavoro come carrellista presso Logistica Nord."]


@pytest.fixture()
def profile(db: Session) -> Profile:
    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name="R", sheet=SHEET)  # type: ignore[union-attr]
    db.add_all([p, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    return p


def _fake(monkeypatch: pytest.MonkeyPatch, paragraphs: list[str]) -> FakeProvider:
    fake = FakeProvider([json.dumps({"paragraphs": paragraphs})] * 3)
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    return fake


def test_a_faithful_answer_is_usable_and_the_name_is_masked(db: Session, profile: Profile,
                                                           monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _fake(monkeypatch, GOOD)
    got = open_answer(db, profile, QUESTION, LETTER)
    assert isinstance(got, Resolved) and got.source == "lettera" and usable_in_auto(got)
    assert got.text == " ".join(GOOD)
    assert fake.calls and "Marco" not in fake.sent_text()
    assert "Magazzini Sud" not in fake.sent_text()  # solo la lettera, non la scheda


def test_data_is_declared_to_run_role(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict = {}

    def spy(role: str, payload: dict, **kwargs: object) -> dict:
        seen.update(kwargs, role=role)
        return {"paragraphs": GOOD}

    monkeypatch.setattr(letter, "run_role", spy)
    open_answer(db, profile, QUESTION, LETTER)
    assert seen["data"] is Data.PERSONAL_TEXT and seen["role"] == "copywriter"


@pytest.mark.parametrize("paragraphs", [
    ["Mi interessa il vostro magazzino.", "Ho la patente C e 20 anni di esperienza."],  # inventato
    ["Mi interessa il vostro magazzino.", "Ho lavorato come magazziniere presso Magazzini Sud."],  # non è in lettera
    ["Mi interessa.", "Il magazzino.", "Mi interessa il magazzino.", "Il vostro magazzino."],  # troppo lunga
    ["", ""],
])
def test_an_unfaithful_or_long_answer_is_missing(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch,
                                                paragraphs: list[str]) -> None:
    _fake(monkeypatch, paragraphs)
    assert isinstance(open_answer(db, profile, QUESTION, LETTER), Missing)


@pytest.mark.parametrize("question", ["Perché hai lasciato il tuo ultimo lavoro?", "Descrivi la tua esperienza",
                                      "Perché c'è un buco nel tuo CV?", "Hai la patente B?"])
def test_only_motivation_questions_reach_the_ai(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch,
                                               question: str) -> None:
    fake = _fake(monkeypatch, GOOD)
    assert isinstance(open_answer(db, profile, question, LETTER), Missing)
    assert fake.calls == []


def test_without_letter_or_with_empty_profile_nothing_is_written(db: Session, profile: Profile,
                                                                monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _fake(monkeypatch, GOOD)
    assert isinstance(open_answer(db, profile, QUESTION, []), Missing)
    profile.sheet = {}
    assert isinstance(open_answer(db, profile, QUESTION, LETTER), Missing)  # lettera non sostenuta dalla scheda
    assert fake.calls == []


def test_hostile_question_is_cleaned(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _fake(monkeypatch, GOOD)
    open_answer(db, profile, f"{QUESTION} {HOSTILE}", LETTER)
    assert fake.calls and leaks(fake.calls) == []


def test_letter_of_the_copywriter_is_checked_on_its_cited_entries(db: Session, profile: Profile,
                                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    """Con I2 la lettera cita le voci: un fatto citato dalla voce sbagliata non fa da base alla risposta."""
    from searchjob.applications.letter import Letter
    from searchjob.cv import Cited

    _fake(monkeypatch, GOOD)
    good = Letter(LETTER)
    good.cited = (Cited("Gentili responsabili,"), Cited("sono Marco Bianchi.", "basics.name"),
                  Cited("Lavoro come carrellista presso Logistica Nord.", "work[0]"),
                  Cited("Il vostro magazzino mi interessa."))
    assert isinstance(open_answer(db, profile, QUESTION, good), Resolved)
    wrong = Letter(LETTER)
    wrong.cited = (*good.cited[:2], Cited("Lavoro come carrellista presso Logistica Nord.", "work[1]"),
                   good.cited[3])
    assert isinstance(open_answer(db, profile, QUESTION, wrong), Missing)


def test_reference_marks_never_reach_the_form(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    _fake(monkeypatch, ["Mi interessa il vostro magazzino.", "Lavoro come carrellista presso Logistica Nord [[work[0]]]."])
    got = open_answer(db, profile, QUESTION, LETTER)
    assert isinstance(got, Resolved) and "[[" not in got.text and "work[0]" not in got.text


def test_facts_of_the_letter_in_other_words_are_not_beyond() -> None:
    """Falso positivo: lo stesso numero scritto in lettere o in cifre, e il ruolo in minuscolo, restano della lettera."""
    from searchjob.cv import facts_beyond
    from searchjob.profiles import Sheet

    sheet = Sheet.model_validate(SHEET)
    letter_text = "Da tre anni lavoro come carrellista presso Logistica Nord."
    assert not facts_beyond(sheet, "Lavoro da 3 anni come carrellista presso Logistica Nord.", letter_text)
    assert facts_beyond(sheet, "Lavoro da 5 anni come carrellista.", letter_text)
    assert facts_beyond(sheet, "Sono stato magazziniere.", letter_text)
    assert not facts_beyond(Sheet(), "", "")  # profilo e testi vuoti: nessun errore


@pytest.mark.parametrize("answer", ["Sono stato elettricista. Parlo tedesco.", "Sono stato elettricista.",
                                    "Parlo tedesco.", "Ho una laurea in economia.", "Ho il diploma di perito.",
                                    "Ho fatto il cuoco.", "Sono stata cameriera.", "Lavoro anche come operaio."])
def test_roles_languages_and_degrees_outside_the_profile_are_facts(answer: str) -> None:
    """Ruoli, lingue e titoli di studio sono fatti anche se il profilo non li ha (né in maiuscolo): la risposta
    tratta dalla lettera non può aggiungerli. Anche con il profilo vuoto."""
    from searchjob.cv import facts_beyond
    from searchjob.profiles import Sheet

    letter_text = "Da tre anni lavoro come carrellista presso Logistica Nord."
    assert facts_beyond(Sheet.model_validate(SHEET), answer, letter_text)
    assert facts_beyond(Sheet(), answer, letter_text)


def test_roles_languages_and_degrees_of_the_letter_are_not_beyond() -> None:
    """Falso positivo: il ruolo, la lingua e il titolo detti dalla lettera (anche al plurale), e le parole comuni che
    finiscono come un ruolo («mestiere», «settore», «carriera»), non fermano la risposta."""
    from searchjob.cv import facts_beyond
    from searchjob.profiles import Sheet

    letter_text = ("Lavoro come carrellista presso Logistica Nord. Parlo inglese e ho il diploma di perito. "
                   "Il vostro settore mi interessa.")
    for answer in ("Come carrellista lavorerei volentieri nel vostro settore.", "Parlo inglese.",
                   "Con il diploma di perito vorrei crescere nella carriera: è il mio mestiere.",
                   "Conosco bene il lavoro dei carrellisti."):
        assert not facts_beyond(Sheet.model_validate(SHEET), answer, letter_text), answer


def test_sentences_are_counted_not_paragraphs(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    _fake(monkeypatch, ["Mi interessa. Il magazzino.", "Mi interessa il magazzino. Il vostro magazzino."])
    assert isinstance(open_answer(db, profile, QUESTION, LETTER), Missing)
