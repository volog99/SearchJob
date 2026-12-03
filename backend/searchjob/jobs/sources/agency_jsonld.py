"""Adattatore `agency`: agenzie per il lavoro da sitemap e JSON-LD (spec Fonti pubbliche §3).

Prima di scaricare una pagina si scartano i percorsi vietati (anche quelli con `*` di robots.txt) e gli
annunci il cui indirizzo non contiene la mansione cercata. Ritmo moderato con il limitatore esistente;
al massimo 15 pagine nuove per agenzia a ogni ricerca."""

import re
from fnmatch import fnmatch
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx
import yaml

from searchjob.jobs.manual import fetch_page
from searchjob.jobs.models import Source
from searchjob.jobs.sources import jsonld
from searchjob.jobs.sources.base import RawJob, SearchQuery, expand_roles, matches_roles

DATA = Path(__file__).parents[1] / "data" / "agencies.yaml"
MAX_PER_AGENCY = 15
KEEP_SEEN = 5_000


@lru_cache(maxsize=1)
def agencies() -> dict[str, Any]:
    return yaml.safe_load(DATA.read_text(encoding="utf-8"))


def forbidden(url: str, patterns: list[str]) -> bool:
    parts = urlsplit(url)
    target = parts.path + (f"?{parts.query}" if parts.query else "")
    return any(fnmatch(target, p) or (not any(c in p for c in "*?") and target.startswith(p)) for p in patterns)


def _slug_words(url: str) -> str:
    return re.sub(r"[-_/]+", " ", urlsplit(url).path)


def _candidates(cfg: dict[str, Any], client: httpx.Client, roles: list[str], seen: set[str]) -> list[str]:
    locs = jsonld._sitemap_locs(cfg["sitemap"], client, child=cfg.get("sottomappe"), strict=True)
    out = [u for u in locs if re.search(cfg["annunci"], urlsplit(u).path) and not forbidden(u, cfg.get("vietati", []))
           and u not in seen and matches_roles(_slug_words(u), roles)]
    return out[:MAX_PER_AGENCY]


class AgencyAdapter:
    kind = "agency"

    def fetch(self, source: Source, query: SearchQuery, *, client: httpx.Client) -> list[RawJob]:
        data = agencies()
        names = source.config.get("agenzie") or [k for k, v in data.items() if not v.get("solo_email")]
        roles = expand_roles(query.roles)
        seen = list(source.config.get("visti") or [])
        known, robots = set(seen), {}
        jobs: list[RawJob] = []
        tried, down = 0, list[httpx.TransportError]()
        for name in names:
            cfg = data.get(name) or {}
            if not cfg.get("sitemap") or cfg.get("solo_email"):
                continue
            tried += 1
            try:
                candidates = _candidates(cfg, client, roles, known)
            except httpx.TransportError as exc:
                down.append(exc)  # un'agenzia irraggiungibile non ferma le altre
                continue
            for url in candidates:
                try:
                    page = fetch_page(url, client, robots)
                except (httpx.HTTPError, PermissionError):
                    continue
                for job in jsonld.extract_jobpostings(page, url):
                    job.source_kind = self.kind
                    job.company = job.company or cfg["nome"]
                    jobs.append(job)
                seen.append(url)
                known.add(url)
        if down and len(down) == tried:
            raise down[0]  # nessuna agenzia raggiungibile (rete giù): la fonte va in errore, non «0 annunci»
        source.config = {**source.config, "visti": seen[-KEEP_SEEN:]}
        return jobs
