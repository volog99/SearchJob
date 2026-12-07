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


def test_sentences_are_counted_not_paragraphs(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    _fake(monkeypatch, ["Mi interessa. Il magazzino.", "Mi interessa il magazzino. Il vostro magazzino."])
    assert isinstance(open_answer(db, profile, QUESTION, LETTER), Missing)
