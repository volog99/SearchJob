"""Eventi costruiti dal monitor stesso, per chi pubblica dal codice osservato: `track(AiEvent, role=…)` invece di
`step(AiEvent(role=…))`. Un campo che non regge lo schema (un identificatore inatteso) non fa sollevare il chiamante:
l'evento semplicemente non compare, e il lavoro prosegue come senza monitor."""

import contextlib
import logging
from collections.abc import Iterator
from typing import Any

from pydantic import BaseModel

from searchjob.monitor.bus import Step, publish, publish_once, step

logger = logging.getLogger(__name__)


class _Quiet:
    """Al posto di `Step` quando l'evento non si è potuto costruire: `update` non fa nulla."""

    def update(self, **fields: Any) -> None:
        return None


def _build[E: BaseModel](schema: type[E], fields: dict[str, Any]) -> E | None:
    try:
        return schema(**fields)
    except Exception:  # noqa: BLE001 - il monitor non fa mai fallire chi lo usa
        logger.debug("Monitor: evento %s non costruito", schema.__name__, exc_info=True)
        return None


@contextlib.contextmanager
def track(schema: type[BaseModel], /, **fields: Any) -> Iterator[Step | _Quiet]:
    """Come `step`, con l'evento costruito qui. Le eccezioni del codice osservato escono invariate."""
    event = _build(schema, fields)
    if event is None:
        yield _Quiet()
        return
    with step(event) as current:  # type: ignore[arg-type]
        yield current


def emit(schema: type[BaseModel], /, **fields: Any) -> None:
    """Come `publish`, con l'evento costruito qui; mai un'eccezione."""
    event = _build(schema, fields)
    if event is not None:
        publish(event)  # type: ignore[arg-type]


def emit_once(schema: type[BaseModel], /, **fields: Any) -> None:
    """Come `emit`, una volta sola per attività (`publish_once`); mai un'eccezione."""
    event = _build(schema, fields)
    if event is not None:
        publish_once(event)  # type: ignore[arg-type]
