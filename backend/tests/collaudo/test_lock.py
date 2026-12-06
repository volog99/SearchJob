"""Blocco del registro: due processi che scrivono insieme non perdono righe né ripetono numeri (Review Focus 1)."""

import json
import multiprocessing
import os
import threading
from pathlib import Path

import pytest

from searchjob import collaudo
from searchjob.collaudo import lock, store

PER_PROCESS = 50


def _record_many(registry: str, docs: str, count: int) -> None:
    """Processo figlio: stesso registro, stessa voce, stessa colonna."""
    from searchjob.collaudo import store as child_store
    from searchjob.core.config import settings as child_settings

    child_settings.COLLAUDO_DIR = registry
    child_store.DOCS_DIR = Path(docs)
    for _ in range(count):
        collaudo.record("carlo", collaudo.AttemptIn(voce="AVV-01", esito="ok"))


def _open_one(registry: str, docs: str, out: multiprocessing.Queue[int]) -> None:
    from searchjob.collaudo import store as child_store
    from searchjob.core.config import settings as child_settings

    child_settings.COLLAUDO_DIR = registry
    child_store.DOCS_DIR = Path(docs)
    child_store._version = lambda: "abc1234"  # type: ignore[method-assign]
    out.put(collaudo.open_round(None).numero)


def _spawn(target: object, *args: object) -> list[multiprocessing.process.BaseProcess]:
    ctx = multiprocessing.get_context("spawn")  # come su Windows anche su Linux: nessuno stato copiato dal padre
    procs = [ctx.Process(target=target, args=args) for _ in range(2)]  # type: ignore[attr-defined]
    for p in procs:
        p.start()
    for p in procs:
        p.join(timeout=120)
        assert p.exitcode == 0
    return procs


def test_two_processes_same_item_no_lost_rows(reg: Path, docs: Path) -> None:
    r = collaudo.open_round(None)
    _spawn(_record_many, str(reg), str(docs), PER_PROCESS)
    raw = (reg / "giri" / r.cartella / "esiti.jsonl").read_bytes()
    lines = raw.split(b"\n")
    assert lines[-1] == b""  # ogni riga finisce con un a capo
    rows = [json.loads(line) for line in lines[:-1]]
    assert len(rows) == 2 * PER_PROCESS
    assert sorted(row["prova"] for row in rows) == list(range(1, 2 * PER_PROCESS + 1))


def test_concurrent_open_round_distinct_numbers(reg: Path, docs: Path) -> None:
    ctx = multiprocessing.get_context("spawn")
    out: multiprocessing.Queue[int] = ctx.Queue()
    _spawn(_open_one, str(reg), str(docs), out)
    numbers = sorted([out.get(timeout=10), out.get(timeout=10)])
    assert numbers == [1, 2]
    assert sorted(r.numero for r in collaudo.rounds()) == [1, 2]


def test_lock_held_too_long_is_busy(reg: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    collaudo.open_round(None)
    monkeypatch.setattr(lock, "WAIT_SECONDS", 0.3)
    inside, release = threading.Event(), threading.Event()

    def holder() -> None:
        with lock.hold(store.registry()):
            inside.set()
            release.wait(10)

    t = threading.Thread(target=holder)
    t.start()
    try:
        assert inside.wait(5)
        with pytest.raises(collaudo.RegistryBusy):
            collaudo.record("capo", collaudo.AttemptIn(voce="AVV-01", esito="ok"))
    finally:
        release.set()
        t.join()
    assert collaudo.record("capo", collaudo.AttemptIn(voce="AVV-01", esito="ok")).prova == 1  # libero di nuovo


def test_lock_file_stays_outside_rounds(reg: Path) -> None:
    collaudo.open_round(None)
    assert (reg / ".lock").exists() and os.path.getsize(reg / ".lock") <= 1
