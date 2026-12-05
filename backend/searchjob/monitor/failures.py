"""Da un'eccezione all'esito d'errore del monitor: categoria da un elenco chiuso e nome della classe, mai il messaggio."""

import re

import httpx

from searchjob.monitor.schemas import ErrorCategory, Failure

# `ProviderError.kind` (ai/providers/base.py), letto per nome: `monitor` non importa `ai`.
_PROVIDER_KINDS: dict[object, ErrorCategory] = {
    "auth": "chiave", "rate_limit": "limite", "unavailable": "non_disponibile", "timeout": "rete",
}
_CLASS_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,79}$")
_NETWORK = (httpx.TransportError, ConnectionError, TimeoutError)


def _category(exc: BaseException) -> ErrorCategory:
    if isinstance(exc, _NETWORK) or isinstance(exc.__cause__, _NETWORK):
        return "rete"  # anche un ProviderError nato da una connessione caduta
    kind = getattr(exc, "kind", None)
    return _PROVIDER_KINDS.get(kind, "interno") if isinstance(kind, str) else "interno"


def failure_of(exc: BaseException) -> Failure:
    """Mai solleva: per un'eccezione strana resta «interno» con un nome generico."""
    try:
        name = type(exc).__name__  # nome tecnico per il dettaglio del monitor (solo amministratore), non un messaggio
        return Failure(category=_category(exc), error_class=name if _CLASS_NAME.match(name) else "Errore")
    except Exception:  # noqa: BLE001 - il monitor non fa mai fallire chi lo usa
        return Failure(category="interno", error_class="Errore")
