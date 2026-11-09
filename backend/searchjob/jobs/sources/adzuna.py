# Adattato da JobRadar/jobradar/sources/aggregators.py (AdzunaSource)
"""API Adzuna per l'Italia. Chiavi nella cassaforte: `api:adzuna_id` e `api:adzuna_key`
(compatibile con il vecchio `api:adzuna` = "app_id:app_key")."""

from datetime import UTC, datetime
from typing import Any

import httpx

from searchjob.core.vault import vault
from searchjob.jobs.models import Source
from searchjob.jobs.sources.base import (
    RawJob,
    SearchQuery,
    SourceNeedsSetup,
    html_text,
    search_terms,
)

URL = "https://api.adzuna.com/v1/api/jobs/it/search/1"


def _job(item: dict[str, Any], now: datetime) -> RawJob:
    predicted = str(item.get("salary_is_predicted", "0")) == "1"  # stima di Adzuna: non è un dato dell'annuncio
    contract = ", ".join(c for c in (item.get("contract_type"), item.get("contract_time")) if c) or None
    return RawJob(source_kind="adzuna", fetched_at=now, external_id=f"adzuna:{item['id']}" if item.get("id") else None,
                  title=html_text(item.get("title")),
                  company=(item.get("company") or {}).get("display_name") or None,
                  location=(item.get("location") or {}).get("display_name") or None,
                  description=html_text(item.get("description")), url=item.get("redirect_url"),
                  salary_min=None if predicted else item.get("salary_min"),
                  salary_max=None if predicted else item.get("salary_max"),
                  salary_unit=None if predicted or item.get("salary_min") is None else "ral",
                  contract=contract, posted_at=item.get("created"), raw={"board": "adzuna"})


def adzuna_keys() -> tuple[str, str]:
    app_id, app_key = vault.get_secret("api:adzuna_id") or "", vault.get_secret("api:adzuna_key") or ""
    if not (app_id or app_key):
        app_id, _, app_key = (vault.get_secret("api:adzuna") or "").partition(":")
    return app_id, app_key


class AdzunaAdapter:
    kind = "adzuna"

    def fetch(self, source: Source, query: SearchQuery, *, client: httpx.Client) -> list[RawJob]:
        app_id, app_key = adzuna_keys()
        if not (app_id and app_key):
            raise SourceNeedsSetup("Adzuna: inserisci la chiave API gratuita (app_id e app_key) in Annunci → Fonti → «Chiavi API delle fonti»")
        now = datetime.now(UTC)
        jobs: list[RawJob] = []
        for term in search_terms(query):
            params: dict[str, Any] = {"app_id": app_id, "app_key": app_key, "results_per_page": 50,
                                      "max_days_old": 30, "sort_by": "date", "content-type": "application/json"}
            if term:
                params["what"] = term
            if query.zone:
                params["where"] = query.zone
                if query.radius_km:
                    params["distance"] = query.radius_km
            try:
                response = client.get(URL, params=params, timeout=30)
                response.raise_for_status()
            except httpx.HTTPError as exc:
                raise RuntimeError(f"Adzuna non risponde ({type(exc).__name__})") from None
            jobs.extend(_job(item, now) for item in response.json().get("results", []))
        return jobs
