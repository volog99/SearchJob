"""Motivi di scarto delle fonti da remoto: quanti annunci letti, quanti adatti e perché gli altri no (F58).
Il conteggio è per giorno in `Source.config["discards"]`, tenuto 7 giorni; si scrive a fine lettura."""

from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from searchjob.core.clock import today_rome
from searchjob.jobs.occupation import occupation
from searchjob.jobs.sources.base import SearchQuery
from searchjob.jobs.sources.remote_common import europe_ok, mostly_german, wanted

KEY = "discards"
DAYS = 7
ROME_OFFSET = 1  # ore rispetto a UTC (ora solare)
FAR_HOURS = 6
REASONS = ("role", "zone", "language", "timezone")


@dataclass
class Tally:
    read: int = 0
    fit: int = 0
    reasons: Counter[str] = field(default_factory=Counter)
    categories: Counter[str] = field(default_factory=Counter)


_tally: ContextVar[Tally | None] = ContextVar("discards_tally", default=None)


@contextmanager
def counting() -> Iterator[Tally]:
    tally = Tally()
    token = _tally.set(tally)
    try:
        yield tally
    finally:
        _tally.reset(token)


def too_far(offsets: Iterable[Any] | None) -> bool:
    """Tutti i fusi ammessi dall'annuncio distano `FAR_HOURS` ore o più dall'Italia; senza dato: no."""
    values = [v for v in (offsets or []) if isinstance(v, int | float) and not isinstance(v, bool)]
    return bool(values) and all(abs(v - ROME_OFFSET) >= FAR_HOURS for v in values)


def screen[T](items: Iterable[T], query: SearchQuery, *, title: Callable[[T], str | None],
           location: Callable[[T], str | None], description: Callable[[T], str | None],
           remote: Callable[[T], bool] = lambda _i: False,
           offsets: Callable[[T], Iterable[Any] | None] = lambda _i: None) -> list[T]:
    """Tiene gli annunci adatti (zona, lingua, fuso, ruolo) e conta i motivi di chi resta fuori."""
    tally = _tally.get()
    kept: list[T] = []
    for item in items:
        if not europe_ok(location(item), remote=remote(item)):
            reason = "zone"
        elif mostly_german(description(item)):
            reason = "language"
        elif too_far(offsets(item)):
            reason = "timezone"
        elif not wanted(title(item), query):
            reason = "role"
        else:
            reason = ""
        if tally is not None:
            tally.read += 1
            if reason:
                tally.reasons[reason] += 1
                if reason == "role" and (label := occupation(title(item))[1]):
                    tally.categories[label] += 1
            else:
                tally.fit += 1
        if not reason:
            kept.append(item)
    return kept


def save(config: dict[str, Any], tally: Tally, today: date | None = None) -> dict[str, Any]:
    """Nuova configurazione con il conteggio di oggi sommato e i giorni vecchi tolti (niente se non si è letto)."""
    if not tally.read:
        return config
    day = today or today_rome()
    days = {d: v for d, v in (config.get(KEY) or {}).items() if isinstance(v, dict)}
    now = days.get(day.isoformat(), {})
    cats = Counter(now.get("categories") or {}) + tally.categories
    entry: dict[str, Any] = {"read": now.get("read", 0) + tally.read, "fit": now.get("fit", 0) + tally.fit,
                             "categories": dict(cats.most_common(10))}
    for reason in REASONS:
        entry[reason] = now.get(reason, 0) + tally.reasons[reason]
    days[day.isoformat()] = entry
    first = (day - timedelta(days=DAYS - 1)).isoformat()
    return {**config, KEY: {d: v for d, v in days.items() if d >= first}}


def summary(config: dict[str, Any], today: date | None = None) -> dict[str, Any] | None:
    """Somma degli ultimi 7 giorni, o None se la fonte non ha mai contato nulla."""
    day = today or today_rome()
    first = (day - timedelta(days=DAYS - 1)).isoformat()
    rows = [v for d, v in (config.get(KEY) or {}).items() if isinstance(v, dict) and d >= first]
    if not rows:
        return None
    cats: Counter[str] = Counter()
    for row in rows:
        cats.update(row.get("categories") or {})
    out: dict[str, Any] = {"read": sum(r.get("read", 0) for r in rows), "fit": sum(r.get("fit", 0) for r in rows)}
    for reason in REASONS:
        out[reason] = sum(r.get(reason, 0) for r in rows)
    out["categories"] = [name for name, _ in cats.most_common(3)]
    return out
