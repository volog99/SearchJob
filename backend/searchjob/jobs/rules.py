"""Regole delle preferenze: le esclusioni scartano, tutto il resto sposta solo il punteggio. Dato mancante = neutro."""

import re
import unicodedata
from datetime import date
from urllib.parse import urlsplit

from searchjob.jobs.geo import distance_km
from searchjob.jobs.models import JobPosting
from searchjob.profiles.preferences import Preferences
from searchjob.profiles.sheet import Sheet

MIN_ADJ, MAX_ADJ = -20, 10


def _plain(text: str | None) -> str:
    s = unicodedata.normalize("NFD", (text or "").lower())
    return " ".join("".join(c for c in s if not unicodedata.combining(c)).split())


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
            if date.fromisoformat(job.expires_at[:10]) < date.today():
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
                    learned: dict | None = None) -> int:
    from searchjob.jobs.learning import apply_learned

    adj = apply_learned(job, learned, prefs.zone or origin_comune) if learned else 0
    salary = job.salary_max or job.salary_min
    comparable = job.salary_unit in ("ral", "netto_mese") or (job.salary_unit is None and salary and salary >= 300)
    if prefs.salary_min and salary and comparable:  # €/ora, €/giorno, lordo mensile: unità non confrontabili
        adj += 5 if monthly_net(salary, job.salary_unit) >= monthly_net(prefs.salary_min, prefs.salary_unit) else -15
    if prefs.radius_km and (prefs.zone or origin_comune) and job.comune:
        km = distance_km(prefs.zone or origin_comune, job.comune)
        if km is not None:
            adj += 5 if km <= prefs.radius_km else -20
    if prefs.contracts and job.contract:
        adj += 0 if any(_plain(c) in _plain(job.contract) or _plain(job.contract) in _plain(c) for c in prefs.contracts) else -10
    if prefs.schedules and job.schedule:
        adj += 0 if any(_plain(s) in _plain(job.schedule) for s in prefs.schedules) else -5
    if prefs.roles_wanted and any(_plain(r) in _plain(job.title) for r in prefs.roles_wanted if _plain(r)):
        adj += 10
    return max(MIN_ADJ, min(MAX_ADJ, adj))
