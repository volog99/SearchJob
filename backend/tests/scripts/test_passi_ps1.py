"""Avvio più rapido (spec otto funzioni §2.8): `scripts/windows/passi.ps1` eseguito davvero da PowerShell su una
cartella finta. Le decisioni le prende il vero `scripts/avvio_passi.py`; uv, bun e il server sono finti e annotano
le chiamate. Si prova che un passo saltato non lascia mai il risultato vecchio o rotto."""

import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).parents[3]
SCRIPT = REPO / "scripts" / "windows" / "passi.ps1"
SHELL = shutil.which("powershell") if os.name == "nt" else shutil.which("pwsh")
pytestmark = pytest.mark.skipif(SHELL is None, reason="PowerShell non installato")

DRIVER = r"""param([string]$Root, [string]$Python, [string]$Script, [string]$Calls, [string]$Action)
$ErrorActionPreference = "Continue"
$Misura = $true
function Say([string]$msg) { Write-Host $msg }
function Warn([string]$msg) { Write-Host "AVVISO $msg" }
function Fail([string]$msg) { Stop-Step; Write-Host "FERMATO $msg"; exit 1 }
function Test-Up([string]$port) { return $true }
. $Script
function Steps { & $Python (Join-Path (Join-Path $Root "scripts") "avvio_passi.py") @args }  # anche con pwsh su Linux
# Finti: annotano la chiamata ed escono con il codice in FINTO_<COMANDO> (0 se manca).
function uv { Add-Content -Path $Calls -Value "uv $args"; $global:LASTEXITCODE = [int]"0$env:FINTO_UV" }
function bun { Add-Content -Path $Calls -Value "bun $args"; $global:LASTEXITCODE = [int]"0$env:FINTO_BUN" }
switch ($Action) {
    "backend" { Install-Backend }
    "frontend" { Start-Step "interfaccia"; $r = Install-FrontendDeps; Write-Host "esito $r" }
    "database" { Update-Database }
    "uvsync" { $r = Invoke-UvSync; Write-Host "esito $r" }
    "log" { Limit-Log (Join-Path (Join-Path (Join-Path $Root "data") "logs") "avvio.log") 1000 }
    "server" {
        $p = Start-Process -FilePath $Python -ArgumentList @("-c", "__import__('time').sleep(60)") -PassThru
        Wait-Server $p "8000"
    }
}
Stop-Step
"""

MIGRATION = "revision = '0001'\ndown_revision = None\n"


@pytest.fixture
def app(tmp_path: Path) -> Path:
    root = tmp_path / "app"
    (root / "scripts").mkdir(parents=True)
    shutil.copy(REPO / "scripts" / "avvio_passi.py", root / "scripts" / "avvio_passi.py")
    backend, front = root / "backend", root / "frontend"
    for venv_python in ("Scripts/python.exe", "bin/python"):
        (backend / ".venv" / venv_python).parent.mkdir(parents=True)
        (backend / ".venv" / venv_python).write_text("", encoding="utf-8")
    (backend / "uv.lock").write_text("versione 1\n", encoding="utf-8")
    (backend / "pyproject.toml").write_text("[project]\n", encoding="utf-8")
    (front / "node_modules" / "vite").mkdir(parents=True)
    (front / "bun.lock").write_text("lock 1\n", encoding="utf-8")
    (front / "package.json").write_text('{"devDependencies": {"vite": "7"}}', encoding="utf-8")
    (root / "data").mkdir()
    (root / ".env").write_text("FIRST_SUPERUSER=admin@example.com\n", encoding="utf-8")
    versions = backend / "searchjob" / "alembic" / "versions"
    versions.mkdir(parents=True)
    (versions / "0001_utenti.py").write_text(MIGRATION, encoding="utf-8")
    return root


