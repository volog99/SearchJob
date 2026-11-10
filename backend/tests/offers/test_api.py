"""Route del confronto offerte (spec Confronto offerte §6): proprietà, stato «offerta», modifica, bozza."""

import uuid

from fastapi.testclient import TestClient
from sqlmodel import Session

from searchjob.applications.models import Application
from searchjob.core.config import settings
from searchjob.jobs.models import Job

API = settings.API_V1_STR


def _offer(db: Session, pid: str, status: str = "offerta") -> Application:
    job = Job(profile_id=uuid.UUID(pid), source="manuale", data={"title": "Magazziniere", "comune": "Bergamo"})
    db.add(job)
    db.commit()
    app = Application(profile_id=uuid.UUID(pid), job_id=job.id, status=status)
    db.add(app)
    db.commit()
    return app


def test_offer_routes(client: TestClient, superuser_token_headers: dict[str, str],
                      normal_user_token_headers: dict[str, str], db: Session) -> None:
    h = superuser_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": "Offerte API"}, headers=h).json()["id"]
    a, b, sent = _offer(db, pid), _offer(db, pid), _offer(db, pid, status="inviata")
    saved = client.put(f"{API}/applications/{a.id}/offer", json={"ral": 27000, "prova_giorni": 60}, headers=h).json()
    assert saved["ral"] == 27000 and saved["origine"]["ral"] == "manuale"
    cmp = client.get(f"{API}/profiles/{pid}/offers/compare", params={"ids": [str(a.id), str(b.id)]}, headers=h).json()
    assert [c["application_id"] for c in cmp["columns"]] == [str(a.id), str(b.id)]
    assert client.put(f"{API}/applications/{sent.id}/offer", json={"ral": 1}, headers=h).status_code == 409
    assert client.get(f"{API}/profiles/{pid}/offers/compare", params={"ids": [str(sent.id)]},
                      headers=h).status_code == 404
    assert client.put(f"{API}/applications/{a.id}/offer", json={"ral": 1},
                      headers=normal_user_token_headers).status_code == 404
    assert client.post(f"{API}/applications/{b.id}/offer/draft", json={}, headers=h).status_code == 422  # manca la RAL
