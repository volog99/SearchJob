"""Sostituzione della copia personale (spec pulizia §2): `data/` e `.env` restano intatti, la versione di prima va in
`<cartella>.precedente` e torna con `ripristina`; con l'app aperta, una cartella git o un errore a metà non cambia nulla."""

import http.server
import importlib.util
import json
import os
import sys
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).parents[3] / "scripts"
sys.path.insert(0, str(SCRIPTS))
SPEC = importlib.util.spec_from_file_location("pulizia_sostituzione", SCRIPTS / "pulizia_sostituzione.py")
ps = importlib.util.module_from_spec(SPEC)  # type: ignore[arg-type]
SPEC.loader.exec_module(ps)  # type: ignore[union-attr]
INDEX = ".versione-personale.json"


def _version(root: Path, commit: str, files: dict[str, str]) -> Path:
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")
    (root / INDEX).write_text(json.dumps({"commit": commit, "file": sorted(files)}), encoding="utf-8")
    return root


def _user_data(dest: Path) -> dict[str, bytes]:
    (dest / "data" / "backup").mkdir(parents=True, exist_ok=True)
    (dest / "data" / "searchjob.db").write_bytes(b"database finto")
    (dest / "data" / "backup" / "b.db").write_bytes(b"copia")
    (dest / ".env").write_text("SECRET_KEY=finta\n", encoding="utf-8")
    return _snapshot(dest)


def _snapshot(dest: Path) -> dict[str, bytes]:
    out = {p.relative_to(dest).as_posix(): p.read_bytes() for p in (dest / "data").rglob("*") if p.is_file()}
    return out | {".env": (dest / ".env").read_bytes()}


@pytest.fixture
def dest(tmp_path: Path) -> Path:
    return tmp_path / "SearchJob"


def test_first_generation_keeps_data_and_env(tmp_path: Path, dest: Path) -> None:
    dest.mkdir()
    before = _user_data(dest)
    new = _version(tmp_path / "nuova", "v1", {"backend/a.py": "a = 1\n", "Avvia SearchJob.bat": "@echo off\n"})
    ps.replace(new, dest, wait_seconds=0)
    assert _snapshot(dest) == before
    assert (dest / "backend" / "a.py").read_text(encoding="utf-8") == "a = 1\n"
    assert json.loads((dest / INDEX).read_text(encoding="utf-8"))["commit"] == "v1"
    assert not (tmp_path / "SearchJob.precedente").exists()


def test_update_keeps_the_previous_version_without_data_and_restore_swaps_back(tmp_path: Path, dest: Path) -> None:
    _version(dest, "v1", {"backend/a.py": "a = 1\n", "backend/vecchio/b.py": "b = 1\n"})
    before = _user_data(dest)
    (dest / "backend" / ".venv").mkdir()
    (dest / "backend" / ".venv" / "x").write_text("ambiente", encoding="utf-8")
    ps.replace(_version(tmp_path / "nuova", "v2", {"backend/a.py": "a = 2\n"}), dest, wait_seconds=0)
    prev = tmp_path / "SearchJob.precedente"
    assert (dest / "backend" / "a.py").read_text(encoding="utf-8") == "a = 2\n"
    assert not (dest / "backend" / "vecchio").exists()  # file tolto dalla versione nuova: sparisce con la cartella
    assert (dest / "backend" / ".venv" / "x").exists() and _snapshot(dest) == before
    assert (prev / "backend" / "vecchio" / "b.py").exists() and not (prev / "data").exists() and not (prev / ".env").exists()
    ps.restore(dest, wait_seconds=0)
    assert (dest / "backend" / "a.py").read_text(encoding="utf-8") == "a = 1\n" and (dest / "backend/vecchio/b.py").exists()
    assert _snapshot(dest) == before and json.loads((prev / INDEX).read_text(encoding="utf-8"))["commit"] == "v2"
    ps.restore(dest, wait_seconds=0)
    assert (dest / "backend" / "a.py").read_text(encoding="utf-8") == "a = 2\n" and _snapshot(dest) == before


def test_restore_without_a_previous_version_says_so(dest: Path) -> None:
    _version(dest, "v1", {"a.txt": "x"})
    with pytest.raises(ps.Refused, match="versione precedente"):
        ps.restore(dest, wait_seconds=0)


