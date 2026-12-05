"""Aggiornamento con un clic (spec otto funzioni §2.7): `scripts/windows/aggiorna.ps1` eseguito davvero da PowerShell
su un clone git finto (nessuna rete). Il backup usa il vero `setup_env.py`; i passi dopo il pull (uv sync,
migrazioni, interfaccia) sono finti: una versione con `rompe.txt` simula un passo che non riesce."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tests.updates.gitrepo import commit, git, make_repos, publish

REPO = Path(__file__).parents[3]
SCRIPT = REPO / "scripts" / "windows" / "aggiorna.ps1"
SHELL = shutil.which("powershell") if os.name == "nt" else shutil.which("pwsh")
pytestmark = pytest.mark.skipif(SHELL is None, reason="PowerShell non installato")

DRIVER = r"""param([string]$Root, [string]$Python, [string]$Script, [string]$Calls, [switch]$RealInstall)
$ErrorActionPreference = "Continue"
function Say([string]$msg) { Write-Host $msg }
function Warn([string]$msg) { Write-Host $msg }
function Fail([string]$msg) { Write-Host "USCITA-FAIL $msg"; exit 1 }  # come avvia.ps1: chiude tutto lo script
function Py { & $Python (Join-Path (Join-Path $Root "scripts") "setup_env.py") @args }  # vale anche con pwsh su Linux
. $Script
if ($RealInstall) {
    # Install-Version vero, strumenti finti: uv riesce; con rompe-build.txt la build esce con Fail come in avvia.ps1
    # quando manca index.html.
    function uv { Add-Content -Path $Calls -Value "uv"; $global:LASTEXITCODE = 0 }
    function Invoke-UvSync { uv sync; return $LASTEXITCODE }  # passi.ps1, provato in test_passi_ps1.py
    function Build-Frontend {
        if (Test-Path (Join-Path $Root "rompe-build.txt")) { Fail "manca index.html" }
        Add-Content -Path $Calls -Value "build"
    }
} else {
    # Finto: la versione nuova «migra» il database e lascia un -wal; con rompe.txt un passo non riesce.
    function Install-Version {
        $broken = Test-Path (Join-Path $Root "rompe.txt")
        Add-Content -Path $Calls -Value $(if ($broken) { "rotta" } else { "buona" })
        if (Test-Path (Join-Path $Root "nuova.txt")) {
            Set-Content -Path (Join-Path $Root "data\searchjob.db") -Value "migrato"
            Set-Content -Path (Join-Path $Root "data\searchjob.db-wal") -Value "wal"
        }
        return -not $broken
    }
}
$result = Update-SearchJob -Root $Root | Select-Object -Last 1
Write-Host "ESITO=$result"
"""


@pytest.fixture
def repos(tmp_path: Path) -> tuple[Path, Path]:
    app, publisher = make_repos(tmp_path)
    (publisher / "scripts").mkdir()
    shutil.copy(REPO / "scripts" / "setup_env.py", publisher / "scripts" / "setup_env.py")
    git(publisher, "add", "scripts")
    git(publisher, "commit", "-q", "-m", "Script di avvio")
    git(publisher, "push", "-q", "origin", "main")
    git(app, "pull", "-q", "--ff-only")
    data = app / "data"
    (data / "documenti").mkdir(parents=True)
    (data / "searchjob.db").write_text("dati v1\n", encoding="utf-8")
    (data / "documenti" / "cv.txt").write_text("cv\n", encoding="utf-8")
    (data / ".interfaccia").write_text("impronta della versione 1\n", encoding="utf-8")
    return app, publisher


def _run(app: Path, *extra: str) -> tuple[str, list[str]]:
    driver, calls = app.parent / "driver.ps1", app.parent / "chiamate.txt"
    driver.write_text(DRIVER, encoding="utf-8-sig")
    args = [SHELL or "", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(driver), "-Root", str(app),
            "-Python", sys.executable, "-Script", str(SCRIPT), "-Calls", str(calls), *extra]
    out = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
                         check=False)
    lines = calls.read_text(encoding="utf-8-sig").split() if calls.exists() else []
    return out.stdout + out.stderr, lines


def _signal(app: Path) -> Path:
    return app / "data" / ".aggiornamento-non-riuscito"


def test_update_moves_to_new_version(repos: tuple[Path, Path]) -> None:
    app, publisher = repos
    _signal(app).write_text("2026-12-01T10:00:00\n", encoding="utf-8")  # fallimento vecchio: sparisce
    commit(publisher, "nuova.txt", "novità\n", "Versione nuova")
    git(publisher, "push", "-q", "origin", "main")
    output, calls = _run(app)
    assert git(app, "rev-parse", "HEAD") == git(publisher, "rev-parse", "HEAD"), output
    assert calls == ["buona"] and "ESITO=True" in output  # avvia.ps1 riparte con lo script nuovo
    assert (app / "data" / "searchjob.db").read_text(encoding="utf-8").strip() == "migrato"
    assert not _signal(app).exists()
    backups = list((app / "data" / "backup").iterdir())
    assert len(backups) == 1 and (backups[0] / "searchjob.db").read_text(encoding="utf-8") == "dati v1\n"


def test_failed_step_rolls_back_code_and_data(repos: tuple[Path, Path]) -> None:
    app, publisher = repos
    before = git(app, "rev-parse", "HEAD")
    commit(publisher, "nuova.txt", "novità\n", "Versione nuova")
    commit(publisher, "rompe.txt", "passo che non riesce\n", "Versione rotta")
    git(publisher, "push", "-q", "origin", "main")
    output, calls = _run(app)
    assert "torno alla versione di prima" in output
    assert git(app, "rev-parse", "HEAD") == before  # codice di prima
    assert not (app / "rompe.txt").exists() and not (app / "nuova.txt").exists()
    data = app / "data"
    assert (data / "searchjob.db").read_text(encoding="utf-8") == "dati v1\n"  # dati di prima
    assert not (data / "searchjob.db-wal").exists()  # un -wal della versione nuova rovinerebbe il database
    assert (data / "documenti" / "cv.txt").exists()
    assert not (data / ".interfaccia").exists()  # l'interfaccia della versione nuova va ricompilata
    assert _signal(app).exists()  # l'app mostra «Aggiornamento non riuscito»
    assert calls == ["rotta", "buona"]  # dopo il ritorno si reinstalla la versione di prima
    assert "ESITO=False" in output  # nessun rilancio: si riparte con la versione di prima


def test_failed_update_keeps_collaudo_registry(repos: tuple[Path, Path]) -> None:
    """`Restore-Data` non cancella il registro del collaudo (non è nel backup: lo salta `SKIP_IN_BACKUP`)."""
    app, publisher = repos
    esiti = app / "data" / "collaudo" / "giri" / "1-20261205" / "esiti.jsonl"
    esiti.parent.mkdir(parents=True)
    esiti.write_text('{"voce": "AVV-01"}\n', encoding="utf-8")
    commit(publisher, "rompe.txt", "passo che non riesce\n", "Versione rotta")
    git(publisher, "push", "-q", "origin", "main")
    output, _ = _run(app)
    assert "torno alla versione di prima" in output
    assert esiti.read_text(encoding="utf-8") == '{"voce": "AVV-01"}\n'


def test_pull_refused_keeps_version_and_warns(repos: tuple[Path, Path]) -> None:
    app, publisher = repos
    mine = commit(app, "mio.txt", "personalizzazione\n", "Personalizzazione")
    publish(publisher, "Versione nuova")
    output, calls = _run(app)
    assert git(app, "rev-parse", "HEAD") == mine, output
    assert (app / "data" / "searchjob.db").read_text(encoding="utf-8") == "dati v1\n"
    assert _signal(app).exists() and calls == ["buona"]


def test_local_changes_stop_before_touching_anything(repos: tuple[Path, Path]) -> None:
    app, publisher = repos
    before = git(app, "rev-parse", "HEAD")
    (app / "LEGGIMI.txt").write_text("cambiato a mano\n", encoding="utf-8")
    publish(publisher, "Versione nuova")
    output, calls = _run(app)
    assert "modifiche locali" in output
    assert git(app, "rev-parse", "HEAD") == before
    assert (app / "LEGGIMI.txt").read_text(encoding="utf-8") == "cambiato a mano\n"  # mai un reset sul lavoro
    assert calls == [] and not (app / "data" / "backup").exists()
    assert _signal(app).exists()


def test_failed_frontend_build_rolls_back_instead_of_exiting(repos: tuple[Path, Path]) -> None:
    """Build-Frontend chiama Fail (che esce da tutto) se manca index.html: dentro l'aggiornamento si torna indietro."""
    app, publisher = repos
    before = git(app, "rev-parse", "HEAD")
    commit(publisher, "rompe-build.txt", "interfaccia che non compila\n", "Versione con la build rotta")
    git(publisher, "push", "-q", "origin", "main")
    output, calls = _run(app, "-RealInstall")
    assert "USCITA-FAIL" not in output and "ESITO=False" in output, output
    assert "annulla l'aggiornamento" in output
    assert "torno alla versione di prima" in output
    assert git(app, "rev-parse", "HEAD") == before and not (app / "rompe-build.txt").exists()
    assert (app / "data" / "searchjob.db").read_text(encoding="utf-8") == "dati v1\n"
    assert _signal(app).exists()
    assert calls.count("build") == 1  # la versione di prima si ricompila


