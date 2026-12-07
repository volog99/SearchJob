"""Sostituzione della copia personale (spec pulizia §2): `data/` e `.env` restano intatti, la versione di prima va in
`<cartella>.precedente` e torna con `ripristina`; con l'app aperta, una cartella git o un errore a metà non cambia nulla."""

import http.server
import importlib.util
import json
import os
import shutil
import sys
import threading
from collections.abc import Callable, Iterator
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
    for bad in (["data/searchjob.db"], [".env"], ["Data/searchjob.db"], [".ENV"], ["C:/x.txt"], ["..\\..\\x.txt"],
                ["/etc/x"], ["a/../../x"], ["./data/x"], ["data./x"], ["data /x"], ["DATA. /searchjob.db"], [".env."],
                ["a//b"], ["a/./b"]):  # Windows toglie punti e spazi finali: `data.` è `data`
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


class PowerCut(BaseException):  # noqa: N818 - corrente staccata: il processo muore, nessun except la gestisce
    pass


def _flaky_replace(monkeypatch: pytest.MonkeyPatch, fail_at: int, error: BaseException, after: bool = False) -> None:
    """os.replace che fallisce alla chiamata `fail_at` (e, con `after`, anche a tutte le successive)."""
    real, calls = os.replace, []

    def flaky(src: str | Path, dst: str | Path) -> None:
        calls.append(src)
        if len(calls) == fail_at or (after and len(calls) > fail_at):
            raise error
        real(src, dst)

    monkeypatch.setattr(ps.os, "replace", flaky)


def _texts(folder: Path, names: tuple[str, ...] = ("a.py", "b.py", "c.py")) -> list[str]:
    return [(folder / n).read_text(encoding="utf-8") for n in names]


ABC = ("a.py", "b.py", "c.py")


def _abc(value: str) -> dict[str, str]:
    return dict.fromkeys(ABC, value)


def test_a_failed_undo_keeps_the_old_files_and_says_where(tmp_path: Path, dest: Path,
                                                         monkeypatch: pytest.MonkeyPatch) -> None:
    _version(dest, "v1", _abc("1"))
    before = _user_data(dest)
    _flaky_replace(monkeypatch, 6, PermissionError("file in uso"), after=True)
    with pytest.raises(ps.Broken, match="Non cancellare"):
        ps.replace(_version(tmp_path / "nuova", "v2", _abc("2")), dest, wait_seconds=0)
    monkeypatch.undo()
    staging = tmp_path / "SearchJob.precedente-nuova"
    assert _texts(staging) == ["1", "1", "1"] and _snapshot(dest) == before
    ps.replace(_version(tmp_path / "nuova3", "v3", _abc("3")), dest, wait_seconds=0)
    assert _texts(dest) == ["3", "3", "3"] and _texts(tmp_path / "SearchJob.precedente") == ["1", "1", "1"]
    assert not staging.exists() and _snapshot(dest) == before


@pytest.mark.parametrize("fail_at", [2, 6])  # a metà della prima fase (vecchi file via) e della seconda (nuovi dentro)
def test_an_interrupted_swap_is_put_back_at_the_next_run(tmp_path: Path, dest: Path, monkeypatch: pytest.MonkeyPatch,
                                                         fail_at: int) -> None:
    _version(dest, "v1", _abc("1"))
    before = _user_data(dest)
    _flaky_replace(monkeypatch, fail_at, PowerCut(), after=True)  # corrente staccata: da qui nessuno spostamento riesce
    with pytest.raises(PowerCut):
        ps.replace(_version(tmp_path / "nuova", "v2", _abc("2")), dest, wait_seconds=0)
    monkeypatch.undo()
    ps.replace(_version(tmp_path / "nuova3", "v3", _abc("3")), dest, wait_seconds=0)
    assert _texts(dest) == ["3", "3", "3"] and _texts(tmp_path / "SearchJob.precedente") == ["1", "1", "1"]
    assert not (tmp_path / "SearchJob.precedente-nuova").exists() and _snapshot(dest) == before


def test_restore_after_an_interruption_does_not_lose_files(tmp_path: Path, dest: Path,
                                                           monkeypatch: pytest.MonkeyPatch) -> None:
    _version(dest, "v1", _abc("1"))
    ps.replace(_version(tmp_path / "nuova", "v2", _abc("2")), dest, wait_seconds=0)
    _flaky_replace(monkeypatch, 6, PowerCut(), after=True)
    with pytest.raises(PowerCut):
        ps.restore(dest, wait_seconds=0)
    monkeypatch.undo()
    ps.restore(dest, wait_seconds=0)
    assert _texts(dest) == ["1", "1", "1"] and _texts(tmp_path / "SearchJob.precedente") == ["2", "2", "2"]


