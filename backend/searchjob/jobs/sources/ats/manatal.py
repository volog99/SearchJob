"""Manatal: Career Page API pubblica (`api.manatal.com/open/v3/career-page/<azienda>/jobs/`), senza chiave.
Le pagine si seguono col campo `next`, al più `MAX_PAGES` per giro."""

from datetime import UTC, datetime

import httpx

from searchjob.jobs.sources.ats.common import TIMEOUT, place
from searchjob.jobs.sources.base import RawJob, SearchQuery, html_text

MAX_PAGES = 5


def fetch(tenant: str, _query: SearchQuery, client: httpx.Client) -> list[RawJob]:
    url: str | None = f"https://api.manatal.com/open/v3/career-page/{tenant}/jobs/"
    now = datetime.now(UTC)
    jobs: list[RawJob] = []
    for _ in range(MAX_PAGES):
        if not url:
            break
        r = client.get(url, timeout=TIMEOUT)
        r.raise_for_status()
        data = r.json()
        for j in data.get("results") or []:
            if not j.get("position_name"):
                continue
            link = f"https://www.careers-page.com/{tenant}/job/{j['hash']}" if j.get("hash") else None
            jobs.append(RawJob(source_kind="ats", fetched_at=now,
                               external_id=f"manatal:{tenant}:{j['id']}" if j.get("id") else None,
                               title=j["position_name"].strip(), company=j.get("organization_name") or None,
                               location=place(j.get("location_display") or place(j.get("city"), j.get("country")),
                                              remote=bool(j.get("is_remote"))),
                               contract=j.get("contract_details") or None, description=html_text(j.get("description")),
                               url=link, apply_url=link, apply_channel="form", raw={"board": "manatal"}))
        nxt = data.get("next")
        url = nxt if isinstance(nxt, str) and nxt.startswith("https://") and ".manatal.com/" in nxt else None
    return jobs