def _run(app: Path, action: str, **fake_codes: int) -> tuple[str, list[str]]:
    driver, calls = app.parent / "driver.ps1", app.parent / "chiamate.txt"
    driver.write_text(DRIVER, encoding="utf-8-sig")
    calls.unlink(missing_ok=True)
    env = {k: v for k, v in os.environ.items() if k not in ("AVVIO_COMPLETO", "DATABASE_URL", "FIRST_SUPERUSER")}
    env["PLAYWRIGHT_BROWSERS_PATH"] = str(app / "browsers")  # vuota: Chromium da installare
    env.update({f"FINTO_{name.upper()}": str(code) for name, code in fake_codes.items()})
    args = [SHELL or "", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(driver),
            "-Root", str(app), "-Python", sys.executable, "-Script", str(SCRIPT), "-Calls", str(calls),
            "-Action", action]
    out = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
                         check=False, env=env)
    lines = calls.read_text(encoding="utf-8-sig").splitlines() if calls.exists() else []
    return out.stdout + out.stderr, lines


def _timing(output: str, step: str) -> str:
    line = next((x for x in output.splitlines() if x.startswith(f"[tempo] {step}:")), "")
    assert line, f"manca il tempo di «{step}»:\n{output}"
    return line


def test_backend_sync_then_skipped(app: Path) -> None:
    output, calls = _run(app, "backend")
    assert "uv sync --quiet" in calls, output
    assert "saltato" not in _timing(output, "dipendenze del backend")
    output, calls = _run(app, "backend")
    assert not any(c.startswith("uv sync") for c in calls), output
    assert "saltato" in _timing(output, "dipendenze del backend")


def test_backend_rerun_when_lock_changes(app: Path) -> None:
    _run(app, "backend")
    (app / "backend" / "uv.lock").write_text("versione 2\n", encoding="utf-8")
    _, calls = _run(app, "backend")
    assert "uv sync --quiet" in calls


def test_backend_rerun_when_stamp_present_but_venv_missing(app: Path) -> None:
    _run(app, "backend")
    for venv_python in ("Scripts/python.exe", "bin/python"):
        (app / "backend" / ".venv" / venv_python).unlink()
    _, calls = _run(app, "backend")
    assert "uv sync --quiet" in calls


def test_failed_sync_stops_and_is_retried(app: Path) -> None:
    output, _ = _run(app, "backend", uv=1)
    assert "FERMATO Installazione delle dipendenze del backend" in output
    assert "[tempo] dipendenze del backend:" in output  # il tempo del passo fallito resta nel registro
    _, calls = _run(app, "backend")
    assert "uv sync --quiet" in calls


def test_forced_sync_failing_with_same_inputs_is_retried(app: Path) -> None:
    """uv sync dell'aggiornamento (aggiorna.ps1, anche nel ritorno indietro): se non riesce, il prossimo avvio
    lo rifà anche con gli stessi ingressi dell'impronta, perché il .venv può essere di un'altra versione."""
    _run(app, "backend")
    output, calls = _run(app, "uvsync", uv=1)
    assert calls == ["uv sync --quiet"] and "esito 1" in output
    _, calls = _run(app, "backend")
    assert "uv sync --quiet" in calls
    output, calls = _run(app, "uvsync")
    assert calls == ["uv sync --quiet"] and "esito 0" in output
    _, calls = _run(app, "backend")
    assert not any(c.startswith("uv sync") for c in calls)  # riuscito: impronta di nuovo valida


def test_chromium_install_runs_until_present(app: Path) -> None:
    _, calls = _run(app, "backend")
    assert "uv run --quiet playwright install chromium" in calls
    output, calls = _run(app, "backend", uv=1)  # uv sync saltato, l'installazione di Chromium fallisce
    assert calls == ["uv run --quiet playwright install chromium"], output  # Chromium manca ancora: si riprova
    assert "AVVISO" in output and "FERMATO" not in output  # senza Chromium l'avvio continua