def test_a_failed_cleanup_says_the_new_version_is_in_use(tmp_path: Path, dest: Path,
                                                         monkeypatch: pytest.MonkeyPatch) -> None:
    _version(dest, "v1", _abc("1"))
    ps.replace(_version(tmp_path / "nuova", "v2", _abc("2")), dest, wait_seconds=0)

    def locked(path: Path, *args: object, **kwargs: object) -> None:
        raise PermissionError("cartella in uso")

    monkeypatch.setattr(ps.shutil, "rmtree", locked)
    with pytest.raises(ps.Incomplete, match="versione nuova è in uso"):
        ps.replace(_version(tmp_path / "nuova3", "v3", _abc("3")), dest, wait_seconds=0)
    monkeypatch.undo()
    assert _texts(dest) == ["3", "3", "3"] and _texts(tmp_path / "SearchJob.precedente-nuova") == ["2", "2", "2"]
    ps.recover(dest)
    assert _texts(dest) == ["3", "3", "3"] and _texts(tmp_path / "SearchJob.precedente") == ["2", "2", "2"]


def test_exit_codes_tell_the_launcher_what_happened() -> None:
    def raising(error: Exception) -> Callable[[object], int]:
        def run(args: object) -> int:
            raise error

        return ps._guarded(run)  # type: ignore[no-any-return]

    assert raising(ps.Refused("no"))(None) == 2 and raising(ps.AppOpen("aperto"))(None) == 3
    assert raising(ps.Incomplete("nuova in uso"))(None) == 4 and raising(ps.Broken("a metà"))(None) == 5


def test_new_files_without_an_old_counterpart_go_back_after_an_interruption(tmp_path: Path, dest: Path,
                                                                            monkeypatch: pytest.MonkeyPatch) -> None:
    """Corrente staccata mentre i file nuovi entrano: `0_nuova.py` (per esempio una migrazione nuova) non ha un
    corrispondente nella versione vecchia e non deve restare nella versione rimessa in uso."""
    _version(dest, "v1", _abc("1"))
    new = _version(tmp_path / "nuova", "v2", _abc("2") | {"0_nuova.py": "2"})
    _flaky_replace(monkeypatch, 7, PowerCut(), after=True)  # 4 spostamenti dei vecchi, poi 0_nuova.py e a.py entrano
    with pytest.raises(PowerCut):
        ps.replace(new, dest, wait_seconds=0)
    monkeypatch.undo()
    assert (dest / "0_nuova.py").exists()  # lo stato a metà che il giro dopo deve sistemare
    ps.recover(dest)
    assert _texts(dest) == ["1", "1", "1"] and not (dest / "0_nuova.py").exists()
    assert _texts(new, ("0_nuova.py", "a.py")) == ["2", "2"]  # tornati da dove venivano
    assert not (tmp_path / "SearchJob.precedente-nuova").exists()


def test_an_interrupted_restore_gives_back_a_complete_previous_version(tmp_path: Path, dest: Path,
                                                                       monkeypatch: pytest.MonkeyPatch) -> None:
    _version(dest, "v1", _abc("1") | {"0_vecchia.py": "1"})
    ps.replace(_version(tmp_path / "nuova", "v2", _abc("2")), dest, wait_seconds=0)
    _flaky_replace(monkeypatch, 7, PowerCut(), after=True)  # 4 della versione in uso, poi 0_vecchia.py e a.py
    with pytest.raises(PowerCut):
        ps.restore(dest, wait_seconds=0)
    monkeypatch.undo()
    ps.recover(dest)
    prev = tmp_path / "SearchJob.precedente"
    assert _texts(dest) == ["2", "2", "2"] and not (dest / "0_vecchia.py").exists()
    assert _texts(prev, (*ABC, "0_vecchia.py")) == ["1", "1", "1", "1"]  # la precedente resta intera


def test_a_leftover_empty_restore_folder_does_not_block_updates(tmp_path: Path, dest: Path) -> None:
    _version(dest, "v1", _abc("1"))
    ps.replace(_version(tmp_path / "nuova", "v2", _abc("2")), dest, wait_seconds=0)
    (tmp_path / "SearchJob.ripristino" / "backend" / "vuota").mkdir(parents=True)  # ripristino finito, pulizia no
    ps.replace(_version(tmp_path / "nuova3", "v3", _abc("3")), dest, wait_seconds=0)
    assert _texts(dest) == ["3", "3", "3"] and not (tmp_path / "SearchJob.ripristino").exists()


