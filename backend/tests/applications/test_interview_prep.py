import json
import uuid
from typing import Any

import pytest
from sqlmodel import Session, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.applications.interview import prepare_interview
from searchjob.applications.models import Application
from searchjob.core.config import settings
from searchjob.jobs.models import Job
from searchjob.models import User
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider

API = settings.API_V1_STR
SHEET = {"basics": {"name": "Lucia Verdi"}, "patenti": [{"categorie": ["B"]}],
         "work": [{"name": "Logistica Finta", "position": "Magazziniere", "startDate": "2022-01-01"}]}
ANSWER = {"azienda": {"cosa_fa": None},
          "domande": [{"domanda": "Perché questo lavoro?", "perche": "motivazione",
                       "traccia": "Ho lavorato come magazziniere in Logistica Finta."},
                      {"domanda": "Hai la patente C?", "perche": "requisito",
                       "traccia": "Sì, ho la patente C e 10 anni di esperienza."}],
          "punti_forti": ["Esperienza in magazzino"], "lacune": ["Patentino muletto"]}


@pytest.fixture()
def env(db: Session, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name="Coach", sheet=SHEET)  # type: ignore[union-attr]
    db.add_all([profile, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    job = Job(profile_id=profile.id, data={"title": "Carrellista", "company": "Acme Finta",
                                           "requirements": ["patente C", "patentino muletto"]})
    db.add(job)
    db.commit()
    app = Application(profile_id=profile.id, job_id=job.id, status="colloquio")
    db.add(app)
    db.commit()
    fake = FakeProvider([json.dumps(ANSWER)] * 3)
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    return {"db": db, "profile": profile, "app": app, "fake": fake}


def test_prep_uses_only_posting_and_sheet(env: dict[str, Any]) -> None:
    prep = prepare_interview(env["db"], env["profile"], env["app"])
    tracce = [d.get("traccia") for d in prep.data["domande"]]
    assert tracce[0] and tracce[1] is None  # la traccia con patente C e anni inventati è tolta, non corretta
    assert prep.data["lacune"] == ["Patentino muletto"] and prep.data["azienda"]["fonte"] == "annuncio"


def test_prep_generated_once_and_regenerable(env: dict[str, Any]) -> None:
    db, profile, app, fake = env["db"], env["profile"], env["app"], env["fake"]
    first = prepare_interview(db, profile, app)
    again = prepare_interview(db, profile, app)
    assert again.created_at == first.created_at and len(fake.calls) == 1
    fresh = prepare_interview(db, profile, app, regenerate=True)
    assert len(fake.calls) == 2 and fresh.application_id == app.id


def test_empty_sheet_no_crash(env: dict[str, Any]) -> None:
    db, profile, app = env["db"], env["profile"], env["app"]
    profile.sheet = {}
    db.add(profile)
    db.commit()
    prep = prepare_interview(db, profile, app, regenerate=True)
    assert all(d.get("traccia") is None for d in prep.data["domande"])  # nessun fatto: nessuna traccia


def test_prep_api(client, superuser_token_headers, db: Session, monkeypatch: pytest.MonkeyPatch) -> None:  # type: ignore[no-untyped-def]
    from sqlmodel import delete

    from searchjob.core import tasks

    db.exec(delete(tasks.Task))  # type: ignore[call-overload]  # solo il task di questo test
    db.commit()
    h = superuser_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": f"Coach API {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    job = Job(profile_id=uuid.UUID(pid), data={"title": "Operaio"})
    db.add(job)
    db.commit()
    app = Application(profile_id=uuid.UUID(pid), job_id=job.id, status="colloquio")
    db.add_all([app, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    monkeypatch.setattr(runner, "provider_factory", lambda conn: FakeProvider([json.dumps(ANSWER)] * 3))
    assert client.get(f"{API}/applications/{app.id}/interview/prep", headers=h).json() is None
    task = client.post(f"{API}/applications/{app.id}/interview/prep", headers=h).json()
    assert task["kind"] == "interview.prep"
    tasks.run_pending(ignore_schedule=True)
    got = client.get(f"{API}/applications/{app.id}/interview/prep", headers=h).json()
    assert got["data"]["lacune"] == ["Patentino muletto"]


def test_strengths_and_company_never_invented(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    db, profile, app = env["db"], env["profile"], env["app"]
    job = db.get(Job, app.job_id)
    job.data = {**job.data, "description": "Acme Finta è un'azienda di logistica che opera in Lombardia."}  # type: ignore[union-attr]
    db.add(job)
    db.commit()
    answer = {**ANSWER, "punti_forti": ["Esperienza in magazzino", "Patente C e 10 anni di esperienza"],
              "azienda": {"cosa_fa": "Azienda di logistica che opera in Lombardia"}}
    invented = {**answer, "azienda": {"cosa_fa": "Leader mondiale con 5000 dipendenti e sedi in Asia"}}
    fake = FakeProvider([json.dumps(answer), json.dumps(invented), json.dumps(answer)])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    prep = prepare_interview(db, profile, app, regenerate=True)
    assert prep.data["punti_forti"] == ["Esperienza in magazzino"]
    assert prep.data["azienda"]["cosa_fa"] == "Azienda di logistica che opera in Lombardia"
    assert prepare_interview(db, profile, app, regenerate=True).data["azienda"]["cosa_fa"] is None
    profile.sheet = {}
    db.add(profile)
    db.commit()
    assert prepare_interview(db, profile, app, regenerate=True).data["punti_forti"] == []  # nessun fatto


def test_confirmed_ats_skills_passed_to_coach(env: dict[str, Any]) -> None:
    db, profile = env["db"], env["profile"]
    profile.cv_settings = {"confirmed": ["sap"]}
    db.add(profile)
    db.commit()
    prepare_interview(db, profile, env["app"])
    sent = json.loads(env["fake"].calls[0]["messages"][0]["content"])
    assert sent["da_dimostrare"] == ["sap"]


def test_posting_cleaned_before_ai(env: dict[str, Any]) -> None:
    """Titolo, requisiti e descrizione arrivano al Coach ripuliti (analisi S2, S8)."""
    from tests.fakes.hostile import HOSTILE, leaks

    job = env["db"].get(Job, env["app"].job_id)
    job.data = {"title": "Carrellista​", "company": "Acme Finta", "requirements": [HOSTILE], "description": HOSTILE}
    env["db"].add(job)
    env["db"].commit()
    prepare_interview(env["db"], env["profile"], env["app"])
    assert env["fake"].calls and leaks(env["fake"].calls) == []
