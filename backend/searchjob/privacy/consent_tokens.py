"""Conferme dell'utente come gettoni monouso in memoria (spec provider AI liberi §5.1).

La rotta crea il gettone prima di `tasks.submit`, il lavoro lo consuma alla prima lettura (`take`). Mai su disco e
mai nel `Task.payload`: dopo un riavvio, «Riprova» o un nuovo tentativo il gettone non c'è e nulla va al cloud.
La chiave è (utente, documento): la conferma di un utente non vale né si sostituisce per un altro.
"""

import threading
import time
import uuid
from collections.abc import Iterable
from typing import cast

from searchjob.privacy.destination import Ask, Consent

TTL_SECONDS = 600.0  # 10 minuti
KINDS = ("identita", "immagine")

Key = tuple[uuid.UUID, uuid.UUID]  # (utente che ha confermato, documento)

_now = time.monotonic
_lock = threading.Lock()
_tokens: dict[Key, tuple[tuple[Consent, ...], float]] = {}


def give(user_id: uuid.UUID, document_id: uuid.UUID, kinds: Iterable[str]) -> None:
    """Le conferme date con un clic da `user_id` per questo documento; un gettone nuovo sostituisce il suo vecchio."""
    wanted = list(dict.fromkeys(kinds))
    if unknown := [k for k in wanted if k not in KINDS]:
        raise ValueError(f"Conferma sconosciuta: {unknown}")
    consents = tuple(Consent(cast(Ask, k), document_id) for k in wanted)
    with _lock:
        _drop_expired()
        _tokens[(user_id, document_id)] = (consents, _now() + TTL_SECONDS)


def take(user_id: uuid.UUID, document_id: uuid.UUID) -> tuple[Consent, ...]:
    """Le conferme di `user_id` per il documento, una volta sola; vuoto se non ci sono o sono scadute."""
    with _lock:
        consents, expires = _tokens.pop((user_id, document_id), ((), 0.0))
    return consents if expires > _now() else ()


def clear() -> None:
    with _lock:
        _tokens.clear()


def _drop_expired() -> None:
    now = _now()
    for key in [k for k, (_, expires) in _tokens.items() if expires <= now]:
        del _tokens[key]