def test_restore_errors_are_messages_not_tracebacks(tmp_path: Path, dest: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _version(dest, "v1", _abc("1"))
    ps.replace(_version(tmp_path / "nuova", "v2", _abc("2")), dest, wait_seconds=0)
    real_rename = Path.rename

    def locked(self: Path, target: Path) -> Path:
        if self.name == "SearchJob.precedente":
            raise PermissionError("cartella aperta in Esplora file")
        return real_rename(self, target)

    monkeypatch.setattr(Path, "rename", locked)
    with pytest.raises(ps.Refused, match="Nessun file è cambiato"):
        ps.restore(dest, wait_seconds=0)
    monkeypatch.undo()
    assert _texts(dest) == ["2", "2", "2"]
    real_remove = ps._remove_empty

    def stuck(folder: Path) -> None:
        if folder.name == "SearchJob.ripristino" and folder.exists():
            raise PermissionError("cartella aperta")
        real_remove(folder)

    monkeypatch.setattr(ps, "_remove_empty", stuck)
    ps.restore(dest, wait_seconds=0)  # ripristino riuscito: una cartella vuota rimasta non lo rende fallito
    assert _texts(dest) == ["1", "1", "1"]


@pytest.mark.parametrize("fail_at", [2, 4, 6])  # fase 1 a metà, fase 1 senza l'indice, fase 2 cominciata
def test_a_power_cut_with_the_new_folder_deleted_leaves_the_copy_in_use_whole(
        tmp_path: Path, dest: Path, monkeypatch: pytest.MonkeyPatch, fail_at: int) -> None:
    """Il trap dello script ha cancellato `.nuova` (l'origine del registro): i file della versione in uso ancora in
    `dest` non sono «entrati» dalla `.nuova` e non vanno spostati via, indice compreso."""
    _version(dest, "v1", _abc("1"))
    before = _user_data(dest)
    new = _version(tmp_path / "SearchJob.nuova", "v2", _abc("2"))
    _flaky_replace(monkeypatch, fail_at, PowerCut(), after=True)
    with pytest.raises(PowerCut):
        ps.replace(new, dest, wait_seconds=0)
    monkeypatch.undo()
    shutil.rmtree(new)
    ps.recover(dest)
    assert _texts(dest) == ["1", "1", "1"] and json.loads((dest / INDEX).read_text(encoding="utf-8"))["commit"] == "v1"
    assert not (tmp_path / "SearchJob.precedente-nuova").exists() and _snapshot(dest) == before
    ps.restore(dest, wait_seconds=0) if (tmp_path / "SearchJob.precedente").exists() else None
    ps.replace(_version(tmp_path / "nuova3", "v3", _abc("3")), dest, wait_seconds=0)  # la copia resta aggiornabile
    assert _texts(dest) == ["3", "3", "3"]


def test_ctrl_c_during_the_swap_puts_back_the_version_in_use(tmp_path: Path, dest: Path,
                                                             monkeypatch: pytest.MonkeyPatch) -> None:
    _version(dest, "v1", _abc("1"))
    before = _user_data(dest)
    _flaky_replace(monkeypatch, 2, KeyboardInterrupt())  # un solo Ctrl+C: l'annullamento riesce
    with pytest.raises(ps.Refused, match="interrott"):
        ps.replace(_version(tmp_path / "nuova", "v2", _abc("2")), dest, wait_seconds=0)
    monkeypatch.undo()
    assert _texts(dest) == ["1", "1", "1"] and (dest / INDEX).exists() and _snapshot(dest) == before
    assert not (tmp_path / "SearchJob.precedente-nuova").exists()


def test_a_finished_first_generation_is_not_sent_back_after_ctrl_c_before_the_journal_goes(
        tmp_path: Path, dest: Path) -> None:
    """Ctrl+C tra l'ultimo spostamento e la cancellazione del registro: la fase 2 è finita, i file restano in `dest`."""
    _version(dest, "v2", _abc("2"))  # prima generazione già entrata, indice compreso
    staging = tmp_path / "SearchJob.precedente-nuova"
    staging.mkdir()
    origin = tmp_path / "nuova"
    origin.mkdir()
    (staging / ps.JOURNAL).write_text(json.dumps({"origine": str(origin), "file": [*ABC, INDEX],
                                                  "prima_generazione": True}), encoding="utf-8")
    ps.recover(dest)
    assert _texts(dest) == ["2", "2", "2"] and (dest / INDEX).exists() and not list(origin.iterdir())
