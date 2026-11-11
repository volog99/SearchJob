"""Annunci fantasma (spec Annunci affidabili §3): annunci vecchi o ripubblicati spesso, con un malus.
Regole locali, nessuna AI. Senza data nessun malus."""

from datetime import UTC, date, datetime, timedelta
from typing import Any

REPOST_WINDOW = timedelta(days=90)


def _date(value: str | None) -> date | None:
    try:
        return datetime.fromisoformat(str(value)[:10]).date() if value else None
    except ValueError:
        return None


def staleness(posted_at: str | None, posted_dates: list[str], now: datetime, cfg: Any) -> list[dict[str, Any]]:
    labels: list[dict[str, Any]] = []
    today = now.astimezone(UTC).date()
    posted = _date(posted_at)
    if posted and (today - posted).days > cfg.stale_days:
        labels.append({"kind": "fantasma", "text": "Probabilmente non più attivo", "malus": cfg.stale_malus})
    recent = {d for d in (_date(x) for x in posted_dates) if d and today - d <= REPOST_WINDOW}
    if len(recent) >= cfg.repost_count:
        labels.append({"kind": "ripubblicato", "text": "Ripubblicato spesso", "malus": cfg.repost_malus})
    return labels


# Segnali di annuncio fantasma validi in Italia (spec 2026-11-11 §5.3): ognuno con un peso nelle Impostazioni
# (0 = spento) e una spiegazione leggibile nel dettaglio. Quelli legati agli USA (SEC, layoffs) non si portano.
UNSTRUCTURED_SOURCES = frozenset({"extract_ai", "recipe_page"})  # pagine lette senza dati strutturati
MIN_SHARED_TEXT = 120  # sotto questa lunghezza un testo uguale non dice nulla
SAME_TEXT_CITIES = 3


def _fingerprint(text: str | None) -> str:
    words = " ".join(str(text or "").lower().split())
    return words[:400] if len(words) >= MIN_SHARED_TEXT else ""


def same_text_cities(jobs: list[dict[str, Any]]) -> list[int]:
    """Per ogni annuncio: in quante località diverse compare lo stesso testo (0 se il testo è troppo corto)."""
    places: dict[str, set[str]] = {}
    keys = [_fingerprint(j.get("description")) for j in jobs]
    for key, job in zip(keys, jobs, strict=True):
        if key:
            places.setdefault(key, set()).add(str(job.get("comune") or job.get("location") or "").lower().strip())
    return [len(places[key]) if key else 0 for key in keys]


def ghost_signals(data: dict[str, Any], *, active: bool | None, source: str | None, cities: int,
                  cfg: Any) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []

    def add(kind: str, text: str, malus: int, help_text: str) -> None:
        if malus > 0:
            out.append({"kind": kind, "text": text, "malus": malus, "help": help_text})

    if not data.get("expires_at"):
        add("senza_scadenza", "Senza data di scadenza", cfg.ghost_no_deadline_malus,
            "Molti annunci veri indicano entro quando candidarsi; da solo non basta per dirlo fantasma.")
    if source in UNSTRUCTURED_SOURCES or data.get("ripiego"):
        add("senza_dati", "Pagina senza dati strutturati", cfg.ghost_unstructured_malus,
            "La pagina non ha i dati dell'annuncio in forma leggibile dalle macchine: succede spesso alle pagine "
            "vecchie o abbandonate.")
    if active is False:
        add("sparito", "Non più sul sito dell'azienda", cfg.ghost_gone_malus,
            "Il link dell'annuncio non risponde più: probabilmente la posizione è chiusa.")
    if cities >= SAME_TEXT_CITIES:
        add("piu_citta", f"Stesso testo in {cities} città", cfg.ghost_multicity_malus,
            "Lo stesso annuncio compare uguale in più città: può essere una raccolta di candidature più che "
            "un posto vero.")
    return out


AGE_KINDS = ("fantasma", "ripubblicato", "senza_scadenza", "senza_dati", "sparito", "piu_citta")


def refresh_labels(match: Any, data: dict[str, Any], now: datetime, cfg: Any, *, active: bool | None = None,
                   source: str | None = None, cities: int = 0) -> bool:
    """Etichette di età e ripubblicazione ricalcolate (l'annuncio invecchia anche se nessuno lo rivaluta):
    il punteggio cambia solo della differenza di malus, così non si applica due volte."""
    fresh = staleness(data.get("posted_at"), data.get("posted_dates") or [], now, cfg) + ghost_signals(
        data, active=active, source=source, cities=cities, cfg=cfg)
    old = [lbl for lbl in (match.labels or []) if lbl.get("kind") in AGE_KINDS]
    if [lbl["kind"] for lbl in old] == [lbl["kind"] for lbl in fresh]:
        return False
    match.score -= sum(int(lbl["malus"]) for lbl in fresh) - sum(int(lbl.get("malus", 0)) for lbl in old)
    match.labels = [lbl for lbl in (match.labels or []) if lbl.get("kind") not in AGE_KINDS] + fresh
    return True