def test_frontend_deps_installed_only_when_lock_changes(app: Path) -> None:
    output, calls = _run(app, "frontend")
    assert calls == ["bun install --frozen-lockfile"] and "esito 0" in output
    _, calls = _run(app, "frontend")
    assert calls == []
    (app / "frontend" / "package.json").write_text('{"devDependencies": {"vite": "8"}}', encoding="utf-8")
    _, calls = _run(app, "frontend")
    assert calls == ["bun install --frozen-lockfile"]


def test_frontend_failed_install_returns_error_and_is_retried(app: Path) -> None:
    output, _ = _run(app, "frontend", bun=1)
    assert "esito 1" in output
    _, calls = _run(app, "frontend")
    assert calls == ["bun install --frozen-lockfile"]


def test_frontend_rerun_when_node_modules_missing(app: Path) -> None:
    _run(app, "frontend")
    shutil.rmtree(app / "frontend" / "node_modules" / "vite")
    _, calls = _run(app, "frontend")
    assert calls == ["bun install --frozen-lockfile"]


def _db(app: Path, version: str, email: str | None = "admin@example.com") -> None:
    conn = sqlite3.connect(app / "data" / "searchjob.db")
    conn.execute("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)")
    conn.execute('CREATE TABLE "user" (id INTEGER PRIMARY KEY, email TEXT)')
    conn.execute("INSERT INTO alembic_version VALUES (?)", (version,))
    if email:
        conn.execute('INSERT INTO "user" (email) VALUES (?)', (email,))
    conn.commit()
    conn.close()


def test_database_steps_skipped_only_at_head_with_account(app: Path) -> None:
    output, calls = _run(app, "database")  # nessun database: migrazioni e account
    assert calls == ["uv run alembic upgrade head", "uv run python searchjob/initial_data.py"], output
    _db(app, "0001")
    output, calls = _run(app, "database")
    assert calls == [] and "saltato" in _timing(output, "database (migrazioni e account)")
    (app / "backend" / "searchjob" / "alembic" / "versions" / "0002_nuova.py").write_text(
        "revision = '0002'\ndown_revision = '0001'\n", encoding="utf-8")
    _, calls = _run(app, "database")
    assert calls[0] == "uv run alembic upgrade head"


def test_failed_migration_stops(app: Path) -> None:
    output, calls = _run(app, "database", uv=1)
    assert "FERMATO Aggiornamento del database non riuscito" in output
    assert calls == ["uv run alembic upgrade head"]


@pytest.mark.skipif(os.name != "nt", reason="taskkill solo su Windows")
def test_server_ready_time_logged_and_stopped_in_measure_mode(app: Path) -> None:
    output, _ = _run(app, "server")
    assert "[tempo] pronto:" in output
    assert (app / "data" / "stop.flag").is_file()  # avvia.ps1 esce dal ciclo senza riavviare


def test_log_rotated_when_too_big(app: Path) -> None:
    logs = app / "data" / "logs"
    logs.mkdir()
    log, old = logs / "avvio.log", logs / "avvio.log.old"
    log.write_text("piccolo", encoding="utf-8")
    _run(app, "log")
    assert log.read_text(encoding="utf-8") == "piccolo" and not old.exists()  # sotto il limite resta
    old.write_text("vecchissimo", encoding="utf-8")
    log.write_text("x" * 2000, encoding="utf-8")
    _run(app, "log")
    assert not log.exists() and old.read_text(encoding="utf-8") == "x" * 2000  # il vecchio .old è sostituito


def test_log_rotation_without_log(app: Path) -> None:
    output, _ = _run(app, "log")  # primo avvio: nessun registro, nessun errore
    assert "Exception" not in output and not (app / "data" / "logs" / "avvio.log.old").exists()


def test_launcher_rotates_log_before_transcript() -> None:
    text = (REPO / "scripts" / "windows" / "avvia.ps1").read_text(encoding="utf-8-sig")
    assert -1 < text.index("Limit-Log") < text.index("Start-Transcript")
