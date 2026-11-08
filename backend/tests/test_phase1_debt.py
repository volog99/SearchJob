"""Debito della Fase 1: permessi dei task, sblocco cassaforte, provider locale, impostazioni AI."""

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.core import tasks
from searchjob.core.config import settings
from searchjob.core.vault import vault
from searchjob.models import User
from searchjob.profiles.models import Profile

API = settings.API_V1_STR


def _superuser(db: Session) -> User:
    return db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()


def test_task_of_other_user_404(client: TestClient, db: Session,
                                superuser_token_headers: dict[str, str],
                                normal_user_token_headers: dict[str, str]) -> None:
    profile = Profile(owner_id=_superuser(db).id, name="Admin")
    db.add(profile)
    db.commit()
    owned = tasks.submit("profile.checks", {"profile_id": str(profile.id)})
    orphan = tasks.submit("sistema", {})
    for task in (owned, orphan):
        assert client.get(f"{API}/tasks/{task.id}", headers=normal_user_token_headers).status_code == 404
        assert client.post(f"{API}/tasks/{task.id}/retry", headers=normal_user_token_headers).status_code == 404
        assert client.get(f"{API}/tasks/{task.id}", headers=superuser_token_headers).status_code == 200


def test_wrong_unlock_keeps_vault_unlocked() -> None:
    vault.reset()
    vault.setup("password-giusta")
    assert vault.unlock("sbagliata") is False
    assert vault.is_unlocked
    vault.lock()
    assert vault.unlock("sbagliata") is False
    assert not vault.is_unlocked


def test_remote_base_url_is_not_local() -> None:
    remote = ProviderConnection(kind="locale", provider="ollama", label="x",
                                base_url="http://192.168.1.50:11434/v1")
    assert runner.is_local(remote) is False
    assert runner.build_provider(remote).is_local is False
    for url in (None, "http://localhost:11434/v1", "http://127.0.0.1:1234/v1",
                "http://[::1]:11434/v1", "http://host.docker.internal:11434/v1"):
        conn = ProviderConnection(kind="locale", provider="ollama", label="x", base_url=url)
        assert runner.is_local(conn) is True
    assert runner.is_local(ProviderConnection(kind="api", provider="openai", label="x")) is False


def test_ai_settings_write_requires_superuser(client: TestClient,
                                              normal_user_token_headers: dict[str, str]) -> None:
    h = normal_user_token_headers
    assert client.get(f"{API}/ai/connections", headers=h).status_code == 200
    assert client.get(f"{API}/ai/level", headers=h).status_code == 200
    body = {"kind": "api", "provider": "openai", "label": "x"}
    assert client.post(f"{API}/ai/connections", json=body, headers=h).status_code == 403
    assert client.put(f"{API}/ai/level", json={"level": "economico"}, headers=h).status_code == 403
    fake = "00000000-0000-0000-0000-000000000000"
    assert client.delete(f"{API}/ai/connections/{fake}", headers=h).status_code == 403
    assert client.post(f"{API}/ai/connections/{fake}/verify", headers=h).status_code == 403
    assert client.put(f"{API}/ai/roles/revisore", json={}, headers=h).status_code == 403
