"""Motivi di scarto delle fonti da remoto: quanti annunci letti, quanti adatti e perché gli altri no (F58).
Per giorno in `Source.config["discards"]`, tenuto 7 giorni: ogni annuncio conta una volta al giorno (chiave
dell'annuncio), con l'ultimo motivo calcolato, così i giri ripetuti non sommano; si scrive a fine lettura."""

import hashlib
from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from searchjob.core.clock import today_rome
from searchjob.jobs.occupation import occupation
from searchjob.jobs.sources.base import SearchQuery
from searchjob.jobs.sources.remote_common import europe_ok, mostly_german, wanted

KEY = "discards"
DAYS = 7
ROME = ZoneInfo("Europe/Rome")
FAR_HOURS = 6
REASONS = ("role", "zone", "language", "timezone")


@dataclass
class Tally:
    items: dict[str, str] = field(default_factory=dict)  # chiave dell'annuncio → motivo ("" = adatto)
    labels: dict[str, str] = field(default_factory=dict)  # chiave → categoria, per gli scarti di mansione

    @property
    def read(self) -> int:
        return len(self.items)

    @property
    def fit(self) -> int:
        return sum(1 for r in self.items.values() if not r)

    @property
    def reasons(self) -> Counter[str]:
        return Counter(r for r in self.items.values() if r)


_tally: ContextVar[Tally | None] = ContextVar("discards_tally", default=None)


@contextmanager
def counting() -> Iterator[Tally]:
    tally = Tally()
    token = _tally.set(tally)
    try:
        yield tally
    finally:
        _tally.reset(token)


def rome_offset(day: date) -> float:
    """Ore di differenza tra l'Italia e UTC in quel giorno (1 d'inverno, 2 con l'ora legale)."""
    offset = datetime(day.year, day.month, day.day, 12, tzinfo=ROME).utcoffset()
    return offset.total_seconds() / 3600 if offset else 0.0


def too_far(offsets: Iterable[Any] | None, day: date | None = None) -> bool:
    """Tutti i fusi ammessi dall'annuncio distano `FAR_HOURS` ore o più dall'Italia; senza dato: no."""
    values = [v for v in (offsets or []) if isinstance(v, int | float) and not isinstance(v, bool)]
    if not values:
        return False
    here = rome_offset(day or today_rome())
    return all(abs(v - here) >= FAR_HOURS for v in values)


def _short(value: Any) -> str:
    return hashlib.sha1(repr(value).encode(), usedforsecurity=False).hexdigest()[:12]


def screen[T](items: Iterable[T], query: SearchQuery, *, title: Callable[[T], str | None],
           location: Callable[[T], str | None], description: Callable[[T], str | None],
           remote: Callable[[T], bool] = lambda _i: False,
           offsets: Callable[[T], Iterable[Any] | None] = lambda _i: None,
           key: Callable[[T], Any] | None = None) -> list[T]:
    """Tiene gli annunci adatti (zona, lingua, fuso, ruolo) e conta i motivi di chi resta fuori. `key`: identità
    dell'annuncio (senza, l'annuncio intero)."""
    tally = _tally.get()
    today = today_rome()
    kept: list[T] = []
    for item in items:
        if not europe_ok(location(item), remote=remote(item)):
            reason = "zone"
        elif mostly_german(description(item)):
            reason = "language"
        elif too_far(offsets(item), today):
            reason = "timezone"
        elif not wanted(title(item), query):
            reason = "role"
        else:
            reason = ""
        if tally is not None:
            name = _short(key(item) if key else item)
            tally.items[name] = reason
            tally.labels.pop(name, None)
            if reason == "role" and (label := occupation(title(item))[1]):
                tally.labels[name] = label
        if not reason:
            kept.append(item)
    return kept


def save(config: dict[str, Any], tally: Tally, today: date | None = None) -> dict[str, Any]:
    """Nuova configurazione con gli annunci di oggi aggiornati e i giorni vecchi tolti (niente se non si è letto)."""
    if not tally.items:
        return config
    day = today or today_rome()
    days = {d: v for d, v in (config.get(KEY) or {}).items() if isinstance(v, dict)}
    now = days.get(day.isoformat(), {})
    items = {**(now.get("items") or {}), **tally.items}
    labels = {k: v for k, v in (now.get("labels") or {}).items() if k not in tally.items} | tally.labels
    days[day.isoformat()] = {"items": items, "labels": labels}
    first = (day - timedelta(days=DAYS - 1)).isoformat()
    return {**config, KEY: {d: v for d, v in days.items() if d >= first}}


def summary(config: dict[str, Any], today: date | None = None) -> dict[str, Any] | None:
    """Somma degli ultimi 7 giorni, o None se la fonte non ha mai contato nulla."""
    day = today or today_rome()
    first = (day - timedelta(days=DAYS - 1)).isoformat()
    rows = [v for d, v in (config.get(KEY) or {}).items() if isinstance(v, dict) and d >= first]
    if not rows:
        return None
    reasons: Counter[str] = Counter()
    cats: Counter[str] = Counter()
    for row in rows:
        reasons.update((row.get("items") or {}).values())
        cats.update((row.get("labels") or {}).values())
    out: dict[str, Any] = {"read": sum(reasons.values()), "fit": reasons[""]}
    for reason in REASONS:
        out[reason] = reasons[reason]
    out["categories"] = [name for name, _ in cats.most_common(3)]
    return out
