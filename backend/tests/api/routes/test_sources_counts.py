"""Conteggio degli annunci per fonte (R9c, parte 2): solo gli annunci attivi del profilo, per fonte."""

import uuid
from typing import Any

from sqlmodel import Session

from searchjob.core.config import settings
from searchjob.jobs.models import Job, Source

API = settings.API_V1_STR


def _profile(client: Any, h: dict[str, str]) -> str:
    return client.post(f"{API}/profiles/", json={"name": f"Conteggi {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]


def _job(db: Session, profile_id: str, source: Source | None, active: bool = True) -> None:
    db.add(Job(profile_id=uuid.UUID(profile_id), status="pronto", source_id=source.id if source else None,
               active=active, data={"title": "Carrellista"}))


def test_counts_only_active_jobs_per_source(client: Any, superuser_token_headers: dict[str, str], db: Session) -> None:
    h = superuser_token_headers
    pid = _profile(client, h)
    a = Source(profile_id=uuid.UUID(pid), kind="rss", name="Feed A")
    b = Source(profile_id=uuid.UUID(pid), kind="rss", name="Feed B")
    db.add(a)
    db.add(b)
    db.commit()
    _job(db, pid, a)
    _job(db, pid, a)
    _job(db, pid, a, active=False)
    _job(db, pid, None)
    db.commit()
    out = client.get(f"{API}/profiles/{pid}/sources/counts", headers=h)
    assert out.status_code == 200
    assert out.json() == {str(a.id): 2}


def test_profile_without_jobs_is_empty(client: Any, superuser_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    out = client.get(f"{API}/profiles/{_profile(client, h)}/sources/counts", headers=h)
    assert out.status_code == 200 and out.json() == {}


def test_other_users_profile_is_refused(client: Any, superuser_token_headers: dict[str, str],
                                        normal_user_token_headers: dict[str, str]) -> None:
    pid = _profile(client, superuser_token_headers)
    out = client.get(f"{API}/profiles/{pid}/sources/counts", headers=normal_user_token_headers)
    assert out.status_code in (403, 404)
