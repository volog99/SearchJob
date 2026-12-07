# Simboli offuscati adattati da email-scraper 0.6 (MIT), email_scraper/scrape.py: HIDDEN_AT_SYM e HIDDEN_DOT_SYM.
"""Contatti degli annunci (spec Fonti intelligenti §7), tutto in locale e senza AI.

Sono dati personali di terzi: restano solo nel database locale, non vanno mai al provider AI
(`strip_contacts`) e si cancellano quando l'annuncio viene scartato o eliminato."""

import logging
import re
from datetime import UTC, datetime
from html import unescape
from typing import Literal
from urllib.parse import quote_plus, urljoin, urlsplit

import httpx
import phonenumbers
from pydantic import BaseModel
from sqlmodel import Session, col, delete

from searchjob.jobs.models import Job, JobContact, JobPosting

Kind = Literal["email", "phone", "person", "form"]
_AT = re.compile(r"\s*(?:\[\s*(?:at|@)\s*\]|\(\s*(?:at|@)\s*\)|\s@\s)\s*", re.I)
_DOT = re.compile(r"\s*(?:\[\s*(?:dot|\.|punto)\s*\]|\(\s*(?:dot|\.|punto)\s*\))\s*", re.I)
_EMAIL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._%+-]*@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
_NOT_EMAIL = re.compile(r"\.(?:png|jpe?g|gif|svg|webp)$|@(?:example|esempio)\.", re.I)
_CFEMAIL = re.compile(r'data-cfemail="([0-9a-fA-F]+)"')
_NOT_PHONE = re.compile(r"(?:p\.?\s*iva|partita\s+iva|c\.?\s*f\.?|codice\s+fiscale|\brea\b|\bcap\b|iscr)\W{0,6}[\w-]*$",
                        re.I)
_NAME = r"[A-ZÀ-Ý][a-zà-ÿ']+(?:\s+[A-ZÀ-Ý][a-zà-ÿ']+){1,2}"
_PERSON = re.compile(rf"\b(?i:referente|riferimento|rif\.|recruiter|responsabile\s+(?:selezione|hr|risorse\s+umane|del\s+personale))\s*[:\-–]\s*({_NAME})")
_FORM = re.compile(r'<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>([^<]*)', re.I)
_FORM_WORDS = re.compile(r"candida|apply|invia\s+(?:il\s+)?cv|partecipa", re.I)
_SITE_PAGES = re.compile(r"lavora|carrier|career|jobs?\b|contatt|contact|team|chi\s+lavora|recruit", re.I)
MAX_SITE_PAGES = 4
PORTAL_ONLY = "Candidatura solo dal portale"


def fetch_page(url: str) -> str:
    """Lettura con robots e ritmo (import ritardato: manual → score → questo modulo)."""
    from searchjob.jobs.manual import fetch_page as _fetch

    return _fetch(url)


class ContactIn(BaseModel):
    kind: Kind
    value: str
    origin: Literal["annuncio", "sito_azienda"] = "annuncio"
    source_url: str | None = None


def _deobfuscate(text: str) -> str:
    return _DOT.sub(".", _AT.sub("@", text))


def _cf_decode(hexed: str) -> str:
    data = bytes.fromhex(hexed)
    return "".join(chr(b ^ data[0]) for b in data[1:])


def _emails(text: str, html: str) -> list[str]:
    found = _EMAIL.findall(_deobfuscate(unescape(f"{text}\n{re.sub(r'<[^>]+>', ' ', html)}")))
    found += [_cf_decode(h) for h in _CFEMAIL.findall(html) if len(h) % 2 == 0 and len(h) > 2]
    return [e.lower() for e in found if _EMAIL.fullmatch(e) and not _NOT_EMAIL.search(e)]


def _phones(text: str) -> list[tuple[str, int, int]]:
    out = []
    for match in phonenumbers.PhoneNumberMatcher(text, "IT"):
        if _NOT_PHONE.search(text[max(0, match.start - 30):match.start]):
            continue
        if phonenumbers.is_valid_number(match.number):
            out.append((phonenumbers.format_number(match.number, phonenumbers.PhoneNumberFormat.E164),
                        match.start, match.end))
    return out


def extract_contacts(text: str, html: str, *, base: str | None = None) -> list[ContactIn]:
    plain = f"{text}\n{unescape(re.sub(r'<[^>]+>', ' ', html or ''))}"
    found = [ContactIn(kind="email", value=e) for e in _emails(text, html or "")]
    found += [ContactIn(kind="phone", value=p) for p, _, _ in _phones(plain)]
    found += [ContactIn(kind="person", value=m) for m in _PERSON.findall(plain)]
    for href, label in _FORM.findall(html or ""):
        if _FORM_WORDS.search(label) and not href.lower().startswith(("mailto:", "tel:", "javascript:")):
            found.append(ContactIn(kind="form", value=urljoin(base or "", href)))
    unique: dict[tuple[str, str], ContactIn] = {}
    for c in found:
        unique.setdefault((c.kind, c.value), c)
    return list(unique.values())


