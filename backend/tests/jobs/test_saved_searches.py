"""Ricerche salvate (spec otto funzioni §2.3): nuovi dall'ultima apertura, filtri ripuliti, solo del proprio profilo."""

import uuid
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from searchjob.core.config import settings
from searchjob.jobs.models import Job, JobMatch
from searchjob.jobs.saved_search import SavedSearch, new_counts
from searchjob.models import User
from searchjob.profiles.models import Profile

API = settings.API_V1_STR


def _profile(db: Session) -> Profile:
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"Ricerche {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    return p


def _job(db: Session, p: Profile, title: str, hours_ago: int, status: str = "nuovo") -> Job:
    job = Job(profile_id=p.id, source="prova", data={"title": title, "location": "Bergamo"},
              created_at=datetime.now(UTC) - timedelta(hours=hours_ago), status="pronto")
    db.add(job)
    db.add(JobMatch(job_id=job.id, profile_id=p.id, score=80, status=status))
    db.commit()
    return job


def test_new_counts_only_after_last_seen_and_matching(db: Session) -> None:
    p = _profile(db)
    seen = datetime.now(UTC) - timedelta(hours=10)
    s = SavedSearch(profile_id=p.id, name="Magazzino", filters={"q": "magazzin"}, last_seen_at=seen)
    empty = SavedSearch(profile_id=p.id, name="Tutto", filters={}, last_seen_at=seen)
    db.add_all([s, empty])
    db.commit()
    _job(db, p, "Magazziniere", 2)
    _job(db, p, "Magazziniere vecchio", 20)  # prima dell'ultima apertura
    _job(db, p, "Cuoco", 1)  # non passa il filtro
    _job(db, p, "Magazziniere scartato", 1, status="scartato")
    assert new_counts(db, p, [s, empty]) == {s.id: 1, empty.id: 2}
    assert new_counts(db, p, []) == {}


def test_api_crud_and_seen(client: TestClient, superuser_token_headers: dict[str, str], db: Session) -> None:
    p = _profile(db)
    h = superuser_token_headers
    base = f"{API}/profiles/{p.id}/saved-searches"
    made = client.post(base, headers=h, json={"name": " Bergamo ", "filters": {
        "luogo": "Bergamo", "q": "", "remoto": False, "estraneo": "x", "ral": {"a": 1}}})
    assert made.status_code == 200 and made.json()["name"] == "Bergamo"
    assert made.json()["filters"] == {"luogo": "Bergamo"}  # vuoti, estranei e annidati tolti
    sid = made.json()["id"]
    _job(db, p, "Magazziniere", 0)
    assert client.get(base, headers=h).json()[0]["new_count"] == 1
    opened = client.patch(f"{base}/{sid}", headers=h, json={"seen": True, "name": "Bergamo e dintorni"})
    assert opened.json()["new_count"] == 0 and opened.json()["name"] == "Bergamo e dintorni"
    assert client.patch(f"{base}/{uuid.uuid4()}", headers=h, json={"seen": True}).status_code == 404
    assert client.delete(f"{base}/{sid}", headers=h).status_code == 200
    assert client.get(base, headers=h).json() == []


def test_other_profile_search_is_not_reachable(client: TestClient, superuser_token_headers: dict[str, str],
                                               db: Session) -> None:
    mine, other = _profile(db), _profile(db)
    row = SavedSearch(profile_id=other.id, name="Altrui")
    db.add(row)
    db.commit()
    url = f"{API}/profiles/{mine.id}/saved-searches/{row.id}"
    assert client.patch(url, headers=superuser_token_headers, json={"seen": True}).status_code == 404
    assert client.delete(url, headers=superuser_token_headers).status_code == 404
