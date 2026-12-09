"""«PR unita» e novità su main per il collaudo (spec missioni-collaudo, «Git»). Solo comandi di lettura e `fetch`,
mai pull né checkout.

- `start()` nel lifespan: legge lo SHA di `HEAD` una volta (il codice che gira) e calcola lo stato senza fetch.
- `merged_prs()` → `{N: "qui" | "github"}`: `qui` nel commit di avvio, `github` solo in `origin/main` o in un
  `HEAD` cambiato dopo l'avvio (serve riavviare). `news()`: commit di `origin/main` che `HEAD` non ha.
- `maybe_fetch()`: `git fetch` di `origin main` in un thread, al massimo ogni 5 minuti e solo con uno stream
  collegato. Un fallimento è silenzioso: stderr e URL di origin (può contenere credenziali) non vanno mai nel log.
- Senza git o senza repo tutto vale `None`: nessun avviso, nessun errore. Lo stato sta in memoria: `state_hash()`
  non lancia processi (il flusso lo legge ogni mezzo secondo).
- `SEARCHJOB_COLLAUDO_GIT_FINTO` (solo prove): un json `{"unite": {...}, "novita": N}` sostituisce git e spegne il
  fetch; si rilegge quando cambiano `mtime_ns` o dimensione; mancante o non valido vale `{"unite": {}, "novita": null}`.
"""

import hashlib
import json
import os
import re
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, ValidationError

from searchjob.collaudo.schemas import CollaudoGit, Merged
from searchjob.core.config import settings

ROOT = Path(__file__).resolve().parents[3]
LOG_LIMIT = 2000
FETCH_EVERY = 300.0
FETCH_TIMEOUT = 20.0
READ_TIMEOUT = 10.0
USAGE_ERROR = 129  # git rifiuta un'opzione che non conosce (`--no-write-fetch-head` prima della 2.29)
_SQUASH = re.compile(r"\(#(\d+)\)$")
_MERGE = re.compile(r"^Merge pull request #(\d+)")
_SHA = re.compile(r"[0-9a-f]{40}")
_FETCH = ["-c", "credential.interactive=never", "fetch", "--quiet", "--no-tags"]


@dataclass(frozen=True)
class _State:
    start: str | None
    head: str | None
    merged: dict[int, Merged] | None
    news: int | None
    pending: tuple[int, ...] = ()  # PR in HEAD ma non nel commit di avvio


class _Fake(BaseModel):
    unite: dict[int, Merged] = {}
    novita: int | None = None
    da_riavviare: list[int] = []


_lock = threading.Lock()
_state: _State | None = None
_streams = 0
_last_fetch: float | None = None
_fetching = False
_fake_cache: tuple[tuple[str, int, int] | None, _Fake] | None = None


def _run(args: list[str], timeout: float = READ_TIMEOUT) -> subprocess.CompletedProcess[str] | None:
    """git nel repo del programma, senza prompt di credenziali; None se git manca o non risponde in tempo."""
    env = os.environ | {"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}
    try:
        return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=timeout, check=False, env=env)
    except (OSError, subprocess.SubprocessError):
        return None


def _out(args: list[str]) -> str | None:
    done = _run(args)
    return done.stdout if done is not None and done.returncode == 0 else None


def _sha(ref: str) -> str | None:
    out = _out(["rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"])
    value = out.strip() if out else ""
    return value if _SHA.fullmatch(value) else None


def _prs(ref: str) -> set[int]:
    out = _out(["log", f"--max-count={LOG_LIMIT}", "--format=%s", ref, "--"]) or ""
    found: set[int] = set()
    for line in out.splitlines():
        match = _SQUASH.search(line.strip()) or _MERGE.match(line.strip())
        if match:
            found.add(int(match.group(1)))
    return found


def _compute(start: str | None) -> _State:
    if start is None:
        return _State(None, None, None, None)
    head = _sha("HEAD")
    here = _prs(start)
    in_head = _prs("HEAD")
    elsewhere = in_head | (_prs("origin/main") if _sha("origin/main") else set())
    here_value: Merged = "qui"
    github_value: Merged = "github"
    merged: dict[int, Merged] = dict.fromkeys(here, here_value) | dict.fromkeys(sorted(elsewhere - here), github_value)
    count = _out(["rev-list", "--count", "HEAD..origin/main"]) if _sha("origin/main") else None
    news = int(count.strip()) if count and count.strip().isdigit() else None
    return _State(start, head, merged, news, tuple(sorted(in_head - here)))


