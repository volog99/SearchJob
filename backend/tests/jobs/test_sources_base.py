from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from searchjob.core.config import settings
from searchjob.jobs.models import Source
from searchjob.jobs.sources import get_adapter, normalize
from searchjob.jobs.sources.base import RawJob

API = settings.API_V1_STR


def _raw(**kw: object) -> RawJob:
    return RawJob(source_kind="test", fetched_at=datetime.now(UTC), **kw)  # type: ignore[arg-type]


def test_normalize_extracts_comune_and_salary() -> None:
    job = normalize(_raw(title="  Magazziniere \n ", location="Bergamo (BG), Lombardia",
                         salary_text="RAL 24.000 - 28.000 €"))
    assert job.title == "Magazziniere"
    assert job.comune == "Bergamo"
    assert (job.salary_min, job.salary_max, job.salary_unit) == (24000, 28000, "ral")


def test_normalize_with_empty_fields() -> None:
    job = normalize(_raw())
    assert job.title is None and job.comune is None and job.salary_min is None


def test_unknown_adapter_kind_raises() -> None:
    with pytest.raises(KeyError):
        get_adapter("non_esiste")


def _profile(client: TestClient, headers: dict[str, str], name: str) -> str:
    return client.post(f"{API}/profiles/", json={"name": name}, headers=headers).json()["id"]


def test_default_sources_created_once(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    pid = _profile(client, superuser_token_headers, "Fonti")
    first = client.get(f"{API}/profiles/{pid}/sources", headers=superuser_token_headers).json()
    second = client.get(f"{API}/profiles/{pid}/sources", headers=superuser_token_headers).json()
    kinds = {s["kind"]: s["status"] for s in first}
    assert kinds == {"email_alert": "disattiva", "manual": "attiva", "adzuna": "disattiva", "jooble": "disattiva",
                     "inpa": "disattiva", "gu_concorsi": "disattiva", "agency": "disattiva",
                     "arbeitnow": "disattiva", "remotive": "disattiva", "remoteok": "disattiva",
                     "eures": "disattiva", "jobicy": "disattiva", "himalayas": "disattiva",
                     "weworkremotely": "disattiva", "hn_hiring": "disattiva"}
    assert len(second) == len(first)


def test_source_crud_ownership(client: TestClient, superuser_token_headers: dict[str, str],
                               normal_user_token_headers: dict[str, str], db: Session) -> None:
    h = superuser_token_headers
    pid = _profile(client, h, "Crud")
    body = {"kind": "jsonld", "name": "Azienda", "config": {"url": "https://esempio.it/lavora"}}
    created = client.post(f"{API}/profiles/{pid}/sources", json=body, headers=h)
    assert created.status_code == 200 and created.json()["status"] == "attiva"
    sid = created.json()["id"]
    other = normal_user_token_headers
    assert client.get(f"{API}/profiles/{pid}/sources", headers=other).status_code == 404
    assert client.patch(f"{API}/sources/{sid}", json={"status": "disattiva"}, headers=other).status_code == 404
    assert client.delete(f"{API}/sources/{sid}", headers=other).status_code == 404
    r = client.patch(f"{API}/sources/{sid}", json={"status": "disattiva"}, headers=h)
    assert r.json()["status"] == "disattiva"
    bad = client.post(f"{API}/profiles/{pid}/sources", json={"kind": "boh", "config": {}}, headers=h)
    assert bad.status_code == 422
    assert client.delete(f"{API}/sources/{sid}", headers=h).status_code == 200
    db.expire_all()
    assert db.exec(select(Source).where(Source.name == "Azienda")).first() is None
