"""Aziende da OpenStreetMap con l'API Overpass (gratuita, senza chiave). Dati ODbL: va mostrata
l'attribuzione «© OpenStreetMap contributors»."""

from urllib.parse import urlsplit

import httpx

from searchjob.companies.models import CompanyCandidate
from searchjob.companies.sectors import Sector

URL = "https://overpass-api.de/api/interpreter"
ATTRIBUTION = "© OpenStreetMap contributors"
MAX_RESULTS = 150


def _query(sectors: list[Sector], lat: float, lon: float, radius_km: float) -> str:
    meters = int(radius_km * 1000)
    parts = []
    for s in sectors:
        for tag in s.osm:
            key, value = tag.split("=", 1)
            parts.append(f'nwr["{key}"="{value}"]["name"](around:{meters},{lat},{lon});')
    return f"[out:json][timeout:25];({''.join(parts)});out center tags {MAX_RESULTS};"


def _domain(url: str | None) -> str | None:
    if not url:
        return None
    host = urlsplit(url if "//" in url else f"https://{url}").hostname or ""
    return host.lower().removeprefix("www.") or None


def find(sectors: list[Sector], lat: float, lon: float, radius_km: float, client: httpx.Client) -> list[CompanyCandidate]:
    response = client.post(URL, data={"data": _query(sectors, lat, lon, radius_km)}, timeout=40)
    response.raise_for_status()
    out = []
    tag_sector = {tag: s.key for s in sectors for tag in s.osm}
    for el in response.json().get("elements", []):
        tags = el.get("tags") or {}
        if not tags.get("name"):
            continue
        center = el.get("center") or el
        street = " ".join(x for x in (tags.get("addr:street"), tags.get("addr:housenumber")) if x)
        sector = next((v for t, v in tag_sector.items() if tags.get(t.split("=")[0]) == t.split("=")[1]), None)
        out.append(CompanyCandidate(name=tags["name"], domain=_domain(tags.get("website") or tags.get("contact:website")),
                                    address=street or None, municipality=tags.get("addr:city"),
                                    lat=center.get("lat"), lon=center.get("lon"), sector=sector, found_by=["osm"]))
    return out
