"""«Aggiorna» nella copia personale (spec pulizia §2, decisione 1 della §7): `aggiorna.ps1` lancia
`versione-personale.sh` del repo di sviluppo invece di `git pull`. Bash e lo script sono finti (un programma Python che
annota gli argomenti); il backup usa il vero `setup_env.py`; i passi della versione nuova sono finti."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).parents[3]
SCRIPT = REPO / "scripts" / "windows" / "aggiorna.ps1"
SHELL = shutil.which("powershell") if os.name == "nt" else shutil.which("pwsh")
pytestmark = pytest.mark.skipif(SHELL is None, reason="PowerShell non installato")

DRIVER = r"""param([string]$Root, [string]$Python, [string]$Script, [string]$Calls, [string]$FakeBash)
$ErrorActionPreference = "Continue"
function Py { & $Python (Join-Path (Join-Path $Root "scripts") "setup_env.py") @args }
function Fail([string]$msg) { Write-Host "USCITA-FAIL $msg"; exit 1 }  # come avvia.ps1: chiude tutto lo script
. $Script
function Find-Bash { if ($FakeBash) { return $FakeBash } else { return $null } }
function Install-Version {
    $broken = Test-Path (Join-Path $Root "rompe.txt")
    Add-Content -Path $Calls -Value $(if ($broken) { "rotta" } else { "buona" })
    $once = Join-Path (Split-Path $Root) "migrato.txt"  # solo la versione nuova migra il database
    if (-not (Test-Path $once)) { Set-Content -Path $once -Value "1"; Set-Content -Path (Join-Path $Root "data\searchjob.db") -Value "migrato" }
    return -not $broken
}
$result = Update-SearchJob -Root $Root | Select-Object -Last 1
Write-Host "ESITO=$result"
"""

# «versione-personale.sh» finto: lo esegue Python (il «bash» finto) e annota gli argomenti; esce con il codice scritto
# in codice.txt accanto alla copia.
FAKE_SCRIPT = """import sys
from pathlib import Path
here = Path(sys.argv[0]).resolve().parents[2]
with open(here / "chiamate.txt", "a", encoding="utf-8") as out:
    out.write("script " + " ".join(a.replace(chr(92), "/").rsplit("/", 1)[-1] for a in sys.argv) + "\\n")
