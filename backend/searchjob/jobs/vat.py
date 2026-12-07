"""Partita IVA di un annuncio e agenzie per il lavoro (spec Funzioni prima del collaudo §2.7). Regole locali."""

import re
import unicodedata
from functools import lru_cache
from pathlib import Path

import yaml

from searchjob.jobs.models import JobPosting
from searchjob.privacy import piva_valid

AGENCIES = Path(__file__).parent / "data" / "agencies.yaml"
ALBO_URL = "https://politicheattive.lavoro.gov.it/albi-informatici/"

# solo il numero scritto subito dopo l'etichetta: gli altri numeri di un annuncio non sono partite IVA
_LABELLED = re.compile(
    r"(?<![a-z])(?:c\.?\s?f\.?\s*(?:/|e|-)\s*p\.?\s?i\.?(?:\s?v\.?a\.?)?|p\.?\s?i\.?v\.?a\.?|partita\s+i\.?v\.?a\.?)"
    r"[\s:.n°º\-]{0,6}(?:it\s?)?(\d{8,13})(?!\d)", re.I)
# non «somministrazione» da sola: baristi e infermieri «somministrano» ogni giorno
_AGENCY_TEXT = re.compile(
    r"agenzi[ae] (?:per il lavoro|di somministrazione)|somministrazione (?:di lavoro|lavoro|a tempo|a termine)"
    r"|(?:contratto|assunzione|inserimento)(?: iniziale)? (?:in|di) somministrazione"
    r"(?! di (?:alimenti|bevande|farmaci|pasti))")


def _numbers(text: str) -> list[str]:
    # 10 cifre che iniziano per 3: è un cellulare («richiesta partita IVA. 333…»), non una partita IVA sbagliata
    return [n for n in _LABELLED.findall(text or "") if not (len(n) == 10 and n.startswith("3"))]


def _valid(number: str) -> bool:
    return len(number) == 11 and piva_valid(number)


def find_vat(text: str) -> str | None:
    """Prima partita IVA scritta nel testo con la cifra di controllo giusta: solo questa può uscire verso VIES."""
    return next((n for n in _numbers(text) if _valid(n)), None)


def invalid_vat(text: str) -> str | None:
    """Primo numero presentato come partita IVA ma con lunghezza o cifra di controllo sbagliate."""
    return next((n for n in _numbers(text) if not _valid(n)), None)


@lru_cache
def _agency_names() -> list[str]:
    return [a["nome"] for a in (yaml.safe_load(AGENCIES.read_text(encoding="utf-8")) or {}).values()]


def _fold(text: str) -> str:
    folded = unicodedata.normalize("NFD", (text or "").lower())
    return " ".join("".join(c for c in folded if not unicodedata.combining(c)).split())


def agency_name(posting: JobPosting) -> str | None:
    """Nome da cercare nell'Albo se l'annuncio è di un'agenzia («» se non è scritto); None se non lo è."""
    company = _fold(posting.company or "")
    # il nome all'inizio: «Risorsa Umana Srl» non è l'agenzia Umana
    if known := next((n for n in _agency_names() if re.match(rf"{re.escape(_fold(n))}\b", company)), None):
        return known
    if _AGENCY_TEXT.search(_fold(f"{posting.company or ''} {posting.title or ''} {posting.description or ''}")):
        return (posting.company or "").strip()
    return None
