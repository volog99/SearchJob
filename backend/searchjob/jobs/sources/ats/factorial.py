# Adattato da career-ops/providers/factorial.mjs (MIT, © 2026 Santiago Fernández de Valderrama, commit d13fbc1)
"""Factorial: la bacheca `<tenant>.<dominio di Factorial>` ha tutti gli annunci nella pagina, divisi per sede (una
sola richiesta, niente date né descrizioni, che stanno nella pagina di ogni annuncio e non si leggono)."""

import html as htmllib
import re
from datetime import UTC, datetime
from urllib.parse import urlsplit

import httpx

from searchjob.jobs.manual import fetch_page
from searchjob.jobs.sources.ats.common import REMOTE, AtsError, place
from searchjob.jobs.sources.ats.detect import factorial_host
from searchjob.jobs.sources.base import RawJob, SearchQuery, html_text

_GROUP = re.compile(r"data-target=['\"]job-filters\.officeGroup['\"]")
_CARD = re.compile(r"<li\s+class=['\"]job-offer-item\b")
_HEADING = re.compile(r"<h3[^>]*>([\s\S]*?)</h3>")
_TITLE = re.compile(r"factorial__headingFontFamily[^>]*>([\s\S]*?)</")
_POSTING = re.compile(r"/job_posting/[a-z0-9-]+", re.I)


def _attr(tag: str, name: str) -> str:
    m = re.search(rf"\s{name}=(?:'([^']*)'|\"([^\"]*)\")", tag)
    return htmllib.unescape(m.group(1) if m.group(1) is not None else m.group(2) or "") if m else ""


def _tenant(name: str | None) -> str | None:
    found = factorial_host((name or "").lower())
    return found.split(".", 1)[0] if found else None


def parse_board(page: str, board: str) -> list[RawJob]:
    """Annunci della bacheca `board` (`<tenant>.<dominio>`): uno per indirizzo, con tutte le sedi in cui compare.
    Una pagina con link ad annunci ma nessuna scheda letta è un errore (il formato è cambiato), non una bacheca
    vuota."""
    tenant = _tenant(board)
    found: dict[str, tuple[str, list[str], bool]] = {}
    for i, part in enumerate(_GROUP.split(page or "")):
        heading = html_text(m.group(1)) if i and (m := _HEADING.search(part)) else None
        for card in _CARD.split(part)[1:]:
            tag = card[: card.find(">") + 1]
            url = _attr(tag, "data-job-postings-url")
            parts = urlsplit(url)
            if parts.scheme != "https" or not _POSTING.search(parts.path) or _tenant(parts.hostname) != tenant:
                continue  # altro tenant o indirizzo non sicuro
            title = html_text(m.group(1)) if (m := _TITLE.search(card)) else None
            if not title or not tenant:
                continue
            office = heading or _attr(tag, "data-location-key").removeprefix("city:") or None
            _, offices, remote = found.setdefault(url, (title, [], False))
            if office and office not in offices:
                offices.append(office)
            found[url] = (title, offices, remote or _attr(tag, "data-is-remote") == "true")
    if not found and _POSTING.search(page or ""):
        raise AtsError("la pagina ha annunci ma il formato della bacheca è cambiato")
    now = datetime.now(UTC)
    jobs = []
    for url, (title, offices, remote) in found.items():
        ident = re.search(r"-(\d+)/?$", urlsplit(url).path)
        jobs.append(RawJob(source_kind="ats", fetched_at=now, title=title,
                           location=place(" / ".join(offices), REMOTE if remote else None, remote=remote),
                           url=url, apply_url=url, apply_channel="form",
                           external_id=f"factorial:{tenant}:{ident.group(1)}" if ident else None,
                           raw={"board": "factorial"}))
    return jobs


def fetch(tenant: str, _query: SearchQuery, client: httpx.Client) -> list[RawJob]:
    board = factorial_host(tenant)
    if board is None:
        raise AtsError("indirizzo della bacheca di Factorial non valido")
    # pagina web: robots.txt e ritmo per dominio; l'host è ricostruito dal tenant, nessun percorso dalla fonte
    return parse_board(fetch_page(f"https://{board}/", client), board)
