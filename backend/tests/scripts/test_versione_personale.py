"""`scripts/versione-personale.sh` eseguito davvero su un repo git finto e su cartelle temporanee (spec pulizia §2):
copia pulita da `main`, sostituzione solo con i controlli verdi, `data/` e `.env` intatti, `--ripristina`, `--prova`.
I controlli pesanti (test, build, avvio) sono sostituiti da VP_CONTROLLI; la vera copia sul Desktop non si tocca."""

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

from tests.updates.gitrepo import git

REPO = Path(__file__).parents[3]
SCRIPTS = ("versione-personale.sh", "pulizia_copia.py", "pulizia_sostituzione.py", "pulizia_controlli.py")
MANIFEST = "[copia]\nAvvia SearchJob.bat\napp/**\n[fuori]\napp/LICENSE\n"


def _bash() -> str | None:
    if os.name != "nt":
        return shutil.which("bash")
    git_exe = shutil.which("git")  # Git Bash e non il bash di WSL, che non vede C:\
    found = [p / "bin" / "bash.exe" for p in Path(git_exe).resolve().parents] if git_exe else []
    return next((str(b) for b in found if b.exists()), None)


BASH = _bash()
pytestmark = pytest.mark.skipif(BASH is None, reason="bash non disponibile")


@pytest.fixture
def dev(tmp_path: Path) -> Path:
    repo = tmp_path / "SearchJob-sviluppo"
    (repo / "scripts").mkdir(parents=True)
    for name in SCRIPTS:
        shutil.copy(REPO / "scripts" / name, repo / "scripts" / name)
    (repo / "scripts" / "versione-personale.manifest").write_text(MANIFEST, encoding="utf-8")
    (repo / "app").mkdir()
    (repo / "app" / "a.py").write_text("# Adattato da progetto-finto/a.py\nVERSIONE = 1  # prima\n", encoding="utf-8")
    (repo / "app" / "LICENSE").write_text("MIT\n", encoding="utf-8")
    (repo / "Avvia SearchJob.bat").write_text("@echo off\r\n", encoding="utf-8")
    git(repo, "init", "-q", "-b", "main")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "Prima versione")
    return repo


@pytest.fixture
def dest(tmp_path: Path) -> Path:
    folder = tmp_path / "SearchJob"
    (folder / "data" / "backup").mkdir(parents=True)
    (folder / "data" / "searchjob.db").write_bytes(b"database finto")
    (folder / "data" / "backup" / "b.db").write_bytes(b"copia")
    (folder / ".env").write_text("SECRET_KEY=finta\n", encoding="utf-8")
    return folder


def _user_data(dest: Path) -> dict[str, bytes]:
    files = {p.relative_to(dest).as_posix(): p.read_bytes() for p in (dest / "data").rglob("*") if p.is_file()}
    return files | {".env": (dest / ".env").read_bytes()}


def _run(dev: Path, *args: str, checks: str = "exit 0", **extra: str) -> subprocess.CompletedProcess[str]:
    fake = dev.parent / "controlli.sh"
    fake.write_text(checks + "\n", encoding="utf-8")
    env = {**os.environ, "PYTHON": sys.executable, "VP_CONTROLLI": fake.as_posix(), "VP_ATTESA": "0", **extra}
    return subprocess.run([BASH or "", (dev / "scripts" / "versione-personale.sh").as_posix(), *args],
                          env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180,
                          check=False)


def _version(dest: Path) -> str:
    return (dest / "app" / "a.py").read_text(encoding="utf-8")


def test_update_writes_a_clean_copy_and_keeps_data_and_env(dev: Path, dest: Path) -> None:
    before = _user_data(dest)
    out = _run(dev, "--destinazione", dest.as_posix())
    assert out.returncode == 0, out.stdout + out.stderr
    assert _version(dest) == "VERSIONE = 1\n" and not (dest / "app" / "LICENSE").exists()
    assert _user_data(dest) == before
    index = json.loads((dest / ".versione-personale.json").read_text(encoding="utf-8"))
    assert index["commit"] == git(dev, "rev-parse", "HEAD") and Path(index["sorgente"]) == dev
    assert not (dest.parent / "SearchJob.aggiornamento").exists()  # il blocco contro due aggiornamenti insieme sparisce


def test_checks_never_see_the_restart_variables_of_the_launcher(dev: Path, dest: Path) -> None:
    """Da «Aggiorna» dell'app lo script eredita RESTART_ON_APPLY e UPDATE_ON_EXIT di avvia.ps1: pytest e il backend di
    prova non devono vederle (la modalità sviluppatore uscirebbe con `os._exit` e l'aggiornamento non riuscirebbe)."""
    seen = dest.parent / "visto.txt"
    checks = f'echo "${{RESTART_ON_APPLY-assente}} ${{UPDATE_ON_EXIT-assente}} $2" > "{seen.as_posix()}"'
    out = _run(dev, "--destinazione", dest.as_posix(), checks=checks, RESTART_ON_APPLY="true", UPDATE_ON_EXIT="true")
    assert out.returncode == 0, out.stdout + out.stderr
    restart, update, new = seen.read_text(encoding="utf-8").split(maxsplit=2)
    assert (restart, update) == ("assente", "assente")
    assert Path(new.strip()).name == "SearchJob.nuova"  # accanto alla copia in uso: stessa unità del disco
    assert not (dest.parent / "SearchJob.nuova").exists()


