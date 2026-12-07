"""Cifre di un corso lette con regole dal testo (spec funzioni utili §2.8): ciò che non è scritto resta vuoto."""

import re

from pydantic import BaseModel

from searchjob.jobs.geo import find_comune


class Facts(BaseModel):
    price_eur: float | None = None
    hours: int | None = None
    mode: str | None = None  # online | presenza | misto
    place: str | None = None
    certificate: str | None = None


_AMOUNT = r"(\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?|\d+(?:,\d{1,2})?)"
_PRICE = re.compile(rf"(?:€|\beuro\b)\s*{_AMOUNT}|{_AMOUNT}\s*(?:€|euro\b)", re.I)
# cifre in euro che non sono il prezzo del corso
_NOT_PRICE = re.compile(r"voucher|borsa|stipendi|retribuzion|indennit|contribut|rimbors|bonus|assegno|premio|bollo|"
                        r"guadagn|\bral\b|fino a", re.I)
_HOURS = re.compile(r"\b(\d{1,4})\s*ore\b(?!\s*(?:su\b|al\b|a settimana|settimanali|giornaliere|di anticipo|prima))",
                    re.I)
_NOT_HOURS = re.compile(r"(?:entro|ogni|in sole|dopo)\s*(?:le\s*)?$", re.I)
_ONLINE = re.compile(r"\bonline\b|\bon-line\b|e-?learning|a distanza|\bfad\b|webinar", re.I)
_PRESENCE = re.compile(r"in presenza|in aula|frontale", re.I)
_MIXED = re.compile(r"blended|modalit\w+ mista|\bibrid", re.I)
_PLACE = re.compile(r"(?:sede (?:di|a)|in aula a|in presenza a)\s+([A-ZÀ-Ú][\w'’]+(?:[ -][A-ZÀ-Ú][\w'’]+){0,2})")
_CERTIFICATES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("ITS", re.compile(r"\bITS\b")),  # maiuscolo: «its» inglese non conta
    ("IFTS", re.compile(r"\bIFTS\b")),
    ("qualifica regionale", re.compile(r"qualifica (?:professionale )?regionale|attestato di qualifica", re.I)),
    ("ICDL", re.compile(r"\b(?:ICDL|ECDL)\b", re.I)),
    ("Cambridge", re.compile(r"cambridge english|certificazion\w+ cambridge", re.I)),
    ("IELTS", re.compile(r"\bIELTS\b", re.I)),
    ("TOEFL", re.compile(r"\bTOEFL\b", re.I)),
    ("Cisco", re.compile(r"certificazion\w+ cisco|\bCCNA\b", re.I)),
    ("Microsoft", re.compile(r"microsoft certifi|certificazion\w+ microsoft", re.I)),
    ("DELF/DELE", re.compile(r"\b(?:DELF|DELE)\b")),
)


def _price(text: str) -> float | None:
    for m in _PRICE.finditer(text):
        if not _NOT_PRICE.search(text[max(0, m.start() - 35):m.start()]):
            return float((m[1] or m[2]).replace(".", "").replace(",", "."))
    return None


def _hours(text: str) -> int | None:
    for m in _HOURS.finditer(text):
        if 0 < int(m[1]) <= 3000 and not _NOT_HOURS.search(text[max(0, m.start() - 12):m.start()]):
            return int(m[1])
    return None


def _mode(text: str) -> str | None:
    online, presence = bool(_ONLINE.search(text)), bool(_PRESENCE.search(text))
    if _MIXED.search(text) or (online and presence):
        return "misto"
    return "online" if online else "presenza" if presence else None


def _place(text: str) -> str | None:
    for m in _PLACE.finditer(text):
        words = re.split(r"[ -]", m[1])
        for size in range(len(words), 0, -1):  # il nome più lungo che è un comune
            name = " ".join(words[:size])
            if find_comune(name):
                return name[:160]
    return None


def facts(text: str) -> Facts:
    certificate = next((name for name, rule in _CERTIFICATES if rule.search(text)), None)
    return Facts(price_eur=_price(text), hours=_hours(text), mode=_mode(text), place=_place(text),
                 certificate=certificate)
