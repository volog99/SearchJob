"""Cartella dati spostabile (S3): gli E2E girano su una cartella temporanea, mai sui dati veri dell'utente."""

import os
import subprocess
import sys
from pathlib import Path

PRINT = (
    "from searchjob.core.files import FILES_DIR; from searchjob.core.logs import LOG_PATH; "
    "from searchjob.core.paths import DATA_DIR; print(DATA_DIR); print(FILES_DIR); print(LOG_PATH)"  # prepr: ok, processo figlio
)
BACKEND = Path(__file__).parents[2]


def _paths(env: dict[str, str]) -> list[Path]:
    out = subprocess.run([sys.executable, "-c", PRINT], cwd=BACKEND, env=env, capture_output=True, text=True,
                         check=True, timeout=120)
    return [Path(line) for line in out.stdout.splitlines()]


def test_default_is_repo_data() -> None:
    env = {k: v for k, v in os.environ.items() if k != "SEARCHJOB_DATA_DIR"}
    data, files, log = _paths(env)
    assert data == BACKEND.parent / "data"
    assert files == data / "files" and log == data / "logs" / "server.log"


def test_env_moves_every_data_path(tmp_path: Path) -> None:
    data, files, log = _paths({**os.environ, "SEARCHJOB_DATA_DIR": str(tmp_path)})
    assert data == tmp_path
    assert files == tmp_path / "files" and log == tmp_path / "logs" / "server.log"
