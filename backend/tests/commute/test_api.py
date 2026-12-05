"""Route del tragitto (spec Tragitto reale §3, §6): proprietà del profilo, remoto, comune mancante, elenco."""

import uuid

from fastapi.testclient import TestClient
from sqlmodel import Session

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
