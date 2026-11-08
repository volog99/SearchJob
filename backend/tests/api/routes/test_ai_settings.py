import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, delete

from searchjob.ai import runner
from searchjob.ai.models import AiCall, ProviderConnection, RoleSetting
from searchjob.ai.providers.base import ProviderError
from searchjob.core.config import settings
from searchjob.core.vault import vault
from tests.fakes.fake_provider import FakeProvider

URL = f"{settings.API_V1_STR}/ai"


@pytest.fixture(autouse=True)
def clean(db: Session) -> None:
    for table in (AiCall, RoleSetting, ProviderConnection):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.commit()
    vault.reset()
    vault.setup("password-test")


def test_api_key_not_returned_in_list(client: TestClient, normal_user_token_headers: dict[str, str]) -> None:
    h = normal_user_token_headers
    r = client.post(f"{URL}/connections", json={"kind": "api", "provider": "anthropic", "label": "Personale",
                                                 "api_key": "sk-segreta-123"}, headers=h)
    assert r.status_code == 200
    listing = client.get(f"{URL}/connections", headers=h).text
    assert "sk-segreta-123" not in listing and "Personale" in listing
    assert vault.get_secret(r.json()["secret_name"]) == "sk-segreta-123"


def test_api_key_requires_unlocked_vault(client: TestClient, normal_user_token_headers: dict[str, str]) -> None:
    vault.lock()
    r = client.post(f"{URL}/connections", json={"kind": "api", "provider": "openai", "label": "x", "api_key": "k"},
                    headers=normal_user_token_headers)
    assert r.status_code == 409


def test_verify_reports_error_message(client: TestClient, normal_user_token_headers: dict[str, str],
                                      monkeypatch: pytest.MonkeyPatch) -> None:
    h = normal_user_token_headers
    cid = client.post(f"{URL}/connections", json={"kind": "locale", "provider": "ollama", "label": "PC"},
                      headers=h).json()["id"]

    class Down(FakeProvider):
        def list_models(self) -> list[str]:
            raise ProviderError("unavailable", "Ollama non risponde")

    monkeypatch.setattr(runner, "provider_factory", lambda conn: Down([]))
    body = client.post(f"{URL}/connections/{cid}/verify", headers=h).json()
    assert body == {"ok": False, "models": [], "error": "Ollama non risponde"}
    monkeypatch.setattr(runner, "provider_factory", lambda conn: FakeProvider([], models=["qwen3:14b"]))
    assert client.post(f"{URL}/connections/{cid}/verify", headers=h).json()["ok"] is True


def test_roles_endpoint_with_no_connections_returns_reason(client: TestClient, normal_user_token_headers: dict[str, str]) -> None:
    roles = client.get(f"{URL}/roles", headers=normal_user_token_headers).json()
    assert isinstance(roles, list)
    for role in roles:
        assert role["recommendation"]["best"] is None and role["recommendation"]["reason"]


def test_level_and_role_setting(client: TestClient, normal_user_token_headers: dict[str, str]) -> None:
    h = normal_user_token_headers
    assert client.put(f"{URL}/level", json={"level": "qualita"}, headers=h).json()["level"] == "qualita"
    assert client.put(f"{URL}/level", json={"level": "altro"}, headers=h).status_code == 422
    cid = client.post(f"{URL}/connections", json={"kind": "locale", "provider": "ollama", "label": "PC"},
                      headers=h).json()["id"]
    r = client.put(f"{URL}/roles/valutatore", json={"mode": "fisso", "connection_id": cid, "model": "qwen3:14b"}, headers=h)
    assert r.status_code == 200 and r.json()["model"] == "qwen3:14b"
