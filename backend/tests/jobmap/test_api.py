"""Mappa degli annunci (spec connettori e carriera §2.7): punti di annunci e aziende dai dati che esistono.

Coordinate dal centro del comune (data-static/comuni.json) o dall'azienda; minuti solo dalla cache del tragitto,
mai una richiesta di rete; annunci senza luogo, da remoto o con comune sconosciuto restano fuori senza errori.
"""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from searchjob.commute.models import RouteCache
from searchjob.companies.models import Company
from searchjob.core.config import settings
from searchjob.jobs.models import Job

API = settings.API_V1_STR
BERGAMO, BRESCIA, MILANO = (45.6944, 9.6684), (45.5399, 10.2191), (45.4668, 9.1903)


def _profile(client: TestClient, h: dict[str, str]) -> str:
    return str(client.post(f"{API}/profiles/", json={"name": f"Mappa {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"])


def _job(db: Session, pid: str, source: str = "manuale", **data: object) -> str:
    job = Job(profile_id=uuid.UUID(pid), source=source, data=data)
    db.add(job)
    db.commit()
    return str(job.id)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*a: object, **k: object) -> None:
        raise AssertionError("la mappa non deve fare richieste di rete")

    monkeypatch.setattr("searchjob.commute.routing.make_client", fail)


def test_empty_profile_gives_empty_map(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    pid = _profile(client, superuser_token_headers)
    r = client.get(f"{API}/profiles/{pid}/map", headers=superuser_token_headers)
    assert r.status_code == 200
    assert r.json() == {"jobs": [], "companies": []}


def test_job_points_from_comune(client: TestClient, superuser_token_headers: dict[str, str], db: Session) -> None:
    h = superuser_token_headers
    pid = _profile(client, h)
    office = _job(db, pid, title="Magazziniere", comune="Bergamo")
    by_location = _job(db, pid, title="Carrellista", location="Brescia, zona industriale")
    _job(db, pid, title="Senza luogo")
    _job(db, pid, title="Assistenza clienti full remote", comune="Milano")
    _job(db, pid, title="Comune inventato", comune="Paperopoli")
    _job(db, pid, source="spontanea", title="Spontanea", comune="Milano")
    jobs = {p["id"]: p for p in client.get(f"{API}/profiles/{pid}/map", headers=h).json()["jobs"]}
    assert set(jobs) == {office, by_location}
    assert (jobs[office]["lat"], jobs[office]["lon"]) == BERGAMO and jobs[office]["place"] == "Bergamo"
    assert (jobs[by_location]["lat"], jobs[by_location]["lon"]) == BRESCIA
    assert jobs[office]["minutes"] is None  # comune di partenza mancante: nessun tempo, nessun errore


def test_minutes_only_from_route_cache(client: TestClient, superuser_token_headers: dict[str, str],
                                       db: Session) -> None:
    h = superuser_token_headers
    pid = _profile(client, h)
    client.put(f"{API}/profiles/{pid}/preferences", json={"zone": "Milano", "commute_mode": "auto"}, headers=h)
    db.merge(RouteCache(origin_cc="F205", dest_cc="A794", mode="auto", km=52.0, minutes=47.4))
    db.commit()
    cached = _job(db, pid, title="Magazziniere", comune="Bergamo")
    missing = _job(db, pid, title="Carrellista", comune="Brescia")
    jobs = {p["id"]: p["minutes"] for p in client.get(f"{API}/profiles/{pid}/map", headers=h).json()["jobs"]}
    assert jobs == {cached: 47, missing: None}


def test_company_points(client: TestClient, superuser_token_headers: dict[str, str], db: Session) -> None:
    h = superuser_token_headers
    pid = _profile(client, h)
    exact = Company(profile_id=uuid.UUID(pid), name="Ditta Finta", municipality="Bergamo", lat=45.7, lon=9.67)
    center = Company(profile_id=uuid.UUID(pid), name="Logistica Finta", municipality="Milano")
    nowhere = Company(profile_id=uuid.UUID(pid), name="Senza indirizzo")
    db.add_all([exact, center, nowhere])
    db.commit()
    ids = str(exact.id), str(center.id)
    out = {p["id"]: p for p in client.get(f"{API}/profiles/{pid}/map", headers=h).json()["companies"]}
    assert set(out) == set(ids)
    assert (out[ids[0]]["lat"], out[ids[0]]["lon"]) == (45.7, 9.67)
    assert (out[ids[1]]["lat"], out[ids[1]]["lon"]) == MILANO
    assert out[ids[1]]["name"] == "Logistica Finta" and out[ids[1]]["place"] == "Milano"


def test_other_user_cannot_read_map(client: TestClient, superuser_token_headers: dict[str, str],
                                    normal_user_token_headers: dict[str, str]) -> None:
    pid = _profile(client, superuser_token_headers)
    assert client.get(f"{API}/profiles/{pid}/map", headers=normal_user_token_headers).status_code == 404
