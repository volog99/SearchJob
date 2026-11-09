"""Categorie protette (L. 68/99) negli annunci, senza AI (spec Fonti pubbliche §5).

«art. 1» o «art. 18» contano solo vicino (circa 40 caratteri) a «68/99» o a «categorie protette»: così lo
Statuto dei lavoratori (L. 300/70), il D.Lgs. 81/08, il GDPR o la L. 903/77 non fanno scattare nulla."""

import re
from typing import Any, Literal

Marker = Literal["art1", "art18", "generic"]
_LAW = re.compile(r"68\s*/\s*(?:19)?99|categori[ae]\s+protett[ae]|collocamento\s+mirato|disabil[ei]", re.I)
_BOTH = re.compile(r"\bart(?:t|icol[io]|\.)*\s*1\s*(?:,|e|ed|/)\s*18\b", re.I)
_ART = re.compile(r"\bart(?:icolo|\.)?\s*(1|18)\b(?!\s*/)", re.I)
NEAR = 40
TEXT = {"art1": "art. 1", "art18": "art. 18"}


def protected_marker(text: str) -> Marker | None:
    laws = [m.span() for m in _LAW.finditer(text or "")]
    if not laws:
        return None
    if _BOTH.search(text):
        return "generic"  # «art. 1 e 18»: riservato a entrambe le categorie
    for art in _ART.finditer(text):
        if any(abs(art.start() - end) <= NEAR or abs(start - art.end()) <= NEAR for start, end in laws):
            return "art1" if art.group(1) == "1" else "art18"
    return "generic"


def protected_label(marker: Marker | None, category: str | None, bonus: int) -> dict[str, Any] | None:
    """Etichetta e bonus: con la categoria vuota o «non indicato» né bonus né malus."""
    if marker is None:
        return None
    where = f" ({TEXT[marker]})" if marker in TEXT else ""
    base = f"Riservato L. 68/99{where}" if marker in TEXT else "Annuncio aperto alle categorie protette (L. 68/99)"
    if category not in ("art1", "art18"):
        return {"kind": "protetti", "text": base, "malus": 0}
    if marker in TEXT and marker != category:
        return {"kind": "protetti", "text": f"{base}: non compatibile con la tua iscrizione", "malus": 0}
    return {"kind": "protetti", "text": f"{base}: fa per te", "malus": -bonus}
