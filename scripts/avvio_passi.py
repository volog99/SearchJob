# ruff: noqa: T201  (script a riga di comando: stampa le decisioni per lo script PowerShell)
"""Passi dell'avvio con doppio clic che si possono saltare (spec otto funzioni §2.8), usato da scripts/windows/passi.ps1.

Regola: un passo si salta solo se l'impronta dei suoi ingressi, salvata DOPO che il passo è riuscito, è uguale a
quella di adesso e il suo risultato c'è ancora. Con qualunque dubbio (file mancante, errore di lettura, AVVIO_COMPLETO=1)
il passo si esegue. Solo libreria standard: gira prima che le dipendenze del backend siano installate. Comandi:
  stale <passo>…  per ogni passo (uv, bun, chromium) stampa `<passo>=salta` o `<passo>=esegui`; un passo da
                  eseguire perde subito l'impronta, così se fallisce a metà il prossimo avvio lo rifà
  stamp <passo>   salva l'impronta degli ingressi dopo la riuscita del passo (uv, bun)
  forget <passo>  toglie l'impronta di un passo eseguito comunque (uv sync dell'aggiornamento con un clic)
  db-ready        esce con 10 se il database è all'ultima migrazione e ha l'account di .env, altrimenti con 0
"""

import hashlib
import json
import os
import re
import sqlite3
import sys
from collections.abc import Mapping
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UP_TO_DATE = 10  # come `setup_env.py frontend-stale`: diverso da 1, che è il codice di un crash
STEP_STAMP = ".searchjob-impronta"  # dentro il risultato del passo (.venv, node_modules): sparisce con lui
FULL_START = "AVVIO_COMPLETO"  # =1: nessun passo saltato (in caso di dubbi e per la misura «prima»)
DEFAULT_DB_URL = "sqlite:///../data/searchjob.db"  # stesso valore in backend/searchjob/core/config.py
CHROMIUM = ("chromium", "chromium-headless-shell")  # quelli che scarica `playwright install chromium`

# passo -> (ingressi obbligatori, ingressi facoltativi, cartella del risultato), relativi alla radice.
# Facoltativi: configurazioni che cambiano cosa si installa; contano anche quando compaiono o spariscono.
STAMPED: dict[str, tuple[tuple[str, ...], tuple[str, ...], str]] = {
    "uv": (("backend/uv.lock", "backend/pyproject.toml"),
           ("backend/.python-version", "backend/uv.toml", "uv.toml"), "backend/.venv"),
    "bun": (("frontend/bun.lock", "frontend/package.json"),
            ("frontend/bunfig.toml", "frontend/.npmrc", ".npmrc"), "frontend/node_modules"),
}


