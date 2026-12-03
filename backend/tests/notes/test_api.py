"""API degli Appunti: conflitto 409 con il testo attuale, cronologia, proprietà, nessuna chiamata AI."""

import uuid

import pytest
from sqlmodel import Session, select

from searchjob.ai import runner
from searchjob.core.config import settings
from searchjob.models import User
from searchjob.profiles.models import Profile

API = settings.API_V1_STR


def _profile(db: Session) -> Profile:
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"ApiAppunti {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    return p


def test_put_get_conflict_and_versions(client, superuser_token_headers: dict[str, str], db: Session,  # noqa: ANN001
                                       monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(runner, "run_role", lambda *a, **k: pytest.fail("gli appunti non vanno all'AI"))
    p = _profile(db)
    url, h = f"{API}/notes/{p.id}", superuser_token_headers
    assert client.get(url, headers=h).json() == {"content": "", "version": 0, "updated_at": None} or \
        client.get(url, headers=h).json()["version"] == 0
    ok = client.put(url, headers=h, json={"content": "- [x] fatto", "version": 0})
    assert ok.status_code == 200 and ok.json()["version"] == 1
    clash = client.put(url, headers=h, json={"content": "altra scheda", "version": 0})
    assert clash.status_code == 409
    assert clash.json()["current"] == {"content": "- [x] fatto", "version": 1}
    assert client.get(f"{url}/versions", headers=h).json() == []


def test_other_users_notes_are_404(client, normal_user_token_headers: dict[str, str], db: Session) -> None:  # noqa: ANN001
    p = _profile(db)
    url = f"{API}/notes/{p.id}"
    assert client.get(url, headers=normal_user_token_headers).status_code == 404
    assert client.put(url, headers=normal_user_token_headers, json={"content": "x", "version": 0}).status_code == 404
    assert client.get(f"{url}/versions", headers=normal_user_token_headers).status_code == 404
