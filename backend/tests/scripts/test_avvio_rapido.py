"""Avvio più rapido (spec otto funzioni §2.8): quando `scripts/avvio_passi.py` salta un passo dell'avvio.
Regola: si salta solo con l'impronta degli ingressi salvata dopo la riuscita e il risultato presente; con un dubbio
il passo si esegue. Solo file temporanei."""

import importlib.util
import json
import sqlite3
from pathlib import Path

import pytest

REPO = Path(__file__).parents[3]
SPEC = importlib.util.spec_from_file_location("avvio_passi", REPO / "scripts" / "avvio_passi.py")
passi = importlib.util.module_from_spec(SPEC)  # type: ignore[arg-type]
SPEC.loader.exec_module(passi)  # type: ignore[union-attr]

ENV = "SECRET_KEY=x\nFIRST_SUPERUSER=admin@example.com\nDATABASE_URL=sqlite:///../data/searchjob.db\n"


@pytest.fixture
def root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for name in ("AVVIO_COMPLETO", "DATABASE_URL", "FIRST_SUPERUSER", "PLAYWRIGHT_BROWSERS_PATH"):
        monkeypatch.delenv(name, raising=False)
    backend, front = tmp_path / "backend", tmp_path / "frontend"
    for venv_python in ("Scripts/python.exe", "bin/python"):  # Windows e Linux
        (backend / ".venv" / venv_python).parent.mkdir(parents=True)
        (backend / ".venv" / venv_python).write_text("", encoding="utf-8")
    (backend / "uv.lock").write_text("versione 1\n", encoding="utf-8")
    (backend / "pyproject.toml").write_text("[project]\n", encoding="utf-8")
    (front / "node_modules" / "vite").mkdir(parents=True)
    (front / "node_modules" / "@tanstack" / "react-query").mkdir(parents=True)
    (front / "bun.lock").write_text("lock 1\n", encoding="utf-8")
    (front / "package.json").write_text(json.dumps({"dependencies": {"@tanstack/react-query": "5"},
                                                    "devDependencies": {"vite": "7"}}), encoding="utf-8")
    (tmp_path / "data").mkdir()
    (tmp_path / ".env").write_text(ENV, encoding="utf-8")
    return tmp_path


def _decisions(root: Path, *steps: str) -> dict[str, bool]:
    return passi.stale_steps(root, list(steps))


@pytest.mark.parametrize("step", ["uv", "bun"])
def test_step_skipped_only_after_success_stamp(root: Path, step: str) -> None:
    assert _decisions(root, step) == {step: True}  # mai fatto: si esegue
    passi.save_stamp(root, step)
    assert _decisions(root, step) == {step: False}


@pytest.mark.parametrize(("step", "lock"), [("uv", "backend/uv.lock"), ("uv", "backend/pyproject.toml"),
                                            ("bun", "frontend/bun.lock"), ("bun", "frontend/package.json")])
def test_changed_input_reruns_step(root: Path, step: str, lock: str) -> None:
    passi.save_stamp(root, step)
    (root / lock).write_text((root / lock).read_text(encoding="utf-8") + " ", encoding="utf-8")
    assert _decisions(root, step) == {step: True}


@pytest.mark.parametrize(("step", "config"), [("uv", "backend/uv.toml"), ("uv", "uv.toml"),
                                              ("uv", "backend/.python-version"), ("bun", "frontend/bunfig.toml"),
                                              ("bun", "frontend/.npmrc"), ("bun", ".npmrc")])
def test_optional_config_added_or_changed_reruns_step(root: Path, step: str, config: str) -> None:
    passi.save_stamp(root, step)  # senza il file di configurazione
    (root / config).write_text("a = 1", encoding="utf-8")
    assert _decisions(root, step) == {step: True}
    passi.save_stamp(root, step)
    assert _decisions(root, step) == {step: False}
    (root / config).write_text("a = 2", encoding="utf-8")
    assert _decisions(root, step) == {step: True}


@pytest.mark.parametrize(("step", "output"), [("uv", "backend/.venv/Scripts/python.exe"),
                                              ("uv", "backend/.venv/bin/python"),
                                              ("bun", "frontend/node_modules/vite"),
                                              ("bun", "frontend/node_modules/@tanstack/react-query")])
def test_stamp_present_but_output_missing_reruns_step(root: Path, step: str, output: str) -> None:
    passi.save_stamp(root, step)
    target = root / output
    if target.is_dir():
        target.rmdir()
    else:
        target.unlink()
    if step == "uv":  # serve solo il python del sistema in uso
        other = "bin/python" if "Scripts" in output else "Scripts/python.exe"
        (root / "backend" / ".venv" / other).unlink()
    assert _decisions(root, step) == {step: True}


def test_stamp_deleted_with_its_output(root: Path) -> None:
    """L'impronta sta dentro il risultato (.venv, node_modules): cancellato il risultato, sparisce anche lei."""
    passi.save_stamp(root, "uv")
    assert (root / "backend" / ".venv" / passi.STEP_STAMP).is_file()
    passi.save_stamp(root, "bun")
    assert (root / "frontend" / "node_modules" / passi.STEP_STAMP).is_file()


