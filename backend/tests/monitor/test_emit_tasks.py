"""Lavori e pianificazioni nel monitor: `core/tasks.py` chiama un osservatore che `monitor/hooks.py` registra.

Il monitor non cambia mai l'esito di un lavoro: un osservatore guasto si ignora, le eccezioni del lavoro restano.
"""

import contextlib
import threading
from collections.abc import Callable, Generator, Iterator
from typing import Any

import httpx
import pytest
from sqlmodel import Session

from searchjob import monitor
from searchjob.core import tasks
from searchjob.core.db import engine
from searchjob.monitor import hooks
from searchjob.monitor.schemas import LinksEvent, MonitorEntry


@pytest.fixture(autouse=True)
def _empty(monkeypatch: pytest.MonkeyPatch) -> Generator[None]:
    monkeypatch.setattr(tasks, "_observer", hooks.OBSERVER)  # un altro test può averlo tolto
    monitor.clear()
    yield
    monitor.clear()


def _entries() -> list[MonitorEntry]:
    return monitor.since(None)[1]


def _activity(name: str) -> list[MonitorEntry]:
    return [e for e in _entries() if e.event.type == "attivita" and e.event.name == name]


def _task(task_id: Any) -> tasks.Task:
    with Session(engine) as s:
        task = s.get(tasks.Task, task_id)
        assert task is not None
        return task


def _run(kind: str, fn: Callable[[dict], dict], payload: dict | None = None, **kw: Any) -> tasks.Task:
    tasks.register(kind, fn, **kw)
    task = tasks.submit(kind, payload or {})
    tasks.run_pending(ignore_schedule=True)
    return _task(task.id)


def test_done_task_opens_and_closes_its_row() -> None:
    task = _run("t.mon.ok", lambda p: {"ok": True})
    rows = _activity("t.mon.ok")
    assert [e.phase for e in rows] == ["inizio", "fine"] and task.status == "done"
    start, end = (e.event for e in rows)
    assert start.kind == "lavoro" and start.status == "in_corso" and start.attempt == 1  # type: ignore[union-attr]
    assert end.status == "fatto" and end.seconds is not None and end.failure is None  # type: ignore[union-attr]
    assert rows[0].row_id == rows[1].row_id == rows[0].activity_id


def test_failed_task_has_category_and_class_never_the_message() -> None:
    def boom(_p: dict) -> dict:
        raise ValueError("messaggio-spia-lavoro")

    task = _run("t.mon.boom", boom)
    end = _activity("t.mon.boom")[-1].event
    assert end.status == "errore" and task.status == "error"  # type: ignore[union-attr]
    assert end.failure is not None and end.failure.category == "interno"  # type: ignore[union-attr]
    assert end.failure.error_class == "ValueError"  # type: ignore[union-attr]
    assert "messaggio-spia-lavoro" not in str([e.model_dump() for e in _entries()])
    assert "messaggio-spia-lavoro" in (task.error or "")  # l'errore per l'utente resta com'era


def test_network_error_is_a_retry_then_the_next_attempt() -> None:
    def flaky(_p: dict) -> dict:
        raise httpx.ConnectError("rete giù")

    task = _run("t.mon.flaky", flaky)
    first = _activity("t.mon.flaky")[-1].event
    assert task.status == "queued" and first.status == "riprova"  # type: ignore[union-attr]
    assert first.failure is not None and first.failure.category == "rete"  # type: ignore[union-attr]
    tasks.run_pending(ignore_schedule=True)
    second = [e.event for e in _activity("t.mon.flaky") if e.phase == "inizio"][-1]
    assert second.attempt == 2  # type: ignore[union-attr]


def test_unknown_kind_closes_with_an_error() -> None:
    task = tasks.submit("t.mon.mai.registrato", {})
    tasks.run_pending(ignore_schedule=True)
    end = _activity("t.mon.mai.registrato")[-1].event
    assert _task(task.id).status == "error" and end.status == "errore"  # type: ignore[union-attr]
    assert end.failure is not None and end.failure.error_class == "RuntimeError"  # type: ignore[union-attr]


