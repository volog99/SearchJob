"""EURES (T10, spec connettori §2.2): annunci dei centri per l'impiego italiani e degli altri paesi UE, dall'API
pubblica del portale (senza chiave). Si filtra per URI ESCO della mansione quando i file ESCO ci sono, altrimenti
per parola chiave; per paese e regione (NUTS-2, il livello più fine che l'API accetta: errori.md 460), poi per
provincia qui. Una richiesta ogni 10 s (Crawl-delay di europa.eu) entro un tetto di tempo; alla visita dopo solo
le novità. Escono solo parole chiave e codici, mai dati della persona. Schema delle richieste da
rorar/EURES-API-Documentation (MIT, non ufficiale); riuso consentito citando la fonte: «via EURES»."""

import re
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx
import yaml  # type: ignore[import-untyped]  # senza stub tra le dipendenze: il codice nuovo resta pulito per mypy

from searchjob.core.errors import friendly
from searchjob.jobs import esco, geo
from searchjob.jobs.models import Source
from searchjob.jobs.sources import jsonld, url_place
from searchjob.jobs.sources.base import RawJob, SearchQuery, SourcePaused, html_text

API = "https://europa.eu/eures/api/jv-searchengine/public/jv-search/search"
DETAIL = "https://europa.eu/eures/portal/jv-se/jv-details/{}?lang=it"
NUTS_FILE = Path(__file__).resolve().parents[1] / "data" / "nuts3_it.yaml"
PACE_S = 10.0  # Crawl-delay di https://europa.eu/robots.txt
BUDGET_S = 60.0
PER_PAGE = 50  # massimo accettato dall'API
MAX_PAGES = 2  # per ricerca: le più recenti bastano, il resto arriva con le visite dopo
MAX_ROLES = 5
_ID = re.compile(r"^[A-Za-z0-9+/=_-]{1,200}$")
_COUNTRY = re.compile(r"^[a-z]{2}$")
_PERIODS = ((1, "LAST_DAY"), (3, "LAST_THREE_DAYS"), (7, "LAST_WEEK"), (30, "LAST_MONTH"))
_SCHEDULE = {"fulltime": "Tempo pieno", "parttime": "Part-time", "flextime": "Orario flessibile"}
_CONTRACT = {"apprenticeship": "Apprendistato", "contract": "Collaborazione", "contracttohire": "Tempo determinato",
             "directhire": "Tempo indeterminato", "internship": "Tirocinio", "oncall": "A chiamata",
             "recruitmentreserve": "Riserva di assunzione", "seasonal": "Stagionale", "selfemployed": "Autonomo",
             "temporary": "Tempo determinato", "temporarytohire": "Tempo determinato", "volunteer": "Volontariato"}
_COUNTRIES = {"AT": "Austria", "BE": "Belgio", "BG": "Bulgaria", "CH": "Svizzera", "CY": "Cipro", "CZ": "Cechia",
              "DE": "Germania", "DK": "Danimarca", "EE": "Estonia", "ES": "Spagna", "FI": "Finlandia",
              "FR": "Francia", "GR": "Grecia", "HR": "Croazia", "HU": "Ungheria", "IE": "Irlanda", "IS": "Islanda",
              "IT": "Italia", "LI": "Liechtenstein", "LT": "Lituania", "LU": "Lussemburgo", "LV": "Lettonia",
              "MT": "Malta", "NL": "Paesi Bassi", "NO": "Norvegia", "PL": "Polonia", "PT": "Portogallo",
              "RO": "Romania", "SE": "Svezia", "SI": "Slovenia", "SK": "Slovacchia"}


@lru_cache
def provinces() -> dict[str, tuple[str, str]]:
    """Codice NUTS-3 → (provincia, sigla), dalla tabella ISTAT in `jobs/data/nuts3_it.yaml`."""
    data = yaml.safe_load(NUTS_FILE.read_text(encoding="utf-8")) or {}
    return {str(code): (str(name), str(sigla)) for code, (name, sigla) in data.items()}


def request_body(uris: list[str], keywords: list[str], locations: list[str], period: str | None,
                 page: int = 1) -> dict[str, Any]:
    """Corpo della ricerca: solo parole chiave e codici (mestiere ESCO, luogo, periodo)."""
    return {"resultsPerPage": PER_PAGE, "page": page, "sortSearch": "MOST_RECENT",
            "keywords": [{"keyword": k, "specificSearchCode": "EVERYWHERE"} for k in keywords],
            "publicationPeriod": period, "occupationUris": uris, "skillUris": [], "requiredExperienceCodes": [],
            "positionScheduleCodes": [], "sectorCodes": [], "educationAndQualificationLevelCodes": [],
            "positionOfferingCodes": [], "locationCodes": locations, "euresFlagCodes": [], "otherBenefitsCodes": [],
            "requiredLanguages": [], "minNumberPost": None, "sessionId": "searchjob", "requestLanguage": "it"}


