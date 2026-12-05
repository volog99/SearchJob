"""Oggetti JSON che sembrano annunci e i loro campi (spec Fonti intelligenti §2, metodo 2).

Un oggetto è un annuncio solo con un titolo plausibile, un link o un id **e** un indizio d'annuncio: un campo da
annuncio (azienda, luogo, contratto…), un link con parole del lavoro nel percorso o di un ATS, oppure
`@type: JobPosting` (errore 635: la lista dei fornitori di un banner dei cookie era diventata 717 annunci; articoli,
categorie dei cookie e slide hanno anche loro titolo e link). Modulo quasi foglia, importa solo `domains`: lo usano
`endpoint_probe`, `embedded_json` e la fonte `public_endpoint` (errore 636, import circolare)."""

import re
from typing import Any
from urllib.parse import urlsplit

from searchjob.jobs.domains import is_ats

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
JOB_ID_KEYS = ("jobId", "job_id", "jobID", "requisitionId", "postingId")
ID_KEYS = ("id", *JOB_ID_KEYS, "uuid", "slug", "reference", "objectID")
# campi da annuncio: senza uno di questi (o un link da annuncio) un elenco con titolo e id non è di annunci, anche se
# ha una descrizione o una data (i servizi dei banner dei cookie e gli articoli le hanno)
JOB_HINT_KEYS = (*FIELDS["company"], *FIELDS["location"], *JOB_ID_KEYS, "datePosted", "publishedAt", "published_at",
                 "hiringOrganization", "jobLocation", "employmentType", "salary", "baseSalary", "contratto")
_JOB_PATH = re.compile(r"job|lavor|career|carrier|offert|posizion|position|annunc|vacanc|stellen|empleo|emploi|"
                       r"recruit|candidat|opening|concors|band[oi]|selezion|assunz|opportunit|"
                       r"(?:^|/)j(?:/|$)", re.I)  # /j/123: indirizzi corti degli annunci (Workable & co.)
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


def _has_id(item: dict[str, Any]) -> bool:
    """Un id vero: testo o numero non vuoto (`True` non è un id)."""
    return any(isinstance(v := item.get(k), (str, int)) and not isinstance(v, bool) and str(v).strip()
               for k in ID_KEYS)


def _job_url(url: str) -> bool:
    """Link d'annuncio: parole del lavoro nel percorso (/lavoro/, /jobs/, /offerte/…) o bacheca di un ATS."""
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    return bool(_JOB_PATH.search(parts.path)) or (bool(parts.hostname) and is_ats(url))


def looks_like_job(item: Any) -> bool:
    """Titolo plausibile, link o id, e un indizio d'annuncio (campo da annuncio o link da annuncio); `@type:
    JobPosting` basta col titolo."""
    if not isinstance(item, dict):
        return False
    if not _plausible(first(item, STRONG_TITLE_KEYS) or first(item, ("name",))):
        return False
    kind = item.get("@type")
    if "JobPosting" in (kind if isinstance(kind, list) else [kind]):
        return True
    url = first(item, FIELDS["url"])
    if not (url or _has_id(item)):
        return False
    return any(item.get(k) not in (None, "", [], {}) for k in JOB_HINT_KEYS) or bool(url and _job_url(url))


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
