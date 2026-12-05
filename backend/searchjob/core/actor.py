"""L'utente che fa la richiesta in corso (vuoto nei lavori in background: scheduler, thread).

Lo imposta la dipendenza `CurrentUser` delle API; serve a chi deve sapere chi agisce senza passarlo per ogni
funzione (es. l'abbonamento AI, che può usare solo il suo proprietario).
"""

import uuid
from collections.abc import Awaitable, Callable
from contextvars import ContextVar
from typing import Any

_ACTOR: ContextVar[uuid.UUID | None] = ContextVar("searchjob_actor", default=None)
_REQUEST: ContextVar[str | None] = ContextVar("searchjob_request", default=None)


def set_actor(user_id: uuid.UUID | None, request: str | None = None) -> None:
    """`request` è metodo e percorso della richiesta («POST /percorso»): con l'utente finisce in ogni riga del
    registro del server (`core.logs`), così «Indaga» manda all'AI solo le righe di chi indaga."""
    _ACTOR.set(user_id)
    _REQUEST.set(request)


def actor() -> uuid.UUID | None:
    return _ACTOR.get()


def current_request() -> str | None:
    return _REQUEST.get()


class ResetActor:
    """Middleware ASGI: ogni richiesta parte senza utente né richiesta. Con il keep-alive uvicorn può riusare il
    contesto della precedente, e le righe di una rotta pubblica (o scritte prima dell'autenticazione) uscirebbero
    con l'utente di un altro."""

    def __init__(self, app: Callable[..., Awaitable[None]]) -> None:
        self.app = app

    async def __call__(self, scope: dict[str, Any], receive: Callable[..., Any], send: Callable[..., Any]) -> None:
        if scope.get("type") in ("http", "websocket"):
            set_actor(None)
        await self.app(scope, receive, send)
