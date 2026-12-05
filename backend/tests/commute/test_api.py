"""Route del tragitto (spec Tragitto reale §3, §6): proprietà del profilo, remoto, comune mancante, elenco."""

import uuid

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, delete, select

from searchjob.applications.models import Application
from searchjob.commute import routing
from searchjob.commute.models import RouteCache
from searchjob.core.config import settings
from searchjob.jobs.models import Job

API = settings.API_V1_STR


def _job(db: Session, profile_id: str, **data: object) -> Job:
    import uuid

    job = Job(profile_id=uuid.UUID(profile_id), source="manuale", data=data)
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def test_commute_route(client: TestClient, superuser_token_headers: dict[str, str],
                       normal_user_token_headers: dict[str, str], db: Session) -> None:
    h = superuser_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": f"Tragitto {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    office = _job(db, pid, title="Magazziniere", comune="Bergamo", salary_min=27000, salary_unit="ral")
    remote = _job(db, pid, title="Assistenza clienti full remote", comune="Milano")
    url = f"{API}/profiles/{pid}/jobs/{office.id}/commute"
    out = client.get(url, headers=h).json()
    assert out["minutes"] is None and "comune" in out["reason"].lower() and out["net"] > 0  # comune mancante
    client.put(f"{API}/profiles/{pid}/preferences", json={"zone": "Milano", "commute_mode": "bici"}, headers=h)
    saved = client.get(url, headers=h).json()  # la lettura non calcola: lo fa il POST
    assert saved["pending"] and saved["minutes"] is None
    out = client.post(url, headers=h).json()  # routing spento nei test: stima, mai un numero dal nulla
    assert out["estimate"] and out["minutes"] > 0 and out["monthly_cost"] == 0 and out["real_net"] == out["net"]
    assert client.get(f"{API}/profiles/{pid}/jobs/{remote.id}/commute", headers=h).json()["remote"] is True
    assert client.get(url, headers=normal_user_token_headers).status_code == 404
    assert client.post(url, headers=normal_user_token_headers).status_code == 404
    listed = {j["job"]["id"]: j["commute_minutes"] for j in client.get(f"{API}/profiles/{pid}/jobs", headers=h).json()}
    assert listed[str(remote.id)] == 0 and listed[str(office.id)] is None  # stima non salvata in cache


def test_post_computes_and_saves_then_get_reads(
    client: TestClient, superuser_token_headers: dict[str, str], normal_user_token_headers: dict[str, str],
    db: Session, monkeypatch: pytest.MonkeyPatch,
) -> None:
    answer = {"routes": [{"distance": 54_000, "duration": 2900}]}
    monkeypatch.setattr(settings, "ROUTING_ENABLED", True)  # server dei percorsi finto
    monkeypatch.setattr(routing, "sleep", lambda _s: None)
    monkeypatch.setattr(routing, "make_client", lambda: httpx.Client(
        transport=httpx.MockTransport(lambda _r: httpx.Response(200, json=answer))))
    h = superuser_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": f"Calcolo {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    client.put(f"{API}/profiles/{pid}/preferences", json={"zone": "Milano", "commute_mode": "auto"}, headers=h)
    job = _job(db, pid, title="Magazziniere", comune="Bergamo")
    app = Application(profile_id=uuid.UUID(pid), job_id=job.id, status="offerta")
    db.add(app)
    db.commit()
    single = f"{API}/profiles/{pid}/jobs/{job.id}/commute"
    compare = f"{API}/profiles/{pid}/offers/compare"
    params = {"ids": [str(app.id)]}
    for url, query, commute in ((single, {}, lambda body: body),
                                (compare, params, lambda body: body["columns"][0]["commute"])):
        db.exec(delete(RouteCache))  # type: ignore[call-overload]
        db.commit()
        assert commute(client.get(url, params=query, headers=h).json())["pending"] is True
        assert db.exec(select(RouteCache)).all() == []
        assert commute(client.post(url, params=query, headers=h).json())["minutes"] == 48
        assert len(db.exec(select(RouteCache)).all()) == 1
        after = commute(client.get(url, params=query, headers=h).json())
        assert (after["minutes"], after["pending"]) == (48, False)
    for method in (client.get, client.post):
        assert method(compare, params=params, headers=normal_user_token_headers).status_code == 404
    db.exec(delete(RouteCache))  # type: ignore[call-overload]
    db.commit()
