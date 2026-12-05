"""Rotta di prova del monitor (solo sviluppo): pubblica eventi veri sul bus, per gli E2E della finestra."""

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient

from searchjob import monitor
from searchjob.core.config import settings

DEMO = f"{settings.API_V1_STR}/private/monitor/demo"


@pytest.fixture(autouse=True)
def _clean() -> Generator[None]:
    monitor.clear()
    yield
    monitor.clear()


def test_base_publishes_one_activity_with_its_rows(client: TestClient) -> None:
    assert client.post(DEMO, json={"scenario": "base", "label": "Prova"}).status_code == 204
    _, entries = monitor.since(None)
    assert {e.activity_id for e in entries} == {entries[0].row_id}
    assert {e.event.type for e in entries} == {"attivita", "documento", "fonte", "ai"}
    names = [e.event.name for e in entries if e.event.type == "fonte"]
    assert names == ["Prova", "Prova"]
    assert entries[-1].phase == "fine"


def test_error_publishes_a_failed_source_without_an_activity(client: TestClient) -> None:
    assert client.post(DEMO, json={"scenario": "errore"}).status_code == 204
    _, entries = monitor.since(None)
    last = entries[-1]
    assert last.activity_id is None and last.event.type == "fonte"
    assert last.event.outcome == "errore" and last.event.failure is not None


def test_restart_makes_an_old_id_reset(client: TestClient) -> None:
    client.post(DEMO, json={"scenario": "base"})
    _, entries = monitor.since(None)
    assert client.post(DEMO, json={"scenario": "azzera"}).status_code == 204
    assert monitor.since(entries[-1].id) == (True, [])


def test_unknown_scenario_is_refused(client: TestClient) -> None:
    assert client.post(DEMO, json={"scenario": "altro"}).status_code == 422
