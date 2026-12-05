"""«Trova aziende» (spec Candidature spontanee §2.1): settori dai ruoli, ricerca nel raggio, deduplica.
Se una fonte non risponde si continua con le altre e si avvisa."""

from dataclasses import dataclass, field
from typing import Any

import httpx
from sqlmodel import Session

from searchjob import monitor
from searchjob.companies.dedup import dedup
from searchjob.companies.finders import osm, places
from searchjob.companies.finders import websearch as web_finder
from searchjob.companies.models import CompanyCandidate
from searchjob.companies.sectors import sector as get_sector
from searchjob.companies.sectors import sectors_for
from searchjob.jobs.geo import find_comune
from searchjob.monitor import CompaniesEvent
from searchjob.profiles import Preferences, Sheet

DEFAULT_RADIUS = 15


class MissingInput(ValueError):
    """Profilo senza ruoli o senza zona: servono un settore e un comune."""


@dataclass
class FindCompaniesResult:
    candidates: list[CompanyCandidate]
    warnings: list[str] = field(default_factory=list)
    attribution: str = osm.ATTRIBUTION


def find_companies(session: Session, profile: Any, radius_km: float | None = None, *, sector: str | None = None,
                   comune: str | None = None, client: httpx.Client | None = None) -> FindCompaniesResult:
    """Nel monitor solo quante aziende e l'esito: mai nomi, comune o testo degli avvisi."""
    with monitor.track(CompaniesEvent) as row:
        result = _find_companies(session, profile, radius_km, sector=sector, comune=comune, client=client)
        row.update(found=len(result.candidates), outcome="parziale" if result.warnings else "ok")
    return result


def _find_companies(session: Session, profile: Any, radius_km: float | None, *, sector: str | None,
                    comune: str | None, client: httpx.Client | None) -> FindCompaniesResult:
    prefs = Preferences.model_validate(profile.preferences or {})
    chosen = [s for s in [get_sector(sector)] if s] if sector else sectors_for(profile)
    town = comune or prefs.zone or Sheet.model_validate(profile.sheet or {}).basics.location.city
    if not chosen or not town:
        raise MissingInput("Per cercare le aziende indica un settore e un comune")
    radius = radius_km or prefs.radius_km or DEFAULT_RADIUS
    client = client or httpx.Client(timeout=40, headers={"User-Agent": "SearchJob"})
    found: list[CompanyCandidate] = []
    warnings: list[str] = []
    if (place := find_comune(town)) is None:
        warnings.append(f"Comune «{town}» non trovato: OpenStreetMap non usato")
    else:
        try:
            found += osm.find(chosen, place["lat"], place["lon"], radius, client)
        except (httpx.HTTPError, ValueError):
            warnings.append("OpenStreetMap non risponde: riprova più tardi")
    try:
        found += web_finder.find(chosen, town)
    except Exception:  # noqa: BLE001 - la ricerca web non deve fermare le altre fonti
        warnings.append("Ricerca web non disponibile")
    if key := places.api_key():
        try:
            found += places.find(session, chosen, town, client, key)
        except places.QuotaExhausted:
            warnings.append("Quota gratuita di Google Places esaurita: riprende il mese prossimo")
        except (httpx.HTTPError, ValueError):
            warnings.append("Google Places non risponde")
    merged = []
    for cand in dedup(found):
        if cand.found_by == ["places"]:
            cand.name = ""  # contenuto di Places: non si conserva, resta il place_id
        if cand.name or cand.place_id:
            merged.append(cand)
    return FindCompaniesResult(merged, warnings)
