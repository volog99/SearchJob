"""Criteri del punteggio a 4 livelli (spec R0 §3.3, F3-F5): ogni funzione dice «punti» o niente.

Un dato mancante da una parte o dall'altra è neutro (0): un profilo o un annuncio vuoto non cambiano il punteggio.
Il livello decide l'intensità (`jobs/levels.py`); qui si riconosce solo se il criterio si applica."""

import re
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path

import yaml

from searchjob.core import clock
from searchjob.jobs.models import JobPosting
from searchjob.profiles import Preferences, Sheet

FRESH_DAYS = 3
PLUS_SKILLS = 3  # competenze della scheda che compaiono nel testo, perché valga «in più»
_BENEFITS = ("buoni pasto", "ticket restaurant", "buono pasto", "welfare", "assicurazione sanitaria",
             "polizza sanitaria", "auto aziendale", "fringe benefit", "premio di risultato", "convenzioni")
_MODE_WORDS = {"remoto": ("full remote", "da remoto", "lavoro remoto", "smart working", "100% remoto"),
               "ibrido": ("ibrido", "hybrid"), "sede": ("in sede", "presso la sede", "in presenza", "on site")}
_SENIOR = re.compile(r"\b(senior|sr|responsabile|capo|head of|lead)\b")
_JUNIOR = re.compile(r"\b(junior|jr|stage|stagista|tirocinio|tirocinante|apprendista|trainee)\b")
_YEARS = re.compile(r"(?:almeno|minimo|oltre|più di)?\s*(\d{1,2})\+?\s*anni\s+di\s+esperienza")
AGENCIES = Path(__file__).parent / "data" / "agencies.yaml"


def _text(job: JobPosting) -> str:
    return f"{job.title or ''} {job.description or ''}".lower()


def is_fresh(job: JobPosting, today: date | None = None) -> bool:
    try:
        posted = date.fromisoformat((job.posted_at or "")[:10])
    except ValueError:
        return False
    return 0 <= ((today or clock.today_rome()) - posted).days <= FRESH_DAYS


def has_benefits(job: JobPosting) -> bool:
    text = _text(job)
    return any(word in text for word in _BENEFITS)


def extra_skills(job: JobPosting, sheet: Sheet | None) -> bool:
    text = _text(job)
    names = {(s.name or "").strip().lower() for s in (sheet.skills if sheet else [])}
    return sum(1 for n in names if len(n) >= 3 and n in text) >= PLUS_SKILLS


def job_mode(job: JobPosting) -> str | None:
    text = _text(job) + " " + (job.location or "").lower()
    for mode, words in _MODE_WORDS.items():
        if any(w in text for w in words):
            return mode
    return None


def mode_differs(job: JobPosting, prefs: Preferences) -> bool:
    mode = job_mode(job)
    return bool(prefs.work_modes) and mode is not None and mode not in prefs.work_modes


def _seniority(title: str | None) -> str | None:
    low = (title or "").lower()
    return "senior" if _SENIOR.search(low) else "junior" if _JUNIOR.search(low) else None


def level_differs(job: JobPosting, prefs: Preferences) -> bool:
    seen = _seniority(job.title)
    return bool(prefs.level) and seen is not None and seen != prefs.level


def required_years(job: JobPosting) -> int | None:
    found = [int(m) for m in _YEARS.findall(_text(job))]
    return max(found) if found else None


def experience_higher(job: JobPosting, sheet: Sheet | None) -> bool:
    """Chiede più anni di quelli della scheda; con la scheda senza lavori non si può dire: neutro."""
    from searchjob.cv import experience_years

    need = required_years(job)
    if need is None or sheet is None or not sheet.work:
        return False
    return need > experience_years(sheet) + 0.5


@lru_cache(maxsize=1)
def agency_names() -> tuple[str, ...]:
    data = yaml.safe_load(AGENCIES.read_text(encoding="utf-8")) or {}
    return tuple(str(v.get("nome")) for v in data.values() if isinstance(v, dict) and v.get("nome"))


def agency_of(job: JobPosting) -> str | None:
    """Nome dell'agenzia per il lavoro (agencies.yaml) che pubblica l'annuncio, se ce n'è una."""
    from searchjob.jobs.rules import _agency_hit

    return next((name for name in agency_names() if _agency_hit(name, job)), None)


def from_agency(job: JobPosting) -> bool:
    return agency_of(job) is not None


def _hours(text: str | None) -> str | None:
    low = (text or "").lower()
    return "part" if "part" in low else "full" if "full" in low or "tempo pieno" in low else None


def hours_differ(job: JobPosting, prefs: Preferences) -> bool:
    wanted = {h for h in (_hours(s) for s in prefs.schedules) if h}
    seen = _hours(job.schedule)
    return bool(wanted) and seen is not None and seen not in wanted


def now_date(now: datetime | None) -> date:
    return clock.today_rome(now) if now else clock.today_rome()
