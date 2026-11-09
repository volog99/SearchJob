"""Siti di selezione (ATS) pubblici: un modulo per piattaforma, un solo adattatore `ats`."""

import re
import unicodedata
from collections.abc import Callable

import httpx

from searchjob.jobs.esco import synonyms
from searchjob.jobs.models import Source
from searchjob.jobs.sources.ats import (
    greenhouse,
    inrecruiting,
    lever,
    personio,
    smartrecruiters,
    workday,
)
from searchjob.jobs.sources.ats.detect import detect_ats
from searchjob.jobs.sources.base import RawJob, SearchQuery

VENDORS: dict[str, Callable[[str, SearchQuery, httpx.Client], list[RawJob]]] = {
    "greenhouse": greenhouse.fetch, "lever": lever.fetch, "workday": workday.fetch,
    "smartrecruiters": smartrecruiters.fetch, "personio": personio.fetch, "inrecruiting": inrecruiting.fetch,
}
STEM = 5


def _stems(text: str | None) -> set[str]:
    folded = unicodedata.normalize("NFD", (text or "").lower())
    words = re.findall(r"[a-z0-9]+", "".join(c for c in folded if not unicodedata.combining(c)))
    return {w[:STEM] for w in words if len(w) >= 4}


def matches_roles(title: str | None, roles: list[str]) -> bool:
    """Filtro locale sul titolo: senza ruoli passa tutto; altrimenti serve una parola in comune."""
    if not roles:
        return True
    title_stems = _stems(title)
    return any(_stems(role) & title_stems for role in roles)


def expand_roles(roles: list[str]) -> list[str]:
    """Ruoli più i sinonimi ESCO (se l'indice è installato)."""
    return list(dict.fromkeys([*roles, *(s for r in roles for s in synonyms(r))]))


class AtsAdapter:
    kind = "ats"

    def fetch(self, source: Source, query: SearchQuery, *, client: httpx.Client) -> list[RawJob]:
        vendor, tenant = source.config.get("vendor"), source.config.get("tenant")
        if not (vendor and tenant):
            detected = detect_ats(source.config.get("url"))
            if detected is None:
                raise ValueError("Piattaforma di selezione non riconosciuta per questo indirizzo")
            vendor, tenant = detected
        try:
            jobs = VENDORS[vendor](tenant, query, client)
        except (httpx.HTTPError, ValueError, KeyError, PermissionError) as exc:
            raise RuntimeError(f"{vendor}: lettura non riuscita ({type(exc).__name__})") from None
        roles = expand_roles(query.roles)
        company = source.name or tenant.split(".")[0].split("/")[0].split(":")[-1]
        for job in jobs:
            job.company = job.company or company  # sito di selezione dell'azienda: l'azienda è nota
        return [j for j in jobs if matches_roles(j.title, roles)]
