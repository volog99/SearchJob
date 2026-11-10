"""Google Places (New), Text Search con field mask Pro (`places.id,places.displayName`): telefono e sito
farebbero scattare lo SKU Enterprise. I termini vietano di conservare i contenuti: si tiene solo il
`place_id`; il nome serve solo per la deduplica in memoria. Quota mensile sotto la soglia gratuita."""

from datetime import UTC, datetime

import httpx
from sqlmodel import Session

from searchjob.companies.models import CompanyCandidate
from searchjob.companies.sectors import Sector
from searchjob.core import keys
from searchjob.core.vault import VaultLocked
from searchjob.settings.service import get_settings, update_settings

URL = "https://places.googleapis.com/v1/places:searchText"
FIELD_MASK = "places.id,places.displayName"


_key_id: str | None = None  # chiave in uso, per contare le richieste del mese (§6.5)


def api_key() -> str | None:
    global _key_id
    try:
        found = keys.get_key("google_places")
        _key_id = found["_id"] if found else None
        return found["api_key"] if found else None
    except VaultLocked:
        return None


def this_month() -> str:
    return datetime.now(UTC).strftime("%Y-%m")


def quota_left(session: Session) -> int:
    cfg = get_settings(session)
    usage = cfg.places_usage or {}
    used = usage.get("richieste", 0) if usage.get("mese") == this_month() else 0
    return max(0, cfg.places_monthly_cap - used)


def _count(session: Session, n: int) -> None:
    usage = get_settings(session).places_usage or {}
    used = usage.get("richieste", 0) if usage.get("mese") == this_month() else 0
    update_settings(session, {"places_usage": {"mese": this_month(), "richieste": used + n}})
    keys.record_use(_key_id, n)


def find(session: Session, sectors: list[Sector], comune: str, client: httpx.Client,
         key: str) -> list[CompanyCandidate]:
    out: list[CompanyCandidate] = []
    for sector in sectors:
        for kind in sector.places:
            if quota_left(session) <= 0:
                raise QuotaExhausted
            response = client.post(URL, json={"textQuery": f"{kind.replace('_', ' ')} {comune}",
                                              "includedType": kind, "languageCode": "it"},
                                   headers={"X-Goog-Api-Key": key, "X-Goog-FieldMask": FIELD_MASK}, timeout=20)
            _count(session, 1)
            response.raise_for_status()
            for place in response.json().get("places", []):
                # displayName solo in memoria (deduplica); dopo la deduplica resta il place_id
                out.append(CompanyCandidate(name=(place.get("displayName") or {}).get("text", ""),
                                            place_id=place.get("id"), sector=sector.key, found_by=["places"]))
    return out


class QuotaExhausted(Exception):
    """Quota gratuita del mese esaurita: Places sospeso fino al mese successivo."""
