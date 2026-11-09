"""Git per la modalità sviluppatore: worktree separato, suite di test, Applica (con punto di ripristino) e Annulla.
Nessun comando di rete: in questo modulo non esistono push, fetch o pull."""

import os
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

BRANCH = "personalizzazioni"
SUITE_TIMEOUT = 1800
MAX_DIFF = 20_000
_IDENTITY = ["-c", "user.name=SearchJob", "-c", "user.email=searchjob@localhost"]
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


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    out = subprocess.run(["git", "-C", str(repo), *_IDENTITY, *args], capture_output=True, text=True,
                         timeout=120, check=False)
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
    if ".devmode/" not in (exclude.read_text() if exclude.exists() else ""):
        with exclude.open("a") as f:  # locale: il collegamento a node_modules e i file della suite non si salvano
            f.write("\n.devmode/\nnode_modules\n__pycache__/\n")
    path = _path(repo, change_id)
    base = _git(repo, "rev-parse", "HEAD").stdout.strip()
    _git(repo, "worktree", "add", "-q", "-b", f"dev/{change_id}", str(path), base)
    return path, base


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
    log: list[str] = []
    for cwd, cmd in steps:
        try:
            out = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=SUITE_TIMEOUT,
                                 env=_clean_env(), check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            return SuiteResult(False, f"{' '.join(cmd[:3])}: {exc}")
        log.append(f"$ {' '.join(cmd[-4:])}\n{(out.stdout + out.stderr)[-1500:]}")
        if out.returncode != 0:
            return SuiteResult(False, "\n".join(log)[-2000:])
    return SuiteResult(True, "\n".join(log)[-2000:])


def _commit_pending(worktree: Path) -> None:
    _git(worktree, "add", "-A")
    if _git(worktree, "diff", "--cached", "--quiet", check=False).returncode != 0:
        _git(worktree, "commit", "-q", "-m", "Modifica proposta dall'assistente")


def summarize(worktree: Path, base: str) -> ChangeSummary:
    _commit_pending(worktree)
    files = [f for f in _git(worktree, "diff", "--name-only", base, "HEAD").stdout.splitlines() if f]
    return ChangeSummary(files, _git(worktree, "diff", "--stat", base, "HEAD").stdout[-3000:],
                         _git(worktree, "diff", base, "HEAD").stdout[:MAX_DIFF])


def _dirty(repo: Path) -> bool:
    return bool(_git(repo, "status", "--porcelain", "--untracked-files=no").stdout.strip())


def _exists(repo: Path, ref: str) -> bool:
    return _git(repo, "rev-parse", "--verify", "--quiet", ref, check=False).returncode == 0


def apply(repo: Path, change_id: str, *, suite_ok: bool) -> str:
    """Unisce dev/<id> al ramo locale «personalizzazioni» dopo un punto di ripristino; restituisce il tag."""
    if not suite_ok:
        raise DevModeError("I test non sono verdi: la modifica non si può applicare")
    branch = f"dev/{change_id}"
    path = _path(repo, change_id)
    if path.exists():
        _commit_pending(path)
    if not _exists(repo, branch):
        raise DevModeError("Modifica non trovata")
    if _exists(repo, BRANCH) and _git(repo, "merge-base", "--is-ancestor", branch, BRANCH, check=False).returncode == 0:
        raise DevModeError("Modifica già applicata")
    if _dirty(repo):
        raise DevModeError("Ci sono modifiche locali non salvate nel progetto: salvale o annullale prima di applicare")
    current = _git(repo, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    if current != BRANCH:
        _git(repo, "switch", "-q", BRANCH) if _exists(repo, BRANCH) else _git(repo, "switch", "-q", "-c", BRANCH)
    tag = f"ripristino-{datetime.now():%Y%m%d-%H%M%S}-{change_id[:8]}"
    _git(repo, "tag", tag)
    merged = _git(repo, "merge", "--no-ff", "--no-edit", "-m", f"Personalizzazione {change_id}", branch, check=False)
    if merged.returncode != 0:
        _git(repo, "merge", "--abort", check=False)
        raise DevModeError(f"La modifica è in conflitto con il codice attuale: {merged.stdout.strip()[:200]}")
    return tag


def undo(repo: Path, tag: str) -> None:
    """Torna al punto di ripristino, solo sul ramo «personalizzazioni»."""
    if not tag.startswith("ripristino-") or not _exists(repo, f"refs/tags/{tag}"):
        raise DevModeError("Punto di ripristino non trovato")
    if _git(repo, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip() != BRANCH:
        raise DevModeError(f"Si annulla solo sul ramo «{BRANCH}»")
    if _dirty(repo):
        raise DevModeError("Ci sono modifiche locali non salvate: salvale o annullale prima")
    _git(repo, "reset", "-q", "--hard", tag)


def discard(repo: Path, change_id: str) -> None:
    path = _path(repo, change_id)
    _git(repo, "worktree", "remove", "--force", str(path), check=False)
    _git(repo, "branch", "-D", f"dev/{change_id}", check=False)
