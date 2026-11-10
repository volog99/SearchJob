"""Nomi automatici dell'archivio: <Categoria>_<Tipo>_<Cognome>[_<dettaglio>][_scad<AAAA-MM>].<ext>"""

import re
import unicodedata
from datetime import date

CATEGORY_LABEL = {"identita": "Identita", "lavoro": "Lavoro", "formazione": "Formazione",
                  "previdenza": "Previdenza", "impiego": "Impiego", "salute": "Salute",
                  "cv_generati": "CV", "altro": "Altro"}
EXPIRING_DAYS = 60


def _clean(part: str) -> str:
    s = unicodedata.normalize("NFD", part)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"['’`]", "", s)
    s = re.sub(r"[^A-Za-z0-9-]+", "-", s.strip())
    return s.strip("-")


def archive_name(category: str | None, doc_type: str | None, surname: str | None, detail: str | None,
                 expiry: date | None, ext: str) -> str:
    parts = [CATEGORY_LABEL.get(category or "altro", "Altro"), _clean(doc_type or "") or "Documento"]
    parts += [p for p in (_clean(surname or ""), _clean(detail or "")) if p]
    if expiry:
        parts.append(f"scad{expiry:%Y-%m}")
    return "_".join(parts) + "." + ext.lower().lstrip(".")


def archive_warnings(category: str | None, *, sides: set[str], expiry: date | None, today: date) -> list[str]:
    warnings = []
    if category == "identita" and sides and "unico" not in sides:
        for side in ("fronte", "retro"):
            if side not in sides:
                warnings.append(f"Manca {side}")
    if expiry:
        days = (expiry - today).days
        if days < 0:
            warnings.append("Scaduto")
        elif days <= EXPIRING_DAYS:
            warnings.append("Scade presto")
    return warnings
