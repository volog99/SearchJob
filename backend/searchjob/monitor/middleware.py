"""Errori non gestiti delle richieste nel monitor: middleware ASGI puro che pubblica l'evento e rilancia.

Della richiesta passano solo il metodo e il modello della rotta (`scope["route"].path_format`, es.
`/tasks/{task_id}`), mai `scope["path"]` né la query: un valore tutto minuscolo (`/contatti/mario`) sembrerebbe una
parola. Con FastAPI 0.162 il modello è quello della rotta come è scritta nel suo router (senza il prefisso `/api/v1`
dato da `include_router`). Senza rotta, o con un modello che non regge lo schema, «sconosciuta».
"""

from starlette.types import ASGIApp, Receive, Scope, Send

from searchjob.monitor.failures import failure_of
from searchjob.monitor.safe import emit
from searchjob.monitor.schemas import ServerErrorEvent

_METHODS = frozenset({"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"})
UNKNOWN = "sconosciuta"


def _route(scope: Scope) -> str:
    try:
        template = getattr(scope.get("route"), "path_format", None)
    except Exception:  # noqa: BLE001 - una rotta strana non toglie l'evento
        return UNKNOWN
    return template if isinstance(template, str) and template else UNKNOWN


def _publish(scope: Scope, exc: BaseException) -> None:
    method = scope.get("method")
    method = method if method in _METHODS else "ALTRO"
    route = _route(scope)
    try:
        ServerErrorEvent(method="GET", route=route)  # solo la prova del modello della rotta
    except Exception:  # noqa: BLE001 - modello con valori (maiuscole, numeri, spazi): non si mostra
        route = UNKNOWN
    emit(ServerErrorEvent, method=method, route=route, failure=failure_of(exc))


class MonitorErrors:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        try:
            await self.app(scope, receive, send)
        except Exception as exc:
            try:
                _publish(scope, exc)
            except Exception:  # noqa: BLE001 - il monitor non cambia mai la risposta né l'eccezione
                pass
            raise
