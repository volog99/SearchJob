"""B18: rifiuto solo delle proposte in attesa, accettazione atomica, «Riprova» solo sui task in errore."""

import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from searchjob.core import tasks
from searchjob.core.config import settings
from searchjob.core.db import engine
from searchjob.profiles.models import Profile
from searchjob.profiles.proposals import Proposal

API = settings.API_V1_STR


@pytest.fixture()
def proposal(client: TestClient, superuser_token_headers: dict[str, str], db: Session) -> Proposal:
    pid = client.post(f"{API}/profiles/", json={"name": f"B18 {uuid.uuid4().hex[:12]}"},
                      headers=superuser_token_headers).json()["id"]
    p = Proposal(profile_id=uuid.UUID(pid), patch={"op": "add", "path": "skills", "value": {"name": "Muletto"}})
    db.add(p)
    db.commit()
    db.refresh(p)
    return p


def test_reject_only_pending(client: TestClient, superuser_token_headers: dict[str, str], db: Session,
                             proposal: Proposal) -> None:
    proposal.status = "accettata"
    db.add(proposal)
    db.commit()
    r = client.post(f"{API}/proposals/{proposal.id}/reject", headers=superuser_token_headers)
    assert r.status_code == 409
    db.refresh(proposal)
    assert proposal.status == "accettata"


def test_accept_atomic_against_concurrent_click(client: TestClient, superuser_token_headers: dict[str, str],
                                                db: Session, proposal: Proposal,
                                                monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.api.routes import proposals as routes

    real = routes._owned

    def racing(session: Session, user: Any, proposal_id: uuid.UUID) -> Proposal:
        found = real(session, user, proposal_id)
        with Session(engine) as other:  # l'altro clic accetta per primo
            row = other.get(Proposal, proposal_id)
            row.status = "accettata"  # type: ignore[union-attr]
            other.add(row)
            other.commit()
        return found

    monkeypatch.setattr(routes, "_owned", racing)
    r = client.post(f"{API}/proposals/{proposal.id}/accept", headers=superuser_token_headers)
    assert r.status_code == 409
    db.expire_all()
    assert (db.get(Profile, proposal.profile_id).sheet or {}).get("skills") in (None, [])  # type: ignore[union-attr]


def test_retry_only_failed_tasks(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    tasks.register("t.b18ok", lambda p: None)
    t = tasks.submit("t.b18ok", {})
    tasks.run_pending(ignore_schedule=True)
    r = client.post(f"{API}/tasks/{t.id}/retry", headers=superuser_token_headers)
    assert r.status_code == 409
    assert client.get(f"{API}/tasks/{t.id}", headers=superuser_token_headers).json()["status"] == "done"
