"""Adattatore `agency`: agenzie per il lavoro da sitemap e JSON-LD (spec Fonti pubbliche §3, spec connettori §2.2).

Prima di scaricare una pagina si scartano i percorsi vietati da robots.txt (anche con `*`) solo se l'utente ha acceso
«Rispetto di robots.txt» (di serie è informazione, decisione del capo del 06/12/2026), poi gli annunci il
cui indirizzo non contiene la mansione cercata e quelli il cui luogo nell'indirizzo è troppo lontano. Si leggono solo
le novità: `lastmod` (in UTC) dalla data dell'ultima visita con gli stessi filtri, le più recenti per prime. Ritmo del
limitatore esistente, allungato dal Crawl-delay di robots.txt o del catalogo; al massimo 15 pagine nuove per agenzia a
ogni ricerca, meno se le richieste (robots.txt, sitemap, pagine, attese comprese) non stanno in CRAWL_BUDGET_S (agenzia
saltata, con avviso nel log, se non ci stanno nemmeno la sitemap e una pagina). La data della visita avanza solo quando
non resta nulla da leggere, sottomappe comprese (quelle con lastmod precedente alla visita contano come lette). Caso
noto: più di 20 sottomappe nuove a ogni giro tengono ferma la data, senza perdere annunci (errori.md 414)."""

import logging
import re
import urllib.robotparser
from datetime import UTC, datetime
from fnmatch import fnmatch
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx
import yaml

from searchjob.jobs.manual import (
    USER_AGENT,
    DeadlineReached,
    fetch_page,
    respects_robots,
    robots_for,
)
from searchjob.jobs.models import Source
from searchjob.jobs.sources import jsonld, url_place
from searchjob.jobs.sources.base import RawJob, SearchQuery, expand_roles, matches_roles

DATA = Path(__file__).parents[1] / "data" / "agencies.yaml"
MAX_PER_AGENCY = 15
KEEP_SEEN = 5_000
CRAWL_BUDGET_S = 60  # tempo massimo per agenzia a ogni ricerca (scadenza sull'orologio del limitatore)

log = logging.getLogger(__name__)
Robots = dict[str, urllib.robotparser.RobotFileParser]


@lru_cache(maxsize=1)
def agencies() -> dict[str, Any]:
    return yaml.safe_load(DATA.read_text(encoding="utf-8"))


def forbidden(url: str, patterns: list[str]) -> bool:
    parts = urlsplit(url)
    target = parts.path + (f"?{parts.query}" if parts.query else "")
    return any(fnmatch(target, p) or (not any(c in p for c in "*?") and target.startswith(p)) for p in patterns)


def _slug_words(url: str) -> str:
    return re.sub(r"[-_/]+", " ", urlsplit(url).path)


def filters_key(query: SearchQuery) -> str:
    """Firma dei filtri che scelgono le pagine da scaricare: la data dell'ultima visita vale solo con gli stessi, perché
    le pagine scartate per mansione o zona non finiscono in `visti` e con filtri nuovi vanno rilette."""
    roles = ",".join(sorted({r.strip().lower() for r in query.roles if r.strip()}))
    return f"{roles}|{(query.zone or '').strip().lower()}|{query.radius_km or ''}"


def _crawl_delay(cfg: dict[str, Any], client: httpx.Client, robots: Robots) -> float:
    """Il più lungo tra il Crawl-delay di robots.txt (per il nostro user agent) e quello del catalogo."""
    from_robots = robots_for(cfg["sitemap"], client, robots).crawl_delay(USER_AGENT)
    return max(float(from_robots or 0), float(cfg.get("crawl_delay") or 0))


def _candidates(cfg: dict[str, Any], entries: list[tuple[str, str | None]], query: SearchQuery, roles: list[str],
                seen: set[str], since: str | None) -> list[str]:
    start = url_place.origin(query.zone, query.radius_km)
    blocked = cfg.get("vietati", []) if respects_robots() else []
    fresh = [(u, mod) for u, mod in entries
             if re.search(cfg["annunci"], urlsplit(u).path) and not forbidden(u, blocked)
             and u not in seen and (not since or not mod or jsonld.utc_day(mod) >= since)
             and matches_roles(_slug_words(u), roles) and not url_place.too_far(u, cfg, start, query.radius_km)]
    fresh.sort(key=lambda e: jsonld.utc_stamp(e[1]) if e[1] else "", reverse=True)  # recenti prima; senza data in fondo
    return [u for u, _ in fresh]