def start() -> None:
    """Nel lifespan: SHA di `HEAD` una volta sola, poi lo stato senza fetch (log locale di HEAD e origin/main)."""
    global _state
    state = _compute(_sha("HEAD"))
    with _lock:
        _state = state


def start_sha() -> str | None:
    return _state.start if _state is not None else None


def refresh() -> None:
    """Ricalcola lo stato con lo stesso SHA di avvio (dopo un fetch e a `GET /collaudo/git`)."""
    global _state
    current = _state
    if current is None or current.start is None:
        return
    state = _compute(current.start)
    with _lock:
        _state = state


def _fake() -> _Fake | None:
    """Il git finto delle prove, riletto quando il file cambia; None se l'aggancio è spento."""
    global _fake_cache
    if not settings.COLLAUDO_GIT_FINTO:
        return None
    path = Path(settings.COLLAUDO_GIT_FINTO)
    try:
        stat = path.stat()
        key: tuple[str, int, int] | None = (str(path), stat.st_mtime_ns, stat.st_size)
    except OSError:
        key = None
    cached = _fake_cache
    if cached is not None and cached[0] == key and key is not None:
        return cached[1]
    try:
        value = _Fake.model_validate_json(path.read_bytes()) if key is not None else _Fake()
    except (OSError, ValidationError):
        value = _Fake()
    _fake_cache = (key, value)
    return value


def merged_prs() -> dict[int, Merged] | None:
    fake = _fake()
    if fake is not None:
        return dict(fake.unite)
    return dict(_state.merged) if _state is not None and _state.merged is not None else None


def news() -> int | None:
    fake = _fake()
    if fake is not None:
        return fake.novita
    return _state.news if _state is not None else None


def restart_needed() -> bool:
    """«Aggiornato: riavvia»: `HEAD` è cambiato dopo l'avvio (Carlo ha aggiornato main nella cartella del programma)."""
    if _fake() is not None or _state is None:
        return False
    return _state.head is not None and _state.start is not None and _state.head != _state.start


def pending_restart() -> list[int]:
    """PR già in `HEAD` ma non nel codice che gira: basta riavviare, senza aggiornare."""
    fake = _fake()
    if fake is not None:
        return list(fake.da_riavviare)
    return list(_state.pending) if _state is not None else []


def snapshot() -> CollaudoGit:
    return CollaudoGit(unite=merged_prs(), novita=news(), riavvia=restart_needed(), da_riavviare=pending_restart())


def state_hash() -> str:
    """Hash breve di unite, novità e riavvio: cambia quando cambia lo stato git, senza processi."""
    data = snapshot().model_dump(mode="json")
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()[:12]


def stream_opened() -> None:
    global _streams
    with _lock:
        _streams += 1


def stream_closed() -> None:
    global _streams
    with _lock:
        _streams = max(0, _streams - 1)


def maybe_fetch() -> bool:
    """Avvia il fetch nel thread se serve (stream collegato, 5 minuti passati, git vero); vero se è partito."""
    global _fetching, _last_fetch
    if not settings.COLLAUDO_FETCH or settings.COLLAUDO_GIT_FINTO or start_sha() is None:
        return False
    now = time.monotonic()
    with _lock:
        if _streams <= 0 or _fetching or (_last_fetch is not None and now - _last_fetch < FETCH_EVERY):
            return False
        _fetching, _last_fetch = True, now
    threading.Thread(target=_fetch_and_refresh, name="collaudo-git-fetch", daemon=True).start()
    return True


def fetch() -> None:
    """`git fetch` di origin main senza scrivere FETCH_HEAD; se git non conosce l'opzione si riprova senza. Ogni
    esito è silenzioso: lo stderr non si legge mai."""
    done = _run([*_FETCH, "--no-write-fetch-head", "origin", "main"], timeout=FETCH_TIMEOUT)
    if done is not None and done.returncode == USAGE_ERROR:
        _run([*_FETCH, "origin", "main"], timeout=FETCH_TIMEOUT)


def _fetch_and_refresh() -> None:
    global _fetching
    try:
        fetch()
        refresh()
    finally:
        with _lock:
            _fetching = False


def forget() -> None:
    """Solo per i test: stato, contatore e git finto da capo."""
    global _state, _streams, _last_fetch, _fetching, _fake_cache
    with _lock:
        _state, _streams, _last_fetch, _fetching, _fake_cache = None, 0, None, False, None
