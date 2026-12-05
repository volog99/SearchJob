"""SE-4: un caricamento che aspetta il database bloccato non ferma il server.

Server vero (uvicorn in un thread, porta libera) e un'altra connessione sqlite che tiene un lock di scrittura
(`BEGIN IMMEDIATE`) per qualche secondo: il caricamento aspetta il lock, ma `/health-check` risponde subito.
Con le rotte `async def` di prima il caricamento aspettava dentro il ciclo degli eventi e `/health-check` restava
fermo fino alla fine del lock (circa 2,5 s su 3).
"""

import socket
import sqlite3
import threading
import time
import uuid
from collections.abc import Callable, Generator
from pathlib import Path

import httpx
import pytest
import uvicorn

from searchjob.core import files
from searchjob.core.config import settings
from searchjob.core.vault import vault
from searchjob.main import app
from tests.utils.docs import make_pdf, make_png

API = settings.API_V1_STR
HOLD = 3.0  # secondi di lock: ben sotto il busy_timeout (30 s), il caricamento poi riesce
MAX_HEALTH = 1.0  # margine per i runner Windows lenti; col codice vecchio era circa 3 s


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture(scope="module")
def base_url() -> Generator[str]:
    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, lifespan="off", log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    started = threading.Event()
    for _ in range(200):  # al massimo 10 s
        if server.started:
            break
        started.wait(0.05)
    assert server.started, "uvicorn non è partito"
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(10)


def _hold_write_lock(ready: threading.Event, release: threading.Event) -> None:
    path = settings.DATABASE_URL.removeprefix("sqlite:///")
    con = sqlite3.connect(path, timeout=10, isolation_level=None, check_same_thread=False)
    try:
        con.execute("BEGIN IMMEDIATE")
        ready.set()
        release.wait(HOLD)
        con.execute("ROLLBACK")
    finally:
        con.close()


def _upload_document(http: httpx.Client, pid: str, h: dict[str, str]) -> httpx.Response:
    return http.post(f"{API}/profiles/{pid}/documents", headers=h,
                     files=[("files", ("cv.pdf", make_pdf(["Ciao"]), "application/pdf"))])


def _upload_photo(http: httpx.Client, pid: str, h: dict[str, str]) -> httpx.Response:
    return http.post(f"{API}/profiles/{pid}/cv/photo", headers=h, files=[("file", ("io.png", make_png(), "image/png"))])


@pytest.mark.parametrize("upload", [_upload_document, _upload_photo], ids=["documento", "foto"])
def test_health_check_answers_while_an_upload_waits_for_the_database(
        base_url: str, normal_user_token_headers: dict[str, str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
        upload: Callable[[httpx.Client, str, dict[str, str]], httpx.Response]) -> None:
    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    vault.reset()
    vault.setup("password-test")
    h = normal_user_token_headers
    with httpx.Client(base_url=base_url, timeout=30) as http, httpx.Client(base_url=base_url, timeout=30) as probe:
        pid = http.post(f"{API}/profiles/", json={"name": f"Lock {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
        ready, release = threading.Event(), threading.Event()
        locker = threading.Thread(target=_hold_write_lock, args=(ready, release))
        locker.start()
        assert ready.wait(10), "lock di scrittura non preso"
        result: dict[str, object] = {}

        def run_upload() -> None:
            start = time.perf_counter()
            result["response"] = upload(http, pid, h)
            result["elapsed"] = time.perf_counter() - start

        uploader = threading.Thread(target=run_upload)
        uploader.start()
        pause = threading.Event()
        latencies = []
        while locker.is_alive():
            start = time.perf_counter()
            assert probe.get(f"{API}/utils/health-check/").status_code == 200
            latencies.append(time.perf_counter() - start)
            pause.wait(0.05)
        uploader.join(30)
        locker.join(5)
    response = result["response"]
    assert isinstance(response, httpx.Response) and response.status_code == 200, response
    # il caricamento ha davvero aspettato il lock: le misure sono state prese mentre era fermo sul database
    assert float(result["elapsed"]) > HOLD / 2  # type: ignore[arg-type]
    assert max(latencies) < MAX_HEALTH, f"/health-check fermo {max(latencies):.2f} s durante il caricamento"
