"""Apprendimento dagli scarti (penalità leggere e suggerimenti mai applicati da soli) e lacune → corsi."""

import math
import re
import unicodedata
from collections import Counter
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus

import yaml
from pydantic import BaseModel
from sqlmodel import Session, select

from searchjob.jobs.esco import skill_group
from searchjob.jobs.geo import distance_km
from searchjob.jobs.models import Job, JobMatch, JobPosting
from searchjob.jobs.rules import monthly_net
from searchjob.profiles import Preferences, normalize_name

DISCARD_REASONS = ("troppo lontano", "stipendio", "ruolo", "azienda", "altro")
COURSES = Path(__file__).resolve().parents[3] / "data-static" / "corsi.yaml"
STEP, MAX_PENALTY = -2, -10
SUGGEST_AFTER = 3
COMPANY_SUGGEST_AFTER = 2
GAP_WINDOW = timedelta(days=60)
NET_PER_RAL = 0.055  # stesso rapporto di rules.monthly_net
_STOP = {"addetto", "addetta", "operatore", "operatrice", "junior", "senior", "con", "per", "del", "della", "anche"}


class Suggestion(BaseModel):
    kind: str
    message: str
    change: dict[str, Any]


class Course(BaseModel):
    name: str
    url: str


class Gap(BaseModel):
    skill: str
    count: int
    courses: list[Course]


def _fold(text: str | None) -> str:
    folded = unicodedata.normalize("NFD", (text or "").lower())
    return "".join(c for c in folded if not unicodedata.combining(c))


def _words(title: str | None) -> list[str]:
    return [w for w in re.findall(r"[a-z]+", _fold(title)) if len(w) >= 4 and w not in _STOP]


def _penalty(count: int) -> int:
    return max(MAX_PENALTY, STEP * count)


def _net(posting: JobPosting) -> float | None:
    """Stipendio in netto mensile, solo se l'unità è confrontabile (non €/ora né lordo mensile)."""
    value = posting.salary_max or posting.salary_min
    if not value or not (posting.salary_unit in ("ral", "netto_mese") or (posting.salary_unit is None and value >= 300)):
        return None
    return monthly_net(value, posting.salary_unit)


def record_discard(session: Session, match: JobMatch, reason: str, note: str | None) -> JobMatch:
    """Segna lo scarto e aggiorna il riepilogo del profilo (`Profile.learned`)."""
    from searchjob.profiles.models import Profile

    if match.status == "scartato":
        revert_discard(session, match)  # scartato di nuovo: non si conta due volte
    match.status, match.discard_reason, match.discard_note = "scartato", reason, note
    match.discarded_at = datetime.now(UTC)
    from searchjob.jobs.contacts import (
        forget_contacts,  # dati di terzi: via con l'archiviazione
    )

    forget_contacts(session, match.job_id)
    from searchjob.contacts.cleanup import forget_job

    forget_job(session, match.job_id)  # rubrica: via i contatti che venivano solo da questo annuncio
    profile = session.get(Profile, match.profile_id)
    job = session.get(Job, match.job_id)
    if profile is not None and job is not None:
        posting = JobPosting(**job.data)
        prefs = Preferences.model_validate(profile.preferences or {})
        learned: dict[str, Any] = {"far_km": [], "salaries": [], "title_words": {}, "companies": {},
                                   **(profile.learned or {})}
        added: dict[str, Any] = {}
        if reason == "troppo lontano" and prefs.zone and posting.comune:
            km = distance_km(prefs.zone, posting.comune)
            if km is not None:
                added["far_km"] = round(km, 1)
                learned["far_km"] = [*learned["far_km"], added["far_km"]][-20:]
        elif reason == "stipendio" and (net := _net(posting)) is not None:
            added["salaries"] = round(net)
            learned["salaries"] = [*learned["salaries"], added["salaries"]][-20:]  # sempre netto mensile
        elif reason == "ruolo":
            words = dict(learned["title_words"])
            added["title_words"] = _words(posting.title)
            for word in added["title_words"]:
                words[word] = words.get(word, 0) + 1
            learned["title_words"] = words
        elif reason == "azienda" and posting.company:
            companies = dict(learned["companies"])
            entry = companies.get(normalize_name(posting.company), {"name": posting.company, "count": 0})
            companies[normalize_name(posting.company)] = {**entry, "count": entry["count"] + 1}
            added["company"] = normalize_name(posting.company)
            learned["companies"] = companies
        profile.learned = learned
        match.discard_snapshot = added
        session.add(profile)
    session.add(match)
    session.commit()
    session.refresh(match)
    return match


