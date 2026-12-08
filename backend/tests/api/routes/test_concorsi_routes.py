"""T9: rotte della vista Concorsi, solo per il proprietario del profilo; nessuna risposta porta la data di nascita."""

import uuid
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from searchjob.core import clock
from searchjob.core.config import settings
from searchjob.jobs.models import Job
from tests.utils.docs import make_pdf

API = settings.API_V1_STR
BIRTH = "1990-05-17"


def _setup(client: TestClient, h: dict[str, str], db: Session) -> tuple[str, Job]:
    pid = client.post(f"{API}/profiles/", json={"name": f"Concorsi {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    client.put(f"{API}/profiles/{pid}/sheet/basics", headers=h, json={"birthDate": BIRTH, "citizenship": "Utopiana"})
    expires = (clock.today_rome() + timedelta(days=10)).isoformat()
    job = Job(profile_id=uuid.UUID(pid), source="inpa", data={
        "title": "Concorso per tecnici finti", "company": "Comune Finto", "expires_at": expires,
        "description": "Età non superiore a 40 anni; cittadinanza italiana."})
    db.add(job)
    db.commit()
    return pid, job


def test_list_upload_and_other_user(client: TestClient, normal_user_token_headers: dict[str, str],
                                    superuser_token_headers: dict[str, str], db: Session) -> None:
    h = superuser_token_headers  # il profilo è dell'amministratore: l'utente normale non lo vede (regola 15)
    pid, job = _setup(client, h, db)
    r = client.get(f"{API}/profiles/{pid}/concorsi", headers=h)
    assert r.status_code == 200, r.text
    [row] = r.json()
    assert {q["tipo"]: q["stato"] for q in row["requisiti"]} == {"eta": "ok", "cittadinanza": "missing"}
    assert BIRTH not in r.text and "1990" not in r.text and "Utopiana" not in r.text
    assert client.get(f"{API}/profiles/{pid}/concorsi?esito=ok", headers=h).json() == []
    pdf = make_pdf(["Requisiti: laurea triennale in ingegneria."])
    up = client.post(f"{API}/profiles/{pid}/concorsi/{job.id}/bando", headers=h,
                     files={"file": ("bando.pdf", pdf, "application/pdf")})
    assert up.status_code == 200 and up.json()["pdf"] is True
    bad = client.post(f"{API}/profiles/{pid}/concorsi/{job.id}/bando", headers=h,
                      files={"file": ("bando.pdf", b"rotto", "application/pdf")})
    assert bad.status_code == 422 and "PDF" in bad.json()["detail"] and "Error" not in bad.json()["detail"]
    # un altro utente: 404 sul profilo, niente letture né scritture
    other = normal_user_token_headers
    assert client.get(f"{API}/profiles/{pid}/concorsi", headers=other).status_code == 404
    assert client.post(f"{API}/profiles/{pid}/concorsi/{job.id}/requisiti-ai", headers=other).status_code == 404
    assert client.post(f"{API}/profiles/{pid}/concorsi/{job.id}/bando", headers=other,
                       files={"file": ("bando.pdf", pdf, "application/pdf")}).status_code == 404


def test_pdf_too_large_is_refused(client: TestClient, superuser_token_headers: dict[str, str], db: Session,
                                  monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.api.routes import concorsi as routes

    h = superuser_token_headers
    pid, job = _setup(client, h, db)
    monkeypatch.setattr(routes, "MAX_PDF", 100)
    r = client.post(f"{API}/profiles/{pid}/concorsi/{job.id}/bando", headers=h,
                    files={"file": ("bando.pdf", b"%PDF-" + b"x" * 200, "application/pdf")})
    assert r.status_code == 413 and "troppo grande" in r.json()["detail"]
    db.refresh(job)
    assert "concorso" not in (job.data or {})  # nulla letto né salvato


def test_job_of_another_profile_is_not_found(client: TestClient, normal_user_token_headers: dict[str, str],
                                             db: Session) -> None:
    h = normal_user_token_headers
    pid, _ = _setup(client, h, db)
    _, foreign = _setup(client, h, db)
    r = client.post(f"{API}/profiles/{pid}/concorsi/{foreign.id}/requisiti-ai", headers=h)
    assert r.status_code == 404
