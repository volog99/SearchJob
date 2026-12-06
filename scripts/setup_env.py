# ruff: noqa: T201  (script a riga di comando: stampa i risultati per lo script PowerShell)
"""Configurazione automatica per l'avvio con doppio clic (Windows, ma funziona ovunque).

Solo libreria standard: si esegue con `uv run --no-project python scripts/setup_env.py <comando>` prima
che le dipendenze del backend siano installate. Comandi:
  env             crea .env con segreti casuali (mai sovrascritto); la password va solo in data/primo-accesso.txt
  frontend-stale  esce con 0 se l'interfaccia va ricompilata, con 10 se è aggiornata (un crash, 1, ricompila)
  frontend-done   registra che l'interfaccia è stata ricompilata e toglie il segnale di build fallita
  frontend-failed lascia in data/ il segnale di build fallita: l'app mostra un avviso
  backup          copia data/ in data/backup/<data-ora> (le ultime 5 e l'ultima di ogni schema precedente)
  preflight       stampa i problemi tipici; esce con 2 se uno blocca l'avvio
  port [inizio]   stampa la prima porta libera da `inizio` (8000)
  host            stampa 127.0.0.1, oppure 0.0.0.0 se ACCESSO_RETE=true in .env
"""

import hashlib
import re
import secrets
import shutil
import socket
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ADMIN = "admin@example.com"
KEEP_BACKUPS = 5
KEEP_SCHEMAS = 10  # versioni precedenti del database di cui resta l'ultimo backup (pre-migrazione)
MIN_FREE = 2 * 1024**3  # 2 GB: dipendenze, Chromium e dati
MAX_PATH = 200  # Windows ha problemi oltre ~260 caratteri; le dipendenze aggiungono molti livelli
SKIP_IN_BACKUP = {"backup", "logs", "collaudo"}  # collaudo: registro scritto da due server (spec finestra-collaudo)
STARTUP_NAME = re.compile(r"\d{4}-\d{2}-\d{2}_\d{2}-\d{2}(-\d{2})?")  # stesso schema in maintenance/service.py
UP_TO_DATE = 10  # codice di «interfaccia aggiornata»: diverso da 1, che è il codice di un crash
STALE_SIGNAL = ".interfaccia-non-aggiornata"  # stesso nome in backend/searchjob/core/startup.py


def ensure_env(root: Path = ROOT) -> str | None:
    """Crea .env da .env.example con chiave segreta e password dell'amministratore casuali.
    Restituisce la password se il file è nuovo, None se esisteva già (mai sovrascritto)."""
    env = root / ".env"
    if env.exists():
        return None
    password = secrets.token_urlsafe(18)
    values = {"SECRET_KEY": secrets.token_urlsafe(48), "FIRST_SUPERUSER": ADMIN,
              "FIRST_SUPERUSER_PASSWORD": password}
    example = root / ".env.example"
    template = example.read_text(encoding="utf-8") if example.exists() else ""
    lines = []
    for line in template.splitlines():
        key = line.split("=", 1)[0].strip()
        if key == "FASTAPI_ENV":
            continue  # uso normale, non sviluppo
        lines.append(f"{key}={values.pop(key)}" if key in values else line)
    lines += [f"{k}={v}" for k, v in values.items()]
    lines.append("# true = raggiungibile anche dagli altri dispositivi di casa (http://<IP-del-PC>:porta)")
    lines.append("ACCESSO_RETE=false")
    env.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (root / "data").mkdir(exist_ok=True)
    (root / "data" / "primo-accesso.txt").write_text(
        "Primo accesso a SearchJob\n\n"
        f"Email: {ADMIN}\nPassword: {password}\n\n"
        "Cambia la password dal tuo profilo dopo il primo accesso e poi cancella questo file.\n",
        encoding="utf-8")
    return password


