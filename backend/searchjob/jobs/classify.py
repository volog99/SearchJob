# Adattato da ats-scrapers 0.3.0 (MIT): ats_scrapers/resolve.py (piattaforma dall'indirizzo, offline)
# e ats_scrapers/scrapers/_slug.py (slug sicuro: non può cambiare l'host della richiesta).
"""Classificazione dei siti senza AI (spec Fonti intelligenti §3.1, punto 3)."""

import re
import urllib.robotparser
from dataclasses import dataclass
from typing import Any, Literal
from urllib.parse import urljoin, urlsplit

from searchjob.jobs.limits import Limits, api_catalog, blocked_portals
from searchjob.jobs.sources.ats.detect import detect_ats, embedded_ats
from searchjob.jobs.sources.jsonld import extract_jobpostings
from searchjob.jobs.webpolicy import host, never_read

Kind = Literal["api_ufficiale", "endpoint_pubblico", "jsonld_ats", "layout", "solo_email", "vietato"]
USER_AGENT = "SearchJob"

# piattaforme del catalogo riconoscibili dall'indirizzo: host fisso con lo slug nel percorso…
_PATH_HOSTS = {"jobs.ashbyhq.com": "ashby", "apply.workable.com": "workable"}
# …oppure slug come sottodominio
_SUBDOMAINS = {".recruitee.com": "recruitee", ".teamtailor.com": "teamtailor", ".bamboohr.com": "bamboohr",
               ".career.softgarden.de": "softgarden"}
_HOST_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", re.I)
_HREF = re.compile(r'href=["\']([^"\']+)["\'][^>]*>([^<]*)', re.I)
_DEV_LINK = re.compile(r"\b(?:api|developers?|sviluppatori)\b", re.I)
_JSON_CALL = re.compile(r'(?:fetch|axios\.get|\$\.getJSON)\(\s*["\']([^"\']+)["\']', re.I)
_JOB_WORDS = re.compile(r"jobs?|offert|annunc|posizion|careers?|lavor|vacanc", re.I)


@dataclass(frozen=True)
class Classification:
    kind: Kind
    reason: str
    api: dict[str, Any] | None = None
    guide: str | None = None


def catalog_api(url: str) -> dict[str, str] | None:
    """Piattaforma del catalogo API e slug dall'indirizzo; None se lo slug non è un'etichetta DNS sicura."""
    parts = urlsplit(url)
    name = (parts.hostname or "").lower()
    vendor = _PATH_HOSTS.get(name)
    slug = next((s for s in parts.path.split("/") if s), "") if vendor else ""
    if vendor is None:
        for suffix, candidate in _SUBDOMAINS.items():
            if name.endswith(suffix):
                vendor, slug = candidate, name.removesuffix(suffix)
                break
    if vendor is None or not _HOST_LABEL.fullmatch(slug):
        return None
    return {"vendor": vendor, "slug": slug, "url": api_catalog()[vendor]["url"].format(slug=slug)}


def _listed_guide(url: str) -> str | None:
    name = host(url)
    for portal in blocked_portals()["lista"]:
        if any(name == d or name.endswith("." + d) for d in (portal["dominio"], *portal.get("altri", []))):
            return f"{portal['nome']}: {portal['avviso_email']}"
    return None


def _links(html: str, base: str) -> list[tuple[str, str]]:
    out = []
    for href, text in _HREF.findall(html or ""):
        try:
            link = urljoin(base, href)
            urlsplit(link).hostname  # noqa: B018 — un indirizzo scritto male («http://[x») solleva qui
        except ValueError:
            continue  # collegamento rotto nella pagina: si salta, la classificazione continua
        out.append((link, text.strip()))
    return out


def classify_site(url: str, html: str, robots: urllib.robotparser.RobotFileParser | None,
                  lim: Limits | None = None) -> Classification:
    lim = lim or Limits()
    guide = _listed_guide(url) if lim.blocked_list else None
    if guide:
        return Classification("solo_email", "Il portale vieta la lettura automatica nei termini d'uso", guide=guide)
    if never_read(url, lim):
        return Classification("vietato", "Sito che SearchJob non legge (rete privata, portale vietato o aggregatore)")
    if lim.respect_robots and robots is not None and not robots.can_fetch(USER_AGENT, url):
        return Classification("solo_email", "robots.txt vieta la lettura automatica: si usano gli avvisi email")
    if detect_ats(url) or extract_jobpostings(html, url):
        return Classification("jsonld_ats", "Annunci strutturati (JSON-LD) o piattaforma di selezione nota")
    if widget := embedded_ats(html, url):  # iframe, script o configurazione del widget di un ATS (spec js-formati §5)
        return Classification("jsonld_ats", "Widget di una piattaforma di selezione nota nella pagina",
                              api={"url": widget[2]})
    links = _links(html, url)
    for candidate in [url, *(href for href, _ in links)]:
        if found := catalog_api(candidate):
            return Classification("endpoint_pubblico", f"API pubblica di {found['vendor']}", api=found)
        if candidate != url and detect_ats(candidate):
            return Classification("jsonld_ats", "Collegamento a una piattaforma di selezione nota",
                                  api={"url": candidate})
    for call in _JSON_CALL.findall(html or ""):
        if _JOB_WORDS.search(call):
            return Classification("endpoint_pubblico", "Dati degli annunci caricati dalla pagina in JSON",
                                  api={"url": urljoin(url, call)})
    for href, text in links:
        if _DEV_LINK.search(text) or re.search(r"//(?:api|developers?)\.", href):
            return Classification("api_ufficiale", "Il sito offre un'API per sviluppatori", api={"url": href})
    return Classification("layout", "Nessun dato strutturato: serve imparare il layout della pagina")
