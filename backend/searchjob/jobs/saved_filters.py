"""Filtri degli Annunci (spec otto funzioni §2.3), gemelli di `frontend/src/lib/jobFilters.ts`: servono a contare gli
annunci nuovi delle ricerche salvate. I due lati si provano sugli stessi casi
(`frontend/tests/unit/fixtures/job-filters.json`). Un filtro vuoto non filtra nulla."""

import re
import unicodedata
from datetime import datetime, timedelta
from typing import Any

REMOTE = re.compile(r"\b(remot[oaie]|remote|smart working|da casa|telelavoro)\b", re.IGNORECASE)


def _fold(text: Any) -> str:
    return unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode().lower()


def _words(value: Any) -> list[str]:
    """Elenco scritto a mano («magazziniere, carrellista»): voci separate da virgola, punto e virgola o a capo."""
    return [w for w in (_fold(part).strip() for part in re.split(r"[,;\n]", str(value or ""))) if w]


def annual_salary(data: dict[str, Any]) -> float | None:
    """Stipendio annuo lordo stimato: RAL com'è; un importo al mese ×13 (anche se netto: è solo un filtro)."""
    values = [v for v in (data.get("salary_max"), data.get("salary_min")) if isinstance(v, (int, float)) and v > 0]
    if not values:
        return None
    top = float(max(values))
    unit = data.get("salary_unit")
    return top if unit == "ral" or (unit is None and top >= 10_000) else top * 13


def matches(job: dict[str, Any], f: dict[str, Any], now: datetime) -> bool:
    """`job`: data, source, created_at (datetime), occupation_label, score, commute_minutes."""
    data = job.get("data") or {}
    words = _fold(f.get("q")).split()
    if words:
        hay = _fold(" ".join(str(data.get(k) or "") for k in ("title", "company", "description")))
        if not all(w in hay for w in words):
            return False
    if roles := _words(f.get("ruoli")):  # «Cosa»: almeno una delle mansioni nel titolo o nel nome del mestiere
        label = _fold(f"{data.get('title') or ''} {job.get('occupation_label') or ''}")
        if not any(r in label for r in roles):
            return False
    if (bad := _words(f.get("escludi"))) and any(w in _fold(" ".join(
            str(data.get(k) or "") for k in ("title", "company", "description"))) for w in bad):
        return False
    if (kind := _fold(f.get("contratto")).strip()) and kind not in _fold(data.get("contract")):
        return False
    if (place := _fold(f.get("luogo")).strip()) and place not in _fold(f"{data.get('location')} {data.get('comune')}"):
        return False
    minutes = f.get("minuti")
    if minutes and job.get("commute_minutes") is not None and job["commute_minutes"] > minutes:
        return False  # senza tempo calcolato l'annuncio resta visibile (come «entro N minuti» di oggi)
    if f.get("remoto") and not REMOTE.search(" ".join(str(data.get(k) or "") for k in
                                                      ("title", "location", "description"))):
        return False
    if (ral := f.get("ral")) and ((pay := annual_salary(data)) is None or pay < ral):
        return False
    if (score := f.get("punteggio")) and (job.get("score") is None or job["score"] < score):
        return False
    if f.get("fonte") and job.get("source") != f["fonte"]:
        return False
    if f.get("mansione") and job.get("occupation_label") != f["mansione"]:
        return False
    days = f.get("giorni")
    return not (days and job.get("created_at") and job["created_at"] < now - timedelta(days=days))
