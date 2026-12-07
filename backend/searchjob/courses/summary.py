"""Riassunto AI di un corso trovato (spec Corsi gratuiti §2, «Riassumi con l'AI»): solo al clic, una volta sola.

All'AI va solo il testo della pagina del corso (pulito da istruzioni nascoste e da nomi di persone) tramite `run_role`,
che pseudonimizza; mai dati del profilo. Il riassunto resta salvato con il risultato."""

import re
import uuid
from typing import Any

import httpx
from sqlmodel import Session

from searchjob.ai.runner import run_role
from searchjob.courses.extract import facts
from searchjob.courses.models import CourseResult
from searchjob.jobs import webpolicy
from searchjob.jobs.contacts import strip_people
from searchjob.jobs.sources.base import html_text
from searchjob.privacy import sanitize_external

MAX_TEXT = 6000
ESTIMATE_TOKENS = MAX_TEXT // 4 + 900  # testo massimo + istruzioni + risposta: un tetto, non una media
USER_AGENT = "SearchJob/1.0 (uso personale)"
_CONTACTS = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+|(?:\+39\s?)?\b\d{2,4}[\s./-]?\d{5,8}\b")


def make_client() -> httpx.Client:
    return httpx.Client(timeout=10, headers={"User-Agent": USER_AGENT})


def course_of(session: Session, profile: Any, course_id: uuid.UUID) -> CourseResult:
    course = session.get(CourseResult, course_id)
    if course is None or course.profile_id != profile.id:
        raise LookupError("Corso non trovato")
    return course


_FREE_COST = re.compile(r"gratuit|finanziat", re.I)
_NOT_FREE = re.compile(r"\bnon\s+(?:\S+\s+){0,2}?(?:gratuit|finanziat)", re.I)


def _fill(course: CourseResult, out: dict) -> None:
    """Le cifre che la ricerca non aveva si leggono, con le stesse regole, nel riassunto."""
    cost = str(out.get("costo") or "")
    found = facts(f"{cost}. {out.get('durata') or ''}. {out.get('sede') or ''}")
    for name, value in found.model_dump().items():
        if value is not None and getattr(course, name) is None:
            setattr(course, name, value)
    # con una cifra da pagare («gratuito solo per…, altrimenti 300 €») non si segna gratuito
    if _FREE_COST.search(cost) and not _NOT_FREE.search(cost) and course.price_eur is None:
        course.free = True


def summarize(session: Session, profile: Any, course_id: uuid.UUID, *, client: httpx.Client | None = None) -> dict:
    course = course_of(session, profile, course_id)
    if course.summary:
        return course.summary  # già pagato una volta
    if webpolicy.never_read(course.url):
        raise ValueError("Questo sito non si legge in automatico: apri il link")
    own = client is None
    client = client or make_client()
    try:
        html = webpolicy.safe_get(client, course.url).text
    except (httpx.HTTPError, PermissionError, ValueError):
        raise ValueError("Pagina del corso non raggiungibile: riprova più tardi o apri il link") from None
    finally:
        if own:
            client.close()
    clean, _ = sanitize_external(html)
    text = _CONTACTS.sub("[recapito]", strip_people(html_text(clean) or ""))[:MAX_TEXT]  # recapiti di terzi: fuori
    if len(text) < 80:
        raise ValueError("La pagina non contiene abbastanza testo da riassumere")
    out = run_role("lettore_corsi", {"url": course.url, "titolo": course.title, "testo": text},
                   profile_id=profile.id, session=session)
    course.summary = out
    _fill(course, out)
    session.add(course)
    session.commit()
    return out
