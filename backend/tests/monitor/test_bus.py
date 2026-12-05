"""Buffer del monitor: ordine, tetto, ripresa, passi, attività e guasti che non escono mai."""

import threading
from collections.abc import Generator

import httpx
import pytest

from searchjob import monitor
from searchjob.monitor import bus
from searchjob.monitor.failures import failure_of
from searchjob.monitor.schemas import (
    ActivityEvent,
    AffinityEvent,
    AiEvent,
    LinksEvent,
    SourceEvent,
)


@pytest.fixture(autouse=True)
def _empty() -> Generator[None]:
    monitor.clear()
    yield
    monitor.clear()


def _ai() -> AiEvent:
    return AiEvent(role="estrattore", provider="ollama", model="qwen3", local=True)


def test_publish_keeps_order_and_increasing_ids() -> None:
    for n in range(3):
        monitor.publish(LinksEvent(checked=n, dead=0))
    reset, entries = monitor.since(None)
    assert reset is False
    assert [e.event.checked for e in entries] == [0, 1, 2]  # type: ignore[union-attr]
    numbers = [int(e.id.split(":")[1]) for e in entries]
    assert numbers == sorted(numbers) and len(set(numbers)) == 3
    assert len({e.id.split(":")[0] for e in entries}) == 1  # stesso avvio
    assert all(e.phase == "info" and e.activity_id is None for e in entries)


def test_buffer_keeps_the_last_500() -> None:
    for n in range(510):
        monitor.publish(LinksEvent(checked=n, dead=0))
    _, entries = monitor.since(None)
    assert len(entries) == 500
    assert entries[0].event.checked == 10  # type: ignore[union-attr]


def test_since_current_id_gives_only_the_new_entries() -> None:
    monitor.publish(LinksEvent(checked=1, dead=0))
    _, first = monitor.since(None)
    monitor.publish(LinksEvent(checked=2, dead=0))
    reset, entries = monitor.since(first[-1].id)
    assert reset is False and [e.event.checked for e in entries] == [2]  # type: ignore[union-attr]
    assert monitor.since(entries[-1].id) == (False, [])


@pytest.mark.parametrize("last_id", ["altroavvio:1", "malformato", "", "abc:xyz", "AVVIO:-4", "AVVIO:999999999"])
def test_since_unknown_id_resets_with_the_whole_buffer(last_id: str) -> None:
    # «AVVIO» si sostituisce qui: l'avvio cambia a ogni processo e i nomi dei test devono essere uguali tra i
    # processi di pytest-xdist (altrimenti la raccolta fallisce)
    monitor.publish(LinksEvent(checked=1, dead=0))
    reset, entries = monitor.since(last_id.replace("AVVIO", bus.BOOT))
    assert reset is True and len(entries) == 1


def test_since_id_with_too_many_digits_resets() -> None:
    monitor.publish(LinksEvent(checked=1, dead=0))
    reset, entries = monitor.since(f"{bus.BOOT}:" + "9" * 5000)
    assert reset is True and len(entries) == 1


def test_lazy_activity_header_comes_before_a_child_of_another_thread(monkeypatch: pytest.MonkeyPatch) -> None:
    """Due figli in thread diversi (contesto copiato): mentre il primo scrive l'intestazione, il secondo aspetta,
    così nessun figlio esce prima del suo gruppo e l'intestazione esce una volta sola."""
    import contextvars

    header_started, child_done = threading.Event(), threading.Event()
    real = bus._append

    def slow_header(activity_id: str | None, row_id: str, phase: str, event: object) -> None:
        if phase == "inizio" and getattr(event, "type", "") == "attivita":
            header_started.set()
            child_done.wait(0.5)  # con il lucchetto giusto il figlio non arriva: si va avanti dopo l'attesa
        real(activity_id, row_id, phase, event)  # type: ignore[arg-type]

    monkeypatch.setattr(bus, "_append", slow_header)

    def second_child() -> None:
        header_started.wait(5)
        monitor.publish(AffinityEvent(jobs=2))
        child_done.set()

    with monitor.activity(ActivityEvent(kind="pianificazione", name="x"), lazy=True):
        other = threading.Thread(target=contextvars.copy_context().run, args=(second_child,))
        other.start()
        monitor.publish(AffinityEvent(jobs=1))
        other.join(timeout=10)
    _, entries = monitor.since(None)
    heads = [e for e in entries if e.event.type == "attivita" and e.phase == "inizio"]
    assert len(heads) == 1 and entries[0] is heads[0]


