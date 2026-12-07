"""Rotte dell'indagine online (spec §4.5, §6.3): solo il proprietario, risposta sempre 200 con lo stato."""

import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from searchjob.core.config import settings
from searchjob.core.tasks import Task
from searchjob.inquiry import collectors, relevance, service, subjects
from searchjob.inquiry.types import CollectContext, Evidence, SourceStatus, Subject
from searchjob.jobs.models import Job
from tests.inquiry.fakes import make_ctx

API = settings.API_V1_STR


class _Collector:
    name = "motore"

    def collect(self, subject: Subject, ctx: CollectContext) -> tuple[list[Evidence], list[SourceStatus]]:
        return [], [SourceStatus(site="glassdoor", status="bloccata", url="https://www.glassdoor.it/x",
                                 detail="CAPTCHA")]


@pytest.fixture(autouse=True)
def fakes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(subjects, "subjects_for",
                        lambda session, job: [Subject(kind="azienda", name=job.data["company"])]
                        if (job.data or {}).get("company") else [])
    monkeypatch.setattr(relevance, "apply", lambda subject, evidence: evidence)
    monkeypatch.setattr(collectors, "COLLECTORS", [_Collector()])


def _job(client: TestClient, h: dict[str, str], db: Session, **data: Any) -> str:
    pid = client.post(f"{API}/profiles/", json={"name": f"Indagine {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    job = Job(profile_id=uuid.UUID(pid), data=data, status="pronto")
    db.add(job)
    db.commit()
    return f"{API}/jobs/{job.id}/inquiry"


def _finish(db: Session, url: str) -> None:
    """Il lavoro gira qui, con il contesto finto (nessuna rete), poi il task in coda si chiude."""
    job_id = uuid.UUID(url.split("/")[-2])
    inquiry = service._find(db, job_id)
    assert inquiry is not None
    service._run(db, inquiry.id, False, lambda on_status, report: service.CollectRun(
        make_ctx(on_status=on_status, report=report)[0]))
    task = db.get(Task, inquiry.task_id)
    assert task is not None
    task.status = "done"
    db.add(task)
    db.commit()


def test_owner_flow_confirm_paste_and_delete(client: TestClient, normal_user_token_headers: dict[str, str],
                                             db: Session) -> None:
    h = normal_user_token_headers
    url = _job(client, h, db, company="Acme Finta Srl")
    assert client.get(url, headers=h).json() is None
    waiting = client.post(url, headers=h)  # senza corpo: tutto spento, conferma del costo di serie
    assert waiting.status_code == 200 and waiting.json()["status"] == "in_attesa_conferma"
    assert waiting.json()["estimate"]["tokens"] == 8000
    early = client.post(f"{url}/paste", json={"site": "x", "text": "t"}, headers=h)
    assert early.status_code == 400 and early.json()["detail"] == service.PASTE_WAIT
    started = client.post(url, json={"confirmed": True}, headers=h).json()
    assert started["status"] == "in_corso"
    assert client.post(url, json={"confirmed": True}, headers=h).json()["status"] == "in_corso"  # niente 409
    _finish(db, url)
    ready = client.get(url, headers=h).json()
    assert ready["status"] == "pronta" and ready["sources"][0]["status"] == "bloccata"
    pasted = client.post(f"{url}/paste", json={"site": "glassdoor", "url": "https://www.glassdoor.it/x",
                                               "text": "Ambiente sereno, stipendio puntuale."}, headers=h)
    assert pasted.status_code == 200 and pasted.json()["evidence"][0]["excerpt"].startswith("Ambiente sereno")
    assert client.post(f"{url}/paste", json={"site": "x", "text": "a" * 4001}, headers=h).status_code == 422
    missing = client.post(f"{url}/paste", json={"site": "x", "text": "t", "subject": "persona"}, headers=h)
    assert missing.status_code == 404 and missing.json()["detail"] == service.NOT_IN_INQUIRY
    assert client.delete(url, headers=h).json()["message"] == "Indagine eliminata"
    assert client.get(url, headers=h).json() is None
    assert client.post(f"{url}/paste", json={"site": "x", "text": "t"}, headers=h).status_code == 404


def test_job_without_company_answers_200_with_what_is_missing(
        client: TestClient, normal_user_token_headers: dict[str, str], db: Session) -> None:
    url = _job(client, normal_user_token_headers, db)
    out = client.post(url, headers=normal_user_token_headers)
    assert out.status_code == 200 and out.json()["error"] == service.NO_SUBJECT


def test_other_users_get_404(client: TestClient, normal_user_token_headers: dict[str, str],
                             superuser_token_headers: dict[str, str], db: Session) -> None:
    url = _job(client, superuser_token_headers, db, company="Acme Finta Srl")  # l'amministratore vede tutto
    other = normal_user_token_headers
    started = client.post(url, json={"confirmed": True}, headers=superuser_token_headers).json()
    assert started["status"] == "in_corso"
    _finish(db, url)  # indagine pronta: per il proprietario «Incolla» funzionerebbe, per gli altri è 404
    assert client.get(url, headers=superuser_token_headers).json()["status"] == "pronta"
    assert client.post(url, headers=other).status_code == 404
    assert client.get(url, headers=other).status_code == 404
    assert client.post(f"{url}/paste", json={"site": "x", "text": "t"}, headers=other).status_code == 404
    assert client.delete(url, headers=other).status_code == 404
    assert client.get(f"{API}/jobs/{uuid.uuid4()}/inquiry", headers=other).status_code == 404
    assert db.exec(select(Task).where(Task.kind == service.TASK_KIND, Task.status == "queued")).all() == []
