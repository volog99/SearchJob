# Adattato da career-ops/providers/smartrecruiters.mjs
# Nota (T11, verificato il 03/12/2026): il robots.txt di api.smartrecruiters.com permette /v1/companies/ solo a
# LinkedInBot e vieta tutto agli altri. La Posting API resta quella pubblica e documentata per le pagine carriere:
# si legge solo la pagina di un'azienda aggiunta a mano da chi usa l'app, mai in giro su altri tenant.
from datetime import UTC, datetime

import httpx

from searchjob.jobs.sources.base import RawJob, SearchQuery

PAGE = 100
MAX_PAGES = 20


def fetch(tenant: str, _query: SearchQuery, client: httpx.Client) -> list[RawJob]:
    now = datetime.now(UTC)
    jobs: list[RawJob] = []
    for page in range(MAX_PAGES):
        r = client.get(f"https://api.smartrecruiters.com/v1/companies/{tenant}/postings",
                       params={"limit": PAGE, "offset": page * PAGE, "status": "PUBLIC"}, timeout=30)
        r.raise_for_status()
        content = r.json().get("content") or []
        for j in content:
            loc = j.get("location") or {}
            url = f"https://jobs.smartrecruiters.com/{tenant}/{j.get('id')}"
            jobs.append(RawJob(source_kind="ats", fetched_at=now, external_id=f"smartrecruiters:{j['id']}" if j.get("id") else None,
                               title=j.get("name"), company=(j.get("company") or {}).get("name"),
                               location=", ".join(p for p in (loc.get("city"), loc.get("region")) if p) or None,
                               contract=(j.get("typeOfEmployment") or {}).get("label"), url=url, apply_url=url,
                               apply_channel="form", posted_at=j.get("releasedDate"),
                               raw={"board": "smartrecruiters"}))
        if len(content) < PAGE:
            break
    return jobs
