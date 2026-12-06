"""F58 e F57 nell'API delle fonti: motivi di scarto a 7 giorni ed eccezione dichiarata di Indeed. Dati finti."""

import uuid

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from searchjob.core.audit import Audit
from searchjob.core.clock import today_rome
from searchjob.core.config import settings
from searchjob.jobs.models import Source

API = settings.API_V1_STR


def _profile(client: TestClient, h: dict[str, str]) -> str:
    return str(client.post(f"{API}/profiles/", json={"name": f"Fonti {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"])


def _source(db: Session, pid: str, kind: str, **config: object) -> Source:
    src = Source(profile_id=uuid.UUID(pid), kind=kind, name=f"Prova {kind}", config=dict(config), status="disattiva")
    db.add(src)
    db.commit()
    return src


def _listed(client: TestClient, h: dict[str, str], pid: str, kind: str) -> dict:  # type: ignore[type-arg]
    rows = client.get(f"{API}/profiles/{pid}/sources", headers=h).json()
    return next(r for r in rows if r["name"] == f"Prova {kind}")  # type: ignore[no-any-return]


def test_discards_are_summed_over_seven_days_and_kept_out_of_config(
        client: TestClient, normal_user_token_headers: dict[str, str], db: Session) -> None:
    h = normal_user_token_headers
    pid = _profile(client, h)
    today = today_rome().isoformat()
    _source(db, pid, "remotive", discards={today: {"read": 10, "fit": 4, "role": 3, "zone": 2, "language": 1,
                                                    "timezone": 0, "categories": {"lavori al computer": 3}},
                                           "2020-01-01": {"read": 99, "fit": 99}})
    _source(db, pid, "remoteok")
    row = _listed(client, h, pid, "remotive")
    assert row["discards"] == {"read": 10, "fit": 4, "role": 3, "zone": 2, "language": 1, "timezone": 0,
                               "categories": ["lavori al computer"]}
    assert "discards" not in row["config"]
    assert _listed(client, h, pid, "remoteok")["discards"] is None  # mai contato: nessuna frase dei motivi


def test_indeed_needs_the_exception_once_then_switches_freely(
        client: TestClient, normal_user_token_headers: dict[str, str], db: Session) -> None:
    h = normal_user_token_headers  # anche un utente non admin può accettare
    pid = _profile(client, h)
    src = _source(db, pid, "jobspy")
    assert _listed(client, h, pid, "jobspy")["exception"] is None
    refused = client.patch(f"{API}/sources/{src.id}", json={"status": "attiva"}, headers=h)
    assert refused.status_code == 409 and "termini" in refused.json()["detail"]
    ok = client.patch(f"{API}/sources/{src.id}", json={"status": "attiva", "accept_exception": True}, headers=h)
    assert ok.status_code == 200 and ok.json()["status"] == "attiva"
    assert ok.json()["exception"]["accepted_at"].startswith(today_rome().isoformat()) and ok.json()["exception"]["text_version"] == 1
    assert "exception" not in ok.json()["config"]
    assert db.exec(select(Audit).where(Audit.what == "eccezione_fonte")).first() is not None
    off = client.patch(f"{API}/sources/{src.id}", json={"status": "disattiva"}, headers=h)
    assert off.json()["status"] == "disattiva" and off.json()["exception"]["accepted_at"]  # la data resta
    again = client.patch(f"{API}/sources/{src.id}", json={"status": "attiva"}, headers=h)
    assert again.status_code == 200 and again.json()["status"] == "attiva"  # nessuna conferma a ogni uso


def test_exception_only_for_sources_that_forbid_reading(
        client: TestClient, normal_user_token_headers: dict[str, str], db: Session) -> None:
    h = normal_user_token_headers
    src = _source(db, _profile(client, h), "remotive")
    r = client.patch(f"{API}/sources/{src.id}", json={"status": "attiva", "accept_exception": True}, headers=h)
    assert r.status_code == 422
