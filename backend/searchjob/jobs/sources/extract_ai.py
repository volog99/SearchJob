"""Lettura con l'AI delle pagine di offerte senza dati strutturati, con controllo di fedeltà:
si tiene solo ciò che compare davvero nella pagina.

Con NuExtract (modello locale, spec estrazione locale §4) il testo può essere più lungo: oltre una finestra si spezza
(`windows.split`), ogni finestra dopo la prima riceve in `previous_output` gli annunci già trovati, e alla fine i
doppioni si uniscono con `jobs.dedup`. Le finestre vanno solo al modello sul PC (`local_models_only`, formato di
NuExtract): se nessun modello locale risponde si fa una sola chiamata con la catena normale. La lettura scelta per sito
(«Leggi con l'AI invece della ricetta») resta sui modelli del PC solo finché manca la scelta iniziale dell'Estrattore
(spec Provider AI liberi §6); le altre pagine usano la catena come prima. Le pagine lette davvero dal modello locale
contano nel tetto per giro (`jobs.limits`): oltre il tetto la fonte aspetta il giro dopo (`SourceDeferred`), e chi
scarica la pagina lo controlla prima con `local_turn`."""

import hashlib
import logging
import re
import unicodedata
import uuid
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urljoin, urlsplit

import httpx
from sqlmodel import Session

from searchjob.ai import runner
from searchjob.ai.runner import AllModelsFailed, run_role
from searchjob.jobs import limits
from searchjob.jobs.limits import Limits
from searchjob.jobs.sources import windows
from searchjob.jobs.sources.base import RawJob, SourceDeferred, html_text
from searchjob.privacy import Data, sanitize_external

log = logging.getLogger(__name__)

ROLE = "estrattore"
MAX_TEXT = 12_000  # modelli di chat (cloud o locali generici): come prima
# NuExtract: al massimo 3 finestre (~3 min di GPU) per pagina. Ogni finestra dopo la prima avanza almeno di
# WINDOW_CHARS - 2 * OVERLAP_CHARS (taglio su uno spazio più sovrapposizione): 72.800 caratteri
MAX_TEXT_LOCAL = windows.WINDOW_CHARS + 2 * (windows.WINDOW_CHARS - 2 * windows.OVERLAP_CHARS)
MAX_POSTINGS = 20  # come `maxItems` del ruolo: NuExtract non lo conosce e le finestre si sommano
PREVIOUS_DESCRIPTION = 300  # in `previous_output` la descrizione si accorcia: il contesto resta per la pagina
POSTER_MIN_TEXT = 400  # sotto questi caratteri di testo la pagina è «scarsa»: l'annuncio può essere una locandina
MAX_POSTERS = 3
MIN_POSTER_SIDE = 300  # pixel del lato lungo: sotto è un'icona, un logo o una miniatura
POSTER_DIGEST = "impronta_locandine"  # chiave della `Source.config`: pagina e mansioni dell'ultima lettura completa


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


def _stays_on_pc(session: Session, per_site: bool) -> bool:
    """Lettura scelta per sito e scelta iniziale dell'Estrattore ancora da fare: solo i modelli del PC."""
    return per_site and runner.still_local(session, ROLE)


def local_turn(session: Session, profile_id: uuid.UUID, *, per_site: bool = False) -> runner.FirstModel | None:
    """Prima di scaricare la pagina: il primo modello dell'Estrattore. Se è sul PC e il tetto del giro è pieno solleva
    `SourceDeferred` (la pagina non si scarica nemmeno). Lettura per sito senza la scelta iniziale e senza un modello
    sul PC: `AllModelsFailed` con il motivo, prima di scaricare."""
    if _stays_on_pc(session, per_site):
        first = runner.first_local_model(session, ROLE, profile_id)
        if first is None:
            raise AllModelsFailed([runner.choose_first(ROLE) if runner.first_model(session, ROLE, profile_id)
                                   else "Nessun provider AI collegato: aggiungine uno in Impostazioni"])
    else:
        first = runner.first_model(session, ROLE, profile_id, no_default_local=limits.local_off())
    if first is not None and first.local and not limits.local_room():
        raise SourceDeferred(limits.deferred_reason())
    return first


