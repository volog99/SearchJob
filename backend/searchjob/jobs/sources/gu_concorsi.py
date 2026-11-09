"""Adattatore `gu_concorsi`: Gazzetta Ufficiale, 4ª Serie Speciale «Concorsi ed esami» (spec Fonti pubbliche §2.2).

Feed verificato il 2026-11-09: contiene solo l'ultimo numero (martedì e venerdì), quindi si legge a ogni
ricerca. Il server a volte chiude la connessione: tre tentativi. I bandi già presi da inPA (stesso ente e
stessa scadenza) si scartano."""

import html as htmlmod
import re
import time
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

import httpx
from sqlmodel import Session, select

from searchjob.core.db import engine
from searchjob.jobs import webpolicy
from searchjob.jobs.models import Job, Source
from searchjob.jobs.sources.base import RawJob, SearchQuery, expand_roles, matches_roles
from searchjob.jobs.sources.inpa import it_date

FEED = "https://www.gazzettaufficiale.it/rss/S4"
TRIES = 3
_ITEM = re.compile(r"<item>(.*?)</item>", re.S)
# tipo con apostrofo («MOBILITA'»); la scadenza può mancare (università, enti senza «(scad. …)»)
_TITLE = re.compile(r"^(?P<ente>.+) - (?P<tipo>[A-Z][A-Z' ]+?)\s*(?:\(scad\.\s*(?P<scad>[^)]+)\))?\s*$")
_sleep = time.sleep


def _tag(item: str, name: str) -> str:
    m = re.search(rf"<{name}>(.*?)</{name}>", item, re.S)
    value = (m.group(1) if m else "").replace("<![CDATA[", "").replace("]]>", "")
    return re.sub(r"\s+", " ", htmlmod.unescape(value)).strip()


def norm_ente(text: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", " ", htmlmod.unescape(text or "").lower().replace("’", "'")).strip()


def _feed(client: httpx.Client) -> str:
    for attempt in range(TRIES):
        try:
            response = webpolicy.safe_get(client, FEED)
            response.raise_for_status()
            return response.text
        except httpx.TransportError:
            if attempt == TRIES - 1:
                raise
            _sleep(2 ** attempt)
    return ""


def _known_inpa(profile_id: object) -> set[tuple[str, str]]:
    with Session(engine) as session:
        rows = session.exec(select(Job).where(Job.profile_id == profile_id, Job.source == "inpa")).all()
    return {(norm_ente(j.data.get("company")), j.data.get("expires_at") or "") for j in rows}


def _job(item: str) -> RawJob | None:
    title = _tag(item, "title")
    m = _TITLE.match(title)
    link = _tag(item, "link").replace("http://", "https://", 1)
    if not m or not link:
        return None
    published = _tag(item, "pubDate")
    try:
        posted = parsedate_to_datetime(published).date().isoformat() if published else None
    except (TypeError, ValueError):
        posted = None
    description = _tag(item, "content:encoded")
    tipo = m.group("tipo").strip().capitalize()
    return RawJob(source_kind="gu_concorsi", fetched_at=datetime.now(UTC), url=link, company=m.group("ente").strip(),
                  title=f"{tipo}: {description[:140]}" if description else tipo, description=description,
                  expires_at=it_date(m.group("scad")) if m.group("scad") else None, posted_at=posted,
                  apply_channel="portale")


class GuConcorsiAdapter:
    kind = "gu_concorsi"

    def fetch(self, source: Source, query: SearchQuery, *, client: httpx.Client) -> list[RawJob]:
        jobs = [j for j in (_job(i) for i in _ITEM.findall(_feed(client))) if j]
        known = _known_inpa(source.profile_id)
        roles = expand_roles(query.roles)
        return [j for j in jobs if (norm_ente(j.company), j.expires_at or "") not in known
                and matches_roles(f"{j.title} {j.description}", roles)]
