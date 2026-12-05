"""Oggetti JSON che sembrano annunci e i loro campi (spec Fonti intelligenti §2, metodo 2).

Un oggetto è un annuncio solo con un titolo plausibile **e** un link o un id (errore 635: la lista dei fornitori di
un banner dei cookie, con `name`, era diventata 717 annunci). Modulo foglia, senza import dagli altri moduli di
`jobs/`: lo usano `endpoint_probe`, `embedded_json` e la fonte `public_endpoint` (errore 636, import circolare)."""

import re
from typing import Any

STRONG_TITLE_KEYS = ("title", "titolo", "jobTitle", "job_title", "position")
TITLE_KEYS = (*STRONG_TITLE_KEYS, "name")
FIELDS = {
    "title": TITLE_KEYS,
    "url": ("url", "link", "absolute_url", "jobUrl", "applyUrl", "permalink"),
    "company": ("company", "companyName", "company_name", "azienda", "employer"),
    "location": ("location", "city", "sede", "locationName", "luogo"),
    "posted_at": ("published_at", "publishedAt", "datePosted", "date", "created_at", "createdAt"),
    "description": ("description", "descrizione", "summary", "body"),
}
ID_KEYS = ("id", "jobId", "job_id", "jobID", "uuid", "slug", "reference", "requisitionId", "postingId", "objectID")
# con `name` come titolo serve anche uno di questi: un elenco di nomi con id (fornitori, categorie) non è di annunci,
# anche se ha una descrizione o una data (i servizi dei banner dei cookie le hanno)
JOB_HINT_KEYS = (*FIELDS["company"], *FIELDS["location"], "datePosted", "publishedAt", "published_at",
                 "hiringOrganization", "jobLocation", "employmentType", "salary", "baseSalary", "contratto")
SAMPLE = 5  # oggetti della lista guardati per decidere se è una lista di annunci
TITLE_MAX = 200
_LETTER = re.compile(r"[^\W\d_]")


def first(item: dict[str, Any], keys: tuple[str, ...]) -> str | None:
    """Primo valore non vuoto tra le chiavi (da un oggetto si prende `name` o `city`)."""
    for key in keys:
        value = item.get(key)
        if isinstance(value, dict):
            value = value.get("name") or value.get("city")
        if isinstance(value, (str, int, float)) and str(value).strip():
            return str(value).strip()
    return None


def _plausible(title: str | None) -> bool:
    return (bool(title) and len(title or "") <= TITLE_MAX and bool(_LETTER.search(title or ""))
            and not (title or "").lower().startswith(("http://", "https://", "www.")))


def looks_like_job(item: Any) -> bool:
    """Titolo plausibile e link o id (o `@type: JobPosting`); con il solo `name` serve anche un campo da annuncio."""
    if not isinstance(item, dict):
        return False
    strong = first(item, STRONG_TITLE_KEYS)
    title = strong or first(item, ("name",))
    if not _plausible(title):
        return False
    if item.get("@type") == "JobPosting":
        return True
    if not (first(item, FIELDS["url"]) or first(item, ID_KEYS)):
        return False
    return bool(strong) or any(item.get(k) not in (None, "", [], {}) for k in JOB_HINT_KEYS)


def job_list(data: Any, depth: int = 0) -> list[dict[str, Any]]:
    """Prima lista di annunci, cercata in profondità: la maggioranza del campione sembra un annuncio, e della lista
    si tengono solo gli oggetti che lo sembrano."""
    if depth > 4:
        return []
    if isinstance(data, list) and data and all(isinstance(i, dict) for i in data[:SAMPLE]):
        sample = data[:SAMPLE]
        if 2 * sum(looks_like_job(i) for i in sample) > len(sample):
            return [i for i in data if looks_like_job(i)]
    children = data.values() if isinstance(data, dict) else data if isinstance(data, list) else []
    for child in children:
        if isinstance(child, (dict, list)) and (found := job_list(child, depth + 1)):
            return found
    return []