RELAUNCH = r"""param([string]$Script, [string]$Child, [int]$Depth)
function Say([string]$msg) { Write-Host $msg }
function Warn([string]$msg) { Write-Host $msg }
function Stop-Log { Write-Host "REGISTRO-CHIUSO" }
. $Script
Invoke-Relaunch $Child $Depth
Write-Host "CONTINUA-VECCHIO"
exit 0
"""
CHILD = 'param([int]$Relaunch = 0)\nWrite-Host "FIGLIO=$Relaunch"\nexit 7\n'


def _relaunch(tmp_path: Path, depth: int) -> subprocess.CompletedProcess[str]:
    driver, child = tmp_path / "rilancio.ps1", tmp_path / "avvia-nuovo.ps1"
    driver.write_text(RELAUNCH, encoding="utf-8-sig")
    child.write_text(CHILD, encoding="utf-8-sig")
    args = [SHELL or "", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(driver), "-Script", str(SCRIPT),
            "-Child", str(child), "-Depth", str(depth)]
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
                          check=False)


def test_relaunch_runs_the_new_launcher_and_passes_its_exit_code(tmp_path: Path) -> None:
    """Dopo un aggiornamento riuscito avvia.ps1 riparte da capo: passi, .env e funzioni della versione nuova."""
    out = _relaunch(tmp_path, 0)
    assert "REGISTRO-CHIUSO" in out.stdout and "FIGLIO=1" in out.stdout, out.stdout + out.stderr
    assert "CONTINUA-VECCHIO" not in out.stdout and out.returncode == 7


def test_relaunch_stops_after_the_limit(tmp_path: Path) -> None:
    out = _relaunch(tmp_path, 3)
    assert "FIGLIO" not in out.stdout and "CONTINUA-VECCHIO" in out.stdout and out.returncode == 0
    assert "chiudi e riapri SearchJob" in out.stdout


def test_launcher_relaunches_only_after_a_successful_update() -> None:
    """Contratto con avvia.ps1: parametro del rilancio e rilancio solo se Update-SearchJob riesce."""
    text = (REPO / "scripts" / "windows" / "avvia.ps1").read_text(encoding="utf-8-sig")
    assert "[int]$Relaunch = 0)" in text  # param([switch]$Misura, [int]$Relaunch = 0) dopo T8
    assert "Invoke-UvSync" in (REPO / "scripts" / "windows" / "passi.ps1").read_text(encoding="utf-8-sig")
    assert "if (Update-SearchJob $Root | Select-Object -Last 1) { Invoke-Relaunch $PSCommandPath $Relaunch }" in text
