import subprocess
from pathlib import Path
from typing import Any

import pytest
from sqlmodel import Session, delete

from searchjob.ai.models import ProviderConnection
from searchjob.assistant.devmode import available
from searchjob.core.config import settings
from searchjob.settings.service import update_settings

API = settings.API_V1_STR


def _git_repo(path: Path) -> Path:
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    return path


def test_availability_reasons(tmp_path: Path, db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    db.exec(delete(ProviderConnection))  # type: ignore[call-overload]
    db.commit()
    ok, reason = available.availability(db, tmp_path)
    assert not ok and "copia git" in (reason or "")
    repo = _git_repo(tmp_path / "repo")
    monkeypatch.setattr(available.shutil, "which", lambda name: f"/usr/bin/{name}")  # anche fuori da Linux
    monkeypatch.setattr(available, "sdk_installed", lambda: False)
    assert "dev-agent" in (available.availability(db, repo)[1] or "")
    monkeypatch.setattr(available, "sdk_installed", lambda: True)
    assert "Anthropic" in (available.availability(db, repo)[1] or "")
    db.add(ProviderConnection(kind="api", provider="anthropic", label="cloud"))
    db.commit()
    assert available.availability(db, repo) == (True, None)


def test_dev_mode_admin_only_and_off_by_default(client: Any, superuser_token_headers: dict[str, str],
                                                normal_user_token_headers: dict[str, str], db: Session,
                                                monkeypatch: pytest.MonkeyPatch) -> None:
    update_settings(db, {"dev_mode": None})
    url = f"{API}/settings/dev-mode"
    state = client.get(url, headers=superuser_token_headers).json()
    assert state["enabled"] is False
    assert client.get(url, headers=normal_user_token_headers).status_code == 403
    assert client.put(url, json={"enabled": True}, headers=normal_user_token_headers).status_code == 403
    monkeypatch.setattr(available, "availability", lambda session, repo=None: (False, "Serve una copia git"))
    r = client.put(url, json={"enabled": True}, headers=superuser_token_headers)
    assert r.status_code == 409 and "git" in r.json()["detail"]
    monkeypatch.setattr(available, "availability", lambda session, repo=None: (True, None))
    assert client.put(url, json={"enabled": True}, headers=superuser_token_headers).json()["enabled"] is True
    assert client.put(url, json={"enabled": False}, headers=superuser_token_headers).json()["enabled"] is False