def _frontend_hash(root: Path) -> str:
    digest = hashlib.sha256()
    front = root / "frontend"
    files = [p for p in sorted(front.rglob("*")) if p.is_file() and "node_modules" not in p.parts
             and "dist" not in p.parts and (p.parts[len(front.parts)] in ("src", "public") or p.parent == front)]
    for path in files:
        digest.update(str(path.relative_to(front)).encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def frontend_stale(root: Path = ROOT) -> bool:
    mark = root / "data" / ".interfaccia"
    if not (root / "backend" / "searchjob" / "frontend" / "index.html").exists():
        return True  # interfaccia compilata sparita (es. cancellata dal vecchio avvia.ps1)
    return not mark.exists() or mark.read_text(encoding="utf-8").strip() != _frontend_hash(root)


def mark_frontend_built(root: Path = ROOT) -> None:
    (root / "data").mkdir(exist_ok=True)
    (root / "data" / ".interfaccia").write_text(_frontend_hash(root), encoding="utf-8")
    (root / "data" / STALE_SIGNAL).unlink(missing_ok=True)


def mark_frontend_failed(root: Path = ROOT) -> None:
    """La build è fallita e resta la versione precedente: il backend lo segnala nell'app (errore 290)."""
    (root / "data").mkdir(exist_ok=True)
    (root / "data" / STALE_SIGNAL).write_text(datetime.now().isoformat(timespec="seconds"), encoding="utf-8")


def _schema_version(db: Path) -> str | None:
    """Versione alembic di un database SQLite, letta senza modificarlo; None se manca o non è leggibile."""
    if not db.is_file():
        return None
    try:
        conn = sqlite3.connect(db.resolve().as_uri() + "?immutable=1", uri=True)
        try:
            row = conn.execute("SELECT version_num FROM alembic_version").fetchone()
        finally:
            conn.close()
    except sqlite3.Error:
        return None
    return row[0] if row else None


def _healthy(db: Path) -> bool:
    """La copia è un database SQLite sano (PRAGMA quick_check), letta senza modificarla."""
    if not db.is_file():
        return False
    try:
        conn = sqlite3.connect(db.resolve().as_uri() + "?immutable=1", uri=True)
        try:
            rows = conn.execute("PRAGMA quick_check").fetchmany(5)
        finally:
            conn.close()
    except sqlite3.Error:
        return False
    return [r[0] for r in rows] == ["ok"]


def _rotate(folder: Path, keep: int, keep_schemas: int, latest: Path) -> None:
    """Tiene le ultime `keep` copie dell'avvio e, per le `keep_schemas` versioni precedenti dello schema, l'ultima
    copia fatta con quella versione: è quella prima della migrazione e non deve mai sparire per rotazione.
    Conta solo le cartelle dell'avvio (le altre sono della manutenzione) e non tocca `latest`, la copia buona
    appena fatta (errore 450)."""
    backups = sorted(p for p in folder.iterdir() if p.is_dir() and STARTUP_NAME.fullmatch(p.name))
    if len(backups) <= keep:
        return
    newest: dict[str, Path] = {}
    for backup in backups:  # in ordine di data: resta l'ultima copia di ogni versione
        version = _schema_version(backup / "searchjob.db")
        if version:
            newest[version] = backup
    current = _schema_version(latest / "searchjob.db")
    previous = sorted(b for v, b in newest.items() if v != current)
    protected = set(previous[max(0, len(previous) - keep_schemas):]) | {latest}
    for old in backups[:-keep]:
        if old not in protected:
            shutil.rmtree(old, ignore_errors=True)


def backup_data(root: Path = ROOT, stamp: str | None = None, keep: int = KEEP_BACKUPS,
                keep_schemas: int = KEEP_SCHEMAS) -> Path | None:
    """Copia di data/ (senza backup e log) prima di aggiornare il database (rotazione in `_rotate`).
    Se la copia del database non è sana non si ruota nulla: con un database rotto ogni avvio farebbe sparire un
    backup buono (errore 450)."""
    data = root / "data"
    if not data.exists():
        return None
    target = data / "backup" / (stamp or datetime.now().strftime("%Y-%m-%d_%H-%M-%S"))
    target.mkdir(parents=True, exist_ok=True)
    for item in data.iterdir():
        if item.name in SKIP_IN_BACKUP:
            continue
        if item.is_dir():
            shutil.copytree(item, target / item.name, dirs_exist_ok=True)
        else:
            shutil.copy2(item, target / item.name)
    if _healthy(target / "searchjob.db"):
        _rotate(data / "backup", keep, keep_schemas, target)
    return target


def preflight(root: Path = ROOT, free_bytes: int | None = None) -> list[dict[str, str]]:
    """Problemi tipici di Windows, con un messaggio comprensibile. Nessuno lancia eccezioni."""
    problems: list[dict[str, str]] = []
    text = str(root)
    if "onedrive" in text.lower():
        problems.append({"tipo": "onedrive", "blocca": "no", "messaggio":
                         "La cartella è dentro OneDrive: la sincronizzazione può bloccare il database. "
                         "Meglio spostare SearchJob in una cartella fuori da OneDrive (es. C:\\SearchJob)."})
    if len(text) > MAX_PATH:
        problems.append({"tipo": "percorso_lungo", "blocca": "si", "messaggio":
                         f"Il percorso della cartella è troppo lungo ({len(text)} caratteri): sposta SearchJob "
                         "in una cartella corta, ad esempio C:\\SearchJob."})
    if free_bytes is None:
        try:
            free_bytes = shutil.disk_usage(root if root.exists() else root.anchor or ".").free
        except OSError:
            free_bytes = MIN_FREE
    if free_bytes < MIN_FREE:
        problems.append({"tipo": "spazio", "blocca": "si", "messaggio":
                         f"Spazio libero insufficiente ({free_bytes // 1024**2} MB): servono almeno 2 GB."})
    return problems


def free_port(start: int = 8000, attempts: int = 20) -> int:
    for port in range(start, start + attempts):
        with socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", port))
            except OSError:
                continue
            return port
    raise OSError(f"Nessuna porta libera tra {start} e {start + attempts}")


def host(root: Path = ROOT) -> str:
    env = root / ".env"
    text = env.read_text(encoding="utf-8") if env.exists() else ""
    on = any(line.strip().lower() == "accesso_rete=true" for line in text.splitlines())
    return "0.0.0.0" if on else "127.0.0.1"


def main(argv: list[str], root: Path = ROOT) -> int:
    command = argv[1] if len(argv) > 1 else ""
    if command == "env":
        try:
            created = ensure_env(root)
        except OSError as exc:
            print(f"Configurazione non riuscita (file .env): {exc}")
            return 1
        if created:  # la password resta solo nel file: l'uscita finisce nel registro di avvio
            print(f"Account amministratore creato: {ADMIN} (password in data\\primo-accesso.txt)")
        return 0
    if command == "frontend-stale":
        return 0 if frontend_stale(root) else UP_TO_DATE
    if command == "frontend-done":
        mark_frontend_built(root)
        return 0
    if command == "frontend-failed":
        mark_frontend_failed(root)
        return 0
    if command == "backup":
        try:
            target = backup_data(root)
        except OSError as exc:
            print(f"Backup dei dati non riuscito: {exc}")
            return 1
        print(f"Backup dei dati: {target}" if target else "Nessun dato da salvare (primo avvio)")
        return 0
    if command == "preflight":
        problems = preflight(root)
        for p in problems:
            print(("ERRORE: " if p["blocca"] == "si" else "ATTENZIONE: ") + p["messaggio"])
        return 2 if any(p["blocca"] == "si" for p in problems) else 0
    if command == "port":
        print(free_port(int(argv[2]) if len(argv) > 2 else 8000))
        return 0
    if command == "host":
        print(host(root))
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