def test_since_same_number_of_another_boot_resets() -> None:
    """Dopo un riavvio i numeri ripartono: lo stesso numero di un altro avvio non è una ripresa."""
    monitor.publish(LinksEvent(checked=1, dead=0))
    _, (entry,) = monitor.since(None)
    reset, entries = monitor.since("altroavvio:" + entry.id.split(":")[1])
    assert reset is True and entries == [entry]


def test_since_too_old_id_resets() -> None:
    monitor.publish(LinksEvent(checked=0, dead=0))
    _, old = monitor.since(None)
    for n in range(501):  # la voce subito dopo `old` è uscita dal buffer: la vista ha un buco
        monitor.publish(LinksEvent(checked=n, dead=0))
    reset, entries = monitor.since(old[0].id)
    assert reset is True and len(entries) == 500


def test_since_oldest_kept_id_is_still_valid() -> None:
    for n in range(501):
        monitor.publish(LinksEvent(checked=n, dead=0))
    _, entries = monitor.since(None)
    reset, again = monitor.since(f"{bus.BOOT}:{int(entries[0].id.split(':')[1]) - 1}")
    assert reset is False and len(again) == 500


def test_step_publishes_start_and_end_with_seconds() -> None:
    with monitor.step(_ai()) as step:
        step.update(input_tokens=10, output_tokens=4)
    _, (start, end) = monitor.since(None)
    assert (start.phase, end.phase) == ("inizio", "fine")
    assert start.row_id == end.row_id
    assert start.event.outcome == "in_corso" and end.event.outcome == "ok"  # type: ignore[union-attr]
    assert end.event.input_tokens == 10 and end.event.seconds is not None  # type: ignore[union-attr]


def test_step_with_an_exception_closes_the_row_and_reraises() -> None:
    boom = httpx.ConnectError("rifiutata da mario@example.com")
    with pytest.raises(httpx.ConnectError) as raised, monitor.step(_ai()):
        raise boom
    assert raised.value is boom  # la stessa eccezione, invariata
    _, (_, end) = monitor.since(None)
    assert end.event.outcome == "errore"  # type: ignore[union-attr]
    assert end.event.failure is not None and end.event.failure.category == "rete"  # type: ignore[union-attr]
    assert end.event.failure.error_class == "ConnectError"  # type: ignore[union-attr]
    assert "mario" not in end.model_dump_json()


def test_step_with_an_exception_keeps_an_outcome_set_on_purpose() -> None:
    """Una fonte rimandata esce con un'eccezione che non è un errore: l'esito scelto resta."""
    with pytest.raises(RuntimeError), monitor.step(SourceEvent(kind="jsonld", name="Indeed")) as step:
        step.update(outcome="rimandata")
        raise RuntimeError("rimandata")
    _, (_, end) = monitor.since(None)
    assert end.event.outcome == "rimandata" and end.event.failure is None  # type: ignore[union-attr]


def test_step_update_is_validated_and_cleaned() -> None:
    with monitor.step(SourceEvent(kind="jsonld")) as step:
        step.update(name="https://sito.example.it/x?nome=Mario", jobs=3)
    _, (_, end) = monitor.since(None)
    assert end.event.name == "sito.example.it" and end.event.jobs == 3  # type: ignore[union-attr]


def test_step_bad_update_never_raises() -> None:
    with monitor.step(SourceEvent(kind="jsonld")) as step:
        step.update(payload="Mario Rossi", jobs="tanti")
    _, (_, end) = monitor.since(None)
    assert end.event.outcome == "ok" and "Mario" not in end.model_dump_json()  # type: ignore[union-attr]


def test_event_built_without_validation_is_not_published() -> None:
    sneaky = SourceEvent.model_construct(kind="jsonld", name="https://sito.it/?nome=Mario", outcome="ok")
    monitor.publish(sneaky)
    _, entries = monitor.since(None)
    assert "Mario" not in "".join(e.model_dump_json() for e in entries)


def test_lazy_activity_without_children_publishes_nothing() -> None:
    with monitor.activity(ActivityEvent(kind="pianificazione", name="refresh_sources"), lazy=True):
        pass
    assert monitor.since(None) == (False, [])


