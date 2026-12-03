"""«Annulla» e «Ripristina» di un annuncio scartato: lo stato torna e `learned` com'era."""

import uuid
from copy import deepcopy

from fastapi.testclient import TestClient
from sqlmodel import Session

from searchjob.core.config import settings
from searchjob.jobs.models import Job, JobMatch, JobPosting
from searchjob.profiles.models import Profile

API = settings.API_V1_STR
BEFORE = {"far_km": [12.5], "salaries": [1400], "title_words": {"venditore": 1},
          "companies": {"beta srl": {"name": "Beta Srl", "count": 1}}}


def _job(client: TestClient, h: dict[str, str], db: Session, status: str = "nuovo") -> tuple[str, str]:
    pid = client.post(f"{API}/profiles/", json={"name": f"Scarti {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    prof = db.get(Profile, uuid.UUID(pid))
    prof.learned = deepcopy(BEFORE)  # type: ignore[union-attr]
    db.add(prof)
    job = Job(profile_id=prof.id, data=JobPosting(title="Venditore porta a porta", company="Alfa Srl").model_dump())  # type: ignore[union-attr]
    db.add(job)
    db.commit()
    db.add(JobMatch(job_id=job.id, profile_id=prof.id, status=status))  # type: ignore[union-attr]
    db.commit()
    return pid, f"{API}/jobs/{job.id}/status"


def _learned(db: Session, pid: str) -> dict:  # type: ignore[type-arg]
    db.expire_all()
    return db.get(Profile, uuid.UUID(pid)).learned  # type: ignore[union-attr,return-value]


def test_undo_restores_new_and_learned(client: TestClient, superuser_token_headers: dict[str, str], db: Session) -> None:
    h = superuser_token_headers
    for reason in ("ruolo", "azienda"):
        pid, url = _job(client, h, db)
        assert client.post(url, json={"status": "scartato", "reason": reason}, headers=h).status_code == 200
        assert _learned(db, pid) != BEFORE  # lo scarto ha lasciato il segno
        r = client.post(url, json={"status": "nuovo"}, headers=h)
        assert r.status_code == 200 and r.json()["status"] == "nuovo" and r.json()["discard_reason"] is None
        assert _learned(db, pid) == BEFORE


def test_undo_back_to_saved(client: TestClient, superuser_token_headers: dict[str, str], db: Session) -> None:
    h = superuser_token_headers
    pid, url = _job(client, h, db, status="salvato")
    client.post(url, json={"status": "scartato", "reason": "azienda"}, headers=h)
    r = client.post(url, json={"status": "salvato"}, headers=h)
    assert r.json()["status"] == "salvato"
    assert _learned(db, pid) == BEFORE


def test_double_restore_is_idempotent(client: TestClient, superuser_token_headers: dict[str, str], db: Session) -> None:
    h = superuser_token_headers
    pid, url = _job(client, h, db)
    client.post(url, json={"status": "scartato", "reason": "ruolo"}, headers=h)
    first = client.post(url, json={"status": "nuovo"}, headers=h)
    second = client.post(url, json={"status": "nuovo"}, headers=h)
    assert first.status_code == second.status_code == 200 and second.json()["status"] == "nuovo"
    assert _learned(db, pid) == BEFORE


def test_restore_other_user_404(client: TestClient, superuser_token_headers: dict[str, str],
                                normal_user_token_headers: dict[str, str], db: Session) -> None:
    pid, url = _job(client, superuser_token_headers, db)
    client.post(url, json={"status": "scartato", "reason": "ruolo"}, headers=superuser_token_headers)
    r = client.post(url, json={"status": "nuovo"}, headers=normal_user_token_headers)
    assert r.status_code == 404
    db.expire_all()
    assert db.get(JobMatch, uuid.UUID(url.split("/")[-2])).status == "scartato"  # type: ignore[union-attr]
