"""Limite d'età scritto nel testo dell'annuncio («età massima 30 anni», «massimo 35 anni di età»): solo una nota nel
«Perché», mai un'esclusione né un cambio di punteggio. Riconosce solo frasi sull'età, non «massimo 3 anni di
esperienza»."""

import re
from datetime import date

_NOT_AGE = r"(?!\s*(?:di\s+)?(?:esperienza|anzianit|servizio|contratto|lavoro|durata|mesi|attivit|garanzia|permanenza))"
_PATTERNS = (
    re.compile(r"\bet[àa]\s+(?:massima|max\.?)\s*(?:di\s*|:\s*)?(\d{2})\b", re.I),
    re.compile(r"\b(?:massimo|max\.?|fino\s+a|non\s+oltre\s+i|entro\s+i|under)\s*(\d{2})\s*anni\b" + _NOT_AGE, re.I),
    # dicitura dei bandi (T9): «età non superiore a 35 anni», «limite di età di 35 anni»
    re.compile(r"\bet[àa]\s+(?:anagrafica\s+)?non\s+superiore\s+(?:a|ai|agli)\s+(\d{2})\s*anni\b", re.I),
    re.compile(r"\blimite\s+(?:massimo\s+)?di\s+et[àa]\s+(?:di|pari\s+a|:)?\s*(\d{2})\s*anni\b", re.I),
)


def age_on(birth: str | None, today: date) -> int | None:
    try:
        born = date.fromisoformat((birth or "")[:10])
    except ValueError:
        return None
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


def age_limit(text: str | None) -> int | None:
    """Il limite in anni (tra 18 e 70) o None."""
    for pattern in _PATTERNS:
        for found in pattern.finditer(text or ""):
            if 18 <= int(found.group(1)) <= 70:
                return int(found.group(1))
    return None


def age_limit_note(text: str | None, birth: str | None, today: date) -> str | None:
    """La frase per il «Perché»; nulla se il limite non c'è o l'utente è sotto il limite."""
    limit = age_limit(text)
    if limit is None:
        return None
    age = age_on(birth, today)
    # niente età dell'utente nella frase: finisce nei «gaps» e viaggia con il resto (privacy)
    if age is None or age > limit:
        return f"Il testo indica un limite di {limit} anni: controlla il limite d'età indicato."
    return None
