"""Confronto annunci (spec otto funzioni §2.4): tabella dai dati salvati, motivi legati a campi pieni."""

import json
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.core.config import settings
from searchjob.jobs.compare import CompareError, compare_jobs
from searchjob.jobs.models import Job, JobMatch
from searchjob.models import User
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider


@pytest.fixture()
def profile(db: Session) -> Profile:
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"Confronto {uuid.uuid4().hex[:12]}")
    db.add_all([p, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    return p


def _job(db: Session, p: Profile, title: str, score: int, **data: object) -> Job:
    job = Job(profile_id=p.id, data={"title": title, "company": "Ditta Finta", **data}, status="pronto")
    db.add(job)
    db.add(JobMatch(job_id=job.id, profile_id=p.id, score=score, ai_fit=score, pros=["Esperienza"], gaps=[]))
    db.commit()
    return job


def test_choice_and_only_faithful_reasons(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    a = _job(db, profile, "Magazziniere", 85, salary_min=30000, salary_unit="ral")
    b = _job(db, profile, "Carrellista", 70)
    answer = {"scelta": "1", "motivi": [
        {"annuncio": "1", "campo": "punteggio", "testo": "85 contro 70"},
        {"annuncio": "2", "campo": "stipendio", "testo": "inventato"},  # il 2 non ha stipendio: scartato
        {"annuncio": "3", "campo": "punteggio", "testo": "annuncio inesistente"},
        {"annuncio": "1", "campo": "stipendio", "testo": "circa 30.000 € l'anno"}]}
    fake = FakeProvider([json.dumps(answer)])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    out = compare_jobs(db, profile, [a.id, b.id])
    assert out.scelta == a.id and [(r.job_id, r.campo) for r in out.motivi] == [(a.id, "punteggio"), (a.id, "stipendio")]
    sent = json.dumps(fake.calls[0]["messages"][0]["content"], ensure_ascii=False)
    assert "Carrellista" in sent and sent.count("stipendio") == 1  # solo l'annuncio che ce l'ha


def test_invalid_choice_and_wrong_counts(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    a, b = _job(db, profile, "A", 50), _job(db, profile, "B", 60)
    monkeypatch.setattr(runner, "provider_factory", lambda conn: FakeProvider([json.dumps({"scelta": "9", "motivi": []})]))
    with pytest.raises(CompareError, match="non è nel confronto"):
        compare_jobs(db, profile, [a.id, b.id])
    with pytest.raises(CompareError, match="da 2 a 3"):
        compare_jobs(db, profile, [a.id, a.id])
    with pytest.raises(CompareError, match="non trovato"):
        compare_jobs(db, profile, [a.id, uuid.uuid4()])


def test_api_returns_choice_or_400(client: TestClient, superuser_token_headers: dict[str, str], db: Session,
                                   profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    a, b = _job(db, profile, "A", 50), _job(db, profile, "B", 60)
    monkeypatch.setattr(runner, "provider_factory", lambda conn: FakeProvider([json.dumps(
        {"scelta": "2", "motivi": [{"annuncio": "2", "campo": "punteggio", "testo": "60 contro 50"}]})]))
    url = f"{settings.API_V1_STR}/profiles/{profile.id}/jobs/compare"
    ok = client.post(url, headers=superuser_token_headers, json={"job_ids": [str(a.id), str(b.id)]})
    assert ok.status_code == 200 and ok.json()["scelta"] == str(b.id)
    assert client.post(url, headers=superuser_token_headers, json={"job_ids": [str(a.id)]}).status_code == 400
