"""Cassaforte: chi può crearla e chiuderla, e il freno sui tentativi di sblocco falliti (analisi S4)."""

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient

from searchjob.core import throttle
from searchjob.core.config import settings
from searchjob.core.vault import vault

API = f"{settings.API_V1_STR}/vault"


@pytest.fixture(autouse=True)
def _clean(monkeypatch: pytest.MonkeyPatch) -> Generator[dict[str, float]]:
    clock = {"now": 1000.0}
    monkeypatch.setattr(throttle, "_now", lambda: clock["now"])
    throttle.unlock_attempts.clear()
    vault.reset()
    vault.setup("password-test")
    yield clock
    throttle.unlock_attempts.clear()
    vault.reset()


def test_only_admin_locks(client: TestClient, normal_user_token_headers: dict[str, str],
                          superuser_token_headers: dict[str, str]) -> None:
    assert client.post(f"{API}/lock", headers=normal_user_token_headers).status_code == 403
    assert vault.is_unlocked
    assert client.post(f"{API}/lock", headers=superuser_token_headers).json()["unlocked"] is False


def test_only_admin_creates(client: TestClient, normal_user_token_headers: dict[str, str],
                            superuser_token_headers: dict[str, str]) -> None:
    vault.reset()
    body = {"password": "password-nuova"}
    assert client.post(f"{API}/setup", headers=normal_user_token_headers, json=body).status_code == 403
    assert not vault.is_initialized()
    assert client.post(f"{API}/setup", headers=superuser_token_headers, json=body).json()["initialized"] is True


def test_any_user_unlocks(client: TestClient, normal_user_token_headers: dict[str, str]) -> None:
    vault.lock()
    r = client.post(f"{API}/unlock", headers=normal_user_token_headers, json={"password": "password-test"})
    assert r.status_code == 200 and r.json()["unlocked"] is True


def test_failed_unlocks_wait_longer_each_time(client: TestClient, normal_user_token_headers: dict[str, str],
                                              _clean: dict[str, float]) -> None:
    vault.lock()
    h, wrong, right = normal_user_token_headers, {"password": "sbagliata-1"}, {"password": "password-test"}
    assert client.post(f"{API}/unlock", headers=h, json=wrong).status_code == 400
    blocked = client.post(f"{API}/unlock", headers=h, json=right)  # anche quella giusta aspetta
    assert blocked.status_code == 429 and "Riprova tra" in blocked.json()["detail"]
    assert not vault.is_unlocked
    _clean["now"] += 1.1
    assert client.post(f"{API}/unlock", headers=h, json=wrong).status_code == 400
    _clean["now"] += 1.1  # il secondo errore chiede 2 secondi
    assert client.post(f"{API}/unlock", headers=h, json=right).status_code == 429
    _clean["now"] += 1.0
    assert client.post(f"{API}/unlock", headers=h, json=right).status_code == 200
    vault.lock()  # dopo un successo il conteggio riparte
    assert client.post(f"{API}/unlock", headers=h, json=wrong).status_code == 400
    _clean["now"] += 1.1
    assert client.post(f"{API}/unlock", headers=h, json=right).status_code == 200


def test_wait_never_exceeds_a_minute(_clean: dict[str, float]) -> None:
    for _ in range(12):
        throttle.unlock_attempts.fail("u")
    assert 59 <= throttle.unlock_attempts.wait("u") <= 60
