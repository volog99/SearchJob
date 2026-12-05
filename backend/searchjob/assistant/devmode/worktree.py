"""Git per la modalità sviluppatore: worktree separato, suite di test, Applica (con punto di ripristino) e Annulla.
Nessun comando di rete: in questo modulo non esistono push, fetch o pull."""

import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

BRANCH = "personalizzazioni"
SUITE_TIMEOUT = 1800
MAX_DIFF = 20_000
_IDENTITY = ["-c", "user.name=SearchJob", "-c", "user.email=searchjob@localhost",
             "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false"]  # niente hook dell'agente
_HIDDEN_HOME = (".ssh", ".aws", ".config", ".claude", ".gnupg", ".netrc", ".docker", ".kube", ".git-credentials")
_SECRET_ENV = re.compile(r"KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL", re.I)


class DevModeError(Exception):
    pass


@dataclass
class SuiteResult:
    ok: bool
    summary: str


@dataclass
class ChangeSummary:
    files: list[str]
    diffstat: str
    diff: str
    head: str = ""


@dataclass
class Applied:
    tag: str
    merge: str


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    out = subprocess.run(["git", "-C", str(repo), *_IDENTITY, *args], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", timeout=120, check=False)
    if check and out.returncode != 0:
        raise DevModeError(f"git {args[0]}: {(out.stderr or out.stdout).strip()[:300]}")
    return out


def _path(repo: Path, change_id: str) -> Path:
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", change_id):
        raise DevModeError("Identificativo della modifica non valido")
    return repo / ".devmode" / change_id


def create(repo: Path, change_id: str) -> tuple[Path, str]:
    """Worktree nuovo su un ramo dev/<id> creato dall'HEAD attuale; restituisce (percorso, commit di partenza)."""
    exclude = repo / ".git" / "info" / "exclude"
    exclude.parent.mkdir(parents=True, exist_ok=True)
    if ".devmode/" not in (exclude.read_text(encoding="utf-8", errors="replace") if exclude.exists() else ""):
        with exclude.open("a", encoding="utf-8") as f:  # locale: il collegamento a node_modules e i file della suite non si salvano
            f.write("\n.devmode/\nnode_modules\n__pycache__/\n")
    path = _path(repo, change_id)
    base = _git(repo, "rev-parse", "HEAD").stdout.strip()
    _git(repo, "worktree", "add", "-q", "-b", f"dev/{change_id}", str(path), base)
    return path, base


def check_worktree(worktree: Path) -> None:
    """Prima di ogni comando git dell'app nella copia: il file .git deve puntare alla sua cartella in
    <repo>/.git/worktrees (l'agente potrebbe averlo cambiato per far lavorare git sul checkout in esecuzione).
    Il controllo si fa in Python, senza eseguire git sulla copia."""
    repo, marker = worktree.parents[1], worktree / ".git"
    try:
        text = marker.read_text(encoding="utf-8").strip() if marker.is_file() and not marker.is_symlink() else ""
    except OSError:
        text = ""
    target = Path(text.removeprefix("gitdir:").strip()).resolve() if text.startswith("gitdir:") else None
    if target is None or target.parent != (repo / ".git" / "worktrees").resolve() or not target.is_dir():
        raise DevModeError("La copia di lavoro non punta più al suo repository: scartala")


def sandbox(worktree: Path) -> list[str]:
    """bubblewrap: tutto in sola lettura tranne la copia, niente rete, data/ .env e segreti della home nascosti."""
    repo, home = worktree.parents[1], Path.home()
    args = ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp",
            "--bind", str(worktree), str(worktree), "--unshare-net", "--unshare-pid", "--die-with-parent",
            "--new-session"]
    for hidden in [repo / "data", repo / ".env", repo / "backend" / ".env", *(home / h for h in _HIDDEN_HOME)]:
        if hidden.is_dir():
            args += ["--tmpfs", str(hidden)]
        elif hidden.exists():
            args += ["--ro-bind", "/dev/null", str(hidden)]
    return args


def _clean_env() -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not _SECRET_ENV.search(k)}  # niente segreti ai test
    return {**env, "PYTHONDONTWRITEBYTECODE": "1"}


