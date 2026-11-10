"""«Rafforza il CV» (spec Fase 11 §F): domande sui punti vaghi, punti nuovi solo con le risposte, «Lo so fare»."""

import json

import pytest
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.models import AiCall, ProviderConnection, RoleSetting
from searchjob.cv.enrich import Answer, add_known_skill, ask_questions, write_points
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.profiles.proposals import Proposal, accept_proposal
from tests.fakes.fake_provider import FakeProvider

SHEET = {"basics": {"name": "Marco Bianchi"},
         "work": [{"name": "Logistica Nord", "position": "Carrellista", "startDate": "2022-03",
                   "highlights": ["Carico e scarico merci"]}]}
QUESTIONS = {"domande": [{"esperienza": "exp_0", "domanda": f"Domanda {i}?", "esempio": "es."} for i in range(7)]
             + [{"esperienza": "exp_9", "domanda": "Di un'esperienza che non c'è?", "esempio": ""}]}
POINTS = {"punti": ["Caricati e scaricati 120 pallet al giorno con carrello frontale",
                    "Gestiti 500 pallet al giorno",
                    "Ottenuto attestato HACCP per alimentaristi",
                    "Carico e scarico merci"]}


def _setup(db: Session, monkeypatch: pytest.MonkeyPatch, answers: list[dict], sheet: dict | None = None):  # type: ignore[no-untyped-def]
    for table in (AiCall, RoleSetting, ProviderConnection, Proposal):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.add(ProviderConnection(kind="api", provider="anthropic", label="cloud"))
    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name="Rafforza", sheet=SHEET if sheet is None else sheet)  # type: ignore[union-attr]
    db.add(profile)
    db.commit()
    db.refresh(profile)
    fake = FakeProvider([json.dumps(a) for a in answers])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    return profile, fake


def test_questions_are_at_most_six_and_only_for_real_experiences(db: Session, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    profile, _ = _setup(db, monkeypatch, [QUESTIONS])
    questions = ask_questions(db, profile)
    assert len(questions) == 6 and {q.esperienza for q in questions} == {"exp_0"}
    assert questions[0].titolo == "Carrellista — Logistica Nord"


def test_no_experiences_no_ai_call(db: Session, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    profile, fake = _setup(db, monkeypatch, [QUESTIONS], sheet={})
    assert ask_questions(db, profile) == [] and fake.calls == []


def test_points_use_only_answers_and_become_proposals(db: Session, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    profile, fake = _setup(db, monkeypatch, [POINTS])
    answers = [Answer(esperienza="exp_0", domanda="Quanti pallet?", risposta="circa 120 pallet al giorno"),
               Answer(esperienza="exp_0", domanda="Con che mezzo?", risposta="carrello frontale")]
    result = write_points(db, profile, answers)
    assert result.discarded == 2  # 500 pallet e l'attestato non vengono dalle risposte né dalla scheda
    [proposal] = result.proposals
    assert proposal.patch["path"] == "work/0" and proposal.status == "in_attesa"
    assert proposal.patch["value"]["highlights"] == ["Carico e scarico merci",
                                                     "Caricati e scaricati 120 pallet al giorno con carrello frontale"]
    sent = json.dumps(fake.calls[0]["messages"])
    assert "120 pallet" in sent
    profile = accept_proposal(db, proposal)
    assert len(profile.sheet["work"][0]["highlights"]) == 2


def test_empty_answers_make_no_ai_call(db: Session, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    profile, fake = _setup(db, monkeypatch, [POINTS])
    result = write_points(db, profile, [Answer(esperienza="exp_0", domanda="?", risposta="  ")])
    assert result.proposals == [] and fake.calls == []


def test_known_skill_added_once_and_remembered(db: Session, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    profile, _ = _setup(db, monkeypatch, [])
    add_known_skill(db, profile, "SAP")
    add_known_skill(db, profile, "sap ")
    db.refresh(profile)
    names = [s["name"] for s in profile.sheet["skills"]]
    assert names == ["SAP"] and profile.sheet["skills"][0]["source"]["manual"] is True
    assert profile.cv_settings["confirmed"] == ["SAP"]
    with pytest.raises(ValueError):
        add_known_skill(db, profile, "   ")
