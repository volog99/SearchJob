"""Cache locale di dati pubblici presi da servizi esterni (Eurostat, VIES): un file JSON per chiave in
`data/cache/<spazio>/`. La durata la sceglie chi legge, e una voce scaduta resta leggibile (rete giù).

È solo un risparmio: un file rovinato vale come assente e un disco che non scrive non è un errore. Mai dati
dell'utente: non si cancella con il profilo."""

import hashlib
import json
import re
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from searchjob.core.paths import DATA_DIR

ROOT = DATA_DIR / "cache"
_NAMESPACE = re.compile(r"[a-z0-9_-]{1,40}")


@dataclass(frozen=True)
class Entry:
    value: Any
    fetched_at: datetime
    fresh: bool  # scaricata da meno di `max_age`


def _path(namespace: str, key: str) -> Path:
    if not _NAMESPACE.fullmatch(namespace):
        raise ValueError(f"spazio della cache non valido: {namespace!r}")
    # la chiave non va nel nome del file: può essere lunga, avere «/» o dire di chi si cercava (partita IVA)
    return ROOT / namespace / f"{hashlib.sha256(key.encode()).hexdigest()}.json"


def read(namespace: str, key: str, *, max_age: timedelta) -> Entry | None:
    try:
        data = json.loads(_path(namespace, key).read_text(encoding="utf-8"))
        fetched = datetime.fromisoformat(data["fetched_at"])
        age = datetime.now(UTC) - fetched  # una data senza fuso solleva TypeError
        return Entry(data["value"], fetched, timedelta(0) <= age < max_age)
    except (OSError, ValueError, KeyError, TypeError):
        return None


def write(namespace: str, key: str, value: Any, *, now: datetime | None = None) -> None:
    path = _path(namespace, key)
    tmp = path.with_name(f"{path.stem}.{uuid.uuid4().hex}.tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps({"fetched_at": (now or datetime.now(UTC)).isoformat(), "value": value}),
                       encoding="utf-8")
        tmp.replace(path)  # atomico: mai un file a metà
    except OSError:
        pass
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