def _read_local(session: Session, profile_id: uuid.UUID, text: str, page: str, page_url: str, host: str,
                windowed: bool) -> list[RawJob]:
    """Lettura con i soli modelli sul PC; con NuExtract a finestre con `previous_output`."""
    parts = windows.split(text[:MAX_TEXT_LOCAL]) if windowed else [text[:MAX_TEXT]]
    jobs: list[RawJob] = []
    for index, part in enumerate(parts):
        payload: dict[str, Any] = {"url": page_url, "testo": part}
        if jobs:
            payload["previous_output"] = _previous(jobs)
        try:
            result = run_role(ROLE, payload, profile_id=profile_id, session=session, data=Data.PUBLIC_TEXT,
                              local_models_only=True)
        except AllModelsFailed:
            if not index:
                raise
            log.warning("Pagina lunga letta a metà: finestra %d di %d non riuscita", index + 1, len(parts))
            break  # gli annunci delle finestre lette restano; la pagina si rilegge intera al giro dopo
        jobs = _unique(jobs + _verified(result.get("postings") or [], page, page_url, host))
    return jobs


def _pixels(value: str | None) -> int | None:
    found = re.match(r"\s*(\d+)\s*(?:px)?\s*$", value or "")
    return int(found.group(1)) if found else None


def poster_urls(html: str, page_url: str) -> list[str]:
    """Al massimo `MAX_POSTERS` immagini che possono essere locandine: niente SVG, `data:`, né immagini dichiarate
    piccole (icone, loghi); `data-src` vale più di `src` (caricamento pigro)."""
    from parsel import Selector

    urls: list[str] = []
    for img in Selector(text=html or "<html></html>").css("img"):
        src = (img.attrib.get("data-src") or img.attrib.get("src") or "").strip()
        sizes = [_pixels(img.attrib.get(k)) for k in ("width", "height")]
        if not src or src.startswith("data:") or urlsplit(src).path.lower().endswith(".svg") \
                or any(s is not None and s < MIN_POSTER_SIDE for s in sizes):
            continue
        url = urljoin(page_url, src)
        if urlsplit(url).scheme in ("http", "https") and url not in urls:
            urls.append(url)
        if len(urls) == MAX_POSTERS:
            break
    return urls


def _poster_text(session: Session, profile_id: uuid.UUID, html: str, page_url: str, *,
                 client: httpx.Client | None = None, robots: dict[str, Any] | None = None,
                 lim: Limits | None = None, deadline: float | None = None,
                 failed: list[str] | None = None) -> str:
    """Testo delle locandine (OCR, o AI sul PC se l'OCR legge male) con le stesse regole della pagina della fonte:
    client, cache di robots.txt, limiti (portali esclusi, interruttore robots) e scadenza del giro.
    Un'immagine piccola o che non si scarica si salta (quelle non lette finiscono in `failed`)."""
    from searchjob.documents import document_text, is_large_image, scan_reader
    from searchjob.jobs import manual

    urls = poster_urls(html, page_url)
    if not urls:
        return ""
    read_scan = scan_reader(session, profile_id)
    cache: dict[str, Any] = robots if robots is not None else {}  # robots.txt letto una volta per host
    texts: list[str] = []
    own = client is None
    http = client or httpx.Client(timeout=20, headers={"User-Agent": manual.USER_AGENT})
    try:
        for url in urls:
            try:
                response = manual.fetch_response(url, http, cache, respect_robots=lim.respect_robots if lim else True,
                                                 lim=lim, deadline=deadline)
                data = response.content
                if not is_large_image(data, MIN_POSTER_SIDE):
                    continue
                text = document_text(data, response.headers.get("content-type", ""), url, read_scan)
            except Exception as exc:  # noqa: BLE001 - una locandina che non si legge non ferma la pagina
                log.info("Locandina %s non letta: %s", url, exc)
                if failed is not None:
                    failed.append(url)
                continue
            if text:
                texts.append(text)
    finally:
        if own:
            http.close()
    return "\n\n".join(texts)