class AgencyAdapter:
    kind = "agency"

    def fetch(self, source: Source, query: SearchQuery, *, client: httpx.Client) -> list[RawJob]:
        data = agencies()
        names = source.config.get("agenzie") or [k for k, v in data.items() if not v.get("solo_email")]
        roles = expand_roles(query.roles)
        seen = list(source.config.get("visti") or [])
        visits = dict(source.config.get("ultime_visite") or {})
        known: set[str] = set(seen)
        robots: Robots = {}
        jobs: list[RawJob] = []
        tried, down = 0, list[httpx.TransportError]()
        today = datetime.now(UTC).date().isoformat()
        key = filters_key(query)
        for name in names:
            cfg = data.get(name) or {}
            if not cfg.get("sitemap") or cfg.get("solo_email"):
                continue
            last = visits.get(name)
            since = last.get("data") if isinstance(last, dict) and last.get("filtri") == key else None
            # Scadenza per agenzia sull'orologio del limitatore: ogni richiesta (robots.txt, sitemap, pagine) parte
            # solo se, attesa compresa, ci sta; il limitatore ricorda anche le richieste dei giri precedenti.
            deadline = jsonld.limiter.clock() + CRAWL_BUDGET_S
            try:
                delay = _crawl_delay(cfg, client, robots)
                pace = max(delay, jsonld.limiter.interval)
                if 2 * pace > CRAWL_BUDGET_S:  # non ci stanno nemmeno la sitemap e una pagina
                    log.warning("%s saltata in questo giro: Crawl-delay di %g s, più del budget di %g s per agenzia",
                                cfg.get("nome", name), delay, CRAWL_BUDGET_S)
                    continue  # non conta tra le agenzie provate: con la rete giù l'errore deve emergere
                tried += 1
                if delay > jsonld.limiter.interval:
                    jsonld.limiter.slow_down(cfg["sitemap"], delay)
                read = jsonld.read_sitemap(cfg["sitemap"], client, cfg.get("sottomappe"), strict=True, since=since,
                                           deadline=deadline - pace)  # resta il tempo per almeno una pagina
                candidates = _candidates(cfg, read.entries, query, roles, known, since)
            except httpx.TransportError as exc:
                down.append(exc)  # un'agenzia irraggiungibile non ferma le altre
                continue
            except PermissionError:
                continue  # sito non leggibile in automatico (rete privata, portale escluso)
            except Exception:  # dati del sito inattesi: si salta solo questa agenzia
                log.warning("%s saltata in questo giro: errore nella lettura della sitemap", cfg.get("nome", name),
                            exc_info=True)
                continue
            complete = read.complete and len(candidates) <= MAX_PER_AGENCY
            for url in candidates[:MAX_PER_AGENCY]:
                if not jsonld.limiter.fits(url, deadline):
                    complete = False  # tempo finito: le altre al prossimo giro
                    break
                try:
                    page = fetch_page(url, client, robots, deadline=deadline)
                except DeadlineReached:
                    complete = False  # un redirect verso un altro host non ci sta più: al prossimo giro
                    break
                except PermissionError:
                    continue  # vietata (robots.txt se l'utente lo rispetta, portale escluso): non cambierà
                except httpx.HTTPStatusError as exc:
                    if exc.response.status_code in (404, 410):  # annuncio tolto: letto, non si riprova
                        seen.append(url)
                        known.add(url)
                    else:
                        complete = False  # pagina rotta: si riprova, la data della visita resta indietro
                    continue
                except httpx.HTTPError:
                    complete = False
                    continue
                for job in jsonld.extract_jobpostings(page, url):
                    job.source_kind = self.kind
                    job.company = job.company or cfg["nome"]
                    jobs.append(job)
                seen.append(url)
                known.add(url)
            if complete:
                visits[name] = {"data": today, "filtri": key}
        if down and len(down) == tried:
            raise down[0]  # nessuna agenzia raggiungibile (rete giù): la fonte va in errore, non «0 annunci»
        source.config = {**source.config, "visti": seen[-KEEP_SEEN:], **({"ultime_visite": visits} if visits else {})}
        return jobs
