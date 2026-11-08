"""Documenti d'identità: riconoscimento locale (mai inviati all'AI)."""

import re
import unicodedata

_KEYWORDS = [
    (("CARTA DIDENTITA", "IDENTITY CARD", "CARTA DI IDENTITA"), "Carta d'identità"),
    (("PATENTE DI GUIDA", "DRIVING LICENCE"), "Patente"),
    (("PASSAPORTO", "PASSPORT"), "Passaporto"),
    (("PERMESSO DI SOGGIORNO", "RESIDENCE PERMIT"), "Permesso di soggiorno"),
    (("TESSERA SANITARIA", "TESSERA EUROPEA"), "Tessera sanitaria"),
]
_MRZ_LINE = re.compile(r"^[A-Z0-9<]{25,44}$", re.M)


def _plain(text: str) -> str:
    s = unicodedata.normalize("NFD", text.upper())
    return "".join(c for c in s if not unicodedata.combining(c)).replace("'", "").replace("’", "")


def detect_identity(text: str | None) -> str | None:
    """Tipo di documento d'identità se il testo lo è chiaramente, altrimenti None.

    Un CV che cita "patente di guida B" non deve essere scambiato per un documento d'identità:
    la parola chiave conta solo in testa a un testo breve, oppure se c'è una zona MRZ.
    """
    if not text:
        return None
    plain = _plain(text)
    has_mrz = any("<<" in line for line in _MRZ_LINE.findall(plain.replace(" ", "")))
    if has_mrz:
        head = plain
    elif len(plain) < 2500:
        head = plain[:400]
    else:
        return None
    for keys, label in _KEYWORDS:
        if any(k in head for k in keys):
            return label
    return "Documento d'identità" if has_mrz else None
