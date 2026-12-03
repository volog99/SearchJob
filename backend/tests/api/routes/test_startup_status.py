"""Avviso «interfaccia non aggiornata» dopo una build fallita all'avvio (stabilizzazione S2, errore 290)."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from searchjob.core import startup
from searchjob.core.config import settings

URL = f"{settings.API_V1_STR}/utils/startup-status/"


@pytest.fixture
def data(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(startup, "data_dir", lambda: tmp_path)  # mai il data/ vero
    return tmp_path


def test_no_signal_means_interface_up_to_date(client: TestClient, data: Path) -> None:
    assert client.get(URL).json() == {"interface_stale": False, "since": None,
                                     "restore_incomplete": False}


def test_signal_shows_warning_with_date(client: TestClient, data: Path) -> None:
    (data / startup.STALE_SIGNAL).write_text("2026-12-03T01:02:03", encoding="utf-8")
    assert client.get(URL).json() == {"interface_stale": True, "since": "2026-12-03T01:02:03",
                                     "restore_incomplete": False}


def test_unreadable_signal_still_warns(data: Path) -> None:
    (data / startup.STALE_SIGNAL).mkdir()  # file illeggibile: l'avviso resta, senza data
    assert startup.startup_status().model_dump() == {"interface_stale": True, "since": None,
                                                       "restore_incomplete": False}


def test_restore_to_complete_asks_for_a_restart(client: TestClient, data: Path) -> None:
    """Errore 451: un ripristino con lo schema vecchio si completa al prossimo avvio (migrazione di avvia.ps1)."""
    (data / startup.RESTORE_SIGNAL).write_text("2026-12-03T01:02:03", encoding="utf-8")
    assert client.get(URL).json() == {"interface_stale": False, "since": None, "restore_incomplete": True}
