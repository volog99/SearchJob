"""Monitor in tempo reale (solo amministratore): eventi chiusi in un buffer in memoria, letti da `/monitor/stream`.

Interfaccia: `publish(evento)`, `step(evento)` (inizio e fine di un'operazione), `activity(evento)` (gruppo legato
via `contextvars`), `since(id)` per il flusso, `failure_of(exc)`; dal codice osservato `track(Tipo, **campi)` ed
`emit(Tipo, **campi)`, che costruiscono l'evento senza mai sollevare. Importa solo `core` e librerie.
"""

from searchjob.monitor import hooks  # noqa: F401 - registra gli agganci all'importazione (M3)
from searchjob.monitor.bus import (
    Activity,
    Step,
    activity,
    clear,
    publish,
    publish_once,
    restart,
    since,
    step,
)
from searchjob.monitor.failures import failure_of
from searchjob.monitor.middleware import MonitorErrors
from searchjob.monitor.safe import emit, emit_once, track
from searchjob.monitor.schemas import (
    ActivityEvent,
    AffinityEvent,
    AiEvent,
    AiNotRunEvent,
    AiSkipEvent,
    CheckEvent,
    CompaniesEvent,
    DiscoveryEvent,
    DocumentEvent,
    DocumentType,
    ErrorCategory,
    Event,
    Failure,
    FallbackEvent,
    ImportEvent,
    LinksEvent,
    MonitorEntry,
    ServerErrorEvent,
    SourceEvent,
    document_type_of,
)

__all__ = [
    "MonitorErrors", "emit", "emit_once", "track", "Activity", "ActivityEvent", "AffinityEvent", "AiEvent", "AiNotRunEvent",
    "AiSkipEvent", "CheckEvent", "CompaniesEvent", "publish_once",
    "DiscoveryEvent", "DocumentEvent", "DocumentType", "MonitorEntry", "ErrorCategory", "Event", "Failure", "FallbackEvent",
    "ImportEvent", "LinksEvent", "ServerErrorEvent", "SourceEvent", "Step", "activity", "clear", "document_type_of",
    "failure_of", "publish", "restart", "since", "step",
]
