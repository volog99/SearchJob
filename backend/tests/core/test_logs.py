"""Registro del server (data/logs/server.log): solo cartelle temporanee, mai data/."""

import logging
from collections.abc import Iterator
from logging.handlers import RotatingFileHandler
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from searchjob.core import logs
from searchjob.core.config import settings
from searchjob.main import app


@pytest.fixture
def log_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    path = tmp_path / "logs" / "server.log"
    monkeypatch.setattr(logs, "LOG_PATH", path)
    yield path
    logs.close_server_log()


def test_server_log_rotates_and_keeps_tracebacks(log_path: Path) -> None:
    handler = logs.setup_server_log()
    assert isinstance(handler, RotatingFileHandler)
    assert handler.maxBytes == logs.MAX_BYTES and handler.backupCount == logs.BACKUPS
    try:
        raise ValueError("guasto di prova")
    except ValueError:
        logging.getLogger("uvicorn.error").exception("Exception in ASGI application")
    logging.getLogger("searchjob.prova").info("messaggio dell'applicazione")
    handler.flush()
    text = log_path.read_text(encoding="utf-8")
    assert "Traceback" in text and "guasto di prova" in text
    assert "messaggio dell'applicazione" in text


def test_server_log_set_up_once(log_path: Path) -> None:
    first = logs.setup_server_log()
    assert logs.setup_server_log() is first
    logging.getLogger("uvicorn").warning("una riga sola")
    first.flush()
    assert log_path.read_text(encoding="utf-8").count("una riga sola") == 1


def test_app_writes_start_and_stop(log_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "SERVER_LOG", True)
    with TestClient(app):
        pass
    text = log_path.read_text(encoding="utf-8")
    assert "SearchJob acceso" in text and "SearchJob spento" in text


def test_tests_never_write_the_real_log() -> None:
    assert settings.SERVER_LOG is False  # conftest.py: nessun file in data/ durante i test
