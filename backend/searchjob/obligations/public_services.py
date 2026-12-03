"""Servizi pubblici e avvisi normativi per chi cerca lavoro (T17, spec connettori e carriera §2.8).

Catalogo in `data/servizi.yaml` (link, fonte e data di verifica). Regione ed età sono facoltative: senza, si
mostra tutto. Informazioni generali, non consulenza: lo dice l'avvertenza che accompagna sempre la risposta.
"""

import re
import unicodedata
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml  # type: ignore[import-untyped]
from pydantic import BaseModel

CATALOG = Path(__file__).resolve().parent / "data" / "servizi.yaml"

_REGIONS = ["Abruzzo", "Basilicata", "Calabria", "Campania", "Emilia-Romagna", "Friuli-Venezia Giulia", "Lazio",
            "Liguria", "Lombardia", "Marche", "Molise", "Piemonte", "Puglia", "Sardegna", "Sicilia", "Toscana",
            "Trentino-Alto Adige", "Umbria", "Valle d'Aosta", "Veneto", "Provincia di Bolzano", "Provincia di Trento"]
_ALIASES = {"fvg": "Friuli-Venezia Giulia", "friuli": "Friuli-Venezia Giulia", "vda": "Valle d'Aosta",
            "alto adige": "Provincia di Bolzano", "bolzano": "Provincia di Bolzano", "sudtirol": "Provincia di Bolzano",
            "trento": "Provincia di Trento", "trentino": "Provincia di Trento", "emilia": "Emilia-Romagna"}


class PublicService(BaseModel):
    key: str
    title: str
    text: str
    link: str
    source: str
    verified_on: date
    uncertain: bool = False


class LegalNotice(BaseModel):
    key: str
    title: str
    text: str
    law: str
    law_date: date | None = None
    source: str
    verified_on: date
    app_link: str | None = None  # pagina dell'app dove agire (es. «/preferenze»)


class PublicServicesOut(BaseModel):
    region: str | None
    age_known: bool
    services: list[PublicService]
    notices: list[LegalNotice]
    disclaimer: str


@lru_cache
def load_catalog() -> dict[str, Any]:
    return yaml.safe_load(CATALOG.read_text(encoding="utf-8")) or {}


def _fold(text: str) -> str:
    s = unicodedata.normalize("NFD", text.lower())
    return " ".join(re.sub(r"[^a-z]+", " ", "".join(c for c in s if not unicodedata.combining(c))).split())


def normalize_region(text: str | None) -> str | None:
    """Nome ufficiale della regione scritta dall'utente; un testo sconosciuto resta com'è."""
    raw = " ".join((text or "").split())
    if not raw:
        return None
    folded = _fold(raw)
    by_name = {_fold(r): r for r in _REGIONS}
    return by_name.get(folded) or _ALIASES.get(folded) or by_name.get(f"provincia di {folded}") or raw


def age_range(birth: str | None, today: date) -> tuple[int, int] | None:
    """Età minima e massima dalla data di nascita (ISO, gg/mm/aaaa, aaaa-mm o solo l'anno); None se non si sa."""
    s = (birth or "").strip()
    if m := re.fullmatch(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})", s):
        s = f"{m[3]}-{int(m[2]):02d}-{int(m[1]):02d}"
    m = re.fullmatch(r"(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?", s)
    if not m:
        return None
    year, month, day = int(m[1]), int(m[2] or 0), int(m[3] or 0)
    if month and day:
        try:
            born = date(year, month, day)
        except ValueError:
            return None
        age = today.year - year - ((today.month, today.day) < (month, day))
        low = high = age
    elif month:  # mese senza giorno: incerto solo nel mese del compleanno
        low = today.year - year - (today.month <= month)
        high = today.year - year - (today.month < month)
        born = date(year, month, 1)
    else:
        low, high, born = today.year - year - 1, today.year - year, date(year, 1, 1)
    if born > today or high > 120:
        return None
    return max(low, 0), high


def _region_text(region: str | None) -> str:
    return f"della tua Regione ({region})" if region else "della tua Regione"


def services_for(region: str | None, birth: str | None, today: date) -> PublicServicesOut:
    catalog = load_catalog()
    region = normalize_region(region)
    ages = age_range(birth, today)
    services = []
    for e in catalog.get("servizi") or []:
        if ages and e.get("eta_max") is not None and ages[0] > int(e["eta_max"]):
            continue  # fuori età di sicuro; nel dubbio il servizio si mostra
        services.append(PublicService(
            key=e["chiave"], title=e["titolo"], text=str(e["testo"]).replace("{regione}", _region_text(region)),
            link=e["link"], source=e["fonte"], verified_on=e["verificato_il"], uncertain=bool(e.get("incerto"))))
    notices = [LegalNotice(key=n["chiave"], title=n["titolo"], text=n["testo"], law=n["norma"],
                           law_date=n.get("data_norma"), source=n["fonte"], verified_on=n["verificato_il"],
                           app_link=n.get("link_app")) for n in catalog.get("avvisi") or []]
    return PublicServicesOut(region=region, age_known=ages is not None, services=services, notices=notices,
                             disclaimer=catalog.get("avvertenza") or "")
