# Adattato da career-ops/providers/recruitee.mjs (MIT, © 2026 Santiago Fernández de Valderrama)
"""Recruitee: API pubblica `/api/offers/`. L'indirizzo email della casella di selezione non si legge mai."""

from datetime import UTC, datetime

import httpx

from searchjob.jobs.sources.ats.common import TIMEOUT, place
from searchjob.jobs.sources.base import RawJob, SearchQuery, html_text
from searchjob.jobs.sources.pay import annual_eur


def _iso(value: str | None) -> str | None:
    """«2026-11-01 09:00:00 UTC» → ISO 8601."""
    try:
        return datetime.strptime(value or "", "%Y-%m-%d %H:%M:%S UTC").replace(tzinfo=UTC).isoformat()
    except ValueError:
        return None


def fetch(tenant: str, _query: SearchQuery, client: httpx.Client) -> list[RawJob]:
    r = client.get(f"https://{tenant}.recruitee.com/api/offers/", timeout=TIMEOUT)
    r.raise_for_status()
    now = datetime.now(UTC)
    jobs = []
    for o in r.json().get("offers") or []:
        if not o.get("title") or o.get("status", "published") != "published":
            continue
        salary = o.get("salary") or {}
        low, high, unit = annual_eur(salary.get("min"), salary.get("max"), salary.get("currency"), salary.get("period"))
        text = " ".join(t for t in (html_text(o.get("description")), html_text(o.get("requirements"))) if t)
        jobs.append(RawJob(source_kind="ats", fetched_at=now, external_id=f"recruitee:{tenant}:{o['id']}" if o.get("id") else None,
                           title=o["title"].strip(), company=o.get("company_name") or None,
                           location=place(o.get("location") or place(o.get("city"), o.get("country")),
                                          remote=bool(o.get("remote"))),
                           contract=o.get("employment_type_code") or None, description=text or None,
                           url=o.get("careers_url"), apply_url=o.get("careers_apply_url") or o.get("careers_url"),
                           apply_channel="form", posted_at=_iso(o.get("published_at")),
                           salary_min=low, salary_max=high, salary_unit=unit, raw={"board": "recruitee"}))
    return jobs
