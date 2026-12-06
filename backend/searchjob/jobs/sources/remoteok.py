"""Remote OK (API pubblica senza chiave): i termini chiedono il link all'annuncio su Remote OK e di citarli come
fonte. La prima riga della risposta sono i termini, non un annuncio. Stipendio 0 = non indicato."""

from datetime import UTC, datetime
from typing import Any

import httpx

from searchjob.core.errors import friendly
from searchjob.jobs.models import Source
from searchjob.jobs.sources import jsonld
from searchjob.jobs.sources.base import RawJob, SearchQuery, html_text
from searchjob.jobs.sources.discards import screen
from searchjob.jobs.sources.remote_common import (
    MAX_PER_SOURCE,
)

API = "https://remoteok.com/api"


def _money(value: object) -> float | None:
    try:
        number = float(str(value))
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


def _salary(item: dict[str, Any]) -> str | None:
    """In dollari l'anno: resta testo (niente cambio di valuta né RAL inventata)."""
    low, high = _money(item.get("salary_min")), _money(item.get("salary_max"))
    if not low and not high:
        return None
    return " – ".join(f"{int(v):,} $".replace(",", ".") for v in (low, high) if v) + " l'anno"


def _job(item: dict[str, Any], now: datetime) -> RawJob:
    return RawJob(source_kind="remoteok", fetched_at=now, external_id=f"remoteok:{item['id']}",
                  title=html_text(item.get("position")), company=item.get("company") or None,
                  location=item.get("location") or None, url=item.get("url"),
                  description=html_text(item.get("description")), posted_at=(item.get("date") or "")[:10] or None,
                  salary_text=_salary(item),
                  raw={"board": "remoteok", "attribution": "via Remote OK"})


class RemoteOkAdapter:
    kind = "remoteok"

    def fetch(self, source: Source, query: SearchQuery, *, client: httpx.Client) -> list[RawJob]:
        try:
            jsonld.limiter.wait(API)
            response = client.get(API, timeout=30)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise RuntimeError(f"Remote OK non risponde: {friendly(exc)}") from None
        now = datetime.now(UTC)
        items = [i for i in response.json() if isinstance(i, dict) and i.get("id")]  # la prima riga sono i termini
        keep = screen(items, query, title=lambda i: i.get("position"), location=lambda i: i.get("location"),
                      description=lambda i: i.get("description"), remote=lambda i: not i.get("location"), key=lambda i: i.get("id"))
        return [_job(i, now) for i in keep[:MAX_PER_SOURCE]]
