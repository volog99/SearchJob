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
