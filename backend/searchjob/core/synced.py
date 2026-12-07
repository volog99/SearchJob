"""Cartelle sincronizzate col cloud: l'esportazione automatica (in chiaro) non ci scrive.

Regola di Carlo del 07/12/2026: un percorso è sincronizzato solo se il suo percorso reale sta sotto una radice di
sincronizzazione vera. Radici: le variabili di OneDrive; Dropbox, Google Drive e Nextcloud dai loro file di
configurazione; le cartelle con quei nomi (e iCloud) direttamente sotto il profilo. Desktop e Documenti contano
solo se sono reindirizzati dentro una di queste radici. Nessuna dipendenza: solo libreria standard.
"""

import json
import os
import re
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path

_ENV_ROOTS = ("OneDrive", "OneDriveConsumer", "OneDriveCommercial")
# nomi delle cartelle di sincronizzazione direttamente sotto il profilo (confronto sull'inizio, senza maiuscole)
_PROFILE_NAMES = ("onedrive", "dropbox", "google drive", "googledrive", "my drive", "il mio drive", "icloud",
                  "nextcloud")
_NEXTCLOUD_PATH = re.compile(r"^\s*\d+\\Folders\\\d+\\localPath\s*=\s*(.+?)\s*$", re.MULTILINE)


def is_synced(path: Path) -> bool:
    """Vero se il percorso reale sta sotto una radice di sincronizzazione (OneDrive, Dropbox, Google Drive…)."""
    real = path.resolve()
    return any(real.is_relative_to(root) for root in sync_roots())


def sync_roots() -> list[Path]:
    """Le radici di sincronizzazione di questo utente, risolte. Un file illeggibile si salta, mai un errore."""
    home = _home()
    found = [os.environ.get(k, "") for k in _ENV_ROOTS]
    found += _dropbox(home) + _google_drive(home) + _nextcloud(home)
    roots = [Path(p).resolve() for p in found if p.strip() and Path(p).is_absolute()]  # mai la cartella corrente
    try:
        roots += [d.resolve() for d in home.iterdir() if d.is_dir() and d.name.casefold().startswith(_PROFILE_NAMES)]
    except OSError:
        pass
    mac_icloud = home / "Library" / "Mobile Documents"
    return roots + ([mac_icloud.resolve()] if mac_icloud.is_dir() else [])


def _home() -> Path:
    return Path(os.environ.get("USERPROFILE") or os.environ.get("HOME") or Path.home())


def _config_dirs(home: Path) -> Iterator[Path]:
    """Dove le app tengono la configurazione: Windows (APPDATA, LOCALAPPDATA), Linux (XDG) e macOS."""
    for key in ("APPDATA", "LOCALAPPDATA"):
        if value := os.environ.get(key):
            yield Path(value)
    yield Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
    yield home / "Library" / "Application Support"
    yield home / "Library" / "Preferences"


def _dropbox(home: Path) -> list[str]:
    """`info.json` di Dropbox: {"personal": {"path": ...}, "business": {"path": ...}}."""
    paths: list[str] = []
    for file in [d / "Dropbox" / "info.json" for d in _config_dirs(home)] + [home / ".dropbox" / "info.json"]:
        try:
            data = json.loads(file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict):
            paths += [v["path"] for v in data.values() if isinstance(v, dict) and isinstance(v.get("path"), str)]
    return paths


def _google_drive(home: Path) -> list[str]:
    """Google Drive per desktop (`DriveFS/root_preference_sqlite.db`) e il vecchio Backup e sincronizzazione."""
    paths: list[str] = []
    for base in _config_dirs(home):
        paths += _sqlite_paths(base / "Google" / "DriveFS" / "root_preference_sqlite.db", None)
        paths += _sqlite_paths(base / "Google" / "Drive" / "user_default" / "sync_config.db",
                               "SELECT data_value FROM data WHERE entry_key = 'local_sync_root_path'")
    return [p.removeprefix("\\\\?\\") for p in paths]


def _sqlite_paths(file: Path, query: str | None) -> list[str]:
    """Valori di testo da un database di configurazione, in sola lettura. Senza query: le colonne con «path»."""
    if not file.is_file():
        return []
    try:
        with closing(sqlite3.connect(f"{file.resolve().as_uri()}?mode=ro", uri=True)) as db:
            if query:
                return [r[0] for r in db.execute(query) if isinstance(r[0], str)]
            values: list[str] = []
            for (table,) in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'"):
                columns = [c[1] for c in db.execute(f'PRAGMA table_info("{table}")') if "path" in c[1].casefold()]
                for column in columns:
                    values += [r[0] for r in db.execute(f'SELECT "{column}" FROM "{table}"') if isinstance(r[0], str)]
            return values
    except sqlite3.Error:
        return []


def _nextcloud(home: Path) -> list[str]:
    """`nextcloud.cfg`: righe `0\\Folders\\1\\localPath=C:/Users/.../Nextcloud/`."""
    paths: list[str] = []
    for file in [d / "Nextcloud" / "nextcloud.cfg" for d in _config_dirs(home)]:
        try:
            paths += _NEXTCLOUD_PATH.findall(file.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
    return paths
