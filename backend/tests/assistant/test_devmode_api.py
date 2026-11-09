import shutil as _shutil
import subprocess
import uuid
from pathlib import Path
from typing import Any

import pytest
from sqlmodel import Session

from searchjob.assistant.devmode import available, rollback, run
from searchjob.core.config import settings
from searchjob.settings.service import update_settings
from tests.assistant.test_devmode_run import FakeDevAgent

pytestmark = pytest.mark.skipif(_shutil.which("bwrap") is None, reason="la suite gira solo nel sandbox bubblewrap")

API = settings.API_V1_STR


@pytest.fixture()
def env(client: Any, superuser_token_headers: dict[str, str], db: Session, tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    r = tmp_path / "progetto"
    subprocess.run(["git", "init", "-q", "-b", "main", str(r)], check=True)
    (r / "backend" / "tests").mkdir(parents=True)
    (r / "backend" / "tests" / "test_ok.py").write_text("def test_ok():\n    assert True\n")
    (r / "app.txt").write_text("versione 1\n")
    git = ["git", "-C", str(r), "-c", "user.name=T", "-c", "user.email=t@example.com"]
    subprocess.run([*git, "add", "-A"], check=True)
    subprocess.run([*git, "commit", "-qm", "inizio"], check=True)
    monkeypatch.setattr(available, "REPO", r)
    monkeypatch.setattr(rollback, "data_dir", lambda: tmp_path / "data")  # mai il data/ vero
    monkeypatch.setattr(run, "agent_factory", lambda session: FakeDevAgent())
    update_settings(db, {"dev_mode": True})
    yield {"client": client, "h": superuser_token_headers, "repo": r, "db": db, "data": tmp_path / "data"}
    update_settings(db, {"dev_mode": None})


def _create(env: dict[str, Any], task: str = "versione 2") -> str:
    r = env["client"].post(f"{API}/dev-changes", json={"task": task}, headers=env["h"])
    assert r.status_code == 200, r.text
    run.wait(uuid.UUID(r.json()["id"]))  # la modifica gira su un thread proprio
    return r.json()["id"]


def test_full_flow_apply_and_undo(env: dict[str, Any]) -> None:
    client, h, repo = env["client"], env["h"], env["repo"]
    cid = _create(env)
    detail = client.get(f"{API}/dev-changes/{cid}", headers=h).json()
    assert detail["status"] == "pronta" and detail["files"] == ["app.txt"] and "versione 2" in detail["diff"]
    assert any(c["id"] == cid for c in client.get(f"{API}/dev-changes", headers=h).json())
    applied = client.post(f"{API}/dev-changes/{cid}/apply", headers=h)
    assert applied.status_code == 200 and applied.json()["status"] == "applicata"
    assert (repo / "app.txt").read_text() == "versione 2\n"
    assert (env["data"] / rollback.PENDING).exists()  # se la nuova versione non partisse, avvio.sh tornerebbe qui
    assert client.post(f"{API}/dev-changes/{cid}/apply", headers=h).status_code == 409
    undone = client.post(f"{API}/dev-changes/{cid}/undo", headers=h)
    assert undone.status_code == 200 and undone.json()["status"] == "annullata"
    assert (repo / "app.txt").read_text() == "versione 1\n"


def test_admin_only_and_mode_off(env: dict[str, Any], normal_user_token_headers: dict[str, str]) -> None:
    client, h = env["client"], env["h"]
    assert client.post(f"{API}/dev-changes", json={"task": "cambia il testo"}, headers=normal_user_token_headers).status_code == 403
    assert client.get(f"{API}/dev-changes", headers=normal_user_token_headers).status_code == 403
    update_settings(env["db"], {"dev_mode": False})
    r = client.post(f"{API}/dev-changes", json={"task": "cambia il testo"}, headers=h)
    assert r.status_code == 409 and "spenta" in r.json()["detail"]


def test_red_suite_cannot_apply_and_discard(env: dict[str, Any]) -> None:
    client, h, repo = env["client"], env["h"], env["repo"]
    (repo / "backend" / "tests" / "test_ok.py").write_text("def test_ok():\n    assert False\n")
    git = ["git", "-C", str(repo), "-c", "user.name=T", "-c", "user.email=t@example.com"]
    subprocess.run([*git, "commit", "-qam", "test rosso"], check=True)
    cid = _create(env)
    assert client.get(f"{API}/dev-changes/{cid}", headers=h).json()["status"] == "test_rossi"
    r = client.post(f"{API}/dev-changes/{cid}/apply", headers=h)
    assert r.status_code == 409 and "test" in r.json()["detail"]
    assert client.post(f"{API}/dev-changes/{cid}/discard", headers=h).json()["status"] == "scartata"
    assert not (repo / ".devmode" / cid.replace("-", "")).exists()


def test_apply_schedules_restart_only_with_launcher(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.api.routes import devmode as routes

    timers: list[tuple] = []

    class FakeThread:
        def __init__(self, target: Any, daemon: bool) -> None:
            timers.append((target, (3,)))

        def start(self) -> None:
            pass
    from types import SimpleNamespace
    monkeypatch.setattr(routes, "threading", SimpleNamespace(Thread=FakeThread))  # solo il riavvio, non i thread delle modifiche
    first = _create(env)
    env["client"].post(f"{API}/dev-changes/{first}/apply", headers=env["h"])
    assert timers == []  # senza scripts/avvio.sh non si esce
    monkeypatch.setattr(settings, "RESTART_ON_APPLY", True)
    env["client"].post(f"{API}/dev-changes/{first}/undo", headers=env["h"])
    assert timers and timers[0][1] == (3,)


def test_restart_waits_for_running_tasks(env: dict[str, Any]) -> None:
    from searchjob.api.routes import devmode as routes
    from searchjob.core.tasks import Task

    db = env["db"]
    busy = Task(kind="prova.lunga", payload={}, status="running")
    db.add(busy)
    db.commit()
    exits: list[int] = []
    sleeps: list[float] = []

    def fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)
        if len(sleeps) == 4:  # il task finisce mentre si aspetta
            busy.status = "done"
            db.add(busy)
            db.commit()
    routes._wait_and_exit(sleep=fake_sleep, exit_fn=exits.append, wait=10)
    assert exits == [3] and len(sleeps) >= 4  # non è uscito finché il task era in corso
