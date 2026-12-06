"""Regole delle preferenze: le esclusioni scartano, tutto il resto sposta solo il punteggio. Dato mancante = neutro."""

import re
import unicodedata
from datetime import date, datetime
from urllib.parse import urlsplit

from searchjob.core import clock
from searchjob.jobs.geo import distance_km
from searchjob.jobs.levels import default_criteria_levels, effect, points
from searchjob.jobs.models import JobPosting
from searchjob.profiles import Preferences, Sheet

MIN_ADJ, MAX_ADJ = -20, 10


def _plain(text: str | None) -> str:
    s = unicodedata.normalize("NFD", (text or "").lower())
    return " ".join("".join(c for c in s if not unicodedata.combining(c)).split())


def _same_words(a: str, b: str) -> bool:
    """Uno dentro l'altro a parole intere: «Determinato» non è dentro «Tempo indeterminato»."""
    pa, pb = _plain(a), _plain(b)
    return bool(pa and pb) and (re.search(rf"\b{re.escape(pa)}\b", pb) is not None
                                or re.search(rf"\b{re.escape(pb)}\b", pa) is not None)


def monthly_net(value: float, unit: str | None) -> float:
    return value * 0.055 if unit == "ral" or value > 10000 else value


def _sector_hit(sector: str, text: str) -> bool:
    """Un settore del catalogo si riconosce dalle sue parole; uno scritto a mano dalla frase intera.
    Import ritardato: companies usa jobs."""
    from searchjob.companies.sectors import sector_words

    return any(_plain(w) in text for w in sector_words(sector) or [sector])


def _agency_hit(agency: str, job: JobPosting) -> bool:
    """Agenzia nel nome dell'azienda a parole intere («Umana» non è «Humana Italia») o come parte intera
    dell'indirizzo del sito («Gi Group» ~ gigroup.it, ma non luigigroup.it)."""
    words = re.findall(r"[a-z0-9]+", _plain(agency))
    if not words:
        return False
    company = re.findall(r"[a-z0-9]+", _plain(job.company))
    if any(company[i:i + len(words)] == words for i in range(len(company) - len(words) + 1)):
        return True
    compact = "".join(words)
    labels = {re.sub(r"[^a-z0-9]", "", label) for u in (job.url, job.apply_url) if u
              for label in (urlsplit(u).hostname or "").split(".")}
    return compact in labels


def hard_exclusions(job: JobPosting, prefs: Preferences, sheet: Sheet) -> list[str]:
    reasons = []
    title, text = _plain(job.title), _plain(f"{job.title} {job.description}")
    reasons += [f"Ruolo escluso: {r}" for r in prefs.roles_excluded if _plain(r) and _plain(r) in title]
    reasons += [f"Settore escluso: {s}" for s in prefs.sectors_excluded if _plain(s) and _sector_hit(s, text)]
    reasons += [f"Azienda esclusa: {c}" for c in prefs.companies_excluded if _plain(c) and _plain(c) in _plain(job.company)]
    reasons += [f"Agenzia esclusa: {a.strip()}" for a in prefs.agencies_excluded if _agency_hit(a, job)]
    if job.expires_at:
        try:
            if date.fromisoformat(job.expires_at[:10]) < clock.today_rome():
                reasons.append("Annuncio scaduto")
        except ValueError:
            pass
    if prefs.exclude_missing_requirements:
        owned = {c for p in sheet.patenti for c in p.categorie} | ({"CQC"} if any(p.cqc for p in sheet.patenti) else set())
        for req in job.requirements:
            for cat in re.findall(r"\b(?:patente\s+)?([A-E]{1,2}|CQC)\b", req) if "patente" in req.lower() or "CQC" in req else []:
                if cat not in owned:
                    reasons.append(f"Requisito non posseduto: {req}")
                    break
    return reasons


def soft_adjustment(job: JobPosting, prefs: Preferences, origin_comune: str | None,
                    learned: dict | None = None, *, levels: dict[str, int] | None = None, sheet: Sheet | None = None,
                    now: datetime | None = None) -> int:
    """Punti dei criteri morbidi. `levels`: livello 0-3 di ogni criterio (`jobs/levels.py`); i mancanti hanno quello
    di serie. Un criterio senza dati (annuncio o profilo) vale 0."""
    from searchjob.jobs import criteria
    from searchjob.jobs.learning import apply_learned

    chosen = {**default_criteria_levels(), **(levels or {})}

    def pts(key: str) -> int:
        return points(key, chosen[key])

    adj = apply_learned(job, learned, prefs.zone or origin_comune) if learned else 0
    salary = job.salary_max or job.salary_min
    comparable = job.salary_unit in ("ral", "netto_mese") or (job.salary_unit is None and salary and salary >= 300)
    if prefs.salary_min and salary and comparable:  # €/ora, €/giorno, lordo mensile: unità non confrontabili
        ok = monthly_net(salary, job.salary_unit) >= monthly_net(prefs.salary_min, prefs.salary_unit)
        bonus, malus = effect("w.pay", chosen["w.pay"])
        adj += bonus if ok else -malus
    if prefs.radius_km and (prefs.zone or origin_comune) and job.comune:
        km = distance_km(prefs.zone or origin_comune, job.comune)
        if km is not None:
            bonus, malus = effect("w.km", chosen["w.km"])
            adj += bonus if km <= prefs.radius_km else -malus
    if prefs.contracts and job.contract:
        match = any(_same_words(c, job.contract) for c in prefs.contracts)
        adj -= 0 if match else effect("w.ct", chosen["w.ct"])[1]
    shift_penalty = False
    if prefs.schedules and job.schedule:
        if any(_plain(s) in _plain(job.schedule) for s in prefs.schedules):
            adj += effect("w.tu", chosen["w.tu"])[0]
        else:
            adj -= effect("w.tux", chosen["w.tux"])[1]
            shift_penalty = bool(effect("w.tux", chosen["w.tux"])[1])
    if prefs.roles_wanted and any(_plain(r) in _plain(job.title) for r in prefs.roles_wanted if _plain(r)):
        adj += 10
    adj += pts("w.fresh") * criteria.is_fresh(job, criteria.now_date(now))
    adj += pts("w.ben") * criteria.has_benefits(job)
    adj += pts("w.plus") * criteria.extra_skills(job, sheet)
    adj -= pts("w.mode") * criteria.mode_differs(job, prefs)
    adj -= pts("w.lv") * criteria.level_differs(job, prefs)
    adj -= pts("w.exp") * criteria.experience_higher(job, sheet)
    adj -= pts("w.agz") * criteria.from_agency(job)
    if not shift_penalty:  # l'orario non si conta due volte: se il turno già penalizza, `w.ora` non si somma
        adj -= pts("w.ora") * criteria.hours_differ(job, prefs)
    return max(MIN_ADJ, min(MAX_ADJ, adj))
