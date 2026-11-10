"""Lettera di presentazione nel profilo (spec Fase 9 §5): generale e aggiornata da sola con un tetto di spesa,
mai sopra una lettera modificata a mano; «Adatta a un annuncio» la salva a parte."""

import json
from datetime import UTC, datetime

import pytest
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.models import AiCall, ProviderConnection
from searchjob.applications import profile_letter as pl
from searchjob.core.config import settings
from searchjob.jobs.models import Job
from searchjob.models import User
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider

API = settings.API_V1_STR
SHEET = {"basics": {"name": "Marco Bianchi"}, "work": [{"name": "Logistica Nord", "position": "Carrellista"}]}
LETTER = json.dumps({"paragraphs": ["Gentili responsabili,", "lavoro come carrellista presso Logistica Nord."]})


@pytest.fixture()
def profile(db: Session, monkeypatch: pytest.MonkeyPatch) -> Profile:
    for table in (ProviderConnection, AiCall, pl.ProfileLetter):
        db.exec(delete(table))  # type: ignore[call-overload]
    owner = db.exec(select(User).where(User.is_superuser)).first()
    p = Profile(owner_id=owner.id, name="Lettera", sheet=SHEET)  # type: ignore[union-attr]
    db.add_all([p, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    db.refresh(p)
    monkeypatch.setattr(runner, "provider_factory", lambda conn: FakeProvider([LETTER] * 5))
    return p


def _refresh(profile: Profile) -> dict:
    return pl.run_refresh({"profile_id": str(profile.id)})


def test_new_data_generates_the_general_letter_as_automatic_spending(db: Session, profile: Profile) -> None:
    assert _refresh(profile) == {"lettera": "generata"}
    state = pl.letter_status(db, profile)
    assert "carrellista" in state["letter"].text and state["outdated"] is False
    assert db.exec(select(AiCall)).all() and all(c.auto for c in db.exec(select(AiCall)).all())
    assert _refresh(profile) == {"skipped": "già aggiornata"}


def test_letter_edited_by_hand_is_never_overwritten(db: Session, profile: Profile) -> None:
    _refresh(profile)
    pl.save_text(db, profile, "La mia lettera scritta a mano.")
    profile.sheet = {**SHEET, "skills": [{"name": "Muletto"}]}
    db.add(profile)
    db.commit()
    assert _refresh(profile) == {"skipped": "modificata a mano"}
    state = pl.letter_status(db, profile)
    assert state["letter"].text == "La mia lettera scritta a mano." and state["outdated"] is True


def test_monthly_cap_stops_automatic_letters(db: Session, profile: Profile) -> None:
    db.add(AiCall(role="copywriter", model="x", cost_eur=2.5, auto=True, created_at=datetime.now(UTC)))
    db.commit()
    assert _refresh(profile) == {"skipped": "tetto di spesa automatica raggiunto"}
    assert pl.letter_status(db, profile)["cap_reached"] is True


def test_empty_profile_gets_no_letter(db: Session, profile: Profile) -> None:
    profile.sheet = {}
    db.add(profile)
    db.commit()
    assert _refresh(profile) == {"skipped": "profilo senza dati"}


def test_api_generate_edit_and_adapt(client, superuser_token_headers, db: Session, profile: Profile) -> None:  # type: ignore[no-untyped-def]
    h = superuser_token_headers
    r = client.post(f"{API}/profiles/{profile.id}/letter/generate", headers=h)
    assert r.status_code == 200 and "Logistica Nord" in r.json()["text"]
    calls = db.exec(select(AiCall)).all()
    assert calls and not any(c.auto for c in calls)  # al clic: non conta nel tetto automatico
    r = client.put(f"{API}/profiles/{profile.id}/letter", json={"text": "Testo mio."}, headers=h)
    assert r.json()["edited"] is True
    job = Job(profile_id=profile.id, data={"title": "Carrellista", "company": "Ditta Finta"}, status="pronto")
    db.add(job)
    db.commit()
    r = client.post(f"{API}/profiles/{profile.id}/letter/adapt", json={"job_id": str(job.id)}, headers=h)
    assert r.status_code == 200 and r.json()["kind"] == "annuncio"
    state = client.get(f"{API}/profiles/{profile.id}/letter", headers=h).json()
    assert state["letter"]["text"] == "Testo mio." and [a["job_id"] for a in state["adapted"]] == [str(job.id)]
    pdf = client.get(f"{API}/letters/{state['letter']['id']}/pdf", headers=h)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")


def test_generate_refused_on_an_empty_profile(client, superuser_token_headers, db: Session,  # type: ignore[no-untyped-def]
                                              profile: Profile) -> None:
    profile.sheet = {}
    db.add(profile)
    db.commit()
    r = client.post(f"{API}/profiles/{profile.id}/letter/generate", headers=superuser_token_headers)
    assert r.status_code == 409 and "Carica un documento" in r.json()["detail"]
    assert db.exec(select(AiCall)).all() == []  # nessuna spesa per una lettera senza fatti
