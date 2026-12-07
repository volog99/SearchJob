"""C'è una versione nuova? `git fetch` e confronto con il ramo remoto seguito (spec otto funzioni §2.7).

Verso GitHub va solo la richiesta di git per il repository pubblico: nessun dato dell'utente esce dal PC. Il
controllo non cambia nulla nella cartella; l'aggiornamento vero lo fa `scripts/windows/aggiorna.ps1`.
Nella copia personale (spec pulizia §2), che non è un repo git, si confronta il commit della copia con `main` del
repo di sviluppo indicato nel suo indice."""

import json
import os
import re
import subprocess
from collections.abc import Callable
from pathlib import Path

from pydantic import BaseModel

Runner = Callable[[list[str]], tuple[int, str]]
MAX_TITLES = 10
NO_GIT = 127  # come la shell quando il comando non esiste
TIMEOUT = 60  # secondi per ogni comando git (il fetch con una rete lenta)
PERSONAL_INDEX = ".versione-personale.json"  # stesso nome in scripts/pulizia_copia.py e scripts/windows/aggiorna.ps1
COMMIT = re.compile(r"[0-9a-f]{7,40}")
REF = re.compile(r"[A-Za-z0-9][\w./-]{0,99}")


class UpdateCheck(BaseModel):
    ok: bool  # controllo riuscito
    behind: int = 0  # commit nuovi sul remoto
    commits: list[str] = []  # titoli dei commit nuovi, i più recenti prima (al massimo MAX_TITLES)
    problem: str | None = None  # perché non si controlla o non si può aggiornare


def git_runner(repo: Path) -> Runner:
    def run(args: list[str]) -> tuple[int, str]:
        env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}  # mai una richiesta di password che blocca
        try:
            out = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8",
                                 errors="replace", timeout=TIMEOUT, env=env, check=False)
        except OSError:
            return NO_GIT, ""
        except subprocess.TimeoutExpired:
            return 1, ""
        return out.returncode, out.stdout

    return run


def check_personal(index: Path, run: Runner | None = None) -> UpdateCheck:
    """Copia personale (spec pulizia §2): commit della copia contro il ramo del repo di sviluppo, senza rete."""
    try:
        data = json.loads(index.read_text(encoding="utf-8"))
        commit, ref, source = str(data["commit"]), str(data.get("ref") or "main"), Path(str(data["sorgente"]))
    except (OSError, ValueError, KeyError, TypeError):
        return UpdateCheck(ok=False, problem="L'elenco della versione personale è illeggibile: rigenerala con "
                                             "«Aggiorna SearchJob.bat».")
    if not COMMIT.fullmatch(commit) or not REF.fullmatch(ref):  # mai un'opzione di git presa da un file
        return UpdateCheck(ok=False, problem="L'elenco della versione personale non è valido: rigenerala con "
                                             "«Aggiorna SearchJob.bat».")
    if not (source / ".git").exists():
        return UpdateCheck(ok=False, problem="Non trovo la cartella di sviluppo di SearchJob: l'aggiornamento con un "
                                             "clic non è disponibile.")
    run = run or git_runner(source)
    if ref != "main" and run(["rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"])[0] not in (0, NO_GIT):
        ref = "main"  # ramo unito e cancellato: anche versione-personale.sh ripiega su main
    code, counts = run(["rev-list", "--count", f"{commit}..{ref}"])
    if code == NO_GIT:
        return UpdateCheck(ok=False, problem="Git non è installato: l'aggiornamento con un clic non è disponibile.")
    try:
        behind = int(counts.strip())
    except ValueError:
        code = 1
    if code != 0:
        return UpdateCheck(ok=False, problem="La cartella di sviluppo non contiene la versione in uso: "
                                             "l'aggiornamento con un clic non è disponibile.")
    commits = run(["log", f"--max-count={MAX_TITLES}", "--format=%s", f"{commit}..{ref}"])[1].splitlines() if behind else []
    return UpdateCheck(ok=True, behind=behind, commits=commits)


def check(repo: Path, run: Runner | None = None) -> UpdateCheck:
    if (repo / PERSONAL_INDEX).exists():
        return check_personal(repo / PERSONAL_INDEX, run)
    if not (repo / ".git").exists():
        return UpdateCheck(ok=False, problem="La cartella di SearchJob non è un clone git: "
                                             "l'aggiornamento con un clic non è disponibile.")
    run = run or git_runner(repo)
    fetched = run(["fetch", "--quiet", "--no-tags"])[0]
    if fetched == NO_GIT:
        return UpdateCheck(ok=False, problem="Git non è installato: l'aggiornamento con un clic non è disponibile.")
    if fetched != 0:
        return UpdateCheck(ok=False, problem="Non riesco a controllare: GitHub non risponde o manca la rete.")
    code, counts = run(["rev-list", "--left-right", "--count", "HEAD...@{u}"])
    try:
        ahead, behind = (int(n) for n in counts.split())
    except ValueError:
        code = 1
    if code != 0:
        return UpdateCheck(ok=False, problem="La copia locale non segue un ramo su GitHub: "
                                             "l'aggiornamento con un clic non è disponibile.")
    problem = None  # un blocco conta solo se c'è qualcosa da aggiornare
    dirty = bool(run(["status", "--porcelain", "--untracked-files=no"])[1].strip())
    if behind and dirty:
        problem = "Ci sono modifiche locali ai file di SearchJob: l'aggiornamento con un clic non è possibile."
    elif behind and ahead:
        problem = ("La tua copia ha modifiche proprie (modalità sviluppatore): l'aggiornamento con un clic "
                   "non è possibile.")
    commits: list[str] = []
    if behind:
        commits = run(["log", f"--max-count={MAX_TITLES}", "--format=%s", "HEAD..@{u}"])[1].splitlines()
    return UpdateCheck(ok=True, behind=behind, commits=commits, problem=problem)