def test_a_git_folder_is_never_replaced(tmp_path: Path, dest: Path) -> None:
    _version(dest, "v0", {"backend/b.py": "b = 1\n"})  # anche con un indice: la cartella di sviluppo non si tocca
    (dest / ".git").mkdir()
    with pytest.raises(ps.Refused, match="repository git"):
        ps.replace(_version(tmp_path / "nuova", "v1", {"backend/a.py": "a = 1\n"}), dest, wait_seconds=0)
    assert not (dest / "backend" / "a.py").exists()


def test_a_folder_not_generated_by_the_script_is_not_touched(tmp_path: Path, dest: Path) -> None:
    (dest / "backend").mkdir(parents=True)
    (dest / "backend" / "mio.py").write_text("x", encoding="utf-8")
    with pytest.raises(ps.Refused, match="non è una copia generata"):
        ps.replace(_version(tmp_path / "nuova", "v1", {"backend/a.py": "a = 1\n"}), dest, wait_seconds=0)
    assert (dest / "backend" / "mio.py").exists() and not (dest / "backend" / "a.py").exists()


def test_an_index_that_lists_data_or_env_is_refused(tmp_path: Path, dest: Path) -> None:
    _version(dest, "v1", {"backend/a.py": "a = 1\n"})
    before = _user_data(dest)
    for bad in (["data/searchjob.db"], [".env"]):
        index = json.loads((dest / INDEX).read_text(encoding="utf-8"))
        (dest / INDEX).write_text(json.dumps(index | {"file": index["file"] + bad}), encoding="utf-8")
        with pytest.raises(ps.Refused, match="data"):
            ps.replace(_version(tmp_path / "nuova", "v2", {"backend/a.py": "a = 2\n"}), dest, wait_seconds=0)
        assert _snapshot(dest) == before and (dest / "backend" / "a.py").read_text(encoding="utf-8") == "a = 1\n"
        (dest / INDEX).write_text(json.dumps(index), encoding="utf-8")


def test_a_failure_halfway_puts_everything_back(tmp_path: Path, dest: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _version(dest, "v1", {"a.py": "1", "b.py": "1", "c.py": "1"})
    before = _user_data(dest)
    new = _version(tmp_path / "nuova", "v2", {"a.py": "2", "b.py": "2", "c.py": "2"})
    real, calls = os.replace, []

    def flaky(src: str | Path, dst: str | Path) -> None:
        calls.append(src)
        if len(calls) == 6:
            raise PermissionError("file in uso")
        real(src, dst)

    monkeypatch.setattr(ps.os, "replace", flaky)
    with pytest.raises(ps.Refused, match="rimessa la versione di prima"):
        ps.replace(new, dest, wait_seconds=0)
    monkeypatch.setattr(ps.os, "replace", real)
    assert [(dest / n).read_text(encoding="utf-8") for n in ("a.py", "b.py", "c.py")] == ["1", "1", "1"]
    assert json.loads((dest / INDEX).read_text(encoding="utf-8"))["commit"] == "v1" and _snapshot(dest) == before
    assert not (tmp_path / "SearchJob.precedente").exists()


class _Health(http.server.BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802 - nome imposto da http.server
        self.send_response(200 if self.path == "/api/v1/utils/health-check/" else 404)
        self.end_headers()
        self.wfile.write(b"true")

    def log_message(self, *args: object) -> None:
        pass


@pytest.fixture
def running_app() -> Iterator[int]:
    server = http.server.HTTPServer(("127.0.0.1", 0), _Health)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server.server_address[1]
    server.shutdown()


def test_with_the_app_open_nothing_is_written(tmp_path: Path, dest: Path, running_app: int) -> None:
    _version(dest, "v1", {"a.py": "1"})
    _user_data(dest)
    (dest / "data" / "porta.txt").write_text(f"{running_app}\n", encoding="utf-8")
    with pytest.raises(ps.AppOpen):
        ps.replace(_version(tmp_path / "nuova", "v2", {"a.py": "2"}), dest, wait_seconds=0)
    assert (dest / "a.py").read_text(encoding="utf-8") == "1"


def test_a_port_file_left_by_a_closed_app_does_not_block(tmp_path: Path, dest: Path) -> None:
    _version(dest, "v1", {"a.py": "1"})
    _user_data(dest)
    (dest / "data" / "porta.txt").write_text("1\n", encoding="utf-8")  # nessuno ascolta sulla porta 1
    ps.replace(_version(tmp_path / "nuova", "v2", {"a.py": "2"}), dest, wait_seconds=0)
    assert (dest / "a.py").read_text(encoding="utf-8") == "2"