def filters_key(query: SearchQuery, countries: list[str]) -> str:
    """Firma dei filtri: «solo novità» vale solo se la ricerca è la stessa della visita prima."""
    def words(values: list[str]) -> str:
        return ",".join(sorted({v.strip().lower() for v in values if v.strip()}))
    zone = (query.zone or "").strip().lower()
    return f"{words(query.roles)}|{words(query.keywords)}|{zone}|{query.radius_km or ''}|{','.join(countries)}"


def _countries(config: dict[str, Any]) -> list[str]:
    wanted = config.get("paesi") or ["it"]
    found = [c.strip().lower() for c in wanted if isinstance(c, str) and _COUNTRY.match(c.strip().lower())]
    return list(dict.fromkeys(found)) or ["it"]


def _nearby(query: SearchQuery) -> set[str] | None:
    """Sigle delle province con almeno un comune nel raggio; None senza zona o raggio validi."""
    start = url_place.origin(query.zone, query.radius_km)
    if not start or not query.radius_km:
        return None
    return {c["p"] for c in geo.comuni() if geo.km_between(start, c) <= query.radius_km}


def _locations(countries: list[str], nearby: set[str] | None) -> list[str]:
    codes: list[str] = []
    for country in countries:
        if country == "it" and nearby is not None:
            regions = {code[:4].lower() for code, (_, sigla) in provinces().items() if sigla in nearby}
            codes += [*sorted(regions), "it-NS"]  # it-NS: annunci italiani senza regione
        else:
            codes.append(country)
    return codes


def _searches(query: SearchQuery) -> list[tuple[list[str], list[str]]]:
    """(URI ESCO, parole chiave) per ogni richiesta: gli URI insieme (l'API li unisce in OR), i ruoli senza URI uno
    per volta; senza ruoli una sola ricerca con le parole chiave (anche nessuna)."""
    roles = list(dict.fromkeys(r.strip() for r in query.roles if r.strip()))[:MAX_ROLES]
    uris: list[str] = []
    plain: list[str] = []
    for role in roles:
        uri = esco.occupation_uri(role)
        if uri:
            uris.append(uri)
        else:
            plain.append(role)
    searches: list[tuple[list[str], list[str]]] = [(list(dict.fromkeys(uris)), [])] if uris else []
    searches += [([], [role]) for role in plain]
    return searches or [([], [k.strip() for k in query.keywords if k.strip()])]


def _period(config: dict[str, Any], key: str) -> str | None:
    visit = config.get("ultima_visita")
    if not isinstance(visit, dict) or visit.get("filtri") != key:
        return None
    try:
        when = datetime.fromisoformat(str(visit.get("data")))
    except ValueError:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=UTC)
    days = (datetime.now(UTC) - when).total_seconds() / 86400
    return next((period for limit, period in _PERIODS if days <= limit), None)


def _places(item: dict[str, Any]) -> list[tuple[str, str | None]]:
    places = item.get("locationMap")
    if not isinstance(places, dict):
        return []
    found: list[tuple[str, str | None]] = []
    for country, codes in places.items():
        for code in codes if isinstance(codes, list) and codes else [None]:
            found.append((str(country).upper(), code if isinstance(code, str) and code else None))
    return found


def _wanted(places: list[tuple[str, str | None]], nearby: set[str] | None) -> bool:
    """Nel raggio se una sede è in una provincia vicina, o all'estero, o senza provincia (non si scarta al buio)."""
    if nearby is None or not places:
        return True
    table = provinces()
    return any(country != "IT" or code not in table or table[code][1] in nearby for country, code in places)


def _place_label(places: list[tuple[str, str | None]]) -> str | None:
    table = provinces()
    for country, code in places:
        if country == "IT" and code in table:
            name, sigla = table[code]
            return f"{name} ({sigla})"
    if not places:
        return None
    return _COUNTRIES.get(places[0][0], places[0][0])


def _day(millis: Any) -> str | None:
    """Giorno UTC da millisecondi dall'epoca; valori strani (enormi, negativi, testo) → nessuna data."""
    if not isinstance(millis, int | float) or isinstance(millis, bool) or millis <= 0:
        return None
    try:
        return datetime.fromtimestamp(millis / 1000, UTC).date().isoformat()
    except (ValueError, OverflowError, OSError):
        return None


