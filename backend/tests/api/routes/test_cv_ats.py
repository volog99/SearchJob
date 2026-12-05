"""Rotta del punteggio ATS per un annuncio salvato o incollato (spec Fase 11 §E.1)."""

import uuid

from fastapi.testclient import TestClient
from sqlmodel import Session

from searchjob.core.config import settings
from searchjob.jobs.models import Job

API = settings.API_V1_STR
SHEET = {"basics": {"label": "Carrellista", "email": "m@esempio.it", "summary": "Carrellista esperto"},
         "work": [{"name": "Logistica Nord", "position": "Carrellista", "startDate": "2022-03"}],
         "skills": [{"name": "WMS"}]}


def _profile(client: TestClient, h: dict[str, str], db: Session) -> str:
    from searchjob.profiles.models import Profile

    pid = client.post(f"{API}/profiles/", json={"name": f"Ats {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    profile = db.get(Profile, uuid.UUID(pid))
    profile.sheet = SHEET  # type: ignore[union-attr]
    db.add(profile)
    db.commit()
    return pid


def test_ats_for_pasted_ad(client: TestClient, normal_user_token_headers: dict[str, str], db: Session) -> None:
    pid = _profile(client, normal_user_token_headers, db)
    r = client.post(f"{API}/profiles/{pid}/cv/ats", headers=normal_user_token_headers,
                    json={"text": "Carrellista\nRequisiti:\n- WMS\n- SAP"})
    body = r.json()
    assert r.status_code == 200 and body["matched"] == ["wms"] and body["missing"] == ["sap"]
    assert body["parts"]["titolo"] == 100 and 0 < body["score"] < 100


def test_ats_for_saved_job(client: TestClient, normal_user_token_headers: dict[str, str], db: Session) -> None:
    pid = _profile(client, normal_user_token_headers, db)
    job = Job(profile_id=uuid.UUID(pid), data={"title": "Magazziniere", "requirements": ["WMS", "Picking"]})
    db.add(job)
    db.commit()
    body = client.post(f"{API}/profiles/{pid}/cv/ats", headers=normal_user_token_headers,
                       json={"job_id": str(job.id)}).json()
    assert body["missing"] == ["picking"] and body["parts"]["titolo"] < 100


def test_ats_needs_ad_and_hides_other_profiles_jobs(client: TestClient, normal_user_token_headers: dict[str, str],
                                                     superuser_token_headers: dict[str, str], db: Session) -> None:
    pid = _profile(client, normal_user_token_headers, db)
    assert client.post(f"{API}/profiles/{pid}/cv/ats", headers=normal_user_token_headers, json={}).status_code == 422
    other = client.post(f"{API}/profiles/", json={"name": f"Altro {uuid.uuid4().hex[:12]}"}, headers=superuser_token_headers).json()["id"]
    job = Job(profile_id=uuid.UUID(other), data={"title": "Segreto"})
    db.add(job)
    db.commit()
    r = client.post(f"{API}/profiles/{pid}/cv/ats", headers=normal_user_token_headers, json={"job_id": str(job.id)})
    assert r.status_code == 404


def test_ats_on_empty_profile(client: TestClient, normal_user_token_headers: dict[str, str]) -> None:
    pid = client.post(f"{API}/profiles/", json={"name": f"Vuoto {uuid.uuid4().hex[:12]}"}, headers=normal_user_token_headers).json()["id"]
    r = client.post(f"{API}/profiles/{pid}/cv/ats", headers=normal_user_token_headers, json={"text": "Carrellista"})
    assert r.status_code == 200 and r.json()["tips"]
