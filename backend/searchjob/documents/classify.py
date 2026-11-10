"""Riconoscimento del tipo di documento sul PC, senza AI (spec Fase 11 §B.1), e scadenza scritta nel testo.

Le regole stanno in `data/tipi.yaml`; le parole lunghe tollerano gli errori dell'OCR (rapidfuzz).
"""

import calendar
import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from rapidfuzz import fuzz

RULES_PATH = Path(__file__).parent / "data" / "tipi.yaml"
HEAD_CHARS = 400  # i titoli contano solo nelle prime righe
FUZZY_CHARS = 4000
FUZZY_MIN_LEN, FUZZY_SCORE = 8, 85


@dataclass(frozen=True)
class Match:
    doc_type: str
    category: str
    sensitive: bool
    score: int


def _plain(text: str) -> str:
    s = unicodedata.normalize("NFD", text.upper())
    return "".join(c for c in s if not unicodedata.combining(c)).replace("'", "").replace("’", "")


def normalize(text: str) -> str:
    """Maiuscolo, senza accenti né punteggiatura (tranne «/» e «%»), spazi singoli."""
    return " ".join(re.sub(r"[^A-Z0-9/%]+", " ", _plain(text)).split())


@lru_cache
def _rules() -> list[dict[str, Any]]:
    data = yaml.safe_load(RULES_PATH.read_text(encoding="utf-8"))
    return [{**r, **{k: [normalize(w) for w in r.get(k) or []] for k in ("titoli", "segni", "richiesti")}}
            for r in data["tipi"]]


def _has(word: str, padded: str, fuzzy_area: str) -> bool:
    if f" {word} " in padded:
        return True
    return len(word) >= FUZZY_MIN_LEN and fuzz.partial_ratio(word, fuzzy_area) >= FUZZY_SCORE


def classify(text: str | None) -> Match | None:
    """Il tipo con il punteggio più alto (titolo in testa = 2, ogni segno = 1), o None se nessuno è sicuro."""
    if not text or not text.strip():
        return None
    norm = normalize(text)
    padded, head = f" {norm} ", f" {norm[:HEAD_CHARS]} "
    fuzzy_area, fuzzy_head = norm[:FUZZY_CHARS], norm[:HEAD_CHARS]
    best: Match | None = None
    for rule in _rules():
        if rule["richiesti"] and not any(_has(w, padded, fuzzy_area) for w in rule["richiesti"]):
            continue
        title = any(_has(w, head, fuzzy_head) for w in rule["titoli"])
        signs = sum(_has(w, padded, fuzzy_area) for w in rule["segni"])
        if not title and signs < rule.get("min_segni", 3):
            continue
        score = 2 * title + signs
        if best is None or score > best.score:
            best = Match(rule["tipo"], rule["categoria"], bool(rule.get("sensibile")), score)
    return best


_EXPIRY = re.compile(
    r"(?:SCADENZA|SCADE IL|SCADE|VALID[OA] FINO AL|VALIDITA FINO AL|DATE OF EXPIRY|EXPIRY DATE|EXPIRES)"
    r"[^0-9]{0,30}(?:(\d{1,2})[./-])?(\d{1,2})[./-](\d{4})")


def find_expiry(text: str | None) -> date | None:
    """La data scritta vicino a «SCADENZA» o «VALIDO FINO AL» (gg/mm/aaaa oppure mm/aaaa = fine mese)."""
    for m in _EXPIRY.finditer(_plain(text or "")):
        day, month, year = m.group(1), int(m.group(2)), int(m.group(3))
        try:
            return date(year, month, int(day) if day else calendar.monthrange(year, month)[1])
        except ValueError:
            continue
    return None
