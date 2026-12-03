"""Stipendio dichiarato dalle fonti: numeri solo se in euro e all'anno (RAL); il resto resta testo nei metadati.
Mai cambi di valuta né conversioni da mese o ora: sarebbero numeri stimati presi per veri."""

import re

_YEAR = re.compile(r"year|annu", re.I)


def money(value: object) -> float | None:
    try:
        number = float(str(value).replace(",", ""))
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


def annual_eur(low: object, high: object, currency: object, period: object) -> tuple[float | None, float | None,
                                                                                      str | None]:
    """(min, max, "ral") se la fonte indica euro all'anno, altrimenti (None, None, None)."""
    lo, hi = money(low), money(high)
    if str(currency or "").upper() != "EUR" or not _YEAR.search(str(period or "")) or not (lo or hi):
        return None, None, None
    return lo or hi, hi or lo, "ral"


def euro_text(text: object) -> str | None:
    """Testo dello stipendio da far leggere a `parse_salary_it` solo se è in euro."""
    value = str(text or "").strip()
    return value if value and re.search(r"€|\bEUR\b|\beuro\b", value, re.I) else None
