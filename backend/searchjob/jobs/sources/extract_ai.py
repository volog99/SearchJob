"""Lettura con l'AI delle pagine di offerte senza dati strutturati, con controllo di fedeltà:
si tiene solo ciò che compare davvero nella pagina.

Con NuExtract (modello locale, spec estrazione locale §4) il testo può essere più lungo: oltre una finestra si spezza
(`windows.split`), ogni finestra dopo la prima riceve in `previous_output` gli annunci già trovati, e alla fine i
doppioni si uniscono con `jobs.dedup`. Le pagine lette con il modello locale contano nel tetto per giro
(`limits.take_local_page`): oltre il tetto la fonte aspetta il giro dopo (`SourceDeferred`)."""

import hashlib
import logging
import re
import unicodedata
import uuid
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlsplit

from sqlmodel import Session

from searchjob.ai import runner
from searchjob.ai.providers.nuextract import is_nuextract
from searchjob.ai.runner import AllModelsFailed, run_role
from searchjob.jobs import limits
from searchjob.jobs.sources import windows
from searchjob.jobs.sources.base import RawJob, SourceDeferred, html_text
from searchjob.privacy import sanitize_external

log = logging.getLogger(__name__)

MAX_TEXT = 12_000  # modelli di chat (cloud o locali generici): come prima
MAX_TEXT_LOCAL = 3 * windows.WINDOW_CHARS  # NuExtract: al massimo 3 finestre (~3 min di GPU) per pagina
MAX_POSTINGS = 20  # come `maxItems` del ruolo: NuExtract non lo conosce e le finestre si sommano
PREVIOUS_DESCRIPTION = 300  # in `previous_output` la descrizione si accorcia: il contesto resta per la pagina
DEFERRED = "Tetto di pagine lette con il modello locale raggiunto: questa fonte si legge al prossimo giro"


def _fold(text: str | None) -> str:
    folded = unicodedata.normalize("NFD", (text or "").lower())
    return " ".join(re.sub(r"[^a-z0-9@.:/_-]+", " ", "".join(c for c in folded if not unicodedata.combining(c))).split())


def _present(value: str | None, page: str) -> bool:
    return bool(value) and _fold(value) in page


def _verified(items: list[dict[str, Any]], page: str, page_url: str, host: str) -> list[RawJob]:
    now, jobs = datetime.now(UTC), []
    for item in items:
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


def _unique(jobs: list[RawJob]) -> list[RawJob]:
    """Un annuncio letto in due finestre (a cavallo, o ripetuto da `previous_output`) resta uno: stessi criteri della
    deduplica tra fonti (`dedup.upsert_jobs`: chiavi in comune, poi `same_job`); i campi vuoti si completano e vince
    la descrizione più lunga."""
    from searchjob.jobs import (
        dedup,  # import ritardato: dedup → sources → questo modulo
    )
    from searchjob.jobs.sources import normalize

    def keys(job: RawJob) -> set[str]:
        return {k for k in (job.external_id, dedup.native_id(job.url), dedup.canonical_key(job.url)) if k}

    out: list[RawJob] = []
    for job in jobs:
        posting, own = normalize(job), keys(job)
        i = next((k for k, kept in enumerate(out) if own & keys(kept) or dedup.same_job(normalize(kept), posting)),
                 None)
        if i is None:
            out.append(job)
            continue
        kept = out[i]
        fill = {k: v for k, v in job.model_dump().items() if getattr(kept, k) in (None, "", [], {})}
        if len(job.description or "") > len(kept.description or ""):
            fill["description"] = job.description
        out[i] = kept.model_copy(update=fill)
    return out


def _previous(jobs: list[RawJob]) -> dict[str, Any]:
    """Annunci già trovati, nel formato del template (solo quelli verificati, descrizione accorciata)."""
    return {"postings": [{"title": j.title, "company": j.company, "location": j.location,
                          "description": (j.description or "")[:PREVIOUS_DESCRIPTION] or None, "url": j.url,
                          "apply_email": j.apply_email} for j in jobs]}


def extract_postings(session: Session, profile_id: uuid.UUID, html: str, page_url: str, *,
                     local_only: bool = False) -> list[RawJob]:
    """`local_only`: la pagina si legge solo con un modello sul PC (scelta per sito «Leggi con il modello locale»)."""
    text, _ = sanitize_external(html)
    from searchjob.jobs.contacts import strip_people

    text = strip_people(html_text(text) or "")  # i referenti non vanno all'AI
    first = runner.first_model(session, "estrattore", profile_id, local_only=local_only)
    if first is not None and first.local and not limits.take_local_page():
        raise SourceDeferred(DEFERRED)
    parts = windows.split(text[:MAX_TEXT_LOCAL]) if first and is_nuextract(first.model) else [text[:MAX_TEXT]]
    page = _fold(html)  # anche i link e gli indirizzi presenti solo negli attributi HTML
    host = (urlsplit(page_url).hostname or "").removeprefix("www.")
    jobs: list[RawJob] = []
    for index, part in enumerate(parts):
        payload: dict[str, Any] = {"url": page_url, "testo": part}
        if jobs:
            payload["previous_output"] = _previous(jobs)
        try:
            result = run_role("estrattore", payload, profile_id=profile_id, session=session, local_only=local_only)
        except AllModelsFailed:
            if not index:
                raise
            log.warning("Pagina lunga letta a metà: finestra %d di %d non riuscita", index + 1, len(parts))
            break  # gli annunci delle finestre lette restano; la pagina si rilegge intera al giro dopo
        jobs = _unique(jobs + _verified(result.get("postings") or [], page, page_url, host))
    return jobs[:MAX_POSTINGS]
