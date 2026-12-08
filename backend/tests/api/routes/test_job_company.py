"""Scheda dell'annuncio: partita IVA scritta e rimando all'Albo (spec Funzioni prima del collaudo §2.7)."""

import uuid

from fastapi.testclient import TestClient
from sqlmodel import Session

from searchjob.core.config import settings
from searchjob.jobs.models import Job

API = settings.API_V1_STR


def _job(db: Session, profile_id: str, raw_text: str | None = None, **data: object) -> Job:
    job = Job(profile_id=uuid.UUID(profile_id), data=data, raw_text=raw_text)
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def test_company_route(client: TestClient, superuser_token_headers: dict[str, str],
                       normal_user_token_headers: dict[str, str], db: Session) -> None:
    h = superuser_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": f"Albo {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    agency = _job(db, pid, title="Operaio", company="Randstad Italia", raw_text="... P.IVA 01234567897")
    empty = _job(db, pid)
    url = f"{API}/profiles/{pid}/jobs/{agency.id}/company"
    out = client.get(url, headers=h).json()
    assert out["vat"] == "01234567897" and out["agency"] == "Randstad" and out["albo_url"].startswith("https://")
    blank = client.get(f"{API}/profiles/{pid}/jobs/{empty.id}/company", headers=h).json()
    assert blank["vat"] is None and blank["agency"] is None
    assert client.get(url, headers=normal_user_token_headers).status_code == 404
    assert client.post(url, headers=normal_user_token_headers).status_code == 404
    assert client.post(f"{API}/profiles/{pid}/jobs/{empty.id}/company", headers=h).status_code == 422
    # profilo proprio, annuncio di un altro profilo
    other = client.post(f"{API}/profiles/", json={"name": f"Altro {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    foreign = f"{API}/profiles/{other}/jobs/{agency.id}/company"
    assert client.get(foreign, headers=h).status_code == 404
    assert client.post(foreign, headers=h).status_code == 404
    # rete spenta nei test: «occupato», mai un esito inventato
    assert client.post(url, headers=h).json()["check"]["status"] == "occupato"
    assert client.get(f"{API}/profiles/{pid}/jobs/{uuid.uuid4()}/company", headers=h).status_code == 404