code = here / "codice.txt"
raise SystemExit(int(code.read_text()) if code.exists() else 0)
"""


@pytest.fixture
def app(tmp_path: Path) -> Path:
    dev = tmp_path / "sviluppo"
    (dev / "scripts").mkdir(parents=True)
    (dev / "scripts" / "versione-personale.sh").write_text(FAKE_SCRIPT, encoding="utf-8")
    copy = tmp_path / "SearchJob"
    (copy / "scripts").mkdir(parents=True)
    shutil.copy(REPO / "scripts" / "setup_env.py", copy / "scripts" / "setup_env.py")
    (copy / ".versione-personale.json").write_text(json.dumps({"commit": "abc1234", "sorgente": dev.as_posix(),
                                                               "file": []}), encoding="utf-8")
    (copy / "data").mkdir()
    (copy / "data" / "searchjob.db").write_text("dati v1\n", encoding="utf-8")
    (copy / "data" / ".interfaccia").write_text("impronta\n", encoding="utf-8")
    return copy


def _run(app: Path, fake_bash: bool = True) -> tuple[str, list[str]]:
    driver, calls = app.parent / "driver.ps1", app.parent / "chiamate.txt"
    driver.write_text(DRIVER, encoding="utf-8-sig")
    args = [SHELL or "", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(driver), "-Root", str(app),
            "-Python", sys.executable, "-Script", str(SCRIPT), "-Calls", str(calls),
            "-FakeBash", sys.executable if fake_bash else ""]
    out = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
                         check=False)
    lines = calls.read_text(encoding="utf-8-sig").splitlines() if calls.exists() else []
    return out.stdout + out.stderr, lines


def _signal(app: Path) -> Path:
    return app / "data" / ".aggiornamento-non-riuscito"


def test_update_runs_the_personal_version_script_on_this_folder(app: Path) -> None:
    output, calls = _run(app)
    assert calls == ["script versione-personale.sh --destinazione SearchJob", "buona"], output
    assert "ESITO=True" in output and not _signal(app).exists()
    assert len(list((app / "data" / "backup").iterdir())) == 1  # backup prima di cambiare versione


def test_a_red_check_keeps_the_version_and_shows_the_warning(app: Path) -> None:
    (app.parent / "codice.txt").write_text("1", encoding="utf-8")
    output, calls = _run(app)
    assert calls == ["script versione-personale.sh --destinazione SearchJob"]  # niente passi della versione nuova
    assert "ESITO=False" in output and "resta la versione di prima" in output and _signal(app).exists()
    assert (app / "data" / "searchjob.db").read_text(encoding="utf-8") == "dati v1\n"


def test_new_version_in_use_without_the_previous_one_still_runs_the_new_steps(app: Path) -> None:
    (app.parent / "codice.txt").write_text("4", encoding="utf-8")
    output, calls = _run(app)
    assert calls == ["script versione-personale.sh --destinazione SearchJob", "buona"], output
    assert "ESITO=True" in output and "resta la versione di prima" not in output and not _signal(app).exists()


def test_a_swap_left_halfway_stops_without_steps_or_restore(app: Path) -> None:
    (app.parent / "codice.txt").write_text("5", encoding="utf-8")
    output, calls = _run(app)
    assert calls == ["script versione-personale.sh --destinazione SearchJob"], output
    assert "Aggiornamento interrotto a met" in output and "resta la versione di prima" not in output
    # avvia.ps1 non riparte sulla cartella mezza vecchia e mezza nuova: Fail chiude tutto
    assert "USCITA-FAIL" in output and "ESITO=" not in output and _signal(app).exists()


def test_the_update_uses_the_branch_the_copy_was_made_from(app: Path) -> None:
    index = app / ".versione-personale.json"
    data = json.loads(index.read_text(encoding="utf-8"))
    index.write_text(json.dumps(data | {"ref": "pulizia-x"}), encoding="utf-8")
    output, calls = _run(app)
    assert calls[0] == "script versione-personale.sh --destinazione SearchJob --ref pulizia-x --ref-salvato", output
    (app.parent / "chiamate.txt").unlink()
    index.write_text(json.dumps(data | {"ref": "--output=x"}), encoding="utf-8")  # mai un'opzione presa dal file
    output, calls = _run(app)
    assert calls[0] == "script versione-personale.sh --destinazione SearchJob", output


def test_a_failed_step_restores_the_previous_copy_and_the_data(app: Path) -> None:
    (app / "rompe.txt").write_text("passo che non riesce\n", encoding="utf-8")
    output, calls = _run(app)
    assert calls == ["script versione-personale.sh --destinazione SearchJob", "rotta",
                     "script versione-personale.sh --destinazione SearchJob --ripristina", "rotta"], output
    assert (app / "data" / "searchjob.db").read_text(encoding="utf-8") == "dati v1\n"
    assert not (app / "data" / ".interfaccia").exists() and _signal(app).exists() and "ESITO=False" in output


@pytest.mark.skipif(os.name != "nt", reason="file .bat: solo Windows")
def test_double_click_file_explains_when_the_folder_is_not_a_personal_copy(tmp_path: Path) -> None:
    (tmp_path / "scripts" / "windows").mkdir(parents=True)
    shutil.copy(SCRIPT, tmp_path / "scripts" / "windows" / "aggiorna.ps1")
    shutil.copy(REPO / "Aggiorna SearchJob.bat", tmp_path / "Aggiorna SearchJob.bat")
    out = subprocess.run(["cmd", "/c", str(tmp_path / "Aggiorna SearchJob.bat")], input="\r\n", capture_output=True,
                         text=True, encoding="utf-8", errors="replace", timeout=120, check=False)
    assert "non è una versione personale" in out.stdout and "Aggiornamento non eseguito" in out.stdout, out.stdout


@pytest.mark.skipif(os.name != "nt", reason="file .bat: solo Windows")
@pytest.mark.parametrize(("code", "expected"), [("0", "Fatto. Riapri"), ("4", "non e' stata salvata"),
                                                ("5", "interrotto a meta'"), ("2", "Aggiornamento non eseguito"),
                                                ("127", "Aggiornamento non eseguito"),  # uv non trovato
                                                ("130", "Aggiornamento non eseguito")])  # Ctrl+C
def test_double_click_file_says_what_really_happened(tmp_path: Path, code: str, expected: str) -> None:
    dev = tmp_path / "sviluppo"
    (dev / "scripts").mkdir(parents=True)
    (dev / "scripts" / "versione-personale.sh").write_text(f"exit {code}\n", encoding="utf-8", newline="\n")
    copy = tmp_path / "SearchJob"
    (copy / "scripts" / "windows").mkdir(parents=True)
    shutil.copy(SCRIPT, copy / "scripts" / "windows" / "aggiorna.ps1")
    shutil.copy(REPO / "Aggiorna SearchJob.bat", copy / "Aggiorna SearchJob.bat")
    (copy / ".versione-personale.json").write_text(json.dumps({"commit": "abc1234", "sorgente": dev.as_posix(),
                                                               "file": []}), encoding="utf-8")
    out = subprocess.run(["cmd", "/c", str(copy / "Aggiorna SearchJob.bat")], input="\r\n", capture_output=True,
                         text=True, encoding="utf-8", errors="replace", timeout=120, check=False)
    assert expected in out.stdout, out.stdout


def test_without_git_bash_the_message_is_in_italian(app: Path) -> None:
    output, calls = _run(app, fake_bash=False)
    assert "serve Git Bash" in output and "ESITO=False" in output and _signal(app).exists()
    assert calls == []
