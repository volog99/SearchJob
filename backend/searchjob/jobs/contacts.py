# Simboli offuscati adattati da email-scraper 0.6 (MIT), email_scraper/scrape.py: HIDDEN_AT_SYM e HIDDEN_DOT_SYM.
"""Contatti degli annunci (spec Fonti intelligenti §7), tutto in locale e senza AI.

Sono dati personali di terzi: restano solo nel database locale, non vanno mai al provider AI
(`strip_contacts`) e si cancellano quando l'annuncio viene scartato o eliminato."""

import logging
import re
import unicodedata
from datetime import UTC, datetime
from html import unescape
from typing import Literal, NamedTuple
from urllib.parse import quote_plus, urljoin, urlsplit

import httpx
import phonenumbers
from pydantic import BaseModel
from sqlalchemy.exc import OperationalError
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
# Nome sulla stessa riga, senza le etichette che lo seguono («Giulia Rossi Email: …» → «Giulia Rossi»)
_NAME = (r"[A-ZÀ-Ý][a-zà-ÿ']+(?:[^\S\r\n]+(?!(?:Email|Mail|Posta|Tel|Telefono|Telef|Cell|Cellulare|Fax|WhatsApp|Mobile|Pec|Recapito)\b)"
         r"[A-ZÀ-Ý][a-zà-ÿ']+){1,2}")
_PERSON = re.compile(rf"\b(?i:referente|riferimento|rif\.|recruiter|responsabile\s+(?:selezione|hr|risorse\s+umane|del\s+personale))\s*[:\-–]\s*({_NAME})")
# Legame esplicito referente↔email (spec dell'invio automatico §4.2): l'email subito dopo il nome, sulla stessa riga,
# con in mezzo solo un segno o un'etichetta («email:», «e-mail»). Una frase in mezzo («inviare il CV a») non lega.
_LINK = re.compile(rf"[ \t]*[(<\[,;:\-–]?[ \t]*(?:(?:e-?mail|mail|posta)[ \t]*[:\-–]?[ \t]*)?[(<\[]?[ \t]*({_EMAIL.pattern})",
                   re.I)
# nei bandi il referente è il «responsabile del procedimento» (RUP), spesso col titolo; un ufficio non è una persona
_OFFICIAL = re.compile(
    r"\b(?i:responsabile\s+(?:unico\s+)?del\s+procedimento(?:\s+amministrativo)?|r\.?u\.?p\.?)\s*[:\-–]\s*"
    r"(?:(?i:dott\.?\s?ssa|dott\.|dr\.\s?ssa|dr\.|ing\.|avv\.|arch\.|rag\.|geom\.|prof\.\s?ssa|prof\.|sig\.\s?ra|sig\.)\s*)?"
    rf"(?!(?:Il|La|Ufficio|Settore|Servizio|Area|Direzione)\b)({_NAME})")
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
    person_email: str | None = None  # solo per un referente, con il legame esplicito (`_person_email`)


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


def _letters(value: str) -> str:
    return re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", value.lower()))


def _person_email(plain: str, match: re.Match[str], emails: list[str]) -> str | None:
    """Email del referente solo con un legame esplicito: scritta subito dopo il nome (`_LINK`), oppure un indirizzo
    che è il nome stesso («giulia.rossi@», «rossi_giulia@»). Una casella generica nella stessa pagina non basta."""
    if near := _LINK.match(_deobfuscate(plain[match.end():match.end() + 200])):
        return near.group(1).lower()
    words = [_letters(w) for w in match.group(1).split()]
    names = {words[0] + words[-1], words[-1] + words[0]}
    return next((e for e in emails if _letters(e.partition("@")[0]) in names), None)


def extract_contacts(text: str, html: str, *, base: str | None = None) -> list[ContactIn]:
    plain = f"{text}\n{unescape(re.sub(r'<[^>]+>', ' ', html or ''))}"
    emails = _emails(text, html or "")
    found = [ContactIn(kind="email", value=e) for e in emails]
    found += [ContactIn(kind="phone", value=p) for p, _, _ in _phones(plain)]
    found += [ContactIn(kind="person", value=m.group(1), person_email=_person_email(plain, m, emails))
              for m in _PERSON.finditer(plain)]
    for href, label in _FORM.findall(html or ""):
        if _FORM_WORDS.search(label) and not href.lower().startswith(("mailto:", "tel:", "javascript:")):
            found.append(ContactIn(kind="form", value=urljoin(base or "", href)))
    unique: dict[tuple[str, str], ContactIn] = {}
    for c in found:
        kept = unique.setdefault((c.kind, c.value), c)
        if kept.person_email is None and c.person_email:  # lo stesso referente scritto due volte: vince il legame
            unique[(c.kind, c.value)] = c
    return list(unique.values())


def strip_people(text: str) -> str:
    """Toglie i nomi dei referenti («Referente: Mario Rossi»): email e telefoni li copre già la pseudonimizzazione."""
    for pattern in (_PERSON, _OFFICIAL):
        text = pattern.sub(lambda m: m.group(0).replace(m.group(1), "[referente]"), text) if text else text
    return text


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
    rows, _book_ok = _store_contacts(session, job, _job_contacts(job))
    session.commit()
    return rows