def run_suite(worktree: Path) -> SuiteResult:
    """Test del backend e controlli del frontend (tsc, biome, build). Niente E2E: la porta 8000 è dell'app."""
    steps: list[tuple[Path, list[str]]] = []
    if (worktree / "backend" / "tests").exists():
        steps.append((worktree / "backend", [sys.executable, "-m", "pytest", "-q", "-x", "-m", "not browser",
                                             "-p", "no:cacheprovider"]))
    frontend = worktree / "frontend"
    if (frontend / "package.json").exists():
        common = Path(_git(worktree, "rev-parse", "--path-format=absolute", "--git-common-dir").stdout.strip())
        modules = common.parent / "frontend" / "node_modules"
        if modules.exists() and not (frontend / "node_modules").exists():
            (frontend / "node_modules").symlink_to(modules)
        steps += [(frontend, ["bunx", "tsc", "--noEmit", "-p", "."]), (frontend, ["bunx", "biome", "check", "src"]),
                  (frontend, ["bun", "run", "build"])]
    if not steps:
        return SuiteResult(False, "Nessun test trovato nella copia di lavoro")
    if shutil.which("bwrap") is None:  # il codice scritto dall'agente si esegue solo dentro il sandbox
        return SuiteResult(False, "Serve bubblewrap (sandbox del sistema) per eseguire i test dell'agente")
    log: list[str] = []
    for cwd, cmd in steps:
        try:
            out = subprocess.run([*sandbox(worktree), "--chdir", str(cwd), *cmd], cwd=cwd, capture_output=True, text=True, timeout=SUITE_TIMEOUT,
                                 encoding="utf-8", errors="replace", env=_clean_env(), check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            return SuiteResult(False, f"{' '.join(cmd[:3])}: {exc}")
        log.append(f"$ {' '.join(cmd[-4:])}\n{(out.stdout + out.stderr)[-1500:]}")
        if out.returncode != 0:
            return SuiteResult(False, "\n".join(log)[-2000:])
    return SuiteResult(True, "\n".join(log)[-2000:])


def _commit_pending(worktree: Path) -> None:
    check_worktree(worktree)
    _git(worktree, "add", "-A")
    if _git(worktree, "diff", "--cached", "--quiet", check=False).returncode != 0:
        _git(worktree, "commit", "-q", "-m", "Modifica proposta dall'assistente")


def summarize(worktree: Path, base: str) -> ChangeSummary:
    _commit_pending(worktree)
    files = [f for f in _git(worktree, "diff", "--name-only", base, "HEAD").stdout.splitlines() if f]
    diff = _git(worktree, "diff", base, "HEAD").stdout
    if len(diff) > MAX_DIFF:
        diff = diff[:MAX_DIFF] + "\n[… differenze tagliate: troppo lunghe da mostrare per intero]"
    return ChangeSummary(files, _git(worktree, "diff", "--stat", base, "HEAD").stdout[-3000:], diff,
                         _git(worktree, "rev-parse", "HEAD").stdout.strip())


def _dirty(repo: Path) -> bool:
    return bool(_git(repo, "status", "--porcelain", "--untracked-files=no").stdout.strip())


def _exists(repo: Path, ref: str) -> bool:
    return _git(repo, "rev-parse", "--verify", "--quiet", ref, check=False).returncode == 0


def apply(repo: Path, change_id: str, *, suite_ok: bool, head: str) -> Applied:
    """Unisce esattamente il commit rivisto (head) al ramo locale «personalizzazioni», dopo un punto di
    ripristino. In caso di errore il checkout torna com'era (ramo e tag)."""
    if not suite_ok:
        raise DevModeError("I test non sono verdi: la modifica non si può applicare")
    branch, path = f"dev/{change_id}", _path(repo, change_id)
    if not _exists(repo, branch) or not head:
        raise DevModeError("Modifica non trovata")
    if _git(repo, "rev-parse", branch).stdout.strip() != head or (
            path.exists() and (check_worktree(path) or _git(path, "status", "--porcelain").stdout.strip())):
        raise DevModeError("La copia è cambiata dopo il riepilogo: scartala e richiedi di nuovo la modifica")
    if _exists(repo, BRANCH) and _git(repo, "merge-base", "--is-ancestor", head, BRANCH, check=False).returncode == 0:
        raise DevModeError("Modifica già applicata")
    if _dirty(repo):
        raise DevModeError("Ci sono modifiche locali non salvate nel progetto: salvale o annullale prima di applicare")
    original = _git(repo, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    created = not _exists(repo, BRANCH)
    tag = f"ripristino-{datetime.now():%Y%m%d-%H%M%S}-{change_id[:8]}"  # noqa: DTZ005 - ora locale nel nome del tag
    try:
        if original != BRANCH:
            _git(repo, "switch", "-q", *(["-c"] if created else []), BRANCH)
        _git(repo, "tag", tag)
        merged = _git(repo, "merge", "--no-ff", "--no-edit", "-m", f"Personalizzazione {change_id}", head, check=False)
        if merged.returncode != 0:
            _git(repo, "merge", "--abort", check=False)
            raise DevModeError(f"La modifica è in conflitto con il codice attuale: {merged.stdout.strip()[:200]}")
    except DevModeError:
        _git(repo, "tag", "-d", tag, check=False)
        if original != BRANCH:
            _git(repo, "switch", "-q", original, check=False)
            if created:
                _git(repo, "branch", "-D", BRANCH, check=False)
        raise
    return Applied(tag, _git(repo, "rev-parse", "HEAD").stdout.strip())


def undo(repo: Path, tag: str, merge: str) -> None:
    """Annulla una modifica applicata: se è l'ultima si torna al punto di ripristino, altrimenti si annulla
    solo quel merge (git revert), senza toccare le modifiche successive."""
    if not tag.startswith("ripristino-") or not _exists(repo, f"refs/tags/{tag}") or not _exists(repo, merge):
        raise DevModeError("Punto di ripristino non trovato")
    if _git(repo, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip() != BRANCH:
        raise DevModeError(f"Si annulla solo sul ramo «{BRANCH}»")
    if _dirty(repo):
        raise DevModeError("Ci sono modifiche locali non salvate: salvale o annullale prima")
    if _git(repo, "rev-parse", "HEAD").stdout.strip() == merge:
        _git(repo, "reset", "-q", "--hard", tag)
        return
    reverted = _git(repo, "revert", "--no-edit", "-m", "1", merge, check=False)
    if reverted.returncode != 0:
        _git(repo, "revert", "--abort", check=False)
        raise DevModeError("Le modifiche successive dipendono da questa: annulla prima quelle più recenti")


def discard(repo: Path, change_id: str) -> None:
    path = _path(repo, change_id)
    _git(repo, "worktree", "remove", "--force", str(path), check=False)
    _git(repo, "branch", "-D", f"dev/{change_id}", check=False)