def revert_discard(session: Session, match: JobMatch) -> None:
    """Annulla il contributo di uno scarto al riepilogo (annuncio recuperato o scartato di nuovo)."""
    from searchjob.profiles.models import Profile

    added, profile = match.discard_snapshot or {}, session.get(Profile, match.profile_id)
    if profile is not None and added:
        learned = dict(profile.learned or {})
        for key in ("far_km", "salaries"):
            if key in added and added[key] in (values := list(learned.get(key) or [])):
                values.remove(added[key])
                learned[key] = values
        words = dict(learned.get("title_words") or {})
        for word in added.get("title_words") or []:
            if words.get(word, 0) > 1:
                words[word] -= 1
            else:
                words.pop(word, None)
        learned["title_words"] = words
        companies = dict(learned.get("companies") or {})
        if (key := added.get("company")) in companies:
            entry = companies[key]
            if entry["count"] > 1:
                companies[key] = {**entry, "count": entry["count"] - 1}
            else:
                companies.pop(key)
        learned["companies"] = companies
        profile.learned = learned
        session.add(profile)
    match.discard_snapshot = {}


def learned_adjustments(profile: Any) -> dict[str, Any]:
    learned = profile.learned or {}
    far, salaries = learned.get("far_km") or [], learned.get("salaries") or []
    return {
        "distance": {"km": min(far), "penalty": _penalty(len(far))} if far else None,
        "salary": {"max": max(salaries), "penalty": _penalty(len(salaries))} if salaries else None,
        "title_words": {w: _penalty(n) for w, n in (learned.get("title_words") or {}).items()},
        "companies": {key: _penalty(c["count"]) for key, c in (learned.get("companies") or {}).items()},
    }


def apply_learned(posting: JobPosting, adjustments: dict[str, Any], zone: str | None) -> int:
    """Penalità per annunci simili a quelli scartati (usata da `soft_adjustment`)."""
    adj = 0
    if (dist := adjustments.get("distance")) and zone and posting.comune:
        km = distance_km(zone, posting.comune)
        adj += dist["penalty"] if km is not None and km >= dist["km"] else 0
    if (salary := adjustments.get("salary")) and (net := _net(posting)) is not None:
        adj += salary["penalty"] if net <= salary["max"] else 0
    words = set(_words(posting.title))
    adj += min((p for w, p in (adjustments.get("title_words") or {}).items() if w in words), default=0)
    adj += (adjustments.get("companies") or {}).get(normalize_name(posting.company), 0) if posting.company else 0
    return adj