def _job(item: Any, nearby: set[str] | None, now: datetime) -> RawJob | None:
    if not isinstance(item, dict):
        return None
    vid, title = item.get("id"), html_text(item.get("title")) if isinstance(item.get("title"), str) else None
    if not isinstance(vid, str) or not _ID.match(vid) or not title:
        return None
    places = _places(item)
    if not _wanted(places, nearby):
        return None
    employer = item["employer"] if isinstance(item.get("employer"), dict) else {}
    name = employer.get("name")
    codes = item.get("positionScheduleCodes")
    schedules = [s for s in codes if isinstance(s, str) and s in _SCHEDULE] if isinstance(codes, list) else []
    offering = item.get("positionOfferingCode")
    categories = item.get("jobCategoriesCodes") or []
    return RawJob(
        source_kind="eures", external_id=f"eures:{vid}", fetched_at=now, title=title,
        company=html_text(name) if isinstance(name, str) else None, location=_place_label(places),
        url=DETAIL.format(quote(vid, safe="")), posted_at=_day(item.get("creationDate")),
        description=html_text(item.get("description")) if isinstance(item.get("description"), str) else None,
        schedule=_SCHEDULE[schedules[0]] if schedules else None,
        contract=_CONTRACT.get(offering) if isinstance(offering, str) else None,
        raw={"board": "eures", "attribution": "via EURES", "posti": item.get("numberOfPosts"),
             "esco": [c for c in categories if isinstance(c, str) and "/esco/occupation/" in c]})


def _page(client: httpx.Client, body: dict[str, Any]) -> tuple[list[Any], int]:
    """Una pagina di risultati; `SourcePaused` se la risposta non ha più la forma attesa."""
    response = client.post(API, json=body, timeout=60)
    if response.status_code == 429 or response.status_code >= 500:
        raise httpx.HTTPStatusError(f"codice {response.status_code}", request=response.request, response=response)
    if response.status_code >= 400:
        raise SourcePaused(f"EURES ha cambiato il formato delle ricerche (codice {response.status_code}).")
    try:
        data = response.json()
    except ValueError:
        data = None
    if not isinstance(data, dict) or not isinstance(data.get("jvs"), list) or not isinstance(
            data.get("numberRecords"), int):
        raise SourcePaused("EURES ha cambiato il formato delle risposte: la fonte va aggiornata.")
    return data["jvs"], data["numberRecords"]


class EuresAdapter:
    kind = "eures"

    def fetch(self, source: Source, query: SearchQuery, *, client: httpx.Client) -> list[RawJob]:
        countries = _countries(source.config or {})
        key = filters_key(query, countries)
        period, nearby = _period(source.config or {}, key), _nearby(query)
        locations = _locations(countries, nearby)
        started = datetime.now(UTC)
        jsonld.limiter.slow_down(API, PACE_S)
        deadline = jsonld.limiter.clock() + BUDGET_S
        jobs: dict[str, RawJob] = {}
        complete, out_of_time = True, False
        for uris, keywords in _searches(query):
            for page in range(1, MAX_PAGES + 1):
                if not jsonld.limiter.fits(API, deadline):
                    complete, out_of_time = False, True
                    break
                jsonld.limiter.wait(API)
                try:
                    items, total = _page(client, request_body(uris, keywords, locations, period, page))
                except (httpx.TransportError, httpx.HTTPStatusError) as exc:
                    if not jobs:
                        raise RuntimeError(f"EURES non risponde: {friendly(exc)}") from exc
                    return list(jobs.values())  # quel che è arrivato resta; la visita non avanza
                read = [job for item in items if (job := _job(item, nearby, started))]
                if items and not read and not any(_readable(item) for item in items):
                    raise SourcePaused("EURES ha cambiato il formato degli annunci: la fonte va aggiornata.")
                for job in read:
                    jobs.setdefault(job.external_id or "", job)
                if page * PER_PAGE >= total or len(items) < PER_PAGE:
                    break
                if page == MAX_PAGES:
                    complete = False
            if out_of_time:
                break
        if complete:
            source.config = {**(source.config or {}), "ultima_visita": {"data": started.isoformat(), "filtri": key}}
        return list(jobs.values())


def _readable(item: Any) -> bool:
    """L'annuncio ha id e titolo validi (scartato magari solo perché fuori dal raggio)."""
    return isinstance(item, dict) and isinstance(item.get("id"), str) and bool(_ID.match(item["id"])) and bool(
        html_text(item.get("title")) if isinstance(item.get("title"), str) else None)
