"""Google Places (New), Text Search con field mask Pro (`places.id,places.displayName`): telefono e sito
farebbero scattare lo SKU Enterprise. I termini vietano di conservare i contenuti: si tiene solo il
`place_id`; il nome serve solo per la deduplica in memoria. Quota mensile sotto la soglia gratuita."""

import httpx

from searchjob.companies.models import CompanyCandidate
from searchjob.companies.sectors import Sector
from searchjob.core import keys
from searchjob.core.vault import VaultLocked
from searchjob.settings import places_quota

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


def find(sectors: list[Sector], comune: str, client: httpx.Client, key: str) -> list[CompanyCandidate]:
    out: list[CompanyCandidate] = []
    for sector in sectors:
        for kind in sector.places:
            if not places_quota.take(_key_id):  # conta prima di partire, sul contatore condiviso
                raise QuotaExhausted
            response = client.post(URL, json={"textQuery": f"{kind.replace('_', ' ')} {comune}",
                                              "includedType": kind, "languageCode": "it"},
                                   headers={"X-Goog-Api-Key": key, "X-Goog-FieldMask": FIELD_MASK}, timeout=20)
            response.raise_for_status()
            for place in response.json().get("places", []):
                # displayName solo in memoria (deduplica); dopo la deduplica resta il place_id
                out.append(CompanyCandidate(name=(place.get("displayName") or {}).get("text", ""),
                                            place_id=place.get("id"), sector=sector.key, found_by=["places"]))
    return out


class QuotaExhausted(Exception):
    """Quota gratuita del mese esaurita: Places sospeso fino al mese successivo."""