def preference_suggestions(profile: Any) -> list[Suggestion]:
    learned = profile.learned or {}
    prefs = Preferences.model_validate(profile.preferences or {})
    out: list[Suggestion] = []
    far = learned.get("far_km") or []
    if len(far) >= SUGGEST_AFTER:
        radius = max(5, int(min(far) // 5 * 5))
        if prefs.radius_km is None or radius < prefs.radius_km:
            out.append(Suggestion(kind="raggio", change={"radius_km": radius},
                                  message=f"Hai scartato {len(far)} annunci perché troppo lontani: "
                                          f"vuoi ridurre il raggio a {radius} km?"))
    salaries = learned.get("salaries") or []
    if len(salaries) >= SUGGEST_AFTER:
        minimum = float(math.ceil((max(salaries) + 1) / 50) * 50)  # netto mensile
        if prefs.salary_unit == "ral":  # proposta nella stessa unità delle preferenze
            minimum = float(math.ceil(minimum / NET_PER_RAL / 500) * 500)
        label = "RAL" if prefs.salary_unit == "ral" else "netti al mese"
        if prefs.salary_min is None or minimum > prefs.salary_min:
            out.append(Suggestion(kind="stipendio", change={"salary_min": minimum},
                                  message=f"Hai scartato {len(salaries)} annunci per lo stipendio: "
                                          f"vuoi impostare lo stipendio minimo a {minimum:.0f} € {label}?"))
    excluded = {_fold(r) for r in prefs.roles_excluded}
    for word, count in sorted((learned.get("title_words") or {}).items(), key=lambda x: -x[1]):
        if count >= SUGGEST_AFTER and word not in excluded:
            out.append(Suggestion(kind="ruolo", change={"roles_excluded_add": word},
                                  message=f"Hai scartato {count} annunci con «{word}» nel titolo: vuoi escluderli?"))
    blocked = {normalize_name(c) for c in prefs.companies_excluded}
    for key, entry in (learned.get("companies") or {}).items():
        if entry["count"] >= COMPANY_SUGGEST_AFTER and key not in blocked:
            out.append(Suggestion(kind="azienda", change={"companies_excluded_add": entry["name"]},
                                  message=f"Hai scartato {entry['count']} annunci di {entry['name']}: "
                                          "vuoi escludere questa azienda?"))
    return out


@lru_cache
def _courses() -> dict[str, Any]:
    return yaml.safe_load(COURSES.read_text(encoding="utf-8")) or {}


def _courses_for(skill: str, zone: str | None, *, general: bool = True) -> list[Course]:
    data, key = _courses(), _fold(skill)
    specific = [c for word, items in (data.get("competenze") or {}).items() if word in key for c in items]
    chosen = list({c["nome"]: c for c in [*specific, *((data.get("generali") or []) if general else [])]}.values())
    q, z = quote_plus(skill), quote_plus(zone or "")
    return [Course(name=c["nome"], url=c["url"].replace("{q}", q).replace("{zona}", z).replace("++", "+"))
            for c in chosen]


courses_for = _courses_for  # interfaccia pubblica: elenco generale dei corsi (ripiego dei Corsi gratuiti)


def known_courses(skill: str, zone: str | None) -> list[Course]:
    """Solo i corsi dell'elenco legati alla competenza, senza i generali (ruoli vicini)."""
    return _courses_for(skill, zone, general=False)


# Le lacune arrivano come frasi («manca la certificazione haccp richiesta come preferenziale»): si tiene solo
# il nome della competenza, senza AI. Una frase che resta lunga non è una competenza e non si mostra.
_GAP_LEAD = re.compile(r"^(?:manca(?:no)?|mancanza|assenza|non\s+(?:ha|possiede|indica|risulta|cita)|nessun[ao]?)"
                       r"\b[\s:,-]*(?:(?:di|del|della|dello|dei|delle|degli)\s+)?", re.I)
_GAP_ARTICLE = re.compile(r"^(?:(?:il|lo|la|i|gli|le|un|uno|una)\s+|l['’]\s*)", re.I)
_GAP_TAIL = re.compile(r"\s*(?:[,;(.]|\b(?:richiest|preferenzial|preferibil|gradit|obbligatori|necessari|"
                       r"indispensabil|come\b|che\b|in\s+quanto\b)).*$", re.I)
MAX_SKILL_WORDS = 4


def short_skill(gap: str) -> str | None:
    """Nome breve della competenza in una lacuna; `None` se resta una frase intera o è vuota."""
    text = _GAP_LEAD.sub("", (gap or "").strip())
    text = _GAP_ARTICLE.sub("", _GAP_TAIL.sub("", text)).strip(" :-")
    words = text.split()
    if not words or len(words) > MAX_SKILL_WORDS:
        return None
    return " ".join(words).lower()


def _gap_key(gap: str) -> tuple[str, str] | None:
    text = short_skill(gap)
    if text is None:
        return None
    label = skill_group(text) or text
    key = " ".join(w for w in re.findall(r"[a-z0-9]+", _fold(label)) if w not in {"del", "della", "di", "il", "la"})
    return key, label.strip().lower()


def recurring_gaps(session: Session, profile: Any, min_count: int = SUGGEST_AFTER) -> list[Gap]:
    """Lacune che compaiono in almeno `min_count` annunci degli ultimi 60 giorni, con corsi suggeriti."""
    since = datetime.now(UTC) - GAP_WINDOW
    rows = session.exec(select(JobMatch, Job).where(JobMatch.profile_id == profile.id, Job.id == JobMatch.job_id,
                                                    Job.created_at >= since)).all()
    counts: Counter[str] = Counter()
    labels: dict[str, str] = {}
    for match, _ in rows:
        for key, label in {k for g in match.gaps if (k := _gap_key(g))}:
            counts[key] += 1
            labels.setdefault(key, label)
    zone = Preferences.model_validate(profile.preferences or {}).zone
    return [Gap(skill=labels[k], count=n, courses=_courses_for(labels[k], zone))
            for k, n in counts.most_common() if n >= min_count]
