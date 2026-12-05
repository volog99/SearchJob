"""Lettura dei file YAML in `catalog/` con cache che si rinnova quando il file cambia.

La cache non si fida del solo mtime (errori 597 e 652): su Windows due scritture nello stesso «tick» dell'orologio
(~15 ms) hanno lo stesso mtime. La chiave è mtime in nanosecondi più dimensione, e `save_yaml` toglie il file dalla
cache: le nostre scritture si rileggono sempre, quelle a mano quasi sempre (stesso tick e stessa lunghezza no).
"""

import logging
from pathlib import Path
from typing import Any

import yaml

log = logging.getLogger(__name__)

CATALOG_DIR = Path(__file__).resolve().parents[3] / "catalog"
_cache: dict[Path, tuple[tuple[int, int], Any]] = {}


def load_yaml(name: str) -> dict[str, Any]:
    """Contenuto di `catalog/<name>` come dizionario. File mancante o vuoto → dizionario vuoto."""
    path = CATALOG_DIR / name
    try:
        stat = path.stat()
    except OSError:
        return {}
    key = (stat.st_mtime_ns, stat.st_size)
    hit = _cache.get(path)
    if hit and hit[0] == key:
        return hit[1]
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        log.warning("Catalogo %s illeggibile: resta l'ultima versione buona", name)
        return hit[1] if hit else {}  # file salvato a metà o scritto male: le chiamate AI non si fermano
    data = data if isinstance(data, dict) else {}
    _cache[path] = (key, data)
    return data


def save_yaml(name: str, data: dict[str, Any], header: str = "") -> None:
    """Scrive `catalog/<name>`: intestazione di commenti + YAML nell'ordine dato, a capo LF."""
    body = yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=120)
    path = CATALOG_DIR / name
    path.write_text(header + body, encoding="utf-8", newline="\n")
    _cache.pop(path, None)  # rilettura sicura anche con lo stesso mtime e la stessa dimensione
