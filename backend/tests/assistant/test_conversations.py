import uuid
from typing import Any

from sqlmodel import Session

from searchjob.applications.models import Application
from searchjob.core.config import settings
from searchjob.jobs.models import Job

API = settings.API_V1_STR


def _profile(client: Any, h: dict[str, str]) -> str:
    return client.post(f"{API}/profiles/", json={"name": f"Chat {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]


def test_conversation_crud_and_ownership(client: Any, superuser_token_headers: dict[str, str],
                                         normal_user_token_headers: dict[str, str], db: Session) -> None:
    h, other = superuser_token_headers, normal_user_token_headers
    pid = _profile(client, h)
    created = client.post(f"{API}/profiles/{pid}/conversations", json={"kind": "chat"}, headers=h)
    assert created.status_code == 200 and created.json()["kind"] == "chat"
    cid = created.json()["id"]
    assert [c["id"] for c in client.get(f"{API}/profiles/{pid}/conversations", headers=h).json()] == [cid]
    assert client.get(f"{API}/conversations/{cid}/messages", headers=h).json() == []
    assert client.get(f"{API}/profiles/{pid}/conversations", headers=other).status_code == 404
    assert client.get(f"{API}/conversations/{cid}/messages", headers=other).status_code == 404
    assert client.delete(f"{API}/conversations/{cid}", headers=other).status_code == 404
    assert client.delete(f"{API}/conversations/{cid}", headers=h).status_code == 204
    assert client.get(f"{API}/profiles/{pid}/conversations", headers=h).json() == []


def test_simulation_needs_own_application(client: Any, superuser_token_headers: dict[str, str], db: Session) -> None:
    h = superuser_token_headers
    pid = _profile(client, h)
    url = f"{API}/profiles/{pid}/conversations"
    assert client.post(url, json={"kind": "simulazione"}, headers=h).status_code == 422
    assert client.post(url, json={"kind": "altro"}, headers=h).status_code == 422
    other_pid = _profile(client, h)
    job = Job(profile_id=uuid.UUID(other_pid), data={"title": "Magazziniere"})
    db.add(job)
    db.commit()
    app = Application(profile_id=job.profile_id, job_id=job.id)
    db.add(app)
    db.commit()
    assert client.post(url, json={"kind": "simulazione", "application_id": str(app.id)}, headers=h).status_code == 404
