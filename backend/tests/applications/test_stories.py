import json
import uuid

import pytest
from sqlmodel import Session, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.applications.models import Application
from searchjob.applications.stories import (
    NoExperience,
    debrief,
    match_stories,
    propose_stories,
)
from searchjob.jobs.models import Job
from searchjob.models import User
from searchjob.profiles.answers import Answer
from searchjob.profiles.models import Profile
from searchjob.profiles.stories import Story
from tests.fakes.fake_provider import FakeProvider

SHEET = {"work": [{"name": "Ditta Finta", "position": "Magazziniere", "startDate": "2018-01",
                   "highlights": ["Gestivo 300 spedizioni al giorno", "Ho riorganizzato il magazzino"]}],
         "skills": [{"name": "Organizzazione"}, {"name": "Gestione stress"}]}


@pytest.fixture
def owner(db: Session) -> User:
    user = db.exec(select(User)).first()
    assert user is not None
    return user


def _profile(db: Session, owner: User, sheet: dict) -> Profile:
    p = Profile(owner_id=owner.id, name=f"Storie {uuid.uuid4().hex[:12]}", sheet=sheet)
    db.add_all([p, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    return p


def _fake(monkeypatch: pytest.MonkeyPatch, answer: dict) -> FakeProvider:
    fake = FakeProvider([json.dumps(answer)])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    return fake


def test_no_experience_explains_and_spends_nothing(db: Session, owner: User, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _fake(monkeypatch, {})
    with pytest.raises(NoExperience, match="esperienz"):
        propose_stories(db, _profile(db, owner, {}))
    assert fake.calls == []


def test_unconfirmed_fields_stay_empty(db: Session, owner: User, monkeypatch: pytest.MonkeyPatch) -> None:
    profile = _profile(db, owner, SHEET)
    _fake(monkeypatch, {"azienda": {"cosa_fa": None}, "domande": [], "punti_forti": [], "lacune": [], "storie": [
        {"titolo": "Riorganizzazione del magazzino", "esperienza": 0,
         "situazione": "Il magazzino era disordinato", "compito": "Riorganizzarlo",
         "azione": "Ho riorganizzato il magazzino", "risultato": "Tempi di prelievo ridotti del 40%",
         "riflessione": None, "competenze": ["Organizzazione"]}]})
    [story] = propose_stories(db, profile)
    assert story.confermata is False
    assert story.azione == "Ho riorganizzato il magazzino"
    assert story.risultato == ""  # «40%» non è nel profilo: non si inventa, resta da completare
    assert story.riflessione == ""
    assert db.exec(select(Story).where(Story.profile_id == profile.id)).all()


def test_question_matched_to_story() -> None:
    stories = [Story(profile_id=uuid.uuid4(), titolo="Riorganizzazione del magazzino", competenze=["Organizzazione"],
                     azione="Ho riorganizzato il magazzino", confermata=True),
               Story(profile_id=uuid.uuid4(), titolo="Picco di Natale", competenze=["Gestione stress"],
                     situazione="Ordini triplicati a dicembre", confermata=True),
               ]
    stories.insert(0, Story(profile_id=uuid.uuid4(), titolo="Organizzazione del lavoro e gestione stress",
                            competenze=["Organizzazione", "Gestione stress"], confermata=False))  # non confermata
    found = match_stories(["Mi parli di una volta in cui ha gestito lo stress", "Come organizza il lavoro?",
                           "Qual è il suo colore preferito?"], stories)
    assert found == {0: "Picco di Natale", 1: "Riorganizzazione del magazzino"}


def test_debrief_creates_draft_answers(db: Session, owner: User) -> None:
    profile = _profile(db, owner, SHEET)
    job = Job(profile_id=profile.id, data={"title": "Magazziniere"})
    db.add(job)
    db.commit()
    app = Application(profile_id=profile.id, job_id=job.id, channel="email", status="colloquio")
    db.add(app)
    db.commit()
    db.add(Answer(profile_id=profile.id, question="Perché vuole lavorare con noi?",
                  question_norm="perche vuole lavorare con noi", answer="Per crescere"))
    db.commit()
    note = debrief(db, app, {"domande": ["Perché vuole lavorare con noi?", "Usa il gestionale SAP?"],
                             "bene": "Ho raccontato la riorganizzazione", "migliorare": "Più esempi numerici",
                             "storie_usate": ["Riorganizzazione del magazzino"]})
    assert note.application_id == app.id and note.migliorare == "Più esempi numerici"
    drafts = db.exec(select(Answer).where(Answer.profile_id == profile.id, Answer.pending == True)).all()  # noqa: E712
    assert [a.question for a in drafts] == ["Usa il gestionale SAP?"]  # la domanda già nota non si duplica


def test_api_stories_crud_and_no_experience(client, superuser_token_headers: dict[str, str], db: Session) -> None:  # noqa: ANN001
    from searchjob.core.config import settings

    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"ApiSt {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    base = f"{settings.API_V1_STR}/profiles/{p.id}/stories"
    r = client.post(f"{base}/propose", headers=superuser_token_headers)
    assert r.status_code == 422 and "esperienz" in r.json()["detail"]
    r = client.post(base, headers=superuser_token_headers, json={"titolo": "Picco di Natale", "confermata": True})
    story_id = r.json()["id"]
    r = client.put(f"{settings.API_V1_STR}/stories/{story_id}", headers=superuser_token_headers,
                   json={"titolo": "Picco di Natale", "riflessione": "Pianificherei prima", "confermata": True})
    assert r.json()["riflessione"] == "Pianificherei prima"
    assert [s["titolo"] for s in client.get(base, headers=superuser_token_headers).json()] == ["Picco di Natale"]
    assert client.delete(f"{settings.API_V1_STR}/stories/{story_id}", headers=superuser_token_headers).status_code == 200


def test_small_numbers_from_dates_are_not_grounding() -> None:
    from searchjob.applications.stories import _grounded, _sheet_numbers
    from searchjob.profiles.sheet import Sheet

    sheet = Sheet.model_validate({"basics": {"phone": "3201520"},
                                  "work": [{"name": "Ditta", "startDate": "2020-01", "highlights": ["Gestiti 300 ordini"]}]})
    numbers = _sheet_numbers(sheet)
    assert not _grounded(sheet, numbers, "Ho ridotto i tempi del 20%")
    assert _grounded(sheet, numbers, "Ho gestito 300 ordini al giorno")