def extract_postings(session: Session, profile_id: uuid.UUID, html: str, page_url: str, *,
                     per_site: bool = False, client: httpx.Client | None = None,
                     robots: dict[str, Any] | None = None, lim: Limits | None = None,
                     deadline: float | None = None, read_posters: bool = True,
                     poster_failures: list[str] | None = None) -> list[RawJob]:
    """`per_site`: lettura scelta per sito «Leggi con l'AI invece della ricetta»; senza la scelta iniziale
    dell'Estrattore solo con un modello sul PC, dopo con il provider scelto (e il ripiego normale).
    Con poco testo si leggono anche le locandine (`_poster_text`), con `client`, `robots`, `lim` e `deadline` della
    fonte; `read_posters=False` le salta (pagina uguale al giro prima, `source_postings`)."""
    text, _ = sanitize_external(html)
    from searchjob.jobs.contacts import strip_people

    text = strip_people(html_text(text) or "")  # i referenti non vanno all'AI
    stays = _stays_on_pc(session, per_site)
    first = local_turn(session, profile_id, per_site=per_site)
    page = _fold(html)  # anche i link e gli indirizzi presenti solo negli attributi HTML
    if read_posters and len(text) < POSTER_MIN_TEXT and (posters := _poster_text(
            session, profile_id, html, page_url, client=client, robots=robots, lim=lim, deadline=deadline,
            failed=poster_failures)):
        clean, _ = sanitize_external(posters)
        text = f"{text}\n\n{strip_people(clean)}".strip()  # ripulito come la pagina
        page = f"{page} {_fold(posters)}"  # un titolo letto solo nella locandina è verificabile
    host = (urlsplit(page_url).hostname or "").removeprefix("www.")
    if first is not None and first.local:
        try:
            jobs = _read_local(session, profile_id, text, page, page_url, host, first.nuextract)
        except AllModelsFailed:
            if stays:
                raise
            log.warning("Nessun modello sul PC ha letto la pagina: una sola lettura con la catena normale")
        else:
            limits.use_local_page()
            return jobs[:MAX_POSTINGS]
    result = run_role(ROLE, {"url": page_url, "testo": text[:MAX_TEXT]}, profile_id=profile_id,
                      session=session, data=Data.PUBLIC_TEXT, no_default_local=limits.local_off())
    return _unique(_verified(result.get("postings") or [], page, page_url, host))[:MAX_POSTINGS]


def poster_digest(html: str, page_url: str, roles: list[str]) -> str:
    """Impronta di ciò che decide le locandine lette: testo visibile della pagina, indirizzi delle immagini e mansioni
    cercate (gli annunci che non c'entravano non sono stati salvati: con mansioni nuove si rileggono)."""
    parts = [html_text(html) or "", *poster_urls(html, page_url), *sorted(r.lower() for r in roles)]
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()


def source_postings(session: Session, source: Any, html: str, page_url: str, roles: list[str],
                    **kwargs: Any) -> list[RawJob]:
    """`extract_postings` per una fonte: se pagina e mansioni sono quelle dell'ultima lettura completa (impronta in
    `Source.config`), le locandine non si rileggono (sono già lette e gli annunci salvati). L'impronta si salva solo
    dopo una lettura riuscita in cui nessuna locandina è fallita."""
    from searchjob.jobs.models import Source

    digest = poster_digest(html, page_url, roles)
    failed: list[str] = []
    jobs = extract_postings(session, source.profile_id, html, page_url,
                            read_posters=source.config.get(POSTER_DIGEST) != digest, poster_failures=failed, **kwargs)
    if not failed and source.config.get(POSTER_DIGEST) != digest:
        row = session.get(Source, source.id)
        if row is not None:
            row.config = {**row.config, POSTER_DIGEST: digest}
            session.add(row)
            session.commit()
        source.config = {**source.config, POSTER_DIGEST: digest}
    return jobs
