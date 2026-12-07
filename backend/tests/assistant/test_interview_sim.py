import json
import uuid
from typing import Any

import pytest
from sqlmodel import Session, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.applications.models import Application
from searchjob.assistant import interview_sim as sim
from searchjob.core.config import settings
from searchjob.jobs.models import Job
from searchjob.models import User
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider

API = settings.API_V1_STR
SHEET = {"basics": {"name": "Lucia Verdi"}, "patenti": [{"categorie": ["B"]}],
         "work": [{"name": "Logistica Finta", "position": "Magazziniere", "startDate": "2022-01-01"}]}


def _q(n: int, model: str | None = "Ho lavorato come magazziniere in Logistica Finta.") -> str:
    return json.dumps({"domanda": f"Domanda {n}?", "fine": False, "giudizio_finale": None,
                       "valutazione": None if n == 1 else {"punti_forti": ["Chiaro"], "da_migliorare": ["Esempi"],
                                                            "risposta_modello": model}})


@pytest.fixture()
def env(client: Any, superuser_token_headers: dict[str, str], db: Session) -> dict[str, Any]:
    h = superuser_token_headers
    pid = uuid.UUID(client.post(f"{API}/profiles/", json={"name": f"Sim {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"])
    profile = db.get(Profile, pid)
    profile.sheet = SHEET  # type: ignore[union-attr]
    db.add_all([profile, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    job = Job(profile_id=pid, data={"title": "Carrellista", "company": "Acme Finta"})
    db.add(job)
    db.commit()
    app = Application(profile_id=pid, job_id=job.id, status="colloquio")
    db.add(app)
    db.commit()
    return {"db": db, "client": client, "h": h, "profile": profile, "app": app}


def _fake(monkeypatch: pytest.MonkeyPatch, items: list[str]) -> FakeProvider:
    fake = FakeProvider(items)
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    return fake


def test_simulation_flow(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    client, h = env["client"], env["h"]
    _fake(monkeypatch, [_q(n) for n in range(1, 9)] + [_q(9)])  # il modello non chiude da solo: chiude il codice
    conv = client.post(f"{API}/applications/{env['app'].id}/simulation", headers=h)
    assert conv.status_code == 200 and conv.json()["kind"] == "simulazione"
    cid = conv.json()["id"]
    first = client.get(f"{API}/conversations/{cid}/messages", headers=h).json()
    assert [m["content"] for m in first] == ["Domanda 1?"]
    for n in range(1, sim.MAX_QUESTIONS + 1):
        r = client.post(f"{API}/conversations/{cid}/answer", json={"text": f"Risposta {n}"}, headers=h)
        assert r.status_code == 200, r.text
    last = r.json()["data"]
    assert last["fine"] is True and last["valutazione"]["punti_forti"] == ["Chiaro"]
    assert client.post(f"{API}/conversations/{cid}/answer", json={"text": "ancora"}, headers=h).status_code == 409


def test_model_answer_never_invented(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    db, profile, app = env["db"], env["profile"], env["app"]
    _fake(monkeypatch, [_q(1), _q(2, "Ho 10 anni di esperienza e la patente C."), _q(3)])
    conv = sim.start_simulation(db, profile, app)
    assert sim.answer(db, profile, conv, "Risposta")["data"]["valutazione"]["risposta_modello"] is None
    profile.sheet = {}
    db.add(profile)
    db.commit()
    assert sim.answer(db, profile, conv, "Altra")["data"]["valutazione"]["risposta_modello"] is None  # scheda vuota


def test_simulation_ownership_and_empty_posting(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch,
                                                normal_user_token_headers: dict[str, str]) -> None:
    db, client = env["db"], env["client"]
    _fake(monkeypatch, [_q(1)] * 3)
    url = f"{API}/applications/{env['app'].id}/simulation"
    assert client.post(url, headers=normal_user_token_headers).status_code == 404
    job = db.get(Job, env["app"].job_id)
    job.data = {}  # type: ignore[union-attr]
    db.add(job)
    db.commit()
    cid = client.post(url, headers=env["h"]).json()["id"]
    assert client.post(f"{API}/conversations/{cid}/answer", json={"text": "x"},
                       headers=normal_user_token_headers).status_code == 404
    chat_cid = client.post(f"{API}/profiles/{env['profile'].id}/conversations", json={}, headers=env["h"]).json()["id"]
    assert client.post(f"{API}/conversations/{chat_cid}/answer", json={"text": "x"}, headers=env["h"]).status_code == 409
    assert db.exec(select(User)).first()


def test_local_data_of_the_posting_never_reach_the_ai(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    """T9: `Job.data["concorso"]` (testo del PDF caricato) e gli allegati restano sul PC."""
    db: Session = env["db"]
    job = db.get(Job, env["app"].job_id)
    job.data = {**job.data, "concorso": {"testo_pdf": "TESTOPDFRISERVATO"},  # type: ignore[union-attr]
                "attachments": [{"name": "ALLEGATORISERVATO.pdf"}]}
    db.add(job)
    db.commit()
    fake = _fake(monkeypatch, [_q(1)])
    env["client"].post(f"{API}/applications/{env['app'].id}/simulation", headers=env["h"])
    sent = fake.sent_text()
    assert "Carrellista" in sent
    assert "TESTOPDFRISERVATO" not in sent and "ALLEGATORISERVATO" not in sent