def test_lazy_activity_appears_with_its_first_child() -> None:
    with monitor.activity(ActivityEvent(kind="pianificazione", name="refresh_sources"), lazy=True):
        monitor.publish(AffinityEvent(jobs=4))
    _, entries = monitor.since(None)
    assert [(e.event.type, e.phase) for e in entries] == [("attivita", "inizio"), ("affinita", "info"),
                                                         ("attivita", "fine")]
    head = entries[0]
    assert head.activity_id == head.row_id and entries[1].activity_id == head.activity_id
    assert entries[2].event.status == "fatto"  # type: ignore[union-attr]


def test_lazy_activity_that_fails_appears() -> None:
    with pytest.raises(ValueError), monitor.activity(ActivityEvent(kind="pianificazione", name="x"), lazy=True):
        raise ValueError("dettaglio con dati")
    _, entries = monitor.since(None)
    assert [e.phase for e in entries] == ["inizio", "fine"]
    assert entries[1].event.status == "errore"  # type: ignore[union-attr]
    assert entries[1].event.failure.category == "interno"  # type: ignore[union-attr]


def test_activity_end_and_update() -> None:
    with monitor.activity(ActivityEvent(kind="lavoro", name="documents.analyze", attempt=1)) as act:
        act.update(progress=40)
        act.end(status="riprova")
    _, entries = monitor.since(None)
    assert [e.phase for e in entries] == ["inizio", "info", "fine"]
    assert entries[1].event.progress == 40  # type: ignore[union-attr]
    assert entries[2].event.status == "riprova" and entries[2].event.seconds is not None  # type: ignore[union-attr]
    assert len({e.row_id for e in entries}) == 1


def test_events_outside_an_activity_have_no_activity_id() -> None:
    with monitor.activity(ActivityEvent(kind="lavoro", name="a")):
        pass
    monitor.publish(AffinityEvent(jobs=1))
    _, entries = monitor.since(None)
    assert entries[-1].activity_id is None


def test_activity_context_is_separate_between_threads() -> None:
    barrier = threading.Barrier(2, timeout=5)

    def work(name: str) -> None:
        with monitor.activity(ActivityEvent(kind="lavoro", name=name)):
            barrier.wait()  # le due attività sono aperte insieme
            monitor.publish(LinksEvent(checked=1 if name == "uno" else 2, dead=0))
            barrier.wait()

    threads = [threading.Thread(target=work, args=(n,)) for n in ("uno", "due")]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)
    _, entries = monitor.since(None)
    heads = {e.event.name: e.activity_id for e in entries if e.event.type == "attivita"}  # type: ignore[union-attr]
    links = {e.event.checked: e.activity_id for e in entries if e.event.type == "link"}  # type: ignore[union-attr]
    assert links[1] == heads["uno"] and links[2] == heads["due"] and heads["uno"] != heads["due"]


def test_publish_with_an_internal_fault_never_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*args: object, **kwargs: object) -> None:
        raise RuntimeError("guasto del monitor")

    monkeypatch.setattr(bus, "_append", broken)
    monitor.publish(AffinityEvent(jobs=1))
    with monitor.step(_ai()) as step:
        step.update(output_tokens=1)
    with monitor.activity(ActivityEvent(kind="lavoro", name="a"), lazy=True) as act:
        monitor.publish(AffinityEvent(jobs=1))
        act.update(progress=5)
        act.end(status="fatto")


def test_monitor_fault_does_not_hide_the_work_exception(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bus, "_append", lambda *a: (_ for _ in ()).throw(RuntimeError("guasto")))
    with pytest.raises(KeyError), monitor.step(_ai()):
        raise KeyError("lavoro")


@pytest.mark.parametrize(("exc", "category"), [
    (httpx.ReadTimeout("lento"), "rete"),
    (ConnectionRefusedError("x"), "rete"),
    (type("ProviderError", (Exception,), {"kind": "auth"})(), "chiave"),
    (type("ProviderError", (Exception,), {"kind": "rate_limit"})(), "limite"),
    (type("ProviderError", (Exception,), {"kind": "unavailable"})(), "non_disponibile"),
    (type("ProviderError", (Exception,), {"kind": "bad_request"})(), "interno"),
    (type("Odd", (Exception,), {"kind": "mario@example.com"})(), "interno"),
    (ValueError("x"), "interno"),
])
def test_failure_of_categories(exc: BaseException, category: str) -> None:
    assert failure_of(exc).category == category


def test_failure_of_sees_the_network_behind_a_provider_error() -> None:
    provider_error = type("ProviderError", (Exception,), {"kind": "unavailable"})()
    try:
        raise provider_error from httpx.ConnectError("giù")
    except Exception as exc:  # noqa: BLE001
        assert failure_of(exc).category == "rete"