def _digest(root: Path, step: str) -> str | None:
    required, optional, _ = STAMPED[step]
    digest = hashlib.sha256()
    for name in required + optional:
        path = root / name
        if not path.is_file():
            if name in required:
                return None
            digest.update(f"{name}:assente\n".encode())
            continue
        digest.update(f"{name}\n".encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _output_ok(root: Path, step: str) -> bool:
    folder = root / STAMPED[step][2]
    if step == "uv":
        return (folder / ("Scripts/python.exe" if os.name == "nt" else "bin/python")).is_file()
    package = json.loads((root / "frontend" / "package.json").read_text(encoding="utf-8"))
    names = [*package.get("dependencies", {}), *package.get("devDependencies", {})]
    return folder.is_dir() and all((folder / name).is_dir() for name in names)


def _browsers_dir(env: Mapping[str, str]) -> Path | None:
    custom = env.get("PLAYWRIGHT_BROWSERS_PATH")
    if custom == "0":
        return None  # browser dentro il pacchetto di Playwright: non si controlla
    if custom:
        return Path(custom)
    if os.name == "nt":
        local = env.get("LOCALAPPDATA")
        return Path(local) / "ms-playwright" if local else None
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Caches" / "ms-playwright"
    return Path(env.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "ms-playwright"


def _chromium_ok(root: Path, env: Mapping[str, str]) -> bool:
    """Le revisioni di Chromium chieste dal Playwright installato (browsers.json) sono scaricate per intero."""
    browsers = _browsers_dir(env)
    venv = root / "backend" / ".venv"
    found = [*venv.glob("Lib/site-packages/playwright/driver/package/browsers.json"),
             *venv.glob("lib/python*/site-packages/playwright/driver/package/browsers.json")]
    if browsers is None or len(found) != 1:
        return False
    entries = {e.get("name"): e for e in json.loads(found[0].read_text(encoding="utf-8")).get("browsers", [])}
    if "chromium" not in entries:
        return False
    for name in CHROMIUM:
        entry = entries.get(name)
        if entry is None:
            continue  # versioni di Playwright senza headless shell
        if entry.get("revisionOverrides") or not entry.get("revision"):
            return False  # revisione diversa secondo il sistema: dubbio
        folder = browsers / f"{name.replace('-', '_')}-{entry['revision']}"
        if not (folder / "INSTALLATION_COMPLETE").is_file():
            return False
    return True


def _needed(root: Path, step: str, env: Mapping[str, str]) -> bool:
    if step == "chromium":
        return not _chromium_ok(root, env)
    if step not in STAMPED:
        return True
    digest = _digest(root, step)
    stamp = root / STAMPED[step][2] / STEP_STAMP
    if digest is None or not stamp.is_file() or not _output_ok(root, step):
        return True
    return stamp.read_text(encoding="utf-8").strip() != digest


def stale_steps(root: Path, steps: list[str], env: Mapping[str, str] | None = None) -> dict[str, bool]:
    """True = il passo va eseguito. Un passo da eseguire perde l'impronta prima di partire."""
    env = os.environ if env is None else env
    full = env.get(FULL_START) == "1"
    result: dict[str, bool] = {}
    for step in steps:
        try:
            needed = full or _needed(root, step, env)
        except (OSError, ValueError, AttributeError, TypeError):
            needed = True
        if needed and step in STAMPED:
            try:
                (root / STAMPED[step][2] / STEP_STAMP).unlink(missing_ok=True)
            except OSError:
                pass  # resta un'impronta vecchia: non coincide con ingressi cambiati, il risultato si ricontrolla
        result[step] = needed
    return result


def save_stamp(root: Path, step: str) -> bool:
    """Impronta degli ingressi, scritta solo se il risultato del passo c'è davvero."""
    if step not in STAMPED:
        return False
    digest = _digest(root, step)
    try:
        if digest is None or not _output_ok(root, step):
            return False
        (root / STAMPED[step][2] / STEP_STAMP).write_text(digest, encoding="utf-8")
    except (OSError, ValueError):
        return False
    return True


def forget_stamp(root: Path, step: str) -> bool:
    """Toglie l'impronta di un passo che sta per essere eseguito comunque: se non riesce, il prossimo avvio lo rifà."""
    if step not in STAMPED:
        return False
    try:
        (root / STAMPED[step][2] / STEP_STAMP).unlink(missing_ok=True)
    except OSError:
        return False
    return True


def _dotenv(root: Path) -> dict[str, str]:
    env = root / ".env"
    values: dict[str, str] = {}
    if env.is_file():
        for line in env.read_text(encoding="utf-8").splitlines():
            key, sep, value = line.partition("=")
            if sep and not key.strip().startswith("#"):
                values[key.strip()] = value.strip().strip("'\"")
    return values


def alembic_heads(root: Path) -> set[str] | None:
    """Ultime revisioni delle migrazioni, lette dai file senza importare alembic; None se un file non si capisce."""
    revisions: set[str] = set()
    parents: set[str] = set()
    for path in (root / "backend" / "searchjob" / "alembic" / "versions").glob("*.py"):
        if path.name == "__init__.py":
            continue
        text = path.read_text(encoding="utf-8")
        revision = re.search(r"^revision\s*(?::[^=\n]*)?=\s*['\"]([^'\"]+)['\"]", text, re.MULTILINE)
        down = re.search(r"^down_revision\s*(?::[^=\n]*)?=\s*(.+)$", text, re.MULTILINE)
        if revision is None or down is None:
            return None
        revisions.add(revision.group(1))
        parents.update(re.findall(r"['\"]([^'\"]+)['\"]", down.group(1)))
    heads = revisions - parents
    return heads or None


def database_ready(root: Path, env: Mapping[str, str] | None = None) -> bool:
    """Il database è all'ultima migrazione e contiene l'account di .env: alembic e initial_data non servono."""
    env = os.environ if env is None else env
    if env.get(FULL_START) == "1":
        return False
    dotenv = _dotenv(root)
    url = env.get("DATABASE_URL") or dotenv.get("DATABASE_URL") or DEFAULT_DB_URL  # come pydantic-settings
    email = env.get("FIRST_SUPERUSER") or dotenv.get("FIRST_SUPERUSER")
    heads = alembic_heads(root)
    db = root / "data" / "searchjob.db"
    if url != DEFAULT_DB_URL or not email or heads is None or not db.is_file():
        return False
    try:  # sola lettura ma non `immutable`: l'ultima versione può stare ancora nel -wal
        conn = sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)
        try:
            versions = {row[0] for row in conn.execute("SELECT version_num FROM alembic_version")}
            account = conn.execute('SELECT 1 FROM "user" WHERE email = ? LIMIT 1', (email,)).fetchone()
        finally:
            conn.close()
    except sqlite3.Error:
        return False
    return versions == heads and account is not None


def main(argv: list[str], root: Path = ROOT) -> int:
    command, args = (argv[1] if len(argv) > 1 else ""), argv[2:]
    if command == "stale":
        for step, needed in stale_steps(root, args).items():
            print(f"{step}={'esegui' if needed else 'salta'}")
        return 0
    if command == "stamp":
        return 0 if args and all(save_stamp(root, step) for step in args) else 1
    if command == "forget":
        return 0 if args and all(forget_stamp(root, step) for step in args) else 1
    if command == "db-ready":
        return UP_TO_DATE if database_ready(root) else 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
