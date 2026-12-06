"""Lettura del CV sul PC, senza AI (primo avvio, C8): nome in testa, email, telefono e patenti dal testo.

Solo ciò che si legge: un dato che non c'è resta vuoto, mai ricostruito. Ciò che l'AI saprà leggere in più viene dopo,
con l'analisi dei documenti. Il testo non lascia il PC.
"""

import re

from pydantic import BaseModel

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_PHONE = re.compile(r"(?<![\w+/.,-])(?:(?:\+|00)39[ .-]?)?(?:3\d{2}[ .-]?\d{3}[ .-]?\d{3,4}|0\d{1,3}[ .-]?\d{5,8})(?![\w/])")
_NAME_WORD = re.compile(r"[A-ZÀ-Ý][A-Za-zÀ-ÿ'’-]+")
_NOT_A_NAME = {"CURRICULUM", "VITAE", "EUROPASS", "CV", "PROFILO", "ESPERIENZE", "ISTRUZIONE", "FORMAZIONE", "CONTATTI",
               "DATI", "PERSONALI", "PATENTE", "COMPETENZE", "LINGUE", "VIA", "PIAZZA", "VIALE", "CORSO", "SRL", "SPA"}
_PATENTE = re.compile(r"(?i:patent[ei])([^\n.;]{0,40})")
_CATEGORY = re.compile(r"\b(?:AM|A1|A2|A|B1|BE|B|C1E|C1|CE|C|D1E|D1|DE|D)\b")


class QuickRead(BaseModel):
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    patenti: list[str] = []


def _name(text: str) -> str | None:
    for line in [ln.strip() for ln in text.splitlines() if ln.strip()][:5]:
        words = line.split()
        if (2 <= len(words) <= 4 and all(_NAME_WORD.fullmatch(w) for w in words)
                and not {w.upper() for w in words} & _NOT_A_NAME):
            return " ".join(words)
    return None


def read_text(text: str) -> QuickRead:
    email = _EMAIL.search(text)
    phone = _PHONE.search(text)
    categories: list[str] = []
    for m in _PATENTE.finditer(text):
        categories += [c for c in _CATEGORY.findall(m.group(1)) if c not in categories]
    return QuickRead(name=_name(text), email=email.group(0) if email else None,
                     phone=phone.group(0).strip() if phone else None, patenti=categories)


def read_texts(texts: list[str]) -> QuickRead:
    """Più documenti: per ogni dato vale il primo che lo contiene."""
    out = QuickRead()
    for found in (read_text(t) for t in texts):
        out = QuickRead(name=out.name or found.name, email=out.email or found.email, phone=out.phone or found.phone,
                        patenti=out.patenti + [c for c in found.patenti if c not in out.patenti])
    return out
