"""Partita IVA di un annuncio e agenzie per il lavoro (spec Funzioni prima del collaudo §2.7). Regole locali."""

import re
import unicodedata
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

import httpx
import yaml  # type: ignore[import-untyped]
from pydantic import BaseModel

from searchjob.core import extcache
from searchjob.jobs.models import JobPosting
from searchjob.privacy import piva_valid

AGENCIES = Path(__file__).parent / "data" / "agencies.yaml"
ALBO_URL = "https://politicheattive.lavoro.gov.it/albi-informatici/"
VIES_URL = "https://ec.europa.eu/taxation_customs/vies/rest-api/ms/IT/vat/"
CACHE_AGE = timedelta(days=30)
_NOT_A_NAME = {"srl", "srls", "spa", "snc", "sas", "societa", "soc", "coop", "cooperativa", "gruppo", "group",
               "italia", "italy", "unipersonale", "di", "e", "c", "s", "r", "l", "p", "a"}


class VatCheck(BaseModel):
    # «non iscritta» è neutro: in Italia l'iscrizione al VIES è facoltativa e non dice se l'azienda è attiva
    status: Literal["iscritta_vies", "non_iscritta_vies", "occupato"]
    name: str | None = None
    city: str | None = None
    checked_at: datetime
    stale: bool = False  # esito scaduto, mostrato perché VIES non risponde


# solo il numero scritto subito dopo l'etichetta: gli altri numeri di un annuncio non sono partite IVA
_CF = r"\s*(?:/|e|-)\s*(?:c\.?\s?f\.?|codice\s+fiscale)"
_LABELLED = re.compile(
    r"(?:(?<![a-z])c\.?\s?f\.?\s*(?:/|e|-)\s*p\.?\s?i\.?(?:\s?v\.?a\.?)?"
    rf"|(?<![a-z])(?:p\.?\s?i\.?v\.?a\.?|partita\s+i\.?v\.?a\.?)(?:{_CF})?"
    rf"|(?<![a-z.])p\.\s?i\.(?:{_CF})?"
    r"|(?<![a-z])vat(?=[\s:.\-]{0,3}it))"  # «VAT» solo con il prefisso italiano
    r"[\s:.n°º\-]{0,6}(?:it[\s\-]?)?"
    r"(\d(?: ?\d){10}(?!\d)|\d{8,13}(?!\d))", re.I)
_MORE_DIGITS = re.compile(r" \d")
# non «somministrazione» da sola: baristi e infermieri «somministrano» ogni giorno
_AGENCY_TEXT = re.compile(
    r"agenzi[ae] (?:per il lavoro|di somministrazione)|somministrazione (?:di lavoro|lavoro|a tempo|a termine)"
    r"|(?:contratto|assunzione|inserimento)(?: iniziale)? (?:in|di) somministrazione"
    r"(?! di (?:alimenti|bevande|farmaci|pasti))")


def _numbers(text: str) -> list[str]:
    found, text = [], text or ""
    for match in _LABELLED.finditer(text):
        raw = match.group(1)
        number = raw.replace(" ", "")
        # numero spezzato da spazi: i confini sono incerti, conta solo se è giusto
        split = " " in raw or (len(number) != 11 and _MORE_DIGITS.match(text, match.end()))
        # 10 cifre con 0 o 3 davanti: un telefono fisso o un cellulare, non una partita IVA sbagliata
        if (split and not _valid(number)) or (len(number) == 10 and number[0] in "03"):
            continue
        found.append(number)
    return found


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


def _stored(entry: extcache.Entry) -> VatCheck | None:
    try:
        return VatCheck(**entry.value, checked_at=entry.fetched_at)
    except (TypeError, ValueError):  # voce rovinata: vale come assente
        return None


def cached_check(vat: str) -> VatCheck | None:
    """Esito ancora valido già salvato: nessuna rete."""
    entry = extcache.read("vies", vat, max_age=CACHE_AGE)
    return _stored(entry) if entry and entry.fresh else None


def _city(address: str) -> str | None:
    lines = [line.strip() for line in address.splitlines() if line.strip()]
    match = re.search(r"\d{5}\s+(.+?)(?:\s+[A-Z]{2})?$", lines[-1]) if lines else None
    return match.group(1) if match else None


def _ask(vat: str, client: httpx.Client) -> dict[str, Any] | None:
    """Risposta di VIES; None se non è un esito (occupato, guasto, rete giù)."""
    try:
        response = client.get(f"{VIES_URL}{vat}", timeout=10)
        response.raise_for_status()
        data = response.json()
        if data.get("userError") == "VALID" and data.get("isValid") is True:
            name = str(data.get("name") or "").strip()
            return {"status": "iscritta_vies", "name": None if name in ("", "---") else name,
                    "city": _city(str(data.get("address") or ""))}
        if data.get("userError") == "INVALID" and data.get("isValid") is False:
            return {"status": "non_iscritta_vies", "name": None, "city": None}
    except (httpx.HTTPError, ValueError, AttributeError):
        pass
    return None


def check_vat(vat: str, *, client: httpx.Client | None = None) -> VatCheck:
    """Chiede a VIES (esce solo la partita IVA di un'azienda); l'esito vale 30 giorni."""
    if not _valid(vat):
        raise ValueError("La partita IVA non è valida: non si controlla")
    if cached := cached_check(vat):
        return cached
    if client is None:
        from searchjob.jobs.search import (
            sources_client,  # ritardato: search importa lo scudo, che importa noi
        )

        with sources_client() as own:
            answer = _ask(vat, own)
    else:
        answer = _ask(vat, client)
    if answer is None:
        stale = extcache.read("vies", vat, max_age=CACHE_AGE)  # meglio l'ultimo esito, con la sua data
        if stale and (old := _stored(stale)):
            return old.model_copy(update={"stale": True})
        return VatCheck(status="occupato", checked_at=datetime.now(UTC))
    extcache.write("vies", vat, answer)
    return VatCheck(**answer, checked_at=datetime.now(UTC))


def name_differs(company: str | None, registered: str | None) -> bool:
    """Solo informativo: nessuna parola in comune tra il nome dell'annuncio e quello registrato."""
    def words(text: str | None) -> set[str]:
        return set(re.findall(r"[a-z0-9]+", _fold(text or "").replace(".", ""))) - _NOT_A_NAME

    ours, theirs = words(company), words(registered)
    return bool(ours and theirs) and not ours & theirs