class BatchResult(NamedTuple):
    failed: int  # annunci senza contatti salvati (errore o database bloccato)
    book_failed: int  # annunci con i contatti salvati ma la rubrica non aggiornata


def _locked(exc: Exception) -> bool:
    """Database bloccato da un altro processo: dopo l'attesa di `busy_timeout` riprovare subito non serve."""
    return isinstance(exc, OperationalError) and "locked" in str(exc.orig).lower()


def _begin(session: Session) -> None:
    """Con pysqlite un SAVEPOINT aperto fuori da una transazione la apre lui e il suo RELEASE vale COMMIT: si apre
    prima la transazione, così il lotto resta una sola transazione di SQLite (un solo COMMIT alla fine).
    IMMEDIATE prende la scrittura subito (con l'attesa di `busy_timeout`): con DEFERRED la prima SELECT fisserebbe lo
    snapshot e un commit di un altro processo prima della prima scrittura darebbe SQLITE_BUSY_SNAPSHOT senza attesa,
    fermando il lotto con tutti i contatti persi."""
    conn = session.connection()
    raw = conn.connection.dbapi_connection
    if conn.dialect.name == "sqlite" and raw is not None and not getattr(raw, "in_transaction", True):
        conn.exec_driver_sql("BEGIN IMMEDIATE")


def save_contacts_batch(session: Session, jobs: list[Job]) -> BatchResult:
    """Contatti degli annunci nuovi di una ricerca: una sola transazione con un SAVEPOINT per annuncio e un commit
    alla fine (dopo ogni commit gli oggetti scadono e si ricaricano). Un annuncio che fallisce annulla solo il suo
    SAVEPOINT; gli altri restano. I contatti si estraggono prima di aprire la transazione, così la scrittura resta
    presa solo per le scritture. Con il database bloccato da un altro processo il lotto non si apre: tutti gli
    annunci contano come non salvati, la ricerca continua e la sessione resta usabile."""
    log = logging.getLogger("searchjob")
    failed = book_failed = 0
    ready: list[tuple[Job, list[ContactIn]]] = []
    # senza autoflush: una modifica in sospeso (es. `active=False` di un link morto) partirebbe qui con un BEGIN
    # normale e il lotto non prenderebbe più la scrittura con BEGIN IMMEDIATE; la scrive il SAVEPOINT del primo annuncio
    with session.no_autoflush:
        for job in jobs:
            try:
                ready.append((job, _job_contacts(job)))
            except Exception:  # noqa: BLE001 - un annuncio illeggibile non deve far perdere i contatti degli altri
                log.exception("Contatti di un annuncio non letti")
                failed += 1
    if ready:
        try:
            _begin(session)
        except OperationalError as exc:
            if not _locked(exc):
                raise
            log.warning("Contatti non salvati: database occupato da un altro processo")
            return BatchResult(failed=len(jobs), book_failed=0)
    for job, found in ready:  # con la scrittura presa, qui il blocco di un altro processo non arriva
        try:
            with session.begin_nested():
                _rows, book_ok = _store_contacts(session, job, found)
            book_failed += not book_ok
        except Exception:  # noqa: BLE001 - un annuncio non deve far perdere i contatti degli altri
            log.exception("Contatti di un annuncio non salvati")
            failed += 1
    session.commit()
    return BatchResult(failed=failed, book_failed=book_failed)


def _job_contacts(job: Job) -> list[ContactIn]:
    """Contatti scritti nell'annuncio (solo lettura, senza il database)."""
    posting = JobPosting(**(job.data or {}))
    text = "\n".join(x for x in (job.raw_text, posting.description, posting.apply_email) if x)
    found = extract_contacts(text, "", base=job.url)
    if posting.apply_url:
        found.append(ContactIn(kind="form", value=posting.apply_url))
    return found


def _store_contacts(session: Session, job: Job, found: list[ContactIn]) -> tuple[list[JobContact], bool]:
    """Contatti dell'annuncio e rubrica, senza commit: lo fa chi chiama. La rubrica ha un SAVEPOINT suo: se fallisce,
    i contatti dell'annuncio (usati da `apply_hint`) restano; il secondo valore dice se la rubrica è aggiornata."""
    session.exec(delete(JobContact).where(col(JobContact.job_id) == job.id,  # type: ignore[call-overload]
                                          col(JobContact.origin) == "annuncio"))
    rows = [JobContact(job_id=job.id, kind=c.kind, value=c.value, origin=c.origin, source_url=c.source_url or job.url,
                       person_email=c.person_email, found_at=datetime.now(UTC)) for c in found]
    session.add_all(rows)
    from searchjob.contacts.ingest import ingest_job  # rubrica unica (spec Contatti §2)

    try:
        with session.begin_nested():
            ingest_job(session, job, rows, commit=False)
    except Exception as exc:  # noqa: BLE001 - la rubrica non deve togliere i contatti dell'annuncio
        if _locked(exc):
            raise
        logging.getLogger("searchjob").exception("Rubrica non aggiornata per un annuncio")
        return rows, False
    return rows, True


def forget_contacts(session: Session, job_id: object) -> None:
    session.exec(delete(JobContact).where(col(JobContact.job_id) == job_id))  # type: ignore[call-overload]
