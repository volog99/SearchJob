import httpx
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from searchjob.core import tasks
from searchjob.core.config import settings
from searchjob.core.db import engine


def _get(task_id):  # type: ignore[no-untyped-def]
    with Session(engine) as s:
        return s.get(tasks.Task, task_id)


def test_submit_and_run_done() -> None:
    tasks.register("t.ok", lambda p: {"echo": p["x"]})
    t = tasks.submit("t.ok", {"x": 1})
    tasks.run_pending(ignore_schedule=True)
    done = _get(t.id)
    assert done.status == "done" and done.result == {"echo": 1} and done.progress == 100


def test_exception_sets_error_with_message() -> None:
    def boom(_p: dict) -> dict:
        raise ValueError("documento illeggibile")

    tasks.register("t.boom", boom)
    t = tasks.submit("t.boom", {})
    tasks.run_pending(ignore_schedule=True)
    failed = _get(t.id)
    assert failed.status == "error" and "documento illeggibile" in failed.error


def test_transport_error_retried_then_error_after_3() -> None:
    calls = {"n": 0}

    def flaky(_p: dict) -> dict:
        calls["n"] += 1
        raise httpx.ConnectError("rete giù")

    tasks.register("t.flaky", flaky)
    t = tasks.submit("t.flaky", {})
    for _ in range(5):
        tasks.run_pending(ignore_schedule=True)
    final = _get(t.id)
    assert calls["n"] == 3 and final.status == "error" and final.attempts == 3


def test_single_attempt_kind_is_never_retried() -> None:
    """Un'azione che può aver già prodotto effetti fuori (il modulo d'invio) non si ripete da sola."""
    calls = {"n": 0}

    def once(_p: dict) -> dict:
        calls["n"] += 1
        raise httpx.ConnectError("rete giù")

    tasks.register("t.once", once, max_attempts=1)
    t = tasks.submit("t.once", {})
    for _ in range(3):
        tasks.run_pending(ignore_schedule=True)
    assert calls["n"] == 1 and _get(t.id).status == "error"


def test_the_form_task_has_a_single_attempt() -> None:
    from searchjob.applications.forms import run  # noqa: F401 - registra `application.form`

    assert tasks.max_attempts_of("application.form") == 1
    assert tasks.max_attempts_of("tipo.mai.registrato") == tasks.MAX_ATTEMPTS


def test_retry_endpoint_requeues(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    tasks.register("t.boom2", lambda p: (_ for _ in ()).throw(RuntimeError("x")))
    t = tasks.submit("t.boom2", {})
    tasks.run_pending(ignore_schedule=True)
    r = client.post(f"{settings.API_V1_STR}/tasks/{t.id}/retry", headers=superuser_token_headers)
    assert r.status_code == 200 and r.json()["status"] == "queued"
    g = client.get(f"{settings.API_V1_STR}/tasks/{t.id}", headers=superuser_token_headers)
    assert g.json()["status"] == "queued"


def test_periodic_error_is_logged(caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch) -> None:
    """B20: una pianificazione rotta non ferma il worker ma lascia traccia nel registro."""
    def broken() -> None:
        raise RuntimeError("pianificazione rotta")

    # elenco isolato: le pianificazioni vere girerebbero sul database condiviso del worker xdist (errore 685)
    ran: list[str] = []
    monkeypatch.setattr(tasks, "_PERIODIC", [])
    tasks.register_periodic(broken)
    tasks.register_periodic(lambda: ran.append("dopo"))
    with caplog.at_level("ERROR", logger="searchjob"):
        tasks.run_periodic()
    assert any(r.exc_info and "pianificazione rotta" in str(r.exc_info[1]) for r in caplog.records)
    assert ran == ["dopo"]


def test_periodic_error_test_skips_real_schedules(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Errore 685: il test qui sopra non deve eseguire le pianificazioni registrate da altri moduli."""
    calls: list[str] = []
    monkeypatch.setattr(tasks, "_PERIODIC", [lambda: calls.append("estranea")])
    test_periodic_error_is_logged(caplog, monkeypatch)
    assert calls == []
