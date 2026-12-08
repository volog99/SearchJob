"""Affinità in locale: vettori di annunci e profilo calcolati sul PC (model2vec), somiglianza del coseno con numpy.
Annunci simili, doppioni della stessa azienda e prefiltro prima del Valutatore. Senza modello: tutto spento."""

import hashlib
import re
import time
import uuid
from difflib import SequenceMatcher
from typing import Any

import numpy as np
from sqlmodel import Session, select

from searchjob import monitor
from searchjob.affinity import model
from searchjob.affinity.models import JobVector, ProfileVector
from searchjob.affinity.skills import (  # competenze richieste, per «Andamento»
    SkillDemand,
    SkillDemandView,
    demand_view,
)
from searchjob.jobs.clean import posting_for_ai
from searchjob.jobs.models import Job
from searchjob.monitor import AffinityEvent

DUPLICATE = 0.93  # somiglianza oltre la quale due annunci della stessa azienda sono proposti come doppione
DUPLICATE_TITLE = 0.9  # e titoli quasi uguali: stesso testo con livello diverso («Staff» / «Senior») non è un doppione
SIMILAR = 5
__all__ = ["SkillDemand", "SkillDemandView", "affinity_of", "demand_view", "prefilter", "refresh", "similar"]


def _join(*parts: Any) -> str:
    out: list[str] = []
    for p in parts:
        if isinstance(p, list):
            out += [str(x) for x in p if x]
        elif p:
            out.append(str(p))
    return "\n".join(out).strip()


def job_text(job: Job) -> str:
    """Titolo, requisiti e descrizione ripulita (lo stesso annuncio che vedrebbe l'AI, senza contatti)."""
    p = posting_for_ai(job.data or {}, max_description=1500)
    return _join(p.get("title"), p.get("requirements"), p.get("description"))


def profile_text(profile: Any) -> str:
    """Titolo, competenze, esperienze e mansioni cercate; vuoto se il profilo non dice nulla."""
    sheet = profile.sheet or {}
    prefs = profile.preferences or {}
    work = [_join(w.get("position"), w.get("summary")) for w in sheet.get("work") or [] if isinstance(w, dict)]
    skills = [s.get("name") for s in sheet.get("skills") or [] if isinstance(s, dict)]
    basics = sheet.get("basics") or {}
    return _join(basics.get("label"), basics.get("summary"), skills, work, prefs.get("roles_wanted"))


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _vec(raw: bytes) -> np.ndarray:
    return np.frombuffer(raw, dtype=np.float32)


def refresh(session: Session, profile: Any) -> int:
    """Calcola i vettori mancanti o vecchi del profilo e dei suoi annunci; restituisce gli annunci ricalcolati."""
    if not model.available():
        return 0
    started = time.monotonic()
    jobs = session.exec(select(Job).where(Job.profile_id == profile.id)).all()
    known = {v.job_id: v for v in session.exec(select(JobVector).where(JobVector.profile_id == profile.id)).all()}
    todo = [(job, text, _digest(text)) for job in jobs if (text := job_text(job))]
    todo = [t for t in todo if t[0].id not in known or known[t[0].id].digest != t[2]]
    for start in range(0, len(todo), 256):
        chunk = todo[start:start + 256]
        for (job, _, digest), vec in zip(chunk, model.encode([t[1] for t in chunk]), strict=True):
            row = known.get(job.id) or JobVector(job_id=job.id, profile_id=profile.id, digest=digest, vec=b"")
            row.digest, row.vec = digest, vec.astype(np.float32).tobytes()
            session.add(row)
    text = profile_text(profile)
    current = session.get(ProfileVector, profile.id)
    if not text and current is not None:
        session.delete(current)
    elif text and (current is None or current.digest != _digest(text)):
        pv = current or ProfileVector(profile_id=profile.id, digest="", vec=b"")
        pv.digest, pv.vec = _digest(text), model.encode([text])[0].astype(np.float32).tobytes()
        session.add(pv)
    session.commit()
    if todo:
        monitor.emit(AffinityEvent, jobs=len(todo), seconds=round(time.monotonic() - started, 3))
    return len(todo)


def _company(job: Job) -> str:
    return " ".join(str((job.data or {}).get("company") or "").lower().split())


def _title(job: Job) -> str:
    text = re.sub(r"\(.*?\)", " ", str((job.data or {}).get("title") or "").lower())
    return " ".join(re.findall(r"[a-z0-9àèéìòù]+", text))


def _same_role(a: Job, b: Job) -> bool:
    return SequenceMatcher(None, _title(a), _title(b)).ratio() >= DUPLICATE_TITLE


def similar(session: Session, job_id: uuid.UUID, k: int = SIMILAR) -> list[dict[str, Any]]:
    """Annunci dello stesso profilo più vicini a questo; «duplicate» se della stessa azienda e quasi uguali."""
    job = session.get(Job, job_id)
    if job is None or not model.available():
        return []
    from searchjob.profiles.models import Profile

    profile = session.get(Profile, job.profile_id)
    refresh(session, profile)
    rows = session.exec(select(JobVector).where(JobVector.profile_id == job.profile_id)).all()
    target = next((r for r in rows if r.job_id == job.id), None)
    others = [r for r in rows if r.job_id != job.id]
    if target is None or not others:
        return []
    sims = np.stack([_vec(r.vec) for r in others]) @ _vec(target.vec)
    best = sorted(zip(others, sims, strict=True), key=lambda x: float(x[1]), reverse=True)[:k]
    jobs = {j.id: j for j in session.exec(select(Job).where(Job.id.in_([r.job_id for r, _ in best]))).all()}  # type: ignore[attr-defined]
    out = []
    for row, sim in best:
        other = jobs.get(row.job_id)
        if other is None:
            continue
        out.append({"id": str(other.id), "title": (other.data or {}).get("title") or "Annuncio",
                    "company": (other.data or {}).get("company") or "", "affinity": round(float(sim) * 100),
                    "duplicate": bool(float(sim) >= DUPLICATE and _company(other) and _company(other) == _company(job)
                                      and _same_role(other, job))})
    return out


def affinity_of(session: Session, profile: Any, job_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    """Affinità (0–100) tra il profilo e ogni annuncio; vuoto senza modello o con il profilo vuoto."""
    if not model.available() or not job_ids:
        return {}
    refresh(session, profile)
    pv = session.get(ProfileVector, profile.id)
    if pv is None:
        return {}
    rows = session.exec(select(JobVector).where(JobVector.job_id.in_(job_ids))).all()  # type: ignore[attr-defined]
    target = _vec(pv.vec)
    return {r.job_id: max(0, round(float(_vec(r.vec) @ target) * 100)) for r in rows}


def prefilter(session: Session, profile: Any, jobs: list[Job], threshold: int) -> tuple[list[Job], list[tuple[Job, int]]]:
    """Prima del Valutatore: gli annunci sotto la soglia non consumano token. Senza modello o profilo: tutti passano."""
    scores = affinity_of(session, profile, [j.id for j in jobs])
    if not scores:
        return jobs, []
    keep = [j for j in jobs if scores.get(j.id, 100) >= threshold]
    low = [(j, scores[j.id]) for j in jobs if scores.get(j.id, 100) < threshold]
    return keep, low