def test_a_red_check_leaves_the_copy_in_use_untouched(dev: Path, dest: Path) -> None:
    assert _run(dev, "--destinazione", dest.as_posix()).returncode == 0
    before = _user_data(dest)
    (dev / "app" / "a.py").write_text("VERSIONE = 2\n", encoding="utf-8")
    git(dev, "commit", "-q", "-am", "Seconda versione")
    out = _run(dev, "--destinazione", dest.as_posix(), checks="echo rosso; exit 1")
    assert out.returncode == 1 and "La copia in uso non è stata toccata" in out.stdout
    assert _version(dest) == "VERSIONE = 1\n" and _user_data(dest) == before
    assert not (dest.parent / "SearchJob.precedente").exists()


def test_restore_puts_back_the_previous_version_and_the_data_stays(dev: Path, dest: Path) -> None:
    before = _user_data(dest)
    assert _run(dev, "--destinazione", dest.as_posix()).returncode == 0
    (dev / "app" / "a.py").write_text("VERSIONE = 2\n", encoding="utf-8")
    git(dev, "commit", "-q", "-am", "Seconda versione")
    assert _run(dev, "--destinazione", dest.as_posix()).returncode == 0
    assert _version(dest) == "VERSIONE = 2\n"
    out = _run(dev, "--ripristina", "--destinazione", dest.as_posix())
    assert out.returncode == 0, out.stdout + out.stderr
    assert _version(dest) == "VERSIONE = 1\n" and _user_data(dest) == before
    prev = dest.parent / "SearchJob.precedente"
    assert not (prev / "data").exists() and not (prev / ".env").exists()


def test_the_dev_repo_itself_is_never_the_destination(dev: Path) -> None:
    before = (dev / "app" / "a.py").read_text(encoding="utf-8")
    out = _run(dev, "--destinazione", dev.as_posix())
    assert out.returncode == 2 and "repository git" in out.stdout
    assert (dev / "app" / "a.py").read_text(encoding="utf-8") == before


def test_trial_prepares_and_checks_without_replacing(dev: Path, dest: Path, tmp_path: Path) -> None:
    out = _run(dev, "--prova", (tmp_path / "prova").as_posix())
    assert out.returncode == 0, out.stdout + out.stderr
    assert (tmp_path / "prova" / "nuova" / "app" / "a.py").read_text(encoding="utf-8") == "VERSIONE = 1\n"
    assert not (dest / "app").exists()


@pytest.mark.parametrize("pid", [None, "999999"])  # blocco senza numero o di un processo che non c'è più
def test_a_lock_left_by_an_interrupted_run_expires(dev: Path, dest: Path, pid: str | None) -> None:
    lock = dest.parent / "SearchJob.aggiornamento"
    lock.mkdir()
    (lock / "altro").write_text("x", encoding="utf-8")  # non vuoto: non si sostituisce con una rinomina
    if pid:
        (lock / "pid").write_text(pid, encoding="utf-8")
    else:  # senza numero scade solo se è vecchio: un giro appena partito non ha ancora scritto il suo
        old = time.time() - 3600
        os.utime(lock, (old, old))
    out = _run(dev, "--destinazione", dest.as_posix())
    assert out.returncode == 0, out.stdout + out.stderr
    assert _version(dest) == "VERSIONE = 1\n" and not lock.exists()
    assert not list(dest.parent.glob("SearchJob.aggiornamento.*"))  # né la cartella di preparazione né lo scaduto


def test_a_fresh_lock_without_a_number_is_a_run_just_started(dev: Path, dest: Path) -> None:
    lock = dest.parent / "SearchJob.aggiornamento"
    lock.mkdir()
    (lock / "altro").write_text("x", encoding="utf-8")
    out = _run(dev, "--destinazione", dest.as_posix())
    assert out.returncode == 2 and "già in corso" in out.stdout and "SearchJob.aggiornamento" in out.stdout
    assert lock.exists() and not (dest / "app").exists()


def test_the_new_folder_stays_while_a_swap_is_left_halfway(dev: Path, dest: Path) -> None:
    """Il trap non cancella la `.nuova` se esiste `.precedente-nuova`: è l'origine dei file da rimandare indietro."""
    checks = 'mkdir -p "${2%.nuova}.precedente-nuova"; exit 1'  # come uno scambio interrotto prima dell'uscita
    out = _run(dev, "--destinazione", dest.as_posix(), checks=checks)
    assert out.returncode == 1 and (dest.parent / "SearchJob.nuova").is_dir(), out.stdout + out.stderr