def test_forget_drops_stamp_even_with_same_inputs(root: Path) -> None:
    """Un passo eseguito comunque (es. uv sync dell'aggiornamento) perde l'impronta prima di partire."""
    passi.save_stamp(root, "uv")
    assert passi.main(["avvio_passi.py", "forget", "uv"], root) == 0
    assert _decisions(root, "uv") == {"uv": True}
    assert passi.main(["avvio_passi.py", "forget", "uv"], root) == 0  # già senza impronta: va bene
    assert passi.main(["avvio_passi.py", "forget", "sconosciuto"], root) == 1


def test_step_to_run_loses_its_stamp(root: Path) -> None:
    """Un passo da rifare perde subito l'impronta: se poi fallisce a metà, il prossimo avvio lo rifà."""
    passi.save_stamp(root, "uv")
    (root / "backend" / "uv.lock").write_text("versione 2\n", encoding="utf-8")
    assert _decisions(root, "uv") == {"uv": True}
    (root / "backend" / "uv.lock").write_text("versione 1\n", encoding="utf-8")  # anche tornando indietro
    assert _decisions(root, "uv") == {"uv": True}


def test_missing_input_always_runs(root: Path) -> None:
    passi.save_stamp(root, "uv")
    (root / "backend" / "uv.lock").unlink()
    assert _decisions(root, "uv") == {"uv": True}
    passi.save_stamp(root, "uv")  # senza lockfile nessuna impronta
    assert _decisions(root, "uv") == {"uv": True}


