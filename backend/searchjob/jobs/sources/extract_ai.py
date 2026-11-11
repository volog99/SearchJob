"""Lettura con l'AI delle pagine di offerte senza dati strutturati, con controllo di fedeltà:
si tiene solo ciò che compare davvero nella pagina."""

import hashlib
import re
import unicodedata
import uuid
from datetime import UTC, datetime
from urllib.parse import urlsplit

from sqlmodel import Session

from searchjob.ai.runner import run_role
from searchjob.jobs.sources.base import RawJob, html_text
from searchjob.privacy.sanitize import sanitize_external

MAX_TEXT = 12_000


def _fold(text: str | None) -> str:
    folded = unicodedata.normalize("NFD", (text or "").lower())
    return " ".join(re.sub(r"[^a-z0-9@.:/_-]+", " ", "".join(c for c in folded if not unicodedata.combining(c))).split())


def _present(value: str | None, page: str) -> bool:
    return bool(value) and _fold(value) in page


def extract_postings(session: Session, profile_id: uuid.UUID, html: str, page_url: str) -> list[RawJob]:
    text, _ = sanitize_external(html)
    from searchjob.jobs.contacts import strip_people

    text = strip_people(html_text(text) or "")[:MAX_TEXT]  # i referenti non vanno all'AI
    result = run_role("estrattore", {"url": page_url, "testo": text}, profile_id=profile_id, session=session)
    page = _fold(html)  # anche i link e gli indirizzi presenti solo negli attributi HTML
    host = (urlsplit(page_url).hostname or "").removeprefix("www.")
    now, jobs = datetime.now(UTC), []
    for item in result.get("postings") or []:
        title = (item.get("title") or "").strip()
        url, email = item.get("url"), item.get("apply_email")
        if not _present(title, page) or (url and not _present(url, page)) or (email and not _present(email, page)):
            continue  # inventato o non verificabile: scartato
        place = url or item.get("location") or ""  # stesso titolo in luoghi diversi: annunci diversi
        key = f"{title}|{place}" if place else title  # senza luogo la chiave resta quella di prima
        ident = hashlib.sha1(_fold(key).encode()).hexdigest()[:10]
        jobs.append(RawJob(source_kind="jsonld", fetched_at=now, title=title, company=item.get("company"),
                           location=item.get("location"), description=item.get("description"), url=url,
                           apply_url=url or page_url, apply_email=email,
                           apply_channel="email" if email else "form",
                           external_id=f"jsonld:{host}:ai:{ident}", raw={"page": page_url, "estratto_ai": True}))
    return jobs