def strip_people(text: str) -> str:
    """Toglie i nomi dei referenti («Referente: Mario Rossi»): email e telefoni li copre già la pseudonimizzazione."""
    return _PERSON.sub(lambda m: m.group(0).replace(m.group(1), "[referente]"), text) if text else text


def strip_contacts(text: str) -> str:
    """Toglie email, telefoni e referenti dal testo diretto al provider AI."""
    if not text:
        return text
    out = _EMAIL.sub("[contatto]", _deobfuscate(text))
    for _value, start, end in sorted(_phones(out), key=lambda p: -p[1]):
        out = out[:start] + "[contatto]" + out[end:]
    return _PERSON.sub(lambda m: m.group(0).replace(m.group(1), "[contatto]"), out)


def company_site_contacts(domain: str, fetch=None) -> list[ContactIn]:  # noqa: ANN001 - fetch(url) -> html
    """Pagine «Lavora con noi», «Contatti», «Team» del sito ufficiale (robots rispettato da `fetch_page`)."""
    fetch = fetch or (lambda url: fetch_page(url))
    home = f"https://{domain.strip().strip('/')}/"
    try:
        html = fetch(home)
    except (PermissionError, OSError, ValueError, httpx.HTTPError):  # sito che non risponde: niente contatti
        return []
    pages: list[str] = []
    for href, label in _FORM.findall(html or ""):
        url = urljoin(home, href)
        if urlsplit(url).hostname == urlsplit(home).hostname and _SITE_PAGES.search(f"{label} {href}"):
            pages.append(url)
    found: list[ContactIn] = []
    for url in list(dict.fromkeys(pages))[:MAX_SITE_PAGES]:
        try:
            page = fetch(url)
        except (PermissionError, OSError, ValueError, httpx.HTTPError):  # sito che non risponde: niente contatti
            continue
        found += [c.model_copy(update={"origin": "sito_azienda", "source_url": url})
                  for c in extract_contacts("", page or "", base=url)]  # anche i moduli «Candidati»
    unique: dict[tuple[str, str], ContactIn] = {}
    for c in found:
        unique.setdefault((c.kind, c.value), c)
    return list(unique.values())


def linkedin_search_link(company: str | None, city: str | None) -> str:
    """Link di ricerca che l'utente apre a mano: LinkedIn non si legge mai."""
    words = " ".join(x for x in ("HR Recruiter", company or "", city or "") if x)
    return "https://www.linkedin.com/search/results/people/?keywords=" + quote_plus(words)


def apply_hint(found: list[ContactIn]) -> str | None:
    """Senza email né telefono ci si candida solo dal portale (la scheda mostra il link al form, se c'è)."""
    return None if any(c.kind in ("email", "phone") for c in found) else PORTAL_ONLY


def save_contacts(session: Session, job: Job) -> list[JobContact]:
    """Contatti presi dall'annuncio (sostituiscono quelli salvati prima con la stessa origine)."""
    rows = _store_contacts(session, job)
    session.commit()
    return rows


def save_contacts_batch(session: Session, jobs: list[Job]) -> int:
    """Contatti degli annunci nuovi di una ricerca: un SAVEPOINT per annuncio e un solo commit alla fine (dopo ogni
    commit gli oggetti scadono e si ricaricano). Un annuncio che fallisce annulla solo il suo SAVEPOINT; gli altri
    restano. Restituisce quanti annunci non sono riusciti."""
    failed = 0
    for job in jobs:
        try:
            with session.begin_nested():
                _store_contacts(session, job)
        except Exception:  # noqa: BLE001 - un annuncio non deve far perdere i contatti degli altri
            logging.getLogger("searchjob").exception("Contatti di un annuncio non salvati")
            failed += 1
    session.commit()
    return failed


def _store_contacts(session: Session, job: Job) -> list[JobContact]:
    """Contatti dell'annuncio e rubrica, senza commit: lo fa chi chiama."""
    posting = JobPosting(**(job.data or {}))
    text = "\n".join(x for x in (job.raw_text, posting.description, posting.apply_email) if x)
    found = extract_contacts(text, "", base=job.url)
    if posting.apply_url:
        found.append(ContactIn(kind="form", value=posting.apply_url))
    session.exec(delete(JobContact).where(col(JobContact.job_id) == job.id,  # type: ignore[call-overload]
                                          col(JobContact.origin) == "annuncio"))
    rows = [JobContact(job_id=job.id, kind=c.kind, value=c.value, origin=c.origin, source_url=c.source_url or job.url,
                       found_at=datetime.now(UTC)) for c in found]
    session.add_all(rows)
    from searchjob.contacts.ingest import ingest_job  # rubrica unica (spec Contatti §2)

    ingest_job(session, job, rows, commit=False)
    return rows


def forget_contacts(session: Session, job_id: object) -> None:
    session.exec(delete(JobContact).where(col(JobContact.job_id) == job_id))  # type: ignore[call-overload]
