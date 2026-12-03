"""BambooHR: elenco JSON della pagina carriere pubblica (`<azienda>.bamboohr.com/careers/list`).
Non è un'API documentata: se cambia, la fonte va in errore con un messaggio chiaro. L'elenco non ha la
descrizione; il link porta alla pagina dell'annuncio. Un'azienda inesistente risponde con un rinvio (errore)."""

from datetime import UTC, datetime

import httpx

from searchjob.jobs.sources.ats.common import TIMEOUT, place
from searchjob.jobs.sources.base import RawJob, SearchQuery


def fetch(tenant: str, _query: SearchQuery, client: httpx.Client) -> list[RawJob]:
    r = client.get(f"https://{tenant}.bamboohr.com/careers/list", timeout=TIMEOUT, follow_redirects=False)
    r.raise_for_status()
    if r.status_code != 200:
        raise ValueError("BambooHR: azienda non trovata")
    now = datetime.now(UTC)
    jobs = []
    for j in r.json().get("result") or []:
        if not j.get("jobOpeningName") or not j.get("id"):
            continue
        loc, ats = j.get("location") or {}, j.get("atsLocation") or {}
        link = f"https://{tenant}.bamboohr.com/careers/{j['id']}"
        jobs.append(RawJob(source_kind="ats", fetched_at=now, external_id=f"bamboohr:{tenant}:{j['id']}",
                           title=j["jobOpeningName"].strip(),
                           location=place(loc.get("city") or ats.get("city"), loc.get("state") or ats.get("state"),
                                          ats.get("country"), remote=bool(j.get("isRemote"))),
                           contract=j.get("employmentStatusLabel") or None, url=link, apply_url=link,
                           apply_channel="form", raw={"board": "bamboohr"}))
    return jobs
