"""Classificazione dei siti dell'elenco dell'utente (spec estrazione locale §3), senza AI e senza dati personali.

Per ogni sito: robots.txt e pagina con `manual.fetch_response` (ritmo per dominio di `jsonld.limiter`, regole di
`webpolicy`), poi `classify.classify_site`, la stessa interfaccia di «Trova fonti». Su una home senza dati strutturati
(siti generici come un quotidiano) si legge la sezione lavoro trovata tra i collegamenti della pagina stessa.
Esiti solo di `classify.Kind`; i motivi (anche di chi non si legge: indirizzo mancante, irraggiungibile, reindirizza a un altro
sito dell'elenco) vanno nel rapporto e in `motivo` dell'elenco, la sezione lavoro usata in `pagina`."""

import logging
import re
import urllib.robotparser
from collections.abc import Callable
from dataclasses import dataclass, replace
from urllib.parse import urljoin, urlsplit

import httpx

from searchjob.catalog import UserSite
from searchjob.jobs.classify import Classification, Kind, classify_site
from searchjob.jobs.limits import Limits
from searchjob.jobs.manual import (
    USER_AGENT,
    RobotsDisallowed,
    fetch_response,
    robots_for,
)
from searchjob.jobs.sources.agency_jsonld import agencies
from searchjob.jobs.sources.jsonld import extract_jobpostings
from searchjob.jobs.webpolicy import ForbiddenRedirect, host

log = logging.getLogger(__name__)
MAX_PAGE = 500_000  # come fetch_page
# Adattatori dedicati già presenti in `jobs/sources/` (valori di `SourceKind`); le agenzie si leggono da agencies.yaml
ADAPTERS = {"adzuna.it": "adzuna", "jooble.org": "jooble", "inpa.gov.it": "inpa", "gazzettaufficiale.it": "gu_concorsi",
            "remotive.com": "remotive", "weworkremotely.com": "weworkremotely", "indeed.com": "jobspy",
            "europa.eu": "eures"}
_NAME_NEEDED = {"europa.eu": "eures"}  # dominio condiviso: l'adattatore vale solo per il sito con questo nome
_LINK = re.compile(r"<a\b[^>]*?href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", re.I | re.S)
_TAG = re.compile(r"<[^>]+>")
_JOB = re.compile(r"\b(?:lavoro|lavora con noi|offerte|careers?|carriere|jobs?|concorsi|bandi|posizioni aperte|"
                   r"tirocini|stage)\b", re.I)  # «lavoro», non «lavori» (cantieri nelle notizie)
# notizie e dettagli (date, id, percorsi lunghi, titoli come slug): non sono sezioni
_ARTICLE = re.compile(r"\d{4,}|(?:/[^/]+){4,}|[^/-]+(?:-[^/-]+){4,}")
Robots = dict[str, urllib.robotparser.RobotFileParser]


@dataclass(frozen=True)
class SurveyRow:
    site: UserSite
    kind: Kind | None
    reason: str
    adapter: str | None = None
    postings: int | None = None  # annunci JSON-LD letti nella prova (solo dove il metodo li dà senza AI)
    page: str | None = None  # pagina classificata
    section: str | None = None  # sezione lavoro letta al posto della home (diventa `pagina` nell'elenco)


def make_client() -> httpx.Client:
    return httpx.Client(timeout=15, headers={"User-Agent": USER_AGENT})


def site_url(address: str) -> str:
    return address if "://" in address else f"https://{address}/"


def _same_site(url: str, base: str) -> bool:
    name, root = host(url), host(base)
    return bool(root) and (name == root or name.endswith("." + root))


def dedicated_adapter(site: UserSite, final_url: str | None = None) -> str | None:
    """Adattatore di `jobs/sources/` che legge già questo sito, se c'è."""
    if not site.address:
        return None
    table = dict(ADAPTERS)
    for cfg in agencies().values():
        if cfg.get("sitemap") and not cfg.get("solo_email"):
            table[host(cfg["sitemap"])] = "agency"
    for url in filter(None, (site_url(site.address), final_url)):
        for domain, kind in table.items():
            if _same_site(url, f"https://{domain}/"):
                needed = _NAME_NEEDED.get(domain)
                return kind if needed is None or needed in site.name.lower() else None
    return None


