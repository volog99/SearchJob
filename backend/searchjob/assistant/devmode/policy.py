"""Recinto dell'agente di sviluppo (spec §9, punto 7). Restituisce None se lo strumento è permesso, altrimenti
il motivo del blocco. Principio: elenco di ciò che è permesso, tutto il resto è negato."""

import re
import shlex
from pathlib import Path

FILE_TOOLS = {"Read", "Write", "Edit", "MultiEdit", "NotebookEdit", "Glob", "Grep", "LS"}
WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
FREE_TOOLS = {"TodoWrite"}
SECRET_NAME = re.compile(r"(^\.env)|(\.db$)|(\.sqlite3?$)|vault|(\.key$)|(\.pem$)|^id_(rsa|ed25519)", re.I)
BASH_DENY = [
    (re.compile(r"[$<>*?\[\]{}~!\\]|(?<!&)&(?!&)"), "caratteri speciali della shell non consentiti ($ < > * ? [ ] {} ~ ! \\ &)"),
    (re.compile(r"--no-index|--output|--ext-diff|--textconv|\s-c\s|--exec|--upload-pack|difftool|mergetool|filter-branch|"
                r"\barchive\b|\bbundle\b"), "opzione git non consentita"),
    (re.compile(r"-fprint|-fls|-ok\b|-okdir"), "opzione di find non consentita"),
    (re.compile(r"\$\(|`"), "sottocomandi $(…) e `…` non consentiti"),
    (re.compile(r"\bgit\s+(push|remote|config|worktree|clone|fetch|pull|submodule|reset)\b"), "comando git non consentito"),
    (re.compile(r"\b(curl|wget|ssh|scp|sftp|rsync|nc|ncat|netcat|telnet|ftp)\b"), "accesso alla rete non consentito"),
    (re.compile(r"\b(sudo|docker|chmod|chown)\b"), "comando di sistema non consentito"),
    (re.compile(r"(^|[;&|]\s*)(env|printenv|set|export)\b"), "lettura delle variabili d'ambiente non consentita"),
    (re.compile(r"\b(python[0-9.]*|node|bash|sh|zsh|perl|ruby)\s+-[a-zA-Z]*[ce]\b"), "codice inline non consentito"),
    (re.compile(r"\bsh\s+-c\b|\bbash\s+-c\b"), "shell annidata non consentita"),
    (re.compile(r"(^|[\s'\"=/])\.\.(/|\s|$)|\bcd\s+\.\."), "uscita dalla cartella di lavoro"),
    (re.compile(r"(^|[\s'\"=])\.?/?data(/|\s|$)"), "la cartella data/ non è accessibile"),
    (re.compile(r"\.env\b|vault|\.db\b|\.pem\b|\.key\b|id_rsa|\.ssh"), "file con segreti non accessibili"),
    (re.compile(r"(^|\s)(~|\$HOME|/root|/etc|/proc|/home|/var|/tmp)\b"), "percorsi di sistema non accessibili"),
    (re.compile(r"-exec\b|-execdir\b|-delete\b"), "opzioni distruttive di find non consentite"),
]
BASH_ALLOW = ("uv run pytest", "uv run ruff", "uv run mypy", "uv run alembic check", "bun run lint", "bun run build",
              "bunx biome", "bunx tsc", "git status", "git diff", "git add", "git commit", "git log", "git show",
              "ls", "cat ", "head ", "tail ", "sed -n", "grep ", "rg ", "wc ", "find ", "echo ", "pwd", "mkdir -p ",
              "cd backend", "cd frontend", "scripts/quick.sh", "scripts/outline.sh")


def _inside(path: Path, root: Path) -> bool:
    return path == root or root in path.parents


def _check_path(raw: str, worktree: Path, write: bool) -> str | None:
    root = worktree.resolve()
    if ".." in Path(raw).parts:
        return f"percorso fuori dalla cartella di lavoro: {raw}"
    path = (Path(raw) if Path(raw).is_absolute() else root / raw).resolve()  # resolve: anche i link simbolici
    if not _inside(path, root):
        return f"percorso fuori dalla cartella di lavoro: {raw}"
    rel = path.relative_to(root).parts
    if ".git" in rel or (raw.strip("./") == ".git"):
        return "i file di git non sono modificabili né leggibili dall'agente"
    if write and "/".join(rel).startswith("backend/searchjob/alembic/versions"):
        return "le migrazioni del database non si creano dalla modalità sviluppatore (Annulla non le toglierebbe)"
    if rel and rel[0] == "data":
        return "la cartella data/ (database, documenti, cassaforte) non è accessibile"
    if any(SECRET_NAME.search(part) for part in rel):
        return f"file con segreti non accessibile: {raw}"
    if write and rel and rel[0] == "third_party":
        return "third_party/ è in sola lettura"
    return None


SED = re.compile(r"^sed -n '?\d+(,\d+)?p'? [\w./-]+$")


def _check_bash(command: str, worktree: Path) -> str | None:
    for pattern, reason in BASH_DENY:
        if pattern.search(command):
            return reason
    for segment in re.split(r"&&|\|\||;|\||\n", command):
        segment = segment.strip()
        if segment.startswith("sed") and not SED.match(segment):
            return "sed consentito solo per leggere righe: sed -n 'A,Bp' file"
        if segment and not segment.startswith(BASH_ALLOW) and segment not in ("ls", "pwd", "git status", "git diff"):
            return f"comando non nell'elenco consentito: {segment[:80]}"
        try:
            tokens = shlex.split(segment)
        except ValueError:
            return "comando non interpretabile"
        for token in tokens:
            token = token.lstrip("<>")
            if token.startswith("/") and not _inside(Path(token).resolve(), worktree.resolve()):
                return f"percorso fuori dalla cartella di lavoro: {token}"
    return None


def check_tool(name: str, args: dict, worktree: Path) -> str | None:
    if name in FREE_TOOLS:
        return None
    if name == "Bash":
        return _check_bash(str(args.get("command") or ""), worktree)
    if name in FILE_TOOLS:
        for key in ("file_path", "path", "notebook_path"):
            if args.get(key) and (reason := _check_path(str(args[key]), worktree, name in WRITE_TOOLS)):
                return reason
        pattern = str(args.get("pattern") or "")
        if name == "Glob" and (".." in pattern or pattern.startswith("/")):
            return "schema di ricerca fuori dalla cartella di lavoro"
        return None
    return f"strumento non consentito all'agente di sviluppo: {name}"
