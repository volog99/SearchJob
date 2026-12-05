"""Installazione di un plugin da .zip: solo file di testo (yaml, md, json, txt), nessun percorso fuori dalla
cartella, nessun collegamento, limiti di dimensione. Il contenuto si valida prima di scrivere su disco."""

import io
import re
import shutil
import stat
import tempfile
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

import yaml

from searchjob.ai.roles import load_role
from searchjob.core.errors import described

PLUGINS_DIR = Path(__file__).resolve().parents[3] / "data" / "plugins"
ALLOWED = {".yaml", ".yml", ".md", ".json", ".txt"}
MAX_FILES = 200
MAX_BYTES = 5_000_000
NAME = re.compile(r"^[a-z0-9][a-z0-9_-]{1,59}$")


class PluginError(Exception):
    pass


def _members(data: bytes) -> dict[str, bytes]:
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise PluginError("Il file non è uno zip valido") from None
    infos = [i for i in archive.infolist() if not i.is_dir()]
    if len(infos) > MAX_FILES:
        raise PluginError(f"Troppi file nel plugin (massimo {MAX_FILES})")
    if sum(i.file_size for i in infos) > MAX_BYTES:
        raise PluginError("Plugin troppo grande (massimo 5 MB decompresso)")
    out: dict[str, bytes] = {}
    for info in infos:
        path = PurePosixPath(info.filename)
        if path.is_absolute() or ".." in path.parts or "\\" in info.filename:
            raise PluginError(f"Percorso non consentito: {info.filename}")
        if stat.S_ISLNK(info.external_attr >> 16):
            raise PluginError(f"Collegamento non consentito: {info.filename}")
        if path.suffix.lower() not in ALLOWED:
            raise PluginError(f"File eseguibile o non consentito: {info.filename} (solo yaml, md, json, txt)")
        out[str(path)] = archive.read(info)
    return out


def _yaml(files: dict[str, bytes], name: str, default: Any) -> Any:
    if name not in files:
        return default
    try:
        return yaml.safe_load(files[name].decode("utf-8")) or default
    except (yaml.YAMLError, UnicodeDecodeError) as exc:
        raise PluginError(f"{name} non valido: {str(exc)[:200]}") from None


def read_plugin(data: bytes) -> tuple[dict[str, Any], dict[str, bytes]]:
    """Valida lo zip e restituisce (manifesto con comandi e connettori, file)."""
    files = _members(data)
    meta = _yaml(files, "plugin.yaml", None)
    if not isinstance(meta, dict):
        raise PluginError("Manca plugin.yaml (nome, versione, descrizione)")
    name, version = str(meta.get("nome") or ""), str(meta.get("versione") or "")
    if not NAME.match(name) or not version:
        raise PluginError("plugin.yaml: «nome» (minuscole, cifre, - e _) e «versione» sono obbligatori")
    roles = {PurePosixPath(p).parts[1] for p in files if p.startswith("roles/") and len(PurePosixPath(p).parts) > 2}
    commands = _yaml(files, "comandi.yaml", [])
    connectors = _yaml(files, "connettori.yaml", [])
    if not isinstance(commands, list) or not isinstance(connectors, list):
        raise PluginError("comandi.yaml e connettori.yaml devono essere elenchi")
    for c in commands:
        if not isinstance(c, dict) or not c.get("id") or c.get("ruolo") not in roles:
            raise PluginError(f"Comando non valido o ruolo mancante nel plugin: {c}"[:300])
        fields = c.get("campi") or []
        if not isinstance(fields, list) or not all(isinstance(f, dict) and isinstance(f.get("nome"), str)
                                                   for f in fields):
            raise PluginError(f"Comando «{c['id']}»: «campi» dev'essere un elenco di {{nome, etichetta, tipo}}")
    for c in connectors:
        if not isinstance(c, dict) or c.get("transport") != "http" or not str(c.get("url", "")).startswith("https://"):
            raise PluginError("I connettori proposti da un plugin devono essere http con indirizzo https")
    return ({"name": name, "version": version, "description": str(meta.get("descrizione") or "")[:500],
             "author": meta.get("autore"), "commands": commands, "connectors": connectors}, files)


def write_plugin(name: str, files: dict[str, bytes]) -> Path:
    """Scrive in una cartella temporanea, verifica che i ruoli si carichino, poi sostituisce quella vera."""
    PLUGINS_DIR.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{name}-", dir=PLUGINS_DIR))
    try:
        for rel, content in files.items():
            target = (staging / rel).resolve()
            if staging.resolve() not in target.parents:
                raise PluginError(f"Percorso non consentito: {rel}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        roles_dir = staging / "roles"
        for role in roles_dir.iterdir() if roles_dir.exists() else []:
            try:
                load_role(role.name, roles_dir)
            except yaml.YAMLError as exc:
                mark = getattr(exc, "problem_mark", None)
                where = f" (riga {mark.line + 1}, colonna {mark.column + 1})" if mark else ""
                raise PluginError(f"Ruolo «{role.name}» non valido: role.yaml scritto male{where}") from None
            except Exception as exc:  # noqa: BLE001 - qualsiasi errore del ruolo rende il plugin non valido
                raise PluginError(described(f"Ruolo «{role.name}» non valido", exc)) from None
        final = PLUGINS_DIR / name
        if final.exists():
            shutil.rmtree(final)
        staging.rename(final)
        return final
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise


def remove_plugin(name: str) -> None:
    shutil.rmtree(PLUGINS_DIR / name, ignore_errors=True)


class PluginExists(PluginError):
    """Plugin con lo stesso nome già installato e nessuna richiesta di aggiornarlo."""


def save_plugin(session: Any, data: bytes, installed_by: Any, *, replace: bool = False) -> Any:
    """Valida il pacchetto, lo scrive su disco e registra il plugin: lo stesso percorso per .zip e libreria."""
    from sqlmodel import select

    from searchjob.plugins.models import Plugin

    if len(data) > MAX_BYTES:
        raise PluginError("Plugin troppo grande (massimo 5 MB)")
    meta, files = read_plugin(data)
    existing = session.exec(select(Plugin).where(Plugin.name == meta["name"])).first()
    if existing and not replace:
        raise PluginExists(f"Il plugin «{meta['name']}» è già installato: scegli «Aggiorna»")
    write_plugin(meta["name"], files)
    plugin = existing or Plugin(name=meta["name"], installed_by=installed_by, version=meta["version"])
    for key in ("version", "description", "author", "commands", "connectors"):
        setattr(plugin, key, meta[key])
    plugin.installed_by = installed_by
    session.add(plugin)
    session.commit()
    session.refresh(plugin)
    return plugin
