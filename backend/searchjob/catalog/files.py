"""Lettura dei file YAML in `catalog/` con cache che si rinnova quando il file cambia."""

import logging
from pathlib import Path
from typing import Any

import yaml

log = logging.getLogger(__name__)

CATALOG_DIR = Path(__file__).resolve().parents[3] / "catalog"
_cache: dict[Path, tuple[float, Any]] = {}


def load_yaml(name: str) -> dict[str, Any]:
    """Contenuto di `catalog/<name>` come dizionario. File mancante o vuoto → dizionario vuoto."""
    path = CATALOG_DIR / name
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return {}
    hit = _cache.get(path)
    if hit and hit[0] == mtime:
        return hit[1]
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        log.warning("Catalogo %s illeggibile: resta l'ultima versione buona", name)
        return hit[1] if hit else {}  # file salvato a metà o scritto male: le chiamate AI non si fermano
    data = data if isinstance(data, dict) else {}
    _cache[path] = (mtime, data)
    return data
