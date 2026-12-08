"""Corsie della coda: le azioni dell'utente non aspettano i lavori lunghi di sfondo."""

import threading
import time
from datetime import UTC, datetime, timedelta

import pytest
from sqlmodel import Session, delete

from searchjob.core import tasks
from searchjob.core.db import engine


def _get(task_id):  # type: ignore[no-untyped-def]
    with Session(engine) as s:
        return s.get(tasks.Task, task_id)


def _set(task_id, **values) -> None:  # type: ignore[no-untyped-def]
    with Session(engine) as s:
        task = s.get(tasks.Task, task_id)
        for key, value in values.items():
            setattr(task, key, value)
        s.add(task)
        s.commit()


@pytest.fixture()
def empty_queue(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    db.exec(delete(tasks.Task))  # type: ignore[call-overload]  (isola dai task lasciati da altri test)
    db.commit()
    monkeypatch.setattr(tasks, "_worker_started", datetime.min.replace(tzinfo=UTC))  # start_worker di altri test


def test_lane_declared_at_register_default_background() -> None:
    tasks.register("t.lane.ui", lambda p: {}, lane="interactive")
    tasks.register("t.lane.bg", lambda p: {})
    assert tasks.lane_of("t.lane.ui") == "interactive"
    assert tasks.lane_of("t.lane.bg") == "background"
    assert tasks.lane_of("t.lane.mai.registrato") == "background"


@pytest.mark.usefixtures("empty_queue")
def test_run_pending_filters_by_lane() -> None:
    tasks.register("t.lane.ui2", lambda p: {"ok": 1}, lane="interactive")
    tasks.register("t.lane.bg2", lambda p: {"ok": 2})
    ui, bg = tasks.submit("t.lane.ui2", {}), tasks.submit("t.lane.bg2", {})
    assert tasks.run_pending(ignore_schedule=True, lane="interactive") == 1
    assert _get(ui.id).status == "done" and _get(bg.id).status == "queued"
    assert tasks.run_pending(ignore_schedule=True, lane="background") == 1
    assert _get(bg.id).status == "done"


@pytest.mark.usefixtures("empty_queue")
def test_unknown_kind_runs_in_background_lane_and_fails_clearly() -> None:
    t = tasks.submit("t.lane.sconosciuto", {})
    assert tasks.run_pending(ignore_schedule=True, lane="interactive") == 0
    tasks.run_pending(ignore_schedule=True, lane="background")
    assert _get(t.id).status == "error" and "sconosciut" in _get(t.id).error


@pytest.mark.usefixtures("empty_queue")
def test_claim_is_atomic() -> None:
    calls = {"n": 0}

    def count(_p: dict) -> dict:
        calls["n"] += 1
        return {}

    tasks.register("t.lane.claim", count)
    t = tasks.submit("t.lane.claim", {})
    assert tasks._claim(t.id) is True
    assert tasks._claim(t.id) is False  # già preso da un altro thread
    _set(t.id, status="queued")
    tasks._run_one(t.id)
    tasks._run_one(t.id)  # il secondo non lo riesegue
    assert calls["n"] == 1 and _get(t.id).status == "done"


@pytest.mark.usefixtures("empty_queue")
def test_interactive_task_not_blocked_by_long_background_task() -> None:
    release, started = threading.Event(), threading.Event()

    def long_search(_p: dict) -> dict:
        started.set()
        release.wait(10)
        return {}

    tasks.register("t.lane.lunga", long_search)
    tasks.register("t.lane.estrai", lambda p: {"ok": True}, lane="interactive")
    slow = tasks.submit("t.lane.lunga", {})
    stop = threading.Event()
    threads = tasks.start_worker(interval=0.02, stop=stop)
    try:
        assert started.wait(5)
        quick = tasks.submit("t.lane.estrai", {})
        deadline = time.monotonic() + 5
        while _get(quick.id).status != "done" and time.monotonic() < deadline:
            time.sleep(0.05)
        assert _get(quick.id).status == "done"
        assert _get(slow.id).status == "running"
    finally:
        release.set()
        stop.set()
        for thread in threads:
            thread.join(5)
    assert _get(slow.id).status == "done"


@pytest.mark.usefixtures("empty_queue")
def test_recover_stuck_marks_unknown_and_stale_tasks_as_error() -> None:
    now = datetime.now(UTC)
    tasks.register("t.lane.ok", lambda p: {})
    unknown = tasks.submit("t.lane.non.esiste", {})
    old_queue = tasks.submit("t.lane.ok", {})
    _set(old_queue.id, run_after=now - timedelta(hours=7))
    orphan = tasks.submit("t.lane.ok", {})
    _set(orphan.id, status="running", updated_at=now - timedelta(minutes=30))
    fresh = tasks.submit("t.lane.ok", {})
    later = tasks.submit("t.lane.ok", {})
    _set(later.id, run_after=now + timedelta(seconds=5))
    assert tasks.recover_stuck() == 3
    for task in (unknown, old_queue, orphan):
        stuck = _get(task.id)
        assert stuck.status == "error" and "Riprova" in stuck.error
    assert _get(fresh.id).status == "queued" and _get(later.id).status == "queued"
    assert tasks.requeue(old_queue.id).status == "queued"  # «Riprova» funziona


@pytest.mark.usefixtures("empty_queue")
def test_recover_stuck_leaves_task_running_in_this_process() -> None:
    tasks.register("t.lane.ok2", lambda p: {})
    t = tasks.submit("t.lane.ok2", {})
    _set(t.id, status="running", updated_at=datetime.now(UTC) - timedelta(hours=2))
    tasks._active.add(t.id)
    try:
        assert tasks.recover_stuck() == 0
    finally:
        tasks._active.discard(t.id)
    assert _get(t.id).status == "running"


@pytest.mark.usefixtures("empty_queue")
def test_submit_debounced_coalesces_and_postpones() -> None:
    payload = {"profile_id": "p-1"}
    first = tasks.submit_debounced("t.lane.check", payload, delay=5)
    for _ in range(19):
        again = tasks.submit_debounced("t.lane.check", dict(payload), delay=5)
        assert again.id == first.id
    other = tasks.submit_debounced("t.lane.check", {"profile_id": "p-2"}, delay=5)
    assert other.id != first.id
    task = _get(first.id)
    run_after = task.run_after if task.run_after.tzinfo else task.run_after.replace(tzinfo=UTC)
    assert run_after > datetime.now(UTC) + timedelta(seconds=3)


@pytest.mark.usefixtures("empty_queue")
def test_submit_debounced_does_not_reuse_running_task() -> None:
    first = tasks.submit_debounced("t.lane.check2", {}, delay=5)
    _set(first.id, status="running")
    second = tasks.submit_debounced("t.lane.check2", {}, delay=5)
    assert second.id != first.id and _get(second.id).status == "queued"


def test_every_task_kind_registered_in_the_right_lane() -> None:
    import searchjob.main  # noqa: F401  (registra tutti i tipi come all'avvio)

    expected = {
        "document.extract": "interactive", "document.analyze": "interactive", "interview.prep": "interactive",
        "job.import": "interactive", "application.form": "interactive", "devmode.run": "interactive",
        "search.run": "background", "profile.checks": "background", "discovery.run": "discovery",
        "esco.scarica": "downloads", "affinita.scarica": "downloads",  # minuti di rete: non fermano la ricerca
    }
    for kind, lane in expected.items():
        assert tasks.is_registered(kind), kind
        assert tasks.lane_of(kind) == lane, kind
    assert set(tasks.LANES) == {"interactive", "background", "discovery", "downloads"}


@pytest.mark.usefixtures("empty_queue")
def test_recover_stuck_counts_queue_hours_from_worker_start(monkeypatch: pytest.MonkeyPatch) -> None:
    """PC spento la notte: i task in coda da ieri non scadono appena i worker ripartono."""
    now = datetime.now(UTC)
    tasks.register("t.lane.notte", lambda p: {})
    t = tasks.submit("t.lane.notte", {})
    _set(t.id, run_after=now - timedelta(hours=10))
    monkeypatch.setattr(tasks, "_worker_started", now - timedelta(hours=1))
    assert tasks.recover_stuck() == 0
    assert _get(t.id).status == "queued"


@pytest.mark.usefixtures("empty_queue")
def test_fail_stuck_does_not_overwrite_task_changed_after_read() -> None:
    """Il task finisce tra la lettura e la scrittura: «done» resta «done»."""
    tasks.register("t.lane.fine", lambda p: {})
    t = tasks.submit("t.lane.fine", {})
    _set(t.id, status="running")
    stale = _get(t.id)
    _set(t.id, status="done", updated_at=datetime.now(UTC) + timedelta(seconds=1))
    with Session(engine) as s:
        assert tasks._fail_stuck(s, stale, "prova") is False
        s.commit()
    assert _get(t.id).status == "done"