def job_section(html: str, url: str) -> str | None:
    """Collegamento alla sezione lavoro dello stesso sito (testo o percorso con parole del lavoro), il migliore."""
    best: tuple[int, str] | None = None
    for href, inner in _LINK.findall(html or ""):
        try:
            link = urljoin(url, href.strip())
            parts = urlsplit(link)
            if (parts.scheme not in ("http", "https") or not _same_site(link, url)
                    or link.rstrip("/") == url.rstrip("/") or _ARTICLE.search(parts.path)):
                continue
        except ValueError:  # indirizzo scritto male nella pagina (es. «http://[x»): si salta il collegamento
            continue
        text = " ".join(_TAG.sub(" ", inner).split())
        path = re.sub(r"[/_\-.]+", " ", f"{parts.hostname} {parts.path}")
        score = 2 * bool(_JOB.search(text)) + bool(_JOB.search(path))
        if score and (best is None or score > best[0]):
            best = (score, link)
    return best[1] if best else None


@dataclass
class _Read:
    classification: Classification | None
    html: str = ""
    final: str = ""
    problem: str = ""
    fetched: bool = False  # pagina scaricata davvero


def _read(url: str, client: httpx.Client, lim: Limits, cache: Robots) -> _Read:
    first = classify_site(url, "", None, lim)
    if first.kind in ("vietato", "solo_email"):
        return _Read(first, final=url)  # portali vietati: nessuna richiesta
    fallback = first if first.kind == "jsonld_ats" else None  # piattaforma nota: si riconosce dall'indirizzo
    try:
        # robots.txt e ritmo per dominio anche dopo ogni redirect: li controlla fetch_response
        response = fetch_response(url, client, cache, respect_robots=lim.respect_robots, lim=lim)
        final = str(response.url)
        # già letto da fetch_response (nessuna richiesta in più), con la stessa regola per l'host di un redirect
        robots = robots_for(final, client, cache, redirected=urlsplit(final).netloc != urlsplit(url).netloc)
    except RobotsDisallowed as exc:
        return _Read(classify_site(exc.url, "", robots_for(exc.url, client, cache), lim), final=exc.url)
    except ForbiddenRedirect as exc:
        return _Read(Classification("vietato", str(exc)), final=url)
    except PermissionError as exc:  # troppi reindirizzamenti, rete privata: non letto, con il motivo
        return _Read(fallback, final=url, problem=f"non letto: {exc}")
    except httpx.HTTPStatusError as exc:
        return _Read(fallback, final=url, problem=f"risponde HTTP {exc.response.status_code}")
    except httpx.TimeoutException:
        return _Read(fallback, final=url, problem="irraggiungibile (tempo scaduto)")
    except (httpx.HTTPError, OSError):
        return _Read(fallback, final=url, problem="irraggiungibile (connessione non riuscita)")
    except ValueError:  # risposta oltre il tetto o indirizzo non valido
        return _Read(fallback, final=url, problem="irraggiungibile (risposta non leggibile)")
    html = response.text[:MAX_PAGE]
    return _Read(classify_site(final, html, robots, lim), html, final, fetched=True)


def _moved_to(final: str, site: UserSite, others: list[UserSite]) -> UserSite | None:
    if not site.address or host(final) == host(site_url(site.address)):
        return None
    return next((o for o in others if o.address and o.id != site.id and o.address != site.address
                 and _same_site(final, site_url(o.address))), None)