def test_a_branch_merged_and_deleted_falls_back_to_main(dev: Path, dest: Path) -> None:
    out = _run(dev, "--destinazione", dest.as_posix(), "--ref", "ramo-cancellato", "--ref-salvato")
    assert out.returncode == 0 and "uso main" in out.stdout, out.stdout + out.stderr
    index = json.loads((dest / ".versione-personale.json").read_text(encoding="utf-8"))
    assert index["ref"] == "main" and _version(dest) == "VERSIONE = 1\n"


def test_a_running_update_blocks_updates_and_restores(dev: Path, dest: Path) -> None:
    lock = dest.parent / "SearchJob.aggiornamento"
    lock.mkdir()
    alive = subprocess.Popen([BASH or "", "-c", "echo $$; exec sleep 60"], stdout=subprocess.PIPE, text=True)
    try:
        (lock / "pid").write_text((alive.stdout.readline() if alive.stdout else "").strip(), encoding="utf-8")
        for args in (["--destinazione", dest.as_posix()], ["--ripristina", "--destinazione", dest.as_posix()]):
            out = _run(dev, *args)
            assert out.returncode == 2 and "già in corso" in out.stdout, out.stdout + out.stderr
        assert not (dest / "app").exists() and lock.exists()
    finally:
        alive.kill()
        alive.wait(timeout=30)


def test_a_lock_taken_by_another_run_during_the_takeover_is_not_stolen(dev: Path, dest: Path) -> None:
    """Gara: B legge il numero morto, nel frattempo A prende il blocco; B non deve cancellare quello di A."""
    lock = dest.parent / "SearchJob.aggiornamento"
    lock.mkdir()
    (lock / "pid").write_text("999999", encoding="utf-8")  # processo che non c'è più
    alive = subprocess.Popen([BASH or "", "-c", "echo $$; exec sleep 60"], stdout=subprocess.PIPE, text=True)
    try:
        pid = (alive.stdout.readline() if alive.stdout else "").strip()
        # tra la lettura del numero e la rinomina, A (vivo) prende il blocco
        out = _run(dev, "--destinazione", dest.as_posix(), VP_PAUSA_BLOCCO=f'echo {pid} > "$lock/pid"')
        assert out.returncode == 2 and "già in corso" in out.stdout, out.stdout + out.stderr
        assert (lock / "pid").read_text(encoding="utf-8").strip() == pid and not (dest / "app").exists()
        assert not list(dest.parent.glob("SearchJob.aggiornamento.scaduto.*"))
    finally:
        alive.kill()
        alive.wait(timeout=30)


def test_an_explicit_missing_ref_is_an_error_but_a_saved_one_falls_back(dev: Path, dest: Path) -> None:
    out = _run(dev, "--destinazione", dest.as_posix(), "--ref", "ramo-sbagliato")
    assert out.returncode == 2 and "Non trovo la versione" in out.stdout, out.stdout + out.stderr
    assert not (dest / "app").exists()


def test_an_interrupted_swap_is_put_back_first_even_if_the_checks_are_red(dev: Path, dest: Path) -> None:
    """Corrente staccata a metà scambio: la `.nuova` ha ancora i file che non erano entrati e il giro dopo, prima
    di cancellarla, rimette in uso la versione di prima e manda indietro i file nuovi (anche `n.py`, senza
    corrispondente)."""
    assert _run(dev, "--destinazione", dest.as_posix()).returncode == 0
    before = _user_data(dest)
    index = dest / ".versione-personale.json"
    staging, new = dest.parent / "SearchJob.precedente-nuova", dest.parent / "SearchJob.nuova"
    (staging / "app").mkdir(parents=True)
    (new / "app").mkdir(parents=True)
    (staging / "app" / "a.py").write_text("VERSIONE = 1\n", encoding="utf-8")
    shutil.copy(index, staging / index.name)
    index.replace(new / index.name)  # nella versione nuova l'indice entra per ultimo: è ancora nella `.nuova`
    (dest / "app" / "a.py").write_text("VERSIONE = 2\n", encoding="utf-8")
    (dest / "app" / "n.py").write_text("nuovo\n", encoding="utf-8")
    (staging / ".scambio-in-corso.json").write_text(json.dumps(
        {"origine": str(new), "file": ["app/a.py", "app/n.py", index.name], "prima_generazione": False}),
        encoding="utf-8")
    out = _run(dev, "--destinazione", dest.as_posix(), checks="exit 1")
    assert out.returncode == 1, out.stdout + out.stderr
    assert _version(dest) == "VERSIONE = 1\n" and not (dest / "app" / "n.py").exists() and index.exists()
    assert not staging.exists() and _user_data(dest) == before
