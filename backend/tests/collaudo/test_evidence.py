"""Prove di una prova: ora d'inizio in memoria e righe del Monitor tra `inizio − 30 s` e `fine` (Review Focus 5)."""

from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from searchjob import collaudo, monitor
from searchjob.collaudo import evidence
from searchjob.monitor import MonitorEntry
from searchjob.monitor.schemas import AffinityEvent


@pytest.fixture(autouse=True)
def _clean_monitor() -> Generator[None]:
    monitor.clear()
    yield
    monitor.clear()


def _entry(n: int, at: datetime) -> MonitorEntry:
    return MonitorEntry(id=f"finto:{n}", at=at, row_id=f"r{n}", phase="info", event=AffinityEvent(jobs=n))


def _fake_buffer(monkeypatch: pytest.MonkeyPatch, entries: list[MonitorEntry]) -> None:
    def fake_since(last_id: str | None) -> tuple[bool, list[MonitorEntry]]:
        if last_id is None:
            return False, list(entries)
        return False, [e for e in entries if int(e.id.split(":")[1]) > int(last_id.split(":")[1])]
    monkeypatch.setattr(evidence, "since", fake_since)


def test_rows_inside_window_only(reg: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    r = collaudo.open_round(None)
    _fake_buffer(monkeypatch, [])
    start = collaudo.begin("capo", "AVV-01")
    later = start  # la prova finisce subito dopo: una voce a metà prova sta all'inizio
    entries = [_entry(1, start - timedelta(seconds=40)), _entry(2, start - timedelta(seconds=20)),
               _entry(3, later), _entry(4, datetime.now(UTC) + timedelta(minutes=5))]
    _fake_buffer(monkeypatch, entries)
    a = collaudo.record("capo", collaudo.AttemptIn(voce="AVV-01", esito="ok"))
    partial, rows = collaudo.monitor_rows(r, "AVV-01", a.prova)
    assert [e.id for e in rows] == ["finto:2", "finto:3"]
    assert partial is False and a.monitor_parziale is False


def test_rows_capped_at_300_latest(reg: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    r = collaudo.open_round(None)
    _fake_buffer(monkeypatch, [])
    start = collaudo.begin("capo", "AVV-01")
    _fake_buffer(monkeypatch, [_entry(n, start - timedelta(milliseconds=400 - n)) for n in range(1, 351)])
    a = collaudo.record("capo", collaudo.AttemptIn(voce="AVV-01", esito="ok"))
    partial, rows = collaudo.monitor_rows(r, "AVV-01", a.prova)
    assert len(rows) == 300 and rows[0].id == "finto:51" and rows[-1].id == "finto:350" and partial


def test_buffer_shorter_than_attempt_is_partial(reg: Path) -> None:
    r = collaudo.open_round(None)
    monitor.publish(AffinityEvent(jobs=1))
    collaudo.begin("capo", "AVV-01")
    for n in range(monitor.bus.MAX_ENTRIES + 10):  # la voce vista all'inizio esce dal buffer
        monitor.publish(AffinityEvent(jobs=n))
    a = collaudo.record("capo", collaudo.AttemptIn(voce="AVV-01", esito="ok"))
    assert a.monitor_parziale and collaudo.monitor_rows(r, "AVV-01", a.prova)[0]


def test_server_restart_between_begin_and_outcome(reg: Path) -> None:
    collaudo.open_round(None)
    monitor.publish(AffinityEvent(jobs=1))
    collaudo.begin("capo", "AVV-01")
    monitor.restart()  # come un riavvio del Monitor: id d'avvio nuovo
    assert collaudo.record("capo", collaudo.AttemptIn(voce="AVV-01", esito="ok")).monitor_parziale
    collaudo.begin("capo", "AVV-02")
    evidence.forget()  # come un riavvio del server: l'inizio in memoria è perso
    a = collaudo.record("capo", collaudo.AttemptIn(voce="AVV-02", esito="ok"))
    assert a.inizio_stimato and a.monitor_parziale


def test_real_buffer_rows_copied(reg: Path) -> None:
    r = collaudo.open_round(None)
    collaudo.begin("capo", "AVV-01")
    monitor.publish(AffinityEvent(jobs=7))
    a = collaudo.record("capo", collaudo.AttemptIn(voce="AVV-01", esito="ok"))
    partial, rows = collaudo.monitor_rows(r, "AVV-01", a.prova)
    assert not partial and [e.event.jobs for e in rows] == [7]  # type: ignore[union-attr]


def test_missing_rows_file(reg: Path) -> None:
    r = collaudo.open_round(None)
    assert collaudo.monitor_rows(r, "AVV-01", 9) == (True, [])
    with pytest.raises(ValueError):
        collaudo.monitor_rows(r, "../AVV-01", 1)