def test_full_start_forces_every_step(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    passi.save_stamp(root, "uv")
    passi.save_stamp(root, "bun")
    monkeypatch.setenv("AVVIO_COMPLETO", "1")
    assert _decisions(root, "uv", "bun") == {"uv": True, "bun": True}


def test_unknown_step_runs(root: Path) -> None:
    assert _decisions(root, "boh") == {"boh": True}


# --- Chromium: il risultato si legge da browsers.json di Playwright, senza impronta ---

def _playwright(root: Path, monkeypatch: pytest.MonkeyPatch, overrides: dict[str, str] | None = None) -> Path:
    browsers = root / "browsers"
    monkeypatch.setenv("PLAYWRIGHT_BROWSERS_PATH", str(browsers))
    package = root / "backend" / ".venv" / "Lib" / "site-packages" / "playwright" / "driver" / "package"
    package.mkdir(parents=True)
    entries: list[dict[str, object]] = [{"name": "chromium", "revision": "1248"},
                                        {"name": "chromium-headless-shell", "revision": "1248"},
                                        {"name": "firefox", "revision": "1555"}]
    if overrides:
        entries[0]["revisionOverrides"] = overrides
    (package / "browsers.json").write_text(json.dumps({"browsers": entries}), encoding="utf-8")
    for folder in ("chromium-1248", "chromium_headless_shell-1248"):
        (browsers / folder).mkdir(parents=True)
        (browsers / folder / "INSTALLATION_COMPLETE").write_text("", encoding="utf-8")
    return browsers


def test_chromium_skipped_when_installed(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _playwright(root, monkeypatch)
    assert _decisions(root, "chromium") == {"chromium": False}


@pytest.mark.parametrize("folder", ["chromium-1248", "chromium_headless_shell-1248"])
def test_chromium_rerun_when_install_incomplete(root: Path, monkeypatch: pytest.MonkeyPatch, folder: str) -> None:
    browsers = _playwright(root, monkeypatch)
    (browsers / folder / "INSTALLATION_COMPLETE").unlink()
    assert _decisions(root, "chromium") == {"chromium": True}


def test_chromium_rerun_after_playwright_update(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    browsers = _playwright(root, monkeypatch)
    json_file = next((root / "backend" / ".venv").rglob("browsers.json"))
    json_file.write_text(json_file.read_text(encoding="utf-8").replace("1248", "1250"), encoding="utf-8")
    assert (browsers / "chromium-1248").is_dir()
    assert _decisions(root, "chromium") == {"chromium": True}


def test_chromium_runs_when_in_doubt(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _playwright(root, monkeypatch, overrides={"win11": "1200"})  # revisione diversa per sistema: dubbio
    assert _decisions(root, "chromium") == {"chromium": True}
    monkeypatch.setenv("PLAYWRIGHT_BROWSERS_PATH", "0")  # browser dentro il pacchetto: non controllato
    assert _decisions(root, "chromium") == {"chromium": True}


def test_chromium_runs_without_playwright(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PLAYWRIGHT_BROWSERS_PATH", str(root / "browsers"))
    assert _decisions(root, "chromium") == {"chromium": True}


# --- Database: migrazioni e account solo se servono ---

def _migrations(root: Path, revisions: list[tuple[str, str | None]]) -> None:
    versions = root / "backend" / "searchjob" / "alembic" / "versions"
    versions.mkdir(parents=True, exist_ok=True)
    for rev, down in revisions:
        down_text = "None" if down is None else down if down.startswith("(") else f"'{down}'"
        (versions / f"{rev}_passo.py").write_text(
            f'"""Passo {rev}."""\n\n# revision identifiers, used by Alembic.\nrevision = \'{rev}\'\n'
            f"down_revision = {down_text}\nbranch_labels = None\n", encoding="utf-8")


def _database(root: Path, versions: list[str], email: str | None = "admin@example.com") -> Path:
    db = root / "data" / "searchjob.db"
    conn = sqlite3.connect(db)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)")
    conn.execute('CREATE TABLE "user" (id INTEGER PRIMARY KEY, email TEXT)')
    conn.executemany("INSERT INTO alembic_version VALUES (?)", [(v,) for v in versions])
    if email:
        conn.execute('INSERT INTO "user" (email) VALUES (?)', (email,))
    conn.commit()
    conn.close()
    return db


@pytest.fixture
def at_head(root: Path) -> Path:
    _migrations(root, [("0001", None), ("0002", "0001")])
    _database(root, ["0002"])
    return root


def test_database_ready_at_head_with_account(at_head: Path) -> None:
    assert passi.database_ready(at_head)


def test_database_older_version_needs_migration(at_head: Path) -> None:
    _migrations(at_head, [("0003", "0002")])  # aggiornamento con una migrazione nuova
    assert not passi.database_ready(at_head)


def test_database_without_account_needs_initial_data(root: Path) -> None:
    _migrations(root, [("0001", None)])
    _database(root, ["0001"], email=None)
    assert not passi.database_ready(root)
    (root / ".env").write_text(ENV.replace("admin@", "altro@"), encoding="utf-8")
    conn = sqlite3.connect(root / "data" / "searchjob.db")
    conn.execute('INSERT INTO "user" (email) VALUES (?)', ("admin@example.com",))
    conn.commit()
    conn.close()
    assert not passi.database_ready(root)  # l'account cercato è quello di .env


def test_database_missing_needs_migration(root: Path) -> None:
    _migrations(root, [("0001", None)])
    assert not passi.database_ready(root)


def test_database_ready_reads_uncommitted_wal(root: Path) -> None:
    """Con il server chiuso di colpo l'ultima versione può stare solo nel -wal: la si legge lo stesso."""
    _migrations(root, [("0001", None), ("0002", "0001")])
    db = _database(root, ["0001"])
    keep = sqlite3.connect(db)  # connessione aperta: niente checkpoint alla chiusura
    keep.execute("PRAGMA wal_autocheckpoint=0")
    keep.execute("UPDATE alembic_version SET version_num='0002'")
    keep.commit()
    try:
        assert passi.database_ready(root)
    finally:
        keep.close()


def test_database_merge_of_two_branches(root: Path) -> None:
    _migrations(root, [("0001", None), ("0002a", "0001"), ("0002b", "0001"), ("0003", "('0002a', '0002b')")])
    _database(root, ["0003"])
    assert passi.database_ready(root)
    (root / "data" / "searchjob.db").unlink()
    _database(root, ["0002a", "0002b"])  # due teste non unite: non è l'ultima versione
    assert not passi.database_ready(root)


@pytest.mark.parametrize("env", [ENV.replace("../data/searchjob.db", "../data/altro.db"),
                                 ENV.replace("sqlite:///../data/searchjob.db", "postgresql://x/y")])
def test_database_elsewhere_runs(at_head: Path, env: str) -> None:
    (at_head / ".env").write_text(env, encoding="utf-8")
    assert not passi.database_ready(at_head)


def test_database_url_from_environment_runs(at_head: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "sqlite:///altrove.db")
    assert not passi.database_ready(at_head)


def test_database_full_start_runs(at_head: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AVVIO_COMPLETO", "1")
    assert not passi.database_ready(at_head)


def test_unparsable_migration_runs(at_head: Path) -> None:
    (at_head / "backend" / "searchjob" / "alembic" / "versions" / "0003_strano.py").write_text(
        "revision = make_revision()\n", encoding="utf-8")
    assert not passi.database_ready(at_head)


def test_project_migrations_have_one_head() -> None:
    """Le migrazioni vere si leggono senza alembic e hanno una sola testa (altrimenti l'avvio le rifà sempre)."""
    heads = passi.alembic_heads(REPO)
    assert heads is not None and len(heads) == 1


# --- Riga di comando: è quella che usa avvia.ps1 ---

def test_stale_command_prints_one_decision_per_step(root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    passi.save_stamp(root, "uv")
    assert passi.main(["avvio_passi.py", "stale", "uv", "bun"], root) == 0
    assert capsys.readouterr().out.split() == ["uv=salta", "bun=esegui"]


def test_stamp_command(root: Path) -> None:
    assert passi.main(["avvio_passi.py", "stamp", "bun"], root) == 0
    assert _decisions(root, "bun") == {"bun": False}
    assert passi.main(["avvio_passi.py", "stamp", "boh"], root) == 1


def test_db_ready_command_exit_codes(at_head: Path) -> None:
    assert passi.main(["avvio_passi.py", "db-ready"], at_head) == passi.UP_TO_DATE
    (at_head / "data" / "searchjob.db").unlink()
    assert passi.main(["avvio_passi.py", "db-ready"], at_head) == 0
