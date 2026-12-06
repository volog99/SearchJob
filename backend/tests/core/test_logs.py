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


def test_lines_of_a_request_carry_user_and_request(log_path: Path, client: TestClient,
                                                  normal_user_token_headers: dict[str, str]) -> None:
    """Ogni riga scritta durante una richiesta porta chi la fa e quale (anche dal thread dell'endpoint): «Indaga»
    sceglie così le righe di chi indaga. Fuori da una richiesta l'etichetta è vuota."""
    handler = logs.setup_server_log()
    me = client.get(f"{settings.API_V1_STR}/users/me", headers=normal_user_token_headers).json()["id"]
    client.post(f"{settings.API_V1_STR}/actions/log", headers=normal_user_token_headers,
                json={"method": "POST", "path": "/api/v1/cv", "status": 500, "message": "RuntimeError: guasto"})
    logging.getLogger("searchjob.prova").warning("fuori da una richiesta")
    handler.flush()
    lines = log_path.read_text(encoding="utf-8").splitlines()
    assert any(f"[u={me} POST /api/v1/actions/log] errore tecnico" in line for line in lines)
    assert any(line.endswith(": [u=- -] fuori da una richiesta") for line in lines)


def test_each_request_starts_without_the_previous_user() -> None:
    """Con il keep-alive due richieste di fila possono condividere il contesto: utente e richiesta della prima non
    devono etichettare le righe della seconda (rotte pubbliche, righe prima dell'autenticazione)."""
    import asyncio
    import uuid

    from searchjob.core.actor import actor, current_request, set_actor

    async def second_request() -> tuple[object, object]:
        set_actor(uuid.uuid4(), "POST /api/v1/cv")  # resto della richiesta di A
        sent: list[object] = []

        async def receive() -> dict[str, object]:
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message: dict[str, object]) -> None:
            sent.append(message)

        scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "GET",
                 "scheme": "http", "path": "/api/v1/non-esiste", "raw_path": b"/api/v1/non-esiste",
                 "query_string": b"", "root_path": "", "headers": [], "server": ("test", 80), "client": ("b", 1)}
        await app(scope, receive, send)  # stessa attività, come uvicorn sulla stessa connessione
        assert sent
        return actor(), current_request()

    assert asyncio.run(second_request()) == (None, None)


def test_tests_never_write_the_real_log() -> None:
    assert settings.SERVER_LOG is False  # conftest.py: nessun file in data/ durante i test


def test_console_handlers_of_uvicorn_never_print_a_key(log_path: Path) -> None:
    """Il traceback che uvicorn scrive su stderr passa dallo stesso filtro del file: nessuna chiave, nemmeno senza prefisso."""
    import io

    from searchjob.core import redact

    secret = "BSAq1w2e3r4t5y6u7i8o9p0zxcvbnmQW"
    redact.remember(secret)
    stream = io.StringIO()
    console = logging.StreamHandler(stream)
    console.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))
    target = logging.getLogger("uvicorn.error")
    target.addHandler(console)
    try:
        logs.setup_server_log()
        try:
            raise RuntimeError(f"chiamata fallita con {secret} e sk-abcdefghijklmnop1234")
        except RuntimeError:
            target.exception("Exception in ASGI application")
    finally:
        target.removeHandler(console)
        redact.forget_all()
    out = stream.getvalue()
    assert "Traceback" in out and "chiamata fallita" in out
    assert secret not in out and "sk-abcdefghijklmnop1234" not in out
