"""Clausola privacy facoltativa nel CV (spec CV e colloqui §4).

Non è richiesta per legge per un CV inviato spontaneamente (art. 111-bis Codice Privacy), ma molti annunci
la chiedono. Modalità: «automatica» (predefinita: solo se l'annuncio la chiede), «sempre», «mai»."""

import re
from pathlib import Path

TEMPLATES = Path(__file__).parent / "templates"
_ASKS = re.compile(r"autorizz\w*\s+(?:al|il)\s+trattamento|trattamento\s+dei\s+(?:tuoi\s+|suoi\s+)?dati|"
                   r"reg(?:\.|olamento)?\s*(?:\(?ue\)?)?\s*(?:n\.\s*)?2016\s*/\s*679|\bgdpr\b|"
                   r"d\.?\s*lgs\.?\s*(?:n\.\s*)?196\s*/\s*(?:20)?03", re.I)


def needs_clause(posting_text: str, mode: str | None) -> bool:
    if mode == "sempre":
        return True
    if mode == "mai":
        return False
    return bool(_ASKS.search(posting_text or ""))


def clause_text(lang: str) -> str:
    path = TEMPLATES / f"privacy_clause.{lang}.md"
    if not path.exists():
        path = TEMPLATES / "privacy_clause.it.md"  # lingua non gestita: versione italiana
    return path.read_text(encoding="utf-8").strip()
