"""Siti di selezione (ATS) pubblici: un modulo per piattaforma, un solo adattatore `ats`."""

from collections.abc import Callable

import httpx

from searchjob.core.errors import friendly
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
from searchjob.jobs.sources.base import RawJob, SearchQuery, expand_roles, matches_roles  # noqa: F401

VENDORS: dict[str, Callable[[str, SearchQuery, httpx.Client], list[RawJob]]] = {
    "greenhouse": greenhouse.fetch, "lever": lever.fetch, "workday": workday.fetch,
    "smartrecruiters": smartrecruiters.fetch, "personio": personio.fetch, "inrecruiting": inrecruiting.fetch,
}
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
            raise RuntimeError(f"{vendor}: lettura non riuscita: {friendly(exc)}") from None
        roles = expand_roles(query.roles)
        company = source.name or tenant.split(".")[0].split("/")[0].split(":")[-1]
        for job in jobs:
            job.company = job.company or company  # sito di selezione dell'azienda: l'azienda è nota
        return [j for j in jobs if matches_roles(j.title, roles)]
