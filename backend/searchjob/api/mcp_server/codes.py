"""Codici di conferma degli invii MCP: monouso, a scadenza breve, solo in memoria.

Il riepilogo di un invio dà un codice legato a cosa si invia (candidatura o sollecito) e a un'impronta del
contenuto mostrato; l'invio parte solo con `confirm: true` più quel codice. Così un `confirm: true` indotto da un
testo esterno (istruzioni nascoste in un annuncio) non basta: serve un riepilogo appena mostrato all'utente."""

import hashlib
import hmac
import json
import secrets
import string
import threading
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

LETTERS = string.ascii_lowercase  # solo minuscole: nessun riconoscitore di dati personali le scambia per un nome
LENGTH = 8


@dataclass(frozen=True)
class _Entry:
    code: str
    digest: str
    expires: datetime
    payload: Any  # ciò che è stato mostrato (es. lettera e CV già preparati), da inviare tale e quale


_entries: dict[str, _Entry] = {}  # un codice valido per volta per ogni invio possibile
_lock = threading.Lock()


def digest(*parts: Any) -> str:
    return hashlib.sha256(json.dumps(parts, default=str, sort_keys=True).encode()).hexdigest()


def _drop_expired() -> None:
    """Toglie le voci scadute (da chiamare con `_lock` preso): la memoria non cresce con i riepiloghi abbandonati."""
    now = datetime.now(UTC)
    for target in [t for t, e in _entries.items() if e.expires <= now]:
        del _entries[target]


def issue(target: str, content: str, payload: Any, ttl: timedelta) -> str:
    """Nuovo codice per `target`; quello precedente non vale più."""
    code = "".join(secrets.choice(LETTERS) for _ in range(LENGTH))
    with _lock:
        _drop_expired()
        _entries[target] = _Entry(code, content, datetime.now(UTC) + ttl, payload)
    return code


def keep(target: str, content: str, payload: Any, ttl: timedelta) -> None:
    """Conserva il materiale di un invio non riuscito senza un codice valido: il prossimo riepilogo lo riusa
    (stessa impronta) invece di rigenerare lettera e CV, ma per inviare serve comunque un codice nuovo."""
    with _lock:
        _entries[target] = _Entry("", content, datetime.now(UTC) + ttl, payload)


def reusable(target: str, content: str) -> Any | None:
    """Il materiale dell'ultimo riepilogo, se è ancora valido e il contenuto non è cambiato (niente token spesi)."""
    with _lock:
        entry = _entries.get(target)
    if entry and entry.digest == content and entry.expires > datetime.now(UTC):
        return entry.payload
    return None


def take(target: str, code: str | None, content: str) -> tuple[bool, Any]:
    """Consuma il codice: `(True, materiale)` solo se è di questo invio, non scaduto e il contenuto è lo stesso.

    Un codice giusto ma scaduto o con il contenuto cambiato si consuma comunque (monouso)."""
    if not code or not code.strip():
        return False, None
    with _lock:
        _drop_expired()
        entry = _entries.get(target)
        if entry is None or not entry.code or not hmac.compare_digest(entry.code.encode(), code.strip().encode()):
            return False, None
        del _entries[target]
    if entry.expires <= datetime.now(UTC) or entry.digest != content:
        return False, None
    return True, entry.payload


def clear() -> None:
    with _lock:
        _entries.clear()