def test_kind_that_is_not_an_identifier_still_shows_the_row() -> None:
    task = tasks.submit("Tipo Strano/Con Spazi", {})
    tasks.run_pending(ignore_schedule=True)
    rows = [e for e in _entries() if e.event.type == "attivita" and e.event.kind == "lavoro"]
    assert _task(task.id).status == "error"
    assert rows and rows[-1].event.name == "" and rows[-1].event.status == "errore"  # type: ignore[union-attr]


def test_report_updates_the_percentage_only() -> None:
    def steps(_p: dict) -> dict:
        tasks.report(40, "Leggo fase-spia-report")
        return {}

    _run("t.mon.report", steps)
    rows = _activity("t.mon.report")
    info = [e for e in rows if e.phase == "info"]
    assert [e.event.progress for e in info] == [40]  # type: ignore[union-attr]
    assert info[0].row_id == rows[0].row_id
    assert "fase-spia-report" not in str([e.model_dump() for e in _entries()])


def test_events_inside_a_task_belong_to_its_row() -> None:
    _run("t.mon.child", lambda p: monitor.publish(LinksEvent(checked=3, dead=1)) or {})
    head = _activity("t.mon.child")[0]
    child = next(e for e in _entries() if e.event.type == "link")
    assert child.activity_id == head.row_id


def test_two_lanes_at_once_keep_their_own_rows() -> None:
    together = threading.Barrier(2, timeout=10)

    def work(n: int) -> Callable[[dict], dict]:
        def run(_p: dict) -> dict:
            together.wait()
            monitor.publish(LinksEvent(checked=n, dead=0))
            together.wait()
            return {}
        return run

    tasks.register("t.mon.lane.a", work(1), lane="interactive")
    tasks.register("t.mon.lane.b", work(2), lane="discovery")
    tasks.submit("t.mon.lane.a", {})
    tasks.submit("t.mon.lane.b", {})
    threads = [threading.Thread(target=tasks.run_pending, kwargs={"ignore_schedule": True, "lane": lane})
               for lane in ("interactive", "discovery")]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=20)
    heads = {name: _activity(name)[0].row_id for name in ("t.mon.lane.a", "t.mon.lane.b")}
    links = {e.event.checked: e.activity_id for e in _entries() if e.event.type == "link"}  # type: ignore[union-attr]
    assert links == {1: heads["t.mon.lane.a"], 2: heads["t.mon.lane.b"]}


def _periodic(monkeypatch: pytest.MonkeyPatch, *fns: Callable[[], None]) -> None:
    monkeypatch.setattr(tasks, "_PERIODIC", [])  # solo le pianificazioni del test (errore 685)
    for fn in fns:
        tasks.register_periodic(fn)
    tasks.run_periodic()


def test_quiet_periodic_does_not_appear(monkeypatch: pytest.MonkeyPatch) -> None:
    def poll_quiet() -> None:
        return None

    _periodic(monkeypatch, poll_quiet)
    assert _entries() == []


def test_periodic_with_events_appears_with_its_name(monkeypatch: pytest.MonkeyPatch) -> None:
    def poll_noisy() -> None:
        monitor.publish(LinksEvent(checked=2, dead=0))

    _periodic(monkeypatch, poll_noisy)
    rows = _activity("poll_noisy")
    assert [e.phase for e in rows] == ["inizio", "fine"]
    assert rows[0].event.kind == "pianificazione" and rows[-1].event.status == "fatto"  # type: ignore[union-attr]
    link = next(e for e in _entries() if e.event.type == "link")
    assert link.activity_id == rows[0].row_id


def test_failed_periodic_appears_and_the_next_one_still_runs(monkeypatch: pytest.MonkeyPatch) -> None:
    ran: list[str] = []

    def poll_broken() -> None:
        raise RuntimeError("pianificazione-spia")

    _periodic(monkeypatch, poll_broken, lambda: ran.append("dopo"))
    end = _activity("poll_broken")[-1].event
    assert end.status == "errore" and end.failure is not None  # type: ignore[union-attr]
    assert ran == ["dopo"] and "pianificazione-spia" not in str([e.model_dump() for e in _entries()])


