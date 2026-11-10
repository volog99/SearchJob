from fastapi.testclient import TestClient

from searchjob.core.config import settings
from searchjob.core.vault import vault

URL = f"{settings.API_V1_STR}/vault"


def test_setup_unlock_lock_flow(client: TestClient, normal_user_token_headers: dict[str, str]) -> None:
    vault.reset()
    h = normal_user_token_headers
    assert client.get(f"{URL}/status", headers=h).json() == {"initialized": False, "unlocked": False}
    assert client.post(f"{URL}/setup", json={"password": "pw-lunga-1"}, headers=h).status_code == 200
    client.post(f"{URL}/lock", headers=h)
    assert client.post(f"{URL}/unlock", json={"password": "sbagliata"}, headers=h).status_code == 400
    assert client.post(f"{URL}/unlock", json={"password": "pw-lunga-1"}, headers=h).status_code == 200
    assert client.get(f"{URL}/status", headers=h).json() == {"initialized": True, "unlocked": True}


def test_setup_twice_rejected(client: TestClient, normal_user_token_headers: dict[str, str]) -> None:
    vault.reset()
    client.post(f"{URL}/setup", json={"password": "pw-lunga-1"}, headers=normal_user_token_headers)
    r = client.post(f"{URL}/setup", json={"password": "altra-pw-2"}, headers=normal_user_token_headers)
    assert r.status_code == 409


def test_unlock_resumes_waiting_documents(client: TestClient, normal_user_token_headers: dict[str, str],
                                          monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from searchjob.documents import ingest

    calls: list[object] = []
    monkeypatch.setattr(ingest, "resume_after_unlock", lambda session: calls.append(session) or 0)
    vault.reset()
    h = normal_user_token_headers
    client.post(f"{URL}/setup", json={"password": "pw-lunga-1"}, headers=h)
    client.post(f"{URL}/lock", headers=h)
    assert client.post(f"{URL}/unlock", json={"password": "pw-lunga-1"}, headers=h).status_code == 200
    assert len(calls) == 1
