"""Revisione di LinkedIn (spec connettori e carriera §2.4): proposte per i ruoli cercati, solo fatti del profilo."""

import json
import uuid

import pytest
from sqlmodel import Session, delete, select

from searchjob.agent_errors.models import AgentError
from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.models import User
from searchjob.profiles.linkedin_review import (
    LinkedInIn,
    NothingToReview,
    review,
    target_roles,
)
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider

SHEET = {"basics": {"name": "Mario Finto", "email": "mario.finto@example.com", "label": "Magazziniere"},
         "work": [{"name": "Ditta Finta", "position": "Magazziniere", "startDate": "2018-01",
                   "highlights": ["Gestivo 300 spedizioni al giorno con il muletto"]}],
         "skills": [{"name": "Patentino muletto"}, {"name": "Gestione scorte"}]}
PREFS = {"roles_wanted": ["Carrellista", "Addetto spedizioni", "Magazziniere", "Autista"]}


@pytest.fixture(autouse=True)
def _clean_registry(db: Session) -> None:
    """Il registro degli errori AI è del database di sessione: un altro file (es. i percorsi verso il cloud, che
    fanno girare ogni ruolo con risposte finte non valide) vi lascia righe dello stesso ruolo."""
    db.exec(delete(AgentError).where(AgentError.role == "revisore_linkedin"))  # type: ignore[call-overload]
    db.commit()


@pytest.fixture
def owner(db: Session) -> User:
    user = db.exec(select(User)).first()
    assert user is not None
    return user


def _profile(db: Session, owner: User, sheet: dict | None, prefs: dict | None = None) -> Profile:
    p = Profile(owner_id=owner.id, name=f"LinkedIn {uuid.uuid4().hex[:12]}", sheet=sheet, preferences=prefs)
    db.add_all([p, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    return p


def _fake(monkeypatch: pytest.MonkeyPatch, answer: dict) -> FakeProvider:
    fake = FakeProvider([json.dumps(answer)])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    return fake


def _proposal(**kw: object) -> dict:
    return {"ruolo": "Carrellista", "titolo": "Carrellista | Magazziniere con patentino muletto",
            "informazioni": "Lavoro dal 2018 in magazzino: 300 spedizioni al giorno con il muletto.",
            "competenze": ["Patentino muletto", "Gestione scorte"], **kw}


def test_proposals_for_wanted_roles_and_nothing_personal_to_the_cloud(db: Session, owner: User,
                                                                        monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _fake(monkeypatch, {"proposte": [_proposal()]})
    pasted = LinkedInIn(titolo="Magazziniere", informazioni="Scrivimi a mario.finto@example.com",
                        competenze=["Logistica"])
    out = review(db, _profile(db, owner, SHEET, PREFS), pasted)
    assert out.ruoli == ["Carrellista", "Addetto spedizioni", "Magazziniere"]  # al massimo 3 ruoli
    [p] = out.proposte
    assert p.titolo.startswith("Carrellista") and "300 spedizioni" in p.informazioni
    assert p.competenze == ["Patentino muletto", "Gestione scorte"] and out.tolti == []
    sent = json.dumps(fake.calls[0]["messages"], ensure_ascii=False)
    assert "mario.finto@example.com" not in sent and "Mario Finto" not in sent
    assert "Carrellista" in sent and "Logistica" in sent  # ruoli e testo incollato arrivano (pseudonimizzati)


def test_invented_facts_are_removed_and_explained(db: Session, owner: User, monkeypatch: pytest.MonkeyPatch) -> None:
    db.exec(delete(AgentError).where(AgentError.role == "revisore_linkedin"))  # type: ignore[call-overload]
    profile = _profile(db, owner, SHEET, PREFS)  # (sopra: gli errori lasciati da altri file nello stesso database)
    _fake(monkeypatch, {"proposte": [
        _proposal(titolo="Carrellista con patente C e CQC", informazioni="Gestivo 500 spedizioni al giorno.",
                  competenze=["Patentino muletto", "SAP"]),
        _proposal(ruolo="Addetto spedizioni", titolo="", informazioni="10 anni di esperienza", competenze=["SAP"])]})
    out = review(db, profile, LinkedInIn())
    [p] = out.proposte  # la seconda resta vuota: non si mostra
    assert p.titolo == "" and p.informazioni == "" and p.competenze == ["Patentino muletto"]
    joined = " ".join(out.tolti)
    assert "Patente C" in joined and "500" in joined and "SAP" in joined and "anni" in joined
    errors = db.exec(select(AgentError).where(AgentError.role == "revisore_linkedin")).all()
    assert [e.kind for e in errors] == ["bozza_non_fedele"]


def test_invented_company_or_role_never_passes_as_fact(db: Session, owner: User,
                                                       monkeypatch: pytest.MonkeyPatch) -> None:
    sheet = {**SHEET, "basics": {**SHEET["basics"], "location": {"city": "Bergamo"}}}  # il comune è un fatto noto
    profile = _profile(db, owner, sheet, PREFS)
    _fake(monkeypatch, {"proposte": [
        _proposal(informazioni="In Ditta Finta ho lavorato come magazziniere a Bergamo. Ho lavorato anche per Amazon Italia."),
        _proposal(ruolo="Addetto spedizioni", titolo="Addetto spedizioni | Magazziniere",
                  informazioni="Ho lavorato come capo reparto per anni. Cerco lavoro come addetto spedizioni.")]})
    first, second = review(db, profile, LinkedInIn()).proposte
    assert first.informazioni and first.da_verificare == ["Amazon Italia"]  # mostrato come «da verificare»
    assert second.informazioni == "" and second.titolo  # mansione inventata: il testo si toglie


def test_skills_match_whole_words_of_skills_work_and_education(db: Session, owner: User,
                                                              monkeypatch: pytest.MonkeyPatch) -> None:
    sheet = {**SHEET, "skills": [{"name": "Patentino muletto", "level": "Buono"}, {"name": "Google Sheets"}]}
    _fake(monkeypatch, {"proposte": [_proposal(competenze=["Go", "level", "name", "Google Sheets", "muletto"])]})
    out = review(db, _profile(db, owner, sheet, PREFS), LinkedInIn())
    assert out.proposte[0].competenze == ["Google Sheets", "muletto"]
    assert "«Go»" in " ".join(out.tolti) and "«level»" in " ".join(out.tolti)


@pytest.mark.parametrize(("sheet", "prefs", "what"), [
    (None, None, "professione"),
    ({}, {}, "professione"),
    ({"basics": {"label": "Magazziniere"}}, None, "esperienza"),  # c'è il ruolo, ma nessun fatto da usare
])
def test_empty_profile_explains_and_spends_nothing(db: Session, owner: User, monkeypatch: pytest.MonkeyPatch,
                                                   sheet: dict | None, prefs: dict | None, what: str) -> None:
    fake = _fake(monkeypatch, {})
    with pytest.raises(NothingToReview, match=what):
        review(db, _profile(db, owner, sheet, prefs), LinkedInIn())
    assert fake.calls == []


def test_target_roles_fall_back_to_title_then_last_position() -> None:
    class P:
        sheet = {"work": [{"name": "Ditta", "position": "Mulettista"}]}
        preferences = None

    assert target_roles(P()) == ["Mulettista"]
    P.sheet = {"basics": {"label": "Cuoco"}, "work": [{"name": "Ditta", "position": "Mulettista"}]}
    assert target_roles(P()) == ["Cuoco"]
