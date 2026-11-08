# Adattato da career-ops/providers/workday.mjs e job-ops/career-boards/workday/src/workday-url-to-cxs.ts
from datetime import UTC, datetime

import httpx

from searchjob.jobs.sources.base import RawJob, SearchQuery, search_terms

PAGE = 20
MAX_PAGES = 10


def fetch(tenant: str, query: SearchQuery, client: httpx.Client) -> list[RawJob]:
    host_part, _, site = tenant.partition("/")
    name = host_part.split(".")[0]
    base = f"https://{host_part}.myworkdayjobs.com"
    now = datetime.now(UTC)
    jobs: list[RawJob] = []
    for term in search_terms(query):
        for page in range(MAX_PAGES):
            body = {"appliedFacets": {}, "limit": PAGE, "offset": page * PAGE, "searchText": term}
            r = client.post(f"{base}/wday/cxs/{name}/{site}/jobs", json=body, timeout=30)
            r.raise_for_status()
            postings = r.json().get("jobPostings") or []
            for j in postings:
                url = f"{base}/{site}{j.get('externalPath', '')}"
                jobs.append(RawJob(source_kind="ats", fetched_at=now, title=j.get("title"),
                                   location=j.get("locationsText"), url=url, apply_url=url,
                                   apply_channel="form", raw={"board": "workday"}))
            if len(postings) < PAGE:
                break
    return jobs
