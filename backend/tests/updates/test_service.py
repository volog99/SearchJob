"""Avviso e richiesta di aggiornamento (spec otto funzioni §2.7): controllo finto, nessuna rete, nessuna uscita vera."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from searchjob.core import restart, startup
from searchjob.core.config import settings
from searchjob.updates import service
from searchjob.updates.check import UpdateCheck

URL = f"{settings.API_V1_STR}/updates/"


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, list]:
    """Avviato da avvia.ps1, data/ temporanea, controllo e uscita finti."""
    monkeypatch.setattr(settings, "UPDATE_ON_EXIT", True)
    monkeypatch.setattr(startup, "data_dir", lambda: tmp_path)
    calls: dict[str, list] = {"checks": [], "exits": []}
    result = UpdateCheck(ok=True, behind=2, commits=["Nuova fonte", "Correzione"])

    def fake_check(repo: Path) -> UpdateCheck:
        calls["checks"].append(repo)
        return result

    monkeypatch.setattr(service, "checker", fake_check)
    monkeypatch.setattr(restart, "exit_later", calls["exits"].append)
    service.reset()
    yield calls
    service.reset()


def test_disabled_without_launcher(client: TestClient, superuser_token_headers: dict[str, str],
                                   monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "UPDATE_ON_EXIT", False)
    service.reset()
    body = client.get(URL, headers=superuser_token_headers).json()
    assert body["enabled"] is False and body["available"] is False
    assert "Avvia SearchJob" in body["problem"]


def test_status_after_check_lists_new_commits(client: TestClient, superuser_token_headers: dict[str, str],
                                              env: dict[str, list]) -> None:
    assert client.get(URL, headers=superuser_token_headers).json()["checked_at"] is None  # prima del controllo nessun avviso
    body = client.post(f"{URL}check", headers=superuser_token_headers).json()
    assert body["available"] is True and body["can_update"] is True
    assert body["behind"] == 2 and body["commits"] == ["Nuova fonte", "Correzione"]
    assert body["checked_at"] and len(env["checks"]) == 1
    assert client.get(URL, headers=superuser_token_headers).json()["available"] is True  # resta in memoria


def test_apply_exits_with_code_four(client: TestClient, superuser_token_headers: dict[str, str],
                                    env: dict[str, list]) -> None:
    client.post(f"{URL}check", headers=superuser_token_headers)
    response = client.post(f"{URL}apply", headers=superuser_token_headers)
    assert response.status_code == 200 and response.json()["updating"] is True
    assert env["exits"] == [4]


def test_second_click_while_updating_is_ignored(client: TestClient, superuser_token_headers: dict[str, str],
                                                env: dict[str, list]) -> None:
    client.post(f"{URL}check", headers=superuser_token_headers)
    client.post(f"{URL}apply", headers=superuser_token_headers)
    response = client.post(f"{URL}apply", headers=superuser_token_headers)
    assert response.status_code == 200 and response.json()["updating"] is True
    assert env["exits"] == [4]  # una sola uscita, un solo thread in attesa


def test_apply_without_new_version_is_refused(client: TestClient, superuser_token_headers: dict[str, str],
                                              env: dict[str, list], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service, "checker", lambda repo: UpdateCheck(ok=True))
    client.post(f"{URL}check", headers=superuser_token_headers)
    assert client.post(f"{URL}apply", headers=superuser_token_headers).status_code == 409
    assert env["exits"] == []


def test_blocked_update_is_refused(client: TestClient, superuser_token_headers: dict[str, str],
                                   env: dict[str, list], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service, "checker",
                        lambda repo: UpdateCheck(ok=True, behind=1, commits=["x"], problem="Ci sono modifiche locali"))
    body = client.post(f"{URL}check", headers=superuser_token_headers).json()
    assert body["available"] is True and body["can_update"] is False
    response = client.post(f"{URL}apply", headers=superuser_token_headers)
    assert response.status_code == 409 and "modifiche locali" in response.json()["detail"]
    assert env["exits"] == []


def test_failed_update_signal_is_shown_and_dismissed(client: TestClient, superuser_token_headers: dict[str, str],
                                                     env: dict[str, list], tmp_path: Path) -> None:
    (tmp_path / service.FAILED_SIGNAL).write_text("2026-12-03T10:00:00\n", encoding="utf-8")
    assert client.get(URL, headers=superuser_token_headers).json()["failed_at"] == "2026-12-03T10:00:00"
    assert client.delete(f"{URL}failure", headers=superuser_token_headers).status_code == 200
    assert client.get(URL, headers=superuser_token_headers).json()["failed_at"] is None
    assert not (tmp_path / service.FAILED_SIGNAL).exists()


def test_periodic_check_every_six_hours(env: dict[str, list]) -> None:
    clock = [1000.0]
    service.poll_updates(now=lambda: clock[0], background=False)
    assert len(env["checks"]) == 1  # all'avvio
    clock[0] += 5 * 3600
    service.poll_updates(now=lambda: clock[0], background=False)
    assert len(env["checks"]) == 1
    clock[0] += 3600
    service.poll_updates(now=lambda: clock[0], background=False)
    assert len(env["checks"]) == 2


def test_periodic_check_off_without_launcher(env: dict[str, list], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "UPDATE_ON_EXIT", False)
    service.poll_updates(now=lambda: 1000.0, background=False)
    assert env["checks"] == []


def test_signal_name_matches_launcher_script() -> None:
    """Stesso nome del segnale in scripts/windows/aggiorna.ps1 (test di contratto)."""
    script = Path(__file__).parents[3] / "scripts" / "windows" / "aggiorna.ps1"
    assert service.FAILED_SIGNAL in script.read_text(encoding="utf-8-sig")


def test_wait_and_exit_uses_given_code() -> None:
    exits: list[int] = []
    restart.wait_and_exit(4, sleep=lambda s: None, exit_fn=exits.append, wait=1)
    assert exits == [4]