def survey_site(site: UserSite, client: httpx.Client, others: list[UserSite], lim: Limits | None = None,
                cache: Robots | None = None) -> SurveyRow:
    lim, cache = lim or Limits(), cache if cache is not None else {}
    if not site.address:
        return SurveyRow(site, None, "indirizzo mancante")
    home = site_url(site.address)
    read = _read(home, client, lim, cache)
    if read.problem.startswith("irraggiungibile") and not urlsplit(home).netloc.startswith("www."):
        # molti siti rispondono solo su www.<dominio>: stesso dominio, nessun indirizzo indovinato
        read = _read(home.replace("://", "://www.", 1), client, lim, cache)
    adapter = dedicated_adapter(site, read.final)
    if (moved := _moved_to(read.final, site, others)) is not None:
        return SurveyRow(site, None, f"reindirizza a {moved.name} ({moved.address})", adapter)
    page, note, used_section = read.final, "", None
    c = read.classification
    if c is not None and c.kind == "layout" and (section := job_section(read.html, read.final)):
        tried = _read(section, client, lim, cache)
        if tried.fetched and tried.classification is not None:  # sezione vietata o giù: resta l'esito della home
            read, page, note = tried, tried.final, f" (letta la sezione lavoro {urlsplit(tried.final).path})"
            c, used_section = tried.classification, tried.final
    if c is None:
        return SurveyRow(site, None, read.problem, adapter)
    postings = len(extract_jobpostings(read.html, page)) if c.kind == "jsonld_ats" and read.html else None
    return SurveyRow(site, c.kind, c.reason + note, adapter, postings, page, used_section)


def survey(sites: list[UserSite], client: httpx.Client, lim: Limits | None = None,
           progress: Callable[[SurveyRow], None] | None = None) -> list[SurveyRow]:
    """Un sito dopo l'altro; un sito che non risponde non ferma gli altri."""
    cache: Robots = {}
    rows = []
    for site in sites:
        try:
            row = survey_site(site, client, sites, lim, cache)
        except Exception:  # noqa: BLE001 — l'errore di un sito resta su quel sito, il giro continua
            log.warning("Classificazione di %s non riuscita", site.id, exc_info=True)  # il dettaglio solo nel log
            row = SurveyRow(site, None, "errore imprevisto nella classificazione")
        rows.append(row)
        if progress:
            progress(row)
    return rows


def apply_outcomes(sites: list[UserSite], rows: list[SurveyRow], day: str) -> list[UserSite]:
    """Esito, giorno, motivo (lo stesso del rapporto) e sezione lavoro usata, se non è la home."""
    found = {r.site.id: r for r in rows}
    return [replace(s, outcome=found[s.id].kind, checked_on=day, page=found[s.id].section,
                    reason=found[s.id].reason or None) if s.id in found else s for s in sites]


def _cell(value: object) -> str:
    return "—" if value is None or value == "" else str(value).replace("|", "/").replace("\n", " ")


def report(rows: list[SurveyRow], day: str) -> str:
    counts: dict[str, int] = {}
    for r in rows:
        counts[r.kind or "non letto"] = counts.get(r.kind or "non letto", 0) + 1
    summary = ", ".join(f"{k} {n}" for k, n in sorted(counts.items(), key=lambda kv: -kv[1])) or "nessun sito"
    lines = [f"# Classificazione delle fonti dell'elenco ({day})", "",
             "Generato da `scripts/classifica_fonti.py` (spec `2026-12-03-estrazione-locale-design.md` §3), senza AI.",
             "Esiti di `jobs.classify.Kind`; «—» = sito non letto (il motivo dice perché). «Annunci» = offerte JSON-LD",
             "lette nella prova, solo per `jsonld_ats`. Nessun sito è stato attivato: si sceglie nella pagina Fonti.",
             "", f"Totale {len(rows)}: {summary}.", "",
             "| Sito | Indirizzo | Esito | Motivo | Adattatore | Annunci |", "|---|---|---|---|---|---|"]
    lines += [f"| {_cell(r.site.name)} | {_cell(r.site.address)} | {_cell(r.kind)} | {_cell(r.reason)} | "
              f"{_cell(r.adapter)} | {_cell(r.postings)} |" for r in rows]
    return "\n".join(lines) + "\n"
