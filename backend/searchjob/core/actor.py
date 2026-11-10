"""L'utente che fa la richiesta in corso (vuoto nei lavori in background: scheduler, thread).

Lo imposta la dipendenza `CurrentUser` delle API; serve a chi deve sapere chi agisce senza passarlo per ogni
funzione (es. l'abbonamento AI, che può usare solo il suo proprietario).
"""

import uuid
from contextvars import ContextVar

_ACTOR: ContextVar[uuid.UUID | None] = ContextVar("searchjob_actor", default=None)


def set_actor(user_id: uuid.UUID | None) -> None:
    _ACTOR.set(user_id)


def actor() -> uuid.UUID | None:
    return _ACTOR.get()