class _Broken:
    """Osservatore guasto in ogni punto: apertura, uscita, fine, percentuale."""

    def __init__(self, where: str) -> None:
        self.where = where

    @contextlib.contextmanager
    def task(self, kind: str, attempt: int) -> Iterator[Callable[[str, BaseException | None], None]]:
        if self.where == "apertura":
            raise RuntimeError("osservatore rotto")

        def finish(status: str, exc: BaseException | None) -> None:
            if self.where == "fine":
                raise RuntimeError("osservatore rotto")

        yield finish
        if self.where == "uscita":
            raise RuntimeError("osservatore rotto")

    def progress(self, percent: int) -> None:
        raise RuntimeError("osservatore rotto")

    @contextlib.contextmanager
    def periodic(self, name: str) -> Iterator[None]:
        if self.where == "apertura":
            raise RuntimeError("osservatore rotto")
        yield
        if self.where == "uscita":
            raise RuntimeError("osservatore rotto")


@pytest.mark.parametrize("where", ["apertura", "uscita", "fine"])
def test_broken_observer_never_changes_the_task(monkeypatch: pytest.MonkeyPatch, where: str) -> None:
    monkeypatch.setattr(tasks, "_observer", _Broken(where))

    def steps(_p: dict) -> dict:
        tasks.report(30, "fase")
        return {"fatto": 1}

    def boom(_p: dict) -> dict:
        raise ValueError("errore del lavoro")

    done = _run(f"t.mon.rotto.ok.{where}", steps)
    failed = _run(f"t.mon.rotto.ko.{where}", boom)
    assert done.status == "done" and done.result == {"fatto": 1} and done.progress == 100
    assert failed.status == "error" and "errore del lavoro" in (failed.error or "")


@pytest.mark.parametrize("where", ["apertura", "uscita"])
def test_broken_observer_never_stops_a_periodic(monkeypatch: pytest.MonkeyPatch, where: str) -> None:
    monkeypatch.setattr(tasks, "_observer", _Broken(where))
    ran: list[str] = []
    _periodic(monkeypatch, lambda: ran.append("prima"), lambda: ran.append("dopo"))
    assert ran == ["prima", "dopo"]


def test_observer_failing_on_an_error_does_not_hide_the_error(monkeypatch: pytest.MonkeyPatch,
                                                               caplog: pytest.LogCaptureFixture) -> None:
    class FailsOnError(_Broken):
        @contextlib.contextmanager
        def periodic(self, name: str) -> Iterator[None]:
            try:
                yield
            except Exception:
                raise RuntimeError("osservatore rotto") from None

    def poll_broken() -> None:
        raise LookupError("errore della pianificazione")

    monkeypatch.setattr(tasks, "_observer", FailsOnError("nessuno"))
    with caplog.at_level("ERROR", logger="searchjob"):
        _periodic(monkeypatch, poll_broken)
    logged = [r.exc_info[1] for r in caplog.records if r.exc_info]
    assert [type(e) for e in logged] == [LookupError]  # l'errore vero, non quello dell'osservatore


def test_without_observer_tasks_work_as_before(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tasks, "_observer", None)
    task = _run("t.mon.senza", lambda p: tasks.report(10, "x") or {"ok": 1})
    assert task.status == "done" and task.result == {"ok": 1} and _entries() == []


def test_every_registered_task_has_an_italian_label() -> None:
    """Il monitor e il pannello «Attività» mostrano il nome di `task_labels`: nessun lavoro dell'app senza."""
    from searchjob.core.task_labels import LABELS
    from searchjob.main import app  # noqa: F401 - importa tutte le rotte, che registrano i lavori

    ours = {kind for kind, fn in tasks._registry.items() if getattr(fn, "__module__", "").startswith("searchjob.")}
    assert ours and ours <= set(LABELS), sorted(ours - set(LABELS))


def test_set_observer_replaces_the_hook(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tasks, "_observer", None)
    tasks.set_observer(hooks.OBSERVER)
    assert tasks._observer is hooks.OBSERVER
